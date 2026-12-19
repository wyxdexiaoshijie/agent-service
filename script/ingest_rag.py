"""RAG知识库构建脚本：查询所有保险产品，解析条款并写入向量库和数据库"""

import asyncio

from langchain_community.embeddings import DashScopeEmbeddings
from langchain_milvus import BM25BuiltInFunction, Milvus
from langchain_ollama import OllamaEmbeddings
from sqlalchemy import select

from app.core.config import settings
from app.core.logging import get_logger
from app.infra.database import AsyncSessionFactory
from app.modules.product.service import ProductService
from app.rag.models import ParentChunk
from app.rag.pipeline import RAGPipeline

logger = get_logger(__name__)

COLLECTION_NAME = "insurance_collection"


def _vector_parent_ids(vector_store: Milvus, product_id: int) -> set[str]:
    """查询 Milvus 中该产品所有子块关联的 parent_id。"""
    client = vector_store.client
    if not client.has_collection(COLLECTION_NAME):
        return set()
    rows = client.query(
        collection_name=COLLECTION_NAME,
        filter=f"product_id == {product_id}",
        output_fields=["parent_id"],
        limit=16384,
    )
    return {row["parent_id"] for row in rows if row.get("parent_id")}


async def main() -> None:
    # 1.初始化EmbeddingModel
    embeddings = DashScopeEmbeddings(
        model="text-embedding-v4"
    )

    # 2.初始化VectorStore，会自动创建Collection
    vector_store = Milvus(
        embedding_function=embeddings,
        collection_name=COLLECTION_NAME,
        builtin_function=BM25BuiltInFunction(analyzer_params={"type": "chinese"}),
        vector_field=["dense", "sparse"],
        connection_args={"uri": settings.rag.milvus_url},
        auto_id=True,
    )

    # 3.初始化Pipeline
    pipeline = RAGPipeline(vector_store)

    try:
        # 4.查询所有products，以及PostgreSQL中每个产品已有的父块ID
        async with AsyncSessionFactory() as session:
            service = ProductService(session)
            products = await service.list_products()
            rows = await session.execute(
                select(ParentChunk.product_id, ParentChunk.id)
            )
            parent_ids_by_product: dict[int, set[str]] = {}
            for product_id, chunk_id in rows.all():
                parent_ids_by_product.setdefault(product_id, set()).add(str(chunk_id))
        logger.info(f"查询到 {len(products)} 个产品")

        # 5.逐个产品构建知识库：向量和父块都存在且能对应上才跳过，避免重复解析和 embedding
        skipped = 0
        for product in products:
            pg_parent_ids = parent_ids_by_product.get(product.id, set())
            vector_parent_ids = _vector_parent_ids(vector_store, product.id)

            if vector_parent_ids and vector_parent_ids.issubset(pg_parent_ids):
                logger.info(f"跳过（已有历史数据）: {product.name}")
                skipped += 1
                continue

            if vector_parent_ids or pg_parent_ids:
                logger.info(
                    f"检测到历史数据不完整，重新构建: {product.name}",
                    vectors=len(vector_parent_ids),
                    parents=len(pg_parent_ids),
                )

            logger.info(f"正在构建知识库: {product.name}...")
            await pipeline.ingest(product)
            logger.info(f"完成: {product.name}")

        logger.info(
            f"RAG知识库构建完成✅（新构建 {len(products) - skipped} 个，跳过 {skipped} 个）"
        )
    finally:
        pipeline.close()
        vector_store.client.close()


if __name__ == "__main__":
    asyncio.run(main())
