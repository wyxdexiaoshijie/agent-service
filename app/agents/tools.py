from decimal import Decimal
from typing import Literal

from fastapi.encoders import jsonable_encoder
from langchain.tools import tool
from pydantic import Field

from app.core.logging import get_logger
from app.infra.database import AsyncSessionFactory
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