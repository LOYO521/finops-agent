"""账单查询用例：编排仓储端口与领域服务，输出 API 契约模型。

错误分层：
- 参数/区间/排序非法 → AppError（422，消息与旧 services.billing 逐字一致）；
- 账期无数据 → AppError BILL_NOT_SYNCED（409，HTTP 文案）；
- 明细查询无数据 → DomainError BILL_NOT_SYNCED（由 skill 边界翻译为短文案）。
"""

from __future__ import annotations

from datetime import date

from finops.application.common import not_synced_409, parse_period_or_422
from finops.core.errors import AppError
from finops.domain.billing.model import BillDetails
from finops.domain.billing.ports import BillingRepositoryPort
from finops.domain.billing.product_categories import product_category
from finops.domain.billing.product_names import product_display_name
from finops.domain.billing.services import CostSummaryCalculator, TrendBuilder
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money
from finops.domain.shared.period import DateRange
from finops.schemas.bills import (
    BillSummaryOut,
    BillTrendOut,
    ProductShareOut,
    TopInstanceOut,
    TopInstancesOut,
    TrendPointOut,
)

MAX_TREND_DAYS = 366


class BillingService:
    """账单查询应用服务。"""

    def __init__(self, repository: BillingRepositoryPort) -> None:
        self._repository = repository

    def summary(self, period: str) -> BillSummaryOut:
        month = parse_period_or_422(period)
        try:
            result = CostSummaryCalculator.calculate(
                month, self._repository.sum_by_product(month)
            )
        except DomainError as exc:
            raise not_synced_409(period) from exc
        return BillSummaryOut(
            period=period,
            total=result.total.render(),
            by_product=[
                ProductShareOut(
                    product_code=item.product_code,
                    product_name=item.product_name,
                    product_category=item.product_category,
                    cost=item.cost.render(),
                    share=item.share.render(),
                )
                for item in result.by_product
            ],
            currency=result.currency,
        )

    def trend(self, start: date, end: date) -> BillTrendOut:
        if start > end:
            raise AppError("INVALID_RANGE", "start 不能晚于 end", 422)
        if (end - start).days + 1 > MAX_TREND_DAYS:
            raise AppError("INVALID_RANGE", f"趋势区间不能超过 {MAX_TREND_DAYS} 天", 422)
        window = DateRange.closed(start, end)
        try:
            series = TrendBuilder.build(window, self._repository.daily_trend(window))
        except DomainError as exc:
            raise not_synced_409(f"{start}~{end}") from exc
        return BillTrendOut(
            start=start,
            end=end,
            series=[
                TrendPointOut(date=point.date, cost=point.cost.render())
                for point in series.points
            ],
        )

    def top_instances(self, period: str, n: int = 10, order: str = "desc") -> TopInstancesOut:
        month = parse_period_or_422(period)
        if order not in {"asc", "desc"}:
            raise AppError("INVALID_ORDER", "order 仅支持 asc / desc", 422)
        if not self._repository.has_data(month):
            raise not_synced_409(period)
        rows = self._repository.top_instances(month, n, descending=order == "desc")
        return TopInstancesOut(
            period=period,
            order=order,
            items=[
                TopInstanceOut(
                    instance_id=instance_id,
                    product_code=product_code,
                    product_name=product_display_name(product_code, product_name),
                    product_category=product_category(product_code, product_name),
                    cost=cost.render(),
                )
                for instance_id, product_code, product_name, cost in rows
            ],
        )

    def details(
        self,
        window: DateRange,
        product_code: str | None = None,
        instance_id: str | None = None,
    ) -> BillDetails:
        rows = self._repository.fetch_range(window, product_code)
        if not rows:
            raise DomainError("BILL_NOT_SYNCED", "该账期尚未同步账单，请先执行 make sync")
        selected = tuple(
            row for row in rows if instance_id is None or row.instance_id == instance_id
        )
        total = Money.zero()
        for row in selected:
            total = total + Money.of(row.cost)
        return BillDetails(bills=selected, total=total)
