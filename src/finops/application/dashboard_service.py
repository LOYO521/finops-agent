"""看板用例：KPI、近 30 天趋势与 Top 产品（组合账单/资源两个端口）。"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from finops.application.common import parse_period_or_422
from finops.application.resource_service import ResourceService
from finops.core.errors import AppError
from finops.domain.billing.ports import BillingRepositoryPort
from finops.domain.billing.product_categories import product_category
from finops.domain.billing.product_names import product_display_name
from finops.domain.billing.tags import apply_resource_tags
from finops.domain.shared.money import money, percent, share_of
from finops.domain.shared.period import DateRange, previous_month
from finops.domain.shared.tags import lookup_tag
from finops.schemas.dashboard import (
    DashboardOverviewOut,
    DashboardTopProductOut,
    DashboardTrendPointOut,
    KpiOut,
)

TREND_DAYS = 30
_ZERO = Decimal("0")


def _mom_delta(current: Decimal, previous: Decimal) -> str | None:
    if previous <= 0:
        return None
    return percent((current - previous) / previous * 100)


class DashboardService:
    """看板聚合应用服务。"""

    def __init__(
        self, billing_repository: BillingRepositoryPort, resource_service: ResourceService
    ) -> None:
        self._billing = billing_repository
        self._resources = resource_service

    def overview(self, period: str | None = None) -> DashboardOverviewOut:
        period = period or previous_month()
        month = parse_period_or_422(period)
        window = month.bounds()
        prev_month = month.previous()

        synced = self._billing.has_data(month)
        total = self._billing.total(month)
        prev_total = self._billing.total(prev_month)
        by_product = self._billing.sum_by_product(month) if synced else []
        resource_total = self._resources.count()
        records = self._billing.fetch_range(window) if synced else []
        trend_end = window.end - timedelta(days=1)
        trend_start = max(window.start, trend_end - timedelta(days=TREND_DAYS - 1))
        daily = (
            self._billing.daily_trend(DateRange(trend_start, window.end)) if synced else {}
        )

        unallocated = _ZERO
        resource_tags = self._resources.tag_map() if records else {}
        for record in apply_resource_tags(records, resource_tags):
            if not lookup_tag(record.tags, "department"):
                unallocated += record.cost
        try:
            idle_count = len(self._resources.idle(cpu_threshold_pct=5.0, days=7).items)
        except AppError:
            idle_count = 0

        kpis = [
            KpiOut(
                key="total_cost",
                label=f"{period} 总成本",
                value=total.render(),
                unit="元",
                delta_pct=_mom_delta(total.amount, prev_total.amount),
            ),
            KpiOut(key="resources", label="资源快照", value=str(resource_total), unit="个"),
            KpiOut(key="idle_resources", label="疑似闲置", value=str(idle_count), unit="个"),
            KpiOut(
                key="unallocated_cost",
                label="未分配成本（department）",
                value=money(unallocated),
                unit="元",
            ),
        ]

        return DashboardOverviewOut(
            period=period,
            synced=synced,
            kpis=kpis,
            trend=[
                DashboardTrendPointOut(
                    date=day,
                    cost=value.render() if (value := daily.get(day)) is not None else "0.00",
                )
                for day in DateRange(trend_start, trend_end + timedelta(days=1)).iter_days()
            ],
            top_products=[
                DashboardTopProductOut(
                    product_code=product_code,
                    product_name=product_display_name(product_code, product_name),
                    product_category=product_category(product_code, product_name),
                    cost=cost.render(),
                    share=str(share_of(cost.amount, total.amount)),
                )
                for product_code, product_name, cost in by_product[:5]
            ],
        )


__all__ = ["DashboardService", "TREND_DAYS"]
