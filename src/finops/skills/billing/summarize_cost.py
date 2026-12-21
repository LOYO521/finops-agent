"""billing.summarize_cost —— 账期成本汇总与产品分布（薄适配器）。

I/O 模型保持不变，逻辑委托 BillingService（application/billing_service），
本层只做：输入校验 → 用例调用 → 领域错误翻译为 SkillError。
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from finops.composition.container import billing_service
from finops.core.errors import AppError
from finops.domain.shared.period import Period
from finops.skills.base import BaseSkill, SkillError
from finops.skills.registry import register


class SummarizeCostInput(BaseModel):
    period: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="账期，YYYY-MM")


class ProductShare(BaseModel):
    product_code: str
    product_name: str = ""
    product_category: str = ""
    cost: str
    share: str


class SummarizeCostOutput(BaseModel):
    period: str
    total: str
    by_product: list[ProductShare]
    currency: str = "CNY"


class SummarizeCostSkill(BaseSkill):
    name = "summarize_cost"
    description = "查询账期总成本与按产品的金额分布（share 为百分比）。"
    input_model = SummarizeCostInput
    output_model = SummarizeCostOutput

    async def run(self, payload: SummarizeCostInput) -> SummarizeCostOutput:  # type: ignore[override]
        try:
            Period.parse(payload.period)
        except ValueError as exc:
            raise SkillError("INVALID_PERIOD", str(exc)) from exc
        try:
            summary = billing_service().summary(payload.period)
        except AppError as exc:
            if exc.code == "BILL_NOT_SYNCED":
                raise SkillError(
                    "BILL_NOT_SYNCED", "该账期尚未同步账单，请先执行 make sync"
                ) from exc
            raise SkillError(exc.code, exc.message) from exc
        return SummarizeCostOutput(
            period=payload.period,
            total=summary.total,
            by_product=[
                ProductShare(
                    product_code=item.product_code,
                    product_name=item.product_name,
                    product_category=item.product_category,
                    cost=item.cost,
                    share=item.share,
                )
                for item in summary.by_product
            ],
            currency=summary.currency,
        )


register(SummarizeCostSkill())
