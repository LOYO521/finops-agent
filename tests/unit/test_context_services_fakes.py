"""第 2 步应用服务假端口单测：资源/分账/成本中心/看板的编排与错误口径。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from finops.application.costcenter_service import CostCenterService
from finops.application.dashboard_service import DashboardService
from finops.application.resource_service import ResourceService
from finops.application.tag_allocation_service import TagAllocationService
from finops.core.errors import AppError
from finops.domain.billing.model import BillRecord
from finops.domain.enums import UNALLOCATED
from finops.domain.resource.model import ResourceRecord
from finops.domain.shared.money import Money
from finops.domain.shared.period import DateRange, Period

_RULES: list[dict[str, Any]] = [
    {
        "id": "ecs_low_cpu",
        "resource_type": "ecs",
        "field": "cpu_avg_pct",
        "op": "<",
        "value": 5,
        "reason": "近 7 天 CPU 均值低于 5%",
    },
    {
        "id": "ecs_stopped",
        "resource_type": "ecs",
        "field": "stopped_days",
        "op": ">=",
        "value": 7,
        "reason": "ECS 停机超过 7 天",
    },
    {
        "id": "eip_unbound",
        "resource_type": "eip",
        "field": "bound",
        "op": "==",
        "value": False,
        "reason": "EIP 未绑定任何资源",
    },
]


class InMemoryBillingRepository:
    """BillingRepositoryPort 的内存实现（仅覆盖本文件用例所需查询）。"""

    def __init__(self, records: Sequence[BillRecord] = ()) -> None:
        self.records: list[BillRecord] = list(records)

    def _in_window(self, window: DateRange) -> list[BillRecord]:
        return [row for row in self.records if window.contains(row.bill_date)]

    def has_data(self, period: Period) -> bool:
        return bool(self._in_window(period.bounds()))

    def fetch_range(
        self, window: DateRange, product_code: str | None = None
    ) -> Sequence[BillRecord]:
        rows = [
            row
            for row in self._in_window(window)
            if product_code is None or row.product_code == product_code
        ]
        return sorted(rows, key=lambda row: row.bill_date)

    def total(self, period: Period) -> Money:
        total = Money.zero()
        for row in self._in_window(period.bounds()):
            total = total + Money.of(row.cost)
        return total

    def sum_by_product(self, period: Period) -> Sequence[tuple[str, str, Money]]:
        sums: dict[str, Decimal] = {}
        names: dict[str, str] = {}
        for row in self._in_window(period.bounds()):
            sums[row.product_code] = sums.get(row.product_code, Decimal("0")) + row.cost
            if row.product_name and row.product_code not in names:
                names[row.product_code] = row.product_name
        ordered = sorted(sums.items(), key=lambda pair: pair[1], reverse=True)
        return [(code, names.get(code, ""), Money.of(cost)) for code, cost in ordered]

    def daily_trend(self, window: DateRange) -> Mapping[date, Money]:
        sums: dict[date, Decimal] = {}
        for row in self._in_window(window):
            sums[row.bill_date] = sums.get(row.bill_date, Decimal("0")) + row.cost
        return {day: Money.of(cost) for day, cost in sums.items()}


class FakeResourceRepository:
    """ResourceRepositoryPort 的内存实现。"""

    def __init__(self, records: Sequence[ResourceRecord] = ()) -> None:
        self.records: list[ResourceRecord] = list(records)

    def list_page(
        self,
        resource_type: str | None = None,
        region_id: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[Sequence[ResourceRecord], int]:
        rows = [
            row
            for row in self.records
            if (resource_type is None or row.resource_type == resource_type)
            and (region_id is None or row.region_id == region_id)
        ]
        start = (page - 1) * page_size
        return rows[start : start + page_size], len(rows)

    def iter_all(self, resource_type: str | None = None) -> Sequence[ResourceRecord]:
        return [
            row
            for row in self.records
            if resource_type is None or row.resource_type == resource_type
        ]


class FakeRulesProvider:
    """IdleRulesProviderPort 的内存实现。"""

    def __init__(self, rules: Sequence[Mapping[str, Any]]) -> None:
        self._rules = list(rules)

    def load(self) -> Sequence[Mapping[str, Any]]:
        return self._rules


class BrokenRulesProvider:
    """模拟规则来源故障，验证看板降级口径。"""

    def load(self) -> Sequence[Mapping[str, Any]]:
        raise AppError("IDLE_RULES_FAILED", "规则加载失败", 500)


class FakeAllocationRepository:
    """TagAllocationRepositoryPort 的内存实现，记录覆盖写入。"""

    def __init__(self) -> None:
        self.replaced: list[Any] = []

    def replace(self, allocation: Any) -> None:
        self.replaced.append(allocation)


def _bill(day: date, product: str, cost: str, **tags: str) -> BillRecord:
    return BillRecord(bill_date=day, product_code=product, cost=Decimal(cost), tags=tags)


def _resource(
    resource_id: str,
    resource_type: str,
    *,
    tags: dict[str, str] | None = None,
    **metrics: object,
) -> ResourceRecord:
    return ResourceRecord(
        resource_id=resource_id,
        resource_type=resource_type,
        region_id="cn-hangzhou",
        status="Running",
        tags=dict(tags or {}),
        metrics=dict(metrics),
    )


@pytest.fixture()
def team_billing() -> InMemoryBillingRepository:
    return InMemoryBillingRepository(
        [
            _bill(date(2026, 11, 3), "ecs", "60", team="core"),
            _bill(date(2026, 11, 5), "oss", "40", team="data"),
        ]
    )


@pytest.fixture()
def costcenter_billing() -> InMemoryBillingRepository:
    return InMemoryBillingRepository(
        [
            _bill(date(2026, 11, 3), "ecs", "60", cost_center="cc1", app_code="app1"),
            _bill(date(2026, 11, 5), "oss", "40", cost_center="cc1", app_code="app2"),
        ]
    )


def test_resource_service_list_page_and_count() -> None:
    service = ResourceService(
        FakeResourceRepository(
            [_resource("i-1", "ecs"), _resource("i-2", "ecs"), _resource("r-1", "rds")]
        ),
        FakeRulesProvider([]),
    )
    page = service.list_page(page=1, page_size=2)
    assert page.total == 3
    assert [row.resource_id for row in page.items] == ["i-1", "i-2"]
    assert (page.page, page.page_size) == (1, 2)
    assert service.count() == 3


def test_resource_service_idle_normalizes_type_and_overrides() -> None:
    service = ResourceService(
        FakeResourceRepository(
            [
                _resource("i-low", "ecs", cpu_avg_pct=2),
                _resource("i-healthy", "ecs", cpu_avg_pct=45),
                _resource("eip-free", "eip", bound=False),
            ]
        ),
        FakeRulesProvider(_RULES),
    )
    filtered = service.idle(resource_type="ECS", cpu_threshold_pct=5, days=7)
    assert filtered.rules_applied == len(_RULES)
    assert [item.resource_id for item in filtered.items] == ["i-low"]

    relaxed = service.idle(cpu_threshold_pct=50)
    assert "i-healthy" in {item.resource_id for item in relaxed.items}
    assert "eip-free" in {item.resource_id for item in relaxed.items}


def test_tag_allocation_persist_flag(team_billing: InMemoryBillingRepository) -> None:
    allocations = FakeAllocationRepository()
    service = TagAllocationService(team_billing, allocations)

    result = service.allocate("2026-11", "team", persist=False)
    assert allocations.replaced == []
    assert result.total == "100.00"
    assert [item.tag_value for item in result.items] == ["core", "data"]
    assert [item.share for item in result.items] == ["60.00", "40.00"]

    service.allocate("2026-11", "team", persist=True)
    assert len(allocations.replaced) == 1
    assert allocations.replaced[0].cost_by_tag() == {
        "core": Decimal("60"),
        "data": Decimal("40"),
    }


def test_tag_allocation_uses_resource_tags_and_reports_available_keys() -> None:
    billing = InMemoryBillingRepository(
        [
            BillRecord(
                bill_date=date(2026, 11, 3),
                product_code="ecs",
                instance_id="i-1",
                cost=Decimal("90"),
            ),
            BillRecord(
                bill_date=date(2026, 11, 4),
                product_code="slb",
                instance_id="lb-1",
                cost=Decimal("10"),
                tags={"env": "prod"},
            ),
        ]
    )
    resources = FakeResourceRepository(
        [
            _resource(
                "i-1",
                "ecs",
                tags={
                    "CostCenter": "3126",
                    "AppCode": "FDE",
                    "acs:tag:createdby": "someone",
                },
            ),
            _resource("lb-1", "slb", tags={}),
        ]
    )
    allocations = FakeAllocationRepository()
    service = TagAllocationService(billing, allocations, resources)

    result = service.allocate("2026-11", "cost_center", persist=False)

    assert [(item.tag_value, item.cost) for item in result.items] == [
        ("3126", "90.00"),
        (UNALLOCATED, "10.00"),
    ]
    assert result.unallocated_cost == "10.00"
    assert [
        (item.product_code, item.instance_id, item.cost, item.share, item.in_snapshot)
        for item in result.unallocated_items
    ] == [("slb", "lb-1", "10.00", "10.00", True)]
    keys = {item.tag_key: item for item in result.available_keys}
    assert "acs:tag:createdby" not in keys
    assert keys["CostCenter"].covered_cost == "90.00"
    assert keys["CostCenter"].coverage == "90.00"
    assert keys["CostCenter"].value_count == 1
    assert keys["AppCode"].covered_cost == "90.00"
    assert keys["env"].covered_cost == "10.00"
    assert allocations.replaced == []


def test_tag_allocation_not_synced_raises_409() -> None:
    service = TagAllocationService(InMemoryBillingRepository(), FakeAllocationRepository())
    with pytest.raises(AppError) as excinfo:
        service.allocate("2026-11", "team", persist=False)
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.http_status == 409
    assert excinfo.value.message == "账期 2026-11 尚未同步账单，请先执行 make sync 或 make seed"


def test_tag_allocation_invalid_period_raises_422() -> None:
    service = TagAllocationService(InMemoryBillingRepository(), FakeAllocationRepository())
    with pytest.raises(AppError) as excinfo:
        service.allocate("2026-13", "team", persist=False)
    assert excinfo.value.code == "INVALID_PERIOD"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "账期格式应为 YYYY-MM，收到 '2026-13'"


def test_costcenter_overview_renders_center_tree(
    costcenter_billing: InMemoryBillingRepository,
) -> None:
    service = CostCenterService(costcenter_billing)
    result = service.overview("2026-11", day=date(2026, 11, 3))
    assert result.date == date(2026, 11, 3)
    assert result.total_day == "60.00"
    assert result.total_month == "100.00"
    assert result.unallocated_month == "0.00"
    (center,) = result.cost_centers
    assert center.cost_center == "cc1"
    assert center.app_code_count == 2
    assert [app.app_code for app in center.app_codes] == ["app1", "app2"]
    assert center.app_codes[0].products[0].share == "100.00"
    assert center.products == ["ecs", "oss"]
    assert center.product_names == ["云服务器 ECS", "对象存储"]
    assert center.product_categories == ["计算", "存储"]
    assert [item.product_name for item in center.app_codes[0].products] == ["云服务器 ECS"]
    assert [item.product_category for item in center.app_codes[0].products] == ["计算"]


def test_costcenter_uses_resource_tags_fallback_and_unallocated_items() -> None:
    billing = InMemoryBillingRepository(
        [
            BillRecord(
                bill_date=date(2026, 11, 3),
                product_code="ecs",
                instance_id="i-1",
                cost=Decimal("90"),
            ),
            BillRecord(
                bill_date=date(2026, 11, 5),
                product_code="slb",
                instance_id="lb-1",
                cost=Decimal("10"),
            ),
        ]
    )
    resources = FakeResourceRepository(
        [
            _resource("i-1", "ecs", tags={"CostCenter": "3126", "AppCode": "FDE"}),
            _resource("lb-1", "slb", tags={}),
        ]
    )
    service = CostCenterService(billing, resources)

    result = service.overview("2026-11", day=date(2026, 11, 5))

    assert result.total_month == "100.00"
    assert result.unallocated_month == "10.00"
    assert result.unallocated_day == "10.00"
    center = next(item for item in result.cost_centers if item.cost_center == "3126")
    assert [app.app_code for app in center.app_codes] == ["FDE"]
    assert center.products == ["ecs"]
    assert [
        (
            item.product_code,
            item.product_name,
            item.product_category,
            item.instance_id,
            item.day_cost,
            item.month_cost,
            item.share,
            item.in_snapshot,
        )
        for item in result.unallocated_items
    ] == [
        ("slb", "负载均衡 SLB", "网络与CDN", "lb-1", "10.00", "10.00", "10.00", True),
    ]


def test_costcenter_invalid_date_raises_422(
    costcenter_billing: InMemoryBillingRepository,
) -> None:
    service = CostCenterService(costcenter_billing)
    with pytest.raises(AppError) as excinfo:
        service.overview("2026-11", day=date(2026, 10, 5))
    assert excinfo.value.code == "INVALID_DATE"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "日期 2026-10-05 不在账期 2026-11 内"


def test_costcenter_not_synced_raises_409() -> None:
    service = CostCenterService(InMemoryBillingRepository())
    with pytest.raises(AppError) as excinfo:
        service.overview("2026-11", day=date(2026, 11, 3))
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.http_status == 409
    assert excinfo.value.message == "账期 2026-11 尚未同步账单，请先执行 make sync 或 make seed"


def _dashboard(
    billing: InMemoryBillingRepository,
    resources: Sequence[ResourceRecord] = (),
    rules_provider: Any = None,
) -> DashboardService:
    provider = rules_provider or FakeRulesProvider(_RULES)
    return DashboardService(billing, ResourceService(FakeResourceRepository(resources), provider))


def test_dashboard_not_synced_returns_zero_series() -> None:
    result = _dashboard(InMemoryBillingRepository()).overview("2026-11")
    assert result.synced is False
    assert len(result.trend) == 30
    assert [point.date for point in result.trend][:2] == [
        date(2026, 11, 1),
        date(2026, 11, 2),
    ]
    assert {point.cost for point in result.trend} == {"0.00"}
    assert result.top_products == []
    kpis = {kpi.key: kpi for kpi in result.kpis}
    assert kpis["total_cost"].value == "0.00"
    assert kpis["total_cost"].delta_pct is None
    assert kpis["resources"].value == "0"
    assert kpis["idle_resources"].value == "0"


def test_dashboard_synced_kpis_trend_and_top_products() -> None:
    billing = InMemoryBillingRepository(
        [
            _bill(date(2026, 11, 1), "ecs", "70"),
            _bill(date(2026, 11, 15), "oss", "30"),
        ]
    )
    service = _dashboard(billing, [_resource("eip-free", "eip", bound=False)])
    result = service.overview("2026-11")

    kpis = {kpi.key: kpi for kpi in result.kpis}
    assert result.synced is True
    assert kpis["total_cost"].value == "100.00"
    assert kpis["total_cost"].delta_pct is None
    assert kpis["unallocated_cost"].value == "100.00"
    assert kpis["idle_resources"].value == "1"

    assert len(result.trend) == 30
    assert result.trend[0].cost == "70.00"
    assert result.trend[1].cost == "0.00"
    assert result.trend[14].cost == "30.00"
    assert [
        (item.product_code, item.product_name, item.product_category, item.cost, item.share)
        for item in result.top_products
    ] == [
        ("ecs", "云服务器 ECS", "计算", "70.00", "70.00"),
        ("oss", "对象存储", "存储", "30.00", "30.00"),
    ]


def test_dashboard_unallocated_uses_resource_tags_fallback() -> None:
    billing = InMemoryBillingRepository(
        [
            BillRecord(
                bill_date=date(2026, 11, 1),
                product_code="ecs",
                instance_id="i-1",
                cost=Decimal("70"),
            ),
            BillRecord(
                bill_date=date(2026, 11, 2),
                product_code="ecs",
                instance_id="i-2",
                cost=Decimal("30"),
            ),
        ]
    )
    resources = [
        _resource("i-1", "ecs", tags={"Department": "data"}),
        _resource("i-2", "ecs", tags={"department": "  "}),
    ]
    result = _dashboard(billing, resources).overview("2026-11")
    kpis = {kpi.key: kpi for kpi in result.kpis}
    assert kpis["unallocated_cost"].value == "30.00"


def test_dashboard_idle_failure_degrades_to_zero() -> None:
    service = _dashboard(InMemoryBillingRepository(), rules_provider=BrokenRulesProvider())
    result = service.overview("2026-11")
    kpis = {kpi.key: kpi for kpi in result.kpis}
    assert kpis["idle_resources"].value == "0"
