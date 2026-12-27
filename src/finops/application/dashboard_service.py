"""看板用例：KPI、账期趋势（日/周/月 + 预算线）、TopN 与成本结构。"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from finops.application.common import parse_period_or_422
from finops.application.resource_service import ResourceService
from finops.core.errors import AppError
from finops.domain.billing.charge_types import (
    CHARGE_TYPE_LABELS,
    CHARGE_TYPES,
    normalize_charge_type,
)
from finops.domain.billing.ports import BillingRepositoryPort
from finops.domain.billing.product_categories import product_category
from finops.domain.billing.product_names import product_display_name
from finops.domain.billing.tags import apply_resource_tags
from finops.domain.enums import UNALLOCATED
from finops.domain.shared.money import Money, percent, quantize_cent, share_of
from finops.domain.shared.period import Period, previous_month
from finops.domain.shared.tags import lookup_tag
from finops.schemas.dashboard import (
    DashboardCostStructureOut,
    DashboardOverviewOut,
    DashboardTopItemOut,
    DashboardTopProductOut,
    DashboardTrendPointOut,
    KpiOut,
)

if TYPE_CHECKING:
    from finops.domain.billing.model import BillRecord
    from finops.domain.budget.ports import BudgetRepositoryPort
    from finops.domain.resource.model import ResourceRecord

TREND_DAYS = 30
_ZERO = Decimal("0")
_GRANULARITIES = ("day", "week", "month")
_DIMENSIONS = ("cost_center", "product", "tag", "region")
_MIN_TOP_N = 1
_MAX_TOP_N = 20
_UNKNOWN_REGION = "__UNKNOWN__"
_BUCKET_DAYS = {"day": 1, "week": 7}


def _mom_delta(current: Decimal, previous: Decimal) -> str | None:
    if previous <= 0:
        return None
    return percent((current - previous) / previous * 100)


def _daily_costs(records: Sequence[BillRecord]) -> dict[date, Decimal]:
    sums: dict[date, Decimal] = defaultdict(lambda: _ZERO)
    for record in records:
        sums[record.bill_date] += record.cost
    return sums


def _build_trend(
    month: Period,
    granularity: str,
    daily: Mapping[date, Decimal],
    total: Money,
) -> list[DashboardTrendPointOut]:
    window = month.bounds()
    if granularity == "month":
        return [
            DashboardTrendPointOut(
                date=window.start, label=month.label, cost=total.render()
            )
        ]
    if granularity == "week":
        buckets: dict[date, Decimal] = {}
        for day in window.iter_days():
            monday = day - timedelta(days=day.weekday())
            buckets[monday] = buckets.get(monday, _ZERO) + daily.get(day, _ZERO)
        points: list[DashboardTrendPointOut] = []
        for monday in sorted(buckets):
            sunday = monday + timedelta(days=6)
            points.append(
                DashboardTrendPointOut(
                    date=monday,
                    label=f"{monday:%m-%d}~{sunday:%m-%d}",
                    cost=Money.of(buckets[monday]).render(),
                )
            )
        return points
    return [
        DashboardTrendPointOut(
            date=day,
            label=f"{day:%m-%d}",
            cost=Money.of(daily.get(day, _ZERO)).render(),
        )
        for day in window.iter_days()
    ]


def _top_items(
    records: Sequence[BillRecord],
    resources: Mapping[str, ResourceRecord],
    *,
    dimension: str,
    tag_key: str,
    n: int,
    total: Decimal,
) -> list[DashboardTopItemOut]:
    if not records:
        return []
    costs: dict[str, Decimal] = defaultdict(lambda: _ZERO)
    labels: dict[str, str] = {}
    cloud_names: dict[str, str] = {}
    for record in records:
        tags = record.tags or {}
        if dimension == "product":
            key = record.product_code
            if record.product_name and key not in cloud_names:
                cloud_names[key] = record.product_name
        elif dimension == "cost_center":
            key = lookup_tag(tags, "cost_center") or UNALLOCATED
            labels.setdefault(key, "未分配" if key == UNALLOCATED else key)
        elif dimension == "tag":
            key = lookup_tag(tags, tag_key) or UNALLOCATED
            labels.setdefault(key, "未分配" if key == UNALLOCATED else key)
        else:
            resource = resources.get(record.instance_id) if record.instance_id else None
            region = (resource.region_id if resource is not None else "") or _UNKNOWN_REGION
            key = region
            labels.setdefault(key, "未知地域" if key == _UNKNOWN_REGION else key)
        costs[key] += record.cost
    if dimension == "product":
        for key in costs:
            labels[key] = product_display_name(key, cloud_names.get(key))
    ordered = sorted(costs.items(), key=lambda pair: (-pair[1], pair[0]))[:n]
    return [
        DashboardTopItemOut(
            key=key,
            label=labels.get(key, key),
            cost=Money.of(cost).render(),
            share=str(share_of(cost, total)),
        )
        for key, cost in ordered
    ]


def _cost_structure(
    records: Sequence[BillRecord], total: Decimal
) -> list[DashboardCostStructureOut]:
    sums: dict[str, Decimal] = {charge_type: _ZERO for charge_type in CHARGE_TYPES}
    for record in records:
        normalized = normalize_charge_type(record.charge_type)
        sums[normalized] = sums.get(normalized, _ZERO) + record.cost
    return [
        DashboardCostStructureOut(
            charge_type=charge_type,
            label=CHARGE_TYPE_LABELS[charge_type],
            cost=Money.of(sums[charge_type]).render(),
            share=str(share_of(sums[charge_type], total)),
        )
        for charge_type in CHARGE_TYPES
    ]


class DashboardService:
    """看板聚合应用服务。"""

    def __init__(
        self,
        billing_repository: BillingRepositoryPort,
        resource_service: ResourceService,
        budget_repository: BudgetRepositoryPort | None = None,
    ) -> None:
        self._billing = billing_repository
        self._resources = resource_service
        self._budgets = budget_repository

    def overview(
        self,
        period: str | None = None,
        granularity: str = "day",
        dimension: str = "product",
        tag_key: str = "department",
        n: int = 5,
    ) -> DashboardOverviewOut:
        if granularity not in _GRANULARITIES:
            raise AppError(
                "VALIDATION_ERROR",
                f"不支持的粒度: {granularity}，可选：{'/'.join(_GRANULARITIES)}",
                422,
            )
        if dimension not in _DIMENSIONS:
            raise AppError(
                "VALIDATION_ERROR",
                f"不支持的维度: {dimension}，可选：{'/'.join(_DIMENSIONS)}",
                422,
            )
        if not _MIN_TOP_N <= n <= _MAX_TOP_N:
            raise AppError(
                "VALIDATION_ERROR",
                f"TopN 必须在 {_MIN_TOP_N}..{_MAX_TOP_N} 之间，收到 {n}",
                422,
            )
        period_text = period or previous_month()
        month = parse_period_or_422(period_text)
        window = month.bounds()
        prev_month = month.previous()
        days_in_month = window.days()

        synced = self._billing.has_data(month)
        total = self._billing.total(month)
        prev_total = self._billing.total(prev_month)
        records = list(self._billing.fetch_range(window)) if synced else []
        by_product = self._billing.sum_by_product(month) if synced else []
        resource_total = self._resources.count()
        resources = self._resources.all_resources()
        resource_tags = {
            resource_id: dict(row.tags or {}) for resource_id, row in resources.items()
        }
        enriched = apply_resource_tags(records, resource_tags)

        unallocated = _ZERO
        for record in enriched:
            if not lookup_tag(record.tags, "department"):
                unallocated += record.cost

        budgets = (
            list(self._budgets.list_budgets(month)) if self._budgets is not None else []
        )
        cc_budget_total = sum(
            (
                budget.amount.amount
                for budget in budgets
                if budget.scope_type == "cost_center" and budget.period == month.label
            ),
            _ZERO,
        )
        try:
            idle_count = len(self._resources.idle(cpu_threshold_pct=5.0, days=7).items)
        except AppError:
            idle_count = 0

        delta = _mom_delta(total.amount, prev_total.amount)
        budget_usage = (
            percent(total.amount / cc_budget_total * Decimal("100"))
            if cc_budget_total > _ZERO
            else None
        )
        data_cutoff = max((record.bill_date for record in records), default=None)
        if data_cutoff is not None and data_cutoff.day > 0:
            forecast = quantize_cent(
                total.amount / Decimal(data_cutoff.day) * Decimal(days_in_month)
            )
        else:
            forecast = quantize_cent(total.amount)

        kpis = [
            KpiOut(
                key="total_cost",
                label="本月总成本",
                value=total.render(),
                unit="CNY",
                delta_pct=delta,
            ),
            KpiOut(key="mom_pct", label="环比", value=delta, unit="%"),
            KpiOut(key="budget_usage", label="预算消耗率", value=budget_usage, unit="%"),
            KpiOut(
                key="forecast_month_end",
                label="预估月末",
                value=Money.of(forecast).render(),
                unit="CNY",
            ),
            KpiOut(
                key="unallocated_ratio",
                label="未分配成本占比",
                value=str(share_of(unallocated, total.amount)),
                unit="%",
            ),
            KpiOut(
                key="resources", label="资源快照", value=str(resource_total), unit="个"
            ),
            KpiOut(
                key="idle_resources", label="疑似闲置", value=str(idle_count), unit="个"
            ),
            KpiOut(
                key="unallocated_cost",
                label="未分配成本（department）",
                value=Money.of(unallocated).render(),
                unit="元",
            ),
        ]

        bucket_days = _BUCKET_DAYS.get(granularity, days_in_month)
        budget_line = (
            Money.of(
                quantize_cent(
                    cc_budget_total / Decimal(days_in_month) * Decimal(bucket_days)
                )
            ).render()
            if cc_budget_total > _ZERO
            else None
        )

        return DashboardOverviewOut(
            period=period_text,
            synced=synced,
            data_cutoff=data_cutoff,
            granularity=granularity,
            dimension=dimension,
            kpis=kpis,
            trend=_build_trend(month, granularity, _daily_costs(records), total),
            budget_line=budget_line,
            top_products=[
                DashboardTopProductOut(
                    product_code=product_code,
                    product_name=product_display_name(product_code, product_name),
                    product_category=product_category(product_code, product_name),
                    cost=cost.render(),
                    share=str(share_of(cost.amount, total.amount)),
                )
                for product_code, product_name, cost in by_product[:n]
            ],
            top_items=_top_items(
                enriched,
                resources,
                dimension=dimension,
                tag_key=tag_key,
                n=n,
                total=total.amount,
            ),
            cost_structure=_cost_structure(enriched, total.amount),
        )


__all__ = ["DashboardService", "TREND_DAYS"]
