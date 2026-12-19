import json
from decimal import Decimal
from typing import Any, Literal

from fastapi.encoders import jsonable_encoder
from langchain.tools import tool
from langgraph.config import get_stream_writer
from langgraph.prebuilt import ToolRuntime
from langgraph.types import interrupt
from pydantic import Field

from app.agents.schemas import InsuranceAgentContext
from app.core.logging import get_logger
from app.infra.database import AsyncSessionFactory, session_scope
from app.modules.insurance_plan.schemas import InsurancePlanCreate
from app.modules.insurance_plan.service import InsurancePlanService
from app.modules.product.models import Product
from app.modules.product.service import ProductService

logger = get_logger(__name__)

@tool
async def query_candidate_products(
        categories: list[Literal["medical","critical_illness","life","accident"]],
        premium_min: Decimal | None = Field(default=None, ge=0),
        limit_per_category: int = Field(default=5, ge=1, le=20)
):
    """
    根据险种和保费条件查询可用于推荐的候选保险产品。当用户咨询具体保险产品或需要保险产品推荐时使用。

    Args:
        categories: 产品分类列表，可选值为 medical、critical_illness、life、accident。
        premium_min: 最低保费上限，可选参数，只返回最低保费小于该值的产品。
        limit_per_category: 每个险种最多返回的产品数量，可选参数，默认5。
    """

    logger.info(
        "工具调用 query_candidate_products：入参",
        categories=categories,
        premium_min=str(premium_min) if premium_min is not None else None,
        limit_per_category=limit_per_category,
    )

    async with AsyncSessionFactory() as session:
        service= ProductService(session)
        products: list[Product] = await service.list_candidates(
            categories,
            premium_min,
            limit_per_category
        )
        result = jsonable_encoder(products)
        logger.info(
            "工具调用 query_candidate_products：返回给 Agent 的结果",
            count=len(result),
            products=result,
        )
        return result



@tool
async def query_product_clause(
    query: str,
    k: int,
    product_id: int,
) -> str:
    """查询指定保险产品的条款内容。

    Args:
        query: 需要从保险条款中查询的问题。
        k: 返回的文档数量。
        product_id: 保险产品ID。
    """
    from app.rag import retriever

    try:
        chunks = await retriever.retrieve(query, k, product_id)
    except Exception:
        logger.exception(
            "工具调用 query_product_clause：检索失败",
            product_id=product_id,
            query=query,
        )
        return "查询保险条款失败，请稍后重试。"

    chunks = [chunk for chunk in chunks if chunk is not None]
    if not chunks:
        return "没有查询到相关保险条款。"

    # 把model转换字典数据
    # 引用编号带上 product_id，避免同一轮里查询多个产品时 ref-001 互相覆盖
    sources = {
        # 最终格式 {"ref-2-001": {"content": ""}}
        f"ref-{chunk.product_id}-{i:03d}": {
            "product_id": chunk.product_id,
            "clause_name": chunk.clause_name,
            "section_path": chunk.section_path,
            "content": chunk.content,
        }
        for i, chunk in enumerate(chunks, start=1)
    }
    # 把sources写到自定义事件中
    writer = get_stream_writer()
    writer({"type": "additional_info", "data": sources})
    # 以JSON格式返回
    return json.dumps(sources, ensure_ascii=False)

@tool
async def save_insurance_plan(
    plan: InsurancePlanCreate,
    runtime: ToolRuntime[InsuranceAgentContext],
) -> dict[str, str]:
    """请用户确认后，保存当前保险推荐方案。"""

    decision: dict[str, Any] = interrupt(  # 中断执行，把方案发给用户看看
        {
            "plan": plan.model_dump(mode="json"),
            "confirm_info": "是否确认保存这份保险推荐方案？",
            "action": ["approve", "reject"],
        }
    )
    # 如果用户拒绝，则拒绝向下执行
    if decision.get("action") != "approve":
        return {"message": f"用户取消保存保险方案, 原因:{decision.get('reject_reason')}"}

    async with session_scope() as session:
        service = InsurancePlanService(session)
        plan_id = await service.create_plan(
            user_id=runtime.context.user_id,
            data=plan,
        )

    return {
        "plan_id": str(plan_id),
        "message": "保险方案保存成功",
    }