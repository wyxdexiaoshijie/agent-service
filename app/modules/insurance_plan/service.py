from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.insurance_plan.models import InsurancePlan, InsurancePlanItem
from app.modules.insurance_plan.schemas import InsurancePlanCreate
from app.modules.product.models import Product


class InsurancePlanService:
    """保险推荐方案保存服务"""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_plan(
        self,
        user_id: int,
        data: InsurancePlanCreate,
    ) -> UUID:
        # 1.校验产品是否存在，避免外键约束失败
        product_ids = [item.product_id for item in data.items]
        existing_ids = set(
            (
                await self.session.scalars(
                    select(Product.id).where(Product.id.in_(product_ids))
                )
            ).all()
        )
        missing = [product_id for product_id in product_ids if product_id not in existing_ids]
        if missing:
            raise ValueError(f"以下产品不存在: {missing}")

        # 2.写入方案主表
        plan_id = uuid4()
        self.session.add(
            InsurancePlan(
                id=plan_id,
                user_id=user_id,
                plan_name=data.plan_name,
                summary=data.summary,
                insured_profile=data.insured_profile,
                annual_premium_budget=data.annual_premium_budget,
                status="uninsured",
            )
        )

        # 3.写入方案项
        for index, item in enumerate(data.items, start=1):
            self.session.add(
                InsurancePlanItem(
                    id=uuid4(),
                    plan_id=plan_id,
                    product_id=item.product_id,
                    priority=item.priority if item.priority is not None else index,
                    recommendation_reason=item.recommendation_reason,
                    annual_premium_budget=item.annual_premium_budget,
                    status="uninsured",
                )
            )

        await self.session.flush()
        return plan_id
