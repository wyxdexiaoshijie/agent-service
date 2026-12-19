from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, model_validator


class InsurancePlanItemCreate(BaseModel):
    """保险方案中的单个推荐产品"""

    product_id: int = Field(description="保险产品ID，必须来自 query_candidate_products 的查询结果")
    priority: int | None = Field(
        default=None,
        ge=1,
        description="方案内展示顺序，从1开始；不传则按传入顺序排列",
    )
    recommendation_reason: str | None = Field(
        default=None,
        description="推荐该产品的理由",
    )
    annual_premium_budget: Decimal | None = Field(
        default=None,
        ge=0,
        description="该产品年缴预算参考（元）",
    )


class InsurancePlanCreate(BaseModel):
    """保存保险推荐方案的入参"""

    plan_name: str = Field(min_length=1, max_length=120, description="方案名称")
    summary: str | None = Field(default=None, description="方案整体说明")
    insured_profile: dict[str, Any] = Field(
        default_factory=dict,
        description="推荐时使用的被保险人画像，如年龄、预算、关注点等",
    )
    annual_premium_budget: Decimal | None = Field(
        default=None,
        ge=0,
        description="组合年缴预算参考（元）",
    )
    items: list[InsurancePlanItemCreate] = Field(
        min_length=1,
        description="推荐的产品组合，至少包含一个产品",
    )

    @model_validator(mode="after")
    def check_unique_products(self) -> "InsurancePlanCreate":
        product_ids = [item.product_id for item in self.items]
        if len(product_ids) != len(set(product_ids)):
            raise ValueError("items 中不能包含重复的 product_id")
        return self
