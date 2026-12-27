"""DashboardService 假端口单测：8 项 KPI、日/周/月趋势与预算线、TopN 与成本结构。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

import pytest

from finops.application.dashboard_service import DashboardService
from finops.core.errors import AppError
from finops.domain.billing.model import BillRecord
from finops.domain.budget.model import BudgetRecord
from finops.domain.resource.model import ResourceRecord
from finops.domain.shared.money import Money
from finops.domain.shared.period import DateRange, Period, previous_month

PERIOD = Period(2026, 11)


class FakeBillingRepository:
    def __init__(
        self,
        records: Sequence[BillRecord],
        by_product: Sequence[tuple[str, str, Money]] = (),
        totals: Mapping[str, Money] | None = None,
        *,
        synced: bool = True,
    ) -> None:
        self.records = list(records)
        self.by_product = list(by_product)
        self.totals = dict(totals or {})
        self.synced = synced
        self.windows: list[DateRange] = []
        self.sum_by_product_periods: list[Period] = []

    def has_data(self, period: Period) -> bool:
        return self.synced

    def total(self, period: Period) -> Money:
        return self.totals.get(period.label, Money.zero())

    def sum_by_product(self, period: Period) -> Sequence[tuple[str, str, Money]]:
        self.sum_by_product_periods.append(period)
        return list(self.by_product)

    def fetch_range(
        self, window: DateRange, product_code: str | None = None
    ) -> Sequence[BillRecord]:
        self.windows.append(window)
        return [row for row in self.records if window.contains(row.bill_date)]

    def daily_trend(self, window: DateRange) -> Mapping[date, Money]:  # pragma: no cover
        raise AssertionError("dashboard 不应调用 daily_trend")

    def top_instances(  # pragma: no cover
        self, period: Period, limit: int, descending: bool
    ) -> Sequence[tuple[str, str, str, Money]]:
        raise AssertionError("dashboard 不应调用 top_instances")

    def upsert_many(self, records: Sequence[BillRecord]) -> int:  # pragma: no cover
        raise AssertionError("dashboard 不应调用 upsert_many")


@dataclass
class FakeIdleReport:
    items: list[object] = field(default_factory=list)


class FakeResourceService:
    def __init__(
        self,
        resources: Sequence[ResourceRecord],
        *,
        idle_count: int = 0,
        idle_error: Exception | None = None,
    ) -> None:
        self._resources = {row.resource_id: row for row in resources}
        self._idle_count = idle_count
        self._idle_error = idle_error
        self.idle_calls: list[dict[str, object]] = []

    def count(self) -> int:
        return len(self._resources)

    def all_resources(self) -> dict[str, ResourceRecord]:
        return dict(self._resources)

    def idle(self, cpu_threshold_pct: float = 5.0, days: int = 7) -> FakeIdleReport:
        self.idle_calls.append({"cpu_threshold_pct": cpu_threshold_pct, "days": days})
        if self._idle_error is not None:
            raise self._idle_error
        return FakeIdleReport(items=[object()] * self._idle_count)


class FakeBudgetRepository:
    def __init__(self, budgets: Sequence[BudgetRecord]) -> None:
        self.budgets = list(budgets)

    def list_budgets(self, period: Period | None = None) -> Sequence[BudgetRecord]:
        return [
            budget
            for budget in self.budgets
            if period is None or budget.period == period.label
        ]


def _bill(
    day: date,
    product: str,
    cost: str,
    *,
    instance_id: str | None,
    tags: Mapping[str, str] | None = None,
    charge_type: str = "postpaid",
) -> BillRecord:
    return BillRecord(
        bill_date=day,
        product_code=product,
        cost=Decimal(cost),
        instance_id=instance_id,
        tags=dict(tags or {}),
        charge_type=charge_type,
    )


def _budget(
    scope_type: str,
    scope_value: str,
    amount: str,
    period: str = "2026-11",
    budget_id: str = "b-1",
) -> BudgetRecord:
    return BudgetRecord(
        budget_id=budget_id,
        scope_type=scope_type,
        scope_value=scope_value,
        period=period,
        amount=Money.of(amount),
    )


def _fixture():
    records = [
        _bill(
            date(2026, 11, 2),
            "ecs",
            "100",
            instance_id="i-1",
            tags={"department": "platform", "cost_center": "3126", "env": "prod"},
        ),
        _bill(
            date(2026, 11, 2),
            "bailian",
            "50",
            instance_id="b-1",
            tags={"department": "platform", "cost_center": "3126", "env": "prod"},
        ),
        _bill(date(2026, 11, 10), "ecs", "60", instance_id="i-2", charge_type="prepaid"),
        _bill(
            date(2026, 11, 11),
            "slb",
            "40",
            instance_id="lb-unknown",
            tags={"env": "prod"},
            charge_type="spot",
        ),
    ]
    resources = [
        ResourceRecord("i-1", "ecs", "cn-hangzhou", "Running", tags={}, metrics={}),
        ResourceRecord(
            "i-2",
            "ecs",
            "cn-shanghai",
            "Running",
            tags={"department": "data", "cost_center": "4001", "env": "staging"},
            metrics={},
        ),
        ResourceRecord("b-1", "ecs", "cn-hangzhou", "Running", tags={}, metrics={}),
    ]
    billing = FakeBillingRepository(
        records,
        by_product=[
            ("ecs", "", Money.of("160")),
            ("bailian", "", Money.of("50")),
            ("slb", "", Money.of("40")),
        ],
        totals={"2026-11": Money.of("250.00"), "2026-10": Money.of("200.00")},
    )
    resources_service = FakeResourceService(resources, idle_count=1)
    budgets = FakeBudgetRepository(
        [
            _budget("cost_center", "3126", "500.00"),
            _budget("project", "p1", "999.00", budget_id="b-2"),
        ]
    )
    service = DashboardService(billing, resources_service, budgets)
    return service, billing, resources_service


def test_overview_kpis_trend_and_budget_line() -> None:
    service, billing, resources = _fixture()
    out = service.overview("2026-11", granularity="day", dimension="product", n=5)

    assert out.period == "2026-11"
    assert out.synced is True
    assert out.data_cutoff == date(2026, 11, 11)
    assert out.granularity == "day"
    assert out.dimension == "product"
    assert billing.windows == [PERIOD.bounds()]
    assert billing.sum_by_product_periods == [PERIOD]
    assert resources.idle_calls == [{"cpu_threshold_pct": 5.0, "days": 7}]

    by_key = {kpi.key: kpi for kpi in out.kpis}
    assert [kpi.key for kpi in out.kpis] == [
        "total_cost",
        "mom_pct",
        "budget_usage",
        "forecast_month_end",
        "unallocated_ratio",
        "resources",
        "idle_resources",
        "unallocated_cost",
    ]
    assert by_key["total_cost"].label == "本月总成本"
    assert by_key["total_cost"].value == "250.00"
    assert by_key["total_cost"].unit == "CNY"
    assert by_key["total_cost"].delta_pct == "25.0"
    assert by_key["mom_pct"].value == "25.0"
    assert by_key["mom_pct"].unit == "%"
    assert by_key["budget_usage"].value == "50.0"
    assert by_key["forecast_month_end"].value == "681.82"
    assert by_key["forecast_month_end"].unit == "CNY"
    assert by_key["unallocated_ratio"].value == "16.00"
    assert by_key["unallocated_ratio"].unit == "%"
    assert by_key["resources"].value == "3"
    assert by_key["resources"].unit == "个"
    assert by_key["idle_resources"].value == "1"
    assert by_key["idle_resources"].unit == "个"
    assert by_key["unallocated_cost"].value == "40.00"
    assert by_key["unallocated_cost"].unit == "元"

    assert len(out.trend) == 30
    assert out.trend[0].date == date(2026, 11, 1)
    assert out.trend[0].label == "11-01"
    assert out.trend[0].cost == "0.00"
    assert out.trend[1].cost == "150.00"
    assert out.trend[9].cost == "60.00"
    assert out.trend[10].cost == "40.00"
    assert sum(Decimal(point.cost) for point in out.trend) == Decimal("250.00")
    assert out.budget_line == "16.67"


def test_week_and_month_trend_with_budget_line() -> None:
    service, _, _ = _fixture()
    week = service.overview("2026-11", granularity="week")
    assert [point.date for point in week.trend] == [
        date(2026, 10, 26),
        date(2026, 11, 2),
        date(2026, 11, 9),
        date(2026, 11, 16),
        date(2026, 11, 23),
        date(2026, 11, 30),
    ]
    assert [point.label for point in week.trend] == [
        "10-26~11-01",
        "11-02~11-08",
        "11-09~11-15",
        "11-16~11-22",
        "11-23~11-29",
        "11-30~12-06",
    ]
    assert [point.cost for point in week.trend] == [
        "0.00",
        "150.00",
        "100.00",
        "0.00",
        "0.00",
        "0.00",
    ]
    assert week.budget_line == "116.67"

    month = service.overview("2026-11", granularity="month")
    assert len(month.trend) == 1
    assert month.trend[0].date == date(2026, 11, 1)
    assert month.trend[0].label == "2026-11"
    assert month.trend[0].cost == "250.00"
    assert month.budget_line == "500.00"


def test_top_products_and_service_cost_structure() -> None:
    service, _, _ = _fixture()
    out = service.overview("2026-11")
    assert [item.product_code for item in out.top_products] == ["ecs", "bailian", "slb"]
    ecs = out.top_products[0]
    assert ecs.product_name == "云服务器 ECS"
    assert ecs.product_category == "计算"
    assert ecs.cost == "160.00"
    assert ecs.share == "64.00"
    bailian = out.top_products[1]
    assert bailian.product_name == "大模型服务平台百炼"
    assert bailian.product_category == "人工智能与机器学习"
    assert bailian.share == "20.00"
    slb = out.top_products[2]
    assert slb.product_name == "负载均衡 SLB"
    assert slb.product_category == "网络与CDN"
    assert slb.share == "16.00"

    structure = [
        (item.charge_type, item.label, item.cost, item.share) for item in out.cost_structure
    ]
    assert structure == [
        ("postpaid", "按量付费", "150.00", "60.00"),
        ("prepaid", "包年包月", "60.00", "24.00"),
        ("spot", "抢占式", "40.00", "16.00"),
    ]

    truncated = service.overview("2026-11", n=2)
    assert [item.product_code for item in truncated.top_products] == ["ecs", "bailian"]


def test_top_items_for_each_dimension() -> None:
    service, _, _ = _fixture()

    cost_center = service.overview("2026-11", dimension="cost_center").top_items
    assert [(item.key, item.label, item.cost, item.share) for item in cost_center] == [
        ("3126", "3126", "150.00", "60.00"),
        ("4001", "4001", "60.00", "24.00"),
        ("__UNALLOCATED__", "未分配", "40.00", "16.00"),
    ]

    department = service.overview(
        "2026-11", dimension="tag", tag_key="department"
    ).top_items
    assert [(item.key, item.label, item.cost, item.share) for item in department] == [
        ("platform", "platform", "150.00", "60.00"),
        ("data", "data", "60.00", "24.00"),
        ("__UNALLOCATED__", "未分配", "40.00", "16.00"),
    ]

    env = service.overview("2026-11", dimension="tag", tag_key="env").top_items
    assert [(item.key, item.cost, item.share) for item in env] == [
        ("prod", "190.00", "76.00"),
        ("staging", "60.00", "24.00"),
    ]

    region = service.overview("2026-11", dimension="region").top_items
    assert [(item.key, item.label, item.cost, item.share) for item in region] == [
        ("cn-hangzhou", "cn-hangzhou", "150.00", "60.00"),
        ("cn-shanghai", "cn-shanghai", "60.00", "24.00"),
        ("__UNKNOWN__", "未知地域", "40.00", "16.00"),
    ]

    product = service.overview("2026-11", dimension="product").top_items
    assert [(item.key, item.label, item.cost, item.share) for item in product] == [
        ("ecs", "云服务器 ECS", "160.00", "64.00"),
        ("bailian", "大模型服务平台百炼", "50.00", "20.00"),
        ("slb", "负载均衡 SLB", "40.00", "16.00"),
    ]


def test_project_budget_does_not_count_as_cost_center_budget() -> None:
    billing = FakeBillingRepository(
        [],
        totals={"2026-11": Money.of("250.00"), "2026-10": Money.of("0")},
    )
    service = DashboardService(
        billing,
        FakeResourceService([]),
        FakeBudgetRepository([_budget("project", "p1", "999")]),
    )
    out = service.overview("2026-11")
    assert out.budget_line is None
    assert {kpi.key: kpi.value for kpi in out.kpis}["budget_usage"] is None
    assert {kpi.key: kpi.delta_pct for kpi in out.kpis}["total_cost"] is None
    assert {kpi.key: kpi.value for kpi in out.kpis}["mom_pct"] is None
    assert {kpi.key: kpi.value for kpi in out.kpis}["forecast_month_end"] == "250.00"


def test_unsynced_period_returns_zeroed_shape() -> None:
    billing = FakeBillingRepository([], synced=False)
    service = DashboardService(billing, FakeResourceService([]), None)
    out = service.overview("2026-11")
    assert out.synced is False
    assert out.data_cutoff is None
    assert out.budget_line is None
    assert billing.windows == []
    values = {kpi.key: kpi.value for kpi in out.kpis}
    assert values["total_cost"] == "0.00"
    assert values["budget_usage"] is None
    assert values["forecast_month_end"] == "0.00"
    assert values["unallocated_ratio"] == "0"
    assert len(out.trend) == 30
    assert all(point.cost == "0.00" for point in out.trend)
    assert out.top_products == []
    assert out.top_items == []
    assert [(item.charge_type, item.cost, item.share) for item in out.cost_structure] == [
        ("postpaid", "0.00", "0"),
        ("prepaid", "0.00", "0"),
        ("spot", "0.00", "0"),
    ]


def test_idle_error_degrades_to_zero_and_default_period_uses_previous_month() -> None:
    service = DashboardService(
        FakeBillingRepository([], totals={}),
        FakeResourceService([], idle_error=AppError("X", "y", 422)),
        None,
    )
    out = service.overview()
    assert out.period == previous_month()
    assert {kpi.key: kpi.value for kpi in out.kpis}["idle_resources"] == "0"


def test_validation_errors() -> None:
    service, _, _ = _fixture()
    with pytest.raises(AppError) as excinfo:
        service.overview("2026-11", granularity="hour")
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "不支持的粒度: hour，可选：day/week/month"

    with pytest.raises(AppError) as excinfo:
        service.overview("2026-11", dimension="owner")
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "不支持的维度: owner，可选：cost_center/product/tag/region"

    with pytest.raises(AppError) as excinfo:
        service.overview("2026-11", n=21)
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "TopN 必须在 1..20 之间，收到 21"

    with pytest.raises(AppError) as excinfo:
        service.overview("2026-11", n=0)
    assert excinfo.value.message == "TopN 必须在 1..20 之间，收到 0"

    with pytest.raises(AppError) as excinfo:
        service.overview("2026-13")
    assert excinfo.value.code == "INVALID_PERIOD"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "账期格式应为 YYYY-MM，收到 '2026-13'"
