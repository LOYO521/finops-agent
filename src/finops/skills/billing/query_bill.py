"""billing.query_bill —— 查询账单明细（薄适配器）。

I/O 模型保持不变，逻辑委托 BillingService（application/billing_service），
本层只做：闭区间语义转换 → 用例调用 → 领域错误翻译为 SkillError。
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel

from finops.composition.container import billing_service
from finops.domain.billing.product_categories import product_category
from finops.domain.billing.product_names import product_display_name
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money
from finops.domain.shared.period import DateRange
from finops.skills.base import BaseSkill, SkillError
from finops.skills.registry import register


class QueryBillInput(BaseModel):
    start: date
    end: date
    product_code: str | None = None
    instance_id: str | None = None


class BillItem(BaseModel):
    bill_date: date
    product_code: str
    product_name: str = ""
    product_category: str = ""
    instance_id: str | None
    cost: str
    currency: str


class QueryBillOutput(BaseModel):
    items: list[BillItem]
    total_cost: str
    currency: str = "CNY"


class QueryBillSkill(BaseSkill):
    name = "query_bill"
    description = "查询指定日期区间的账单明细，可按产品与实例过滤。金额为两位小数字符串。"
    input_model = QueryBillInput
    output_model = QueryBillOutput

    async def run(self, payload: QueryBillInput) -> QueryBillOutput:  # type: ignore[override]
        try:
            window = DateRange.closed(payload.start, payload.end)
        except ValueError as exc:
            # 与旧实现一致：倒置区间视为空结果，归为账期未同步
            raise SkillError("BILL_NOT_SYNCED", "该账期尚未同步账单，请先执行 make sync") from exc
        try:
            details = billing_service().details(
                window, product_code=payload.product_code, instance_id=payload.instance_id
            )
        except DomainError as exc:
            raise SkillError(exc.code, exc.message) from exc
        items = [
            BillItem(
                bill_date=row.bill_date,
                product_code=row.product_code,
                product_name=product_display_name(row.product_code, row.product_name),
                product_category=product_category(row.product_code, row.product_name),
                instance_id=row.instance_id,
                cost=Money.of(row.cost).render(),
                currency=row.currency,
            )
            for row in details.bills
        ]
        return QueryBillOutput(
            items=items,
            total_cost=details.total.render(),
            currency=items[0].currency if items else "CNY",
        )


register(QueryBillSkill())
