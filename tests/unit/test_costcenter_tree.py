"""成本中心五级下钻树与应用服务单测：汇总口径、预算达成率、利用率与降级。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

import pytest

from finops.application.costcenter_service import CostCenterService
from finops.core.errors import AppError
from finops.domain.billing.model import BillRecord
from finops.domain.budget.model import BudgetRecord
from finops.domain.costcenter.model import CostCenterNode
from finops.domain.costcenter.services import TREE_LEVELS, CostCenterTreeBuilder
from finops.domain.resource.model import ResourceRecord
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money
from finops.domain.shared.period import DateRange, Period

PERIOD = Period(2026, 11)
DAY = date(2026, 11, 15)


def _bill(
    day: date,
    cost: str,
    *,
    product: str = "ecs",
    instance_id: str | None = "i-1",
    tags: Mapping[str, str] | None = None,
    product_name: str | None = None,
    charge_type: str = "postpaid",
) -> BillRecord:
    return BillRecord(
        bill_date=day,
        product_code=product,
        cost=Decimal(cost),
        instance_id=instance_id,
        tags=dict(tags or {}),
        product_name=product_name,
        charge_type=charge_type,
    )


def _resource(resource_id: str, metrics: Mapping[str, object] | None = None) -> ResourceRecord:
    return ResourceRecord(
        resource_id=resource_id,
        resource_type="ecs",
        region_id="cn-hangzhou",
        status="Running",
        tags={},
        metrics=dict(metrics or {}),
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


def _find(roots: Sequence[CostCenterNode], keys: Sequence[str]) -> CostCenterNode:
    current: CostCenterNode | None = None
    options = tuple(roots)
    for key in keys:
        current = next(node for node in options if node.key == key)
        options = current.children
    assert current is not None
    return current


def _tree_fixture() -> tuple[CostCenterNode, ...]:
    path_tags = {"cost_center": "3126", "project": "p1", "app_code": "FDE", "env": "prod"}
    other_tags = {"cost_center": "3126", "project": "p2", "app_code": "CRM", "env": "prod"}
    records = [
        _bill(
            DAY,
            "100",
            instance_id="i-1",
            tags=path_tags,
            product_name="云服务器 ECS",
        ),
        _bill(
            date(2026, 11, 10),
            "60",
            instance_id="i-2",
            tags=path_tags,
            product_name="云服务器 ECS",
            charge_type="prepaid",
        ),
        _bill(
            date(2026, 11, 5),
            "40",
            product="rds",
            instance_id="rm-1",
            tags=other_tags,
            product_name="云数据库 RDS",
        ),
        _bill(date(2026, 11, 5), "20", product="slb", instance_id=None, tags={}),
    ]
    prev_records = [_bill(date(2026, 10, 15), "250", instance_id="i-1", tags=path_tags)]
    last_year_records = [_bill(date(2025, 11, 15), "100", instance_id="i-1", tags=path_tags)]
    resources = {
        "i-1": _resource("i-1", {"cpu_avg_pct": 40.0}),
        "i-2": _resource("i-2", {"cpu_avg_pct": 20.0}),
        "rm-1": _resource("rm-1", {}),
        "x-1": _resource("x-1", {"cpu_avg_pct": 99.0}),
    }
    budgets = [
        _budget("cost_center", "3126", "400.00"),
        _budget("project", "p1", "200.00", budget_id="b-2"),
        _budget("cost_center", "3126", "999.00", period="2026-10", budget_id="b-3"),
        _budget("cost_center", "9999", "888.00", budget_id="b-4"),
    ]
    return CostCenterTreeBuilder.build(
        PERIOD,
        DAY,
        records,
        prev_records=prev_records,
        last_year_records=last_year_records,
        resources=resources,
        budgets=budgets,
    )


def test_tree_levels_costs_ratios_budget_and_utilization() -> None:
    roots = _tree_fixture()
    assert [node.key for node in roots] == ["3126", "__UNALLOCATED__"]

    root = roots[0]
    assert root.level == "cost_center"
    assert root.name == "3126"
    assert root.month_cost.render() == "200.00"
    assert root.day_cost.render() == "100.00"
    assert root.prev_month_cost.render() == "250.00"
    assert root.last_year_cost.render() == "100.00"
    assert root.mom_pct == Decimal("-20.0")
    assert root.yoy_pct == Decimal("100.0")
    assert root.budget_amount == Money.of("400.00")
    assert root.budget_usage_pct == Decimal("50.0")
    assert root.resource_count == 3
    assert root.utilization_pct == Decimal("30.0")
    assert root.instance_id is None
    assert root.product_code is None
    assert root.product_name is None
    assert root.charge_type is None

    project = _find(roots, ["3126", "p1"])
    assert project.level == "project"
    assert project.month_cost.render() == "160.00"
    assert project.day_cost.render() == "100.00"
    assert project.prev_month_cost.render() == "250.00"
    assert project.last_year_cost.render() == "100.00"
    assert project.mom_pct == Decimal("-36.0")
    assert project.yoy_pct == Decimal("60.0")
    assert project.budget_amount == Money.of("200.00")
    assert project.budget_usage_pct == Decimal("80.0")
    assert project.resource_count == 2
    assert project.utilization_pct == Decimal("30.0")

    app_node = _find(roots, ["3126", "p1", "FDE"])
    assert app_node.level == "app"
    assert app_node.month_cost.render() == "160.00"
    assert app_node.budget_amount is None
    assert app_node.budget_usage_pct is None
    assert app_node.resource_count == 2
    assert app_node.utilization_pct == Decimal("30.0")

    env_node = _find(roots, ["3126", "p1", "FDE", "prod"])
    assert env_node.level == "env"
    assert env_node.resource_count == 2
    assert env_node.utilization_pct == Decimal("30.0")

    prod_leaf = _find(roots, ["3126", "p1", "FDE", "prod", "i-1"])
    assert prod_leaf.level == "instance"
    assert prod_leaf.instance_id == "i-1"
    assert prod_leaf.product_code == "ecs"
    assert prod_leaf.product_name == "云服务器 ECS"
    assert prod_leaf.charge_type == "postpaid"
    assert prod_leaf.month_cost.render() == "100.00"
    assert prod_leaf.day_cost.render() == "100.00"
    assert prod_leaf.prev_month_cost.render() == "250.00"
    assert prod_leaf.last_year_cost.render() == "100.00"
    assert prod_leaf.mom_pct == Decimal("-60.0")
    assert prod_leaf.yoy_pct == Decimal("0.0")
    assert prod_leaf.resource_count == 1
    assert prod_leaf.utilization_pct == Decimal("40.0")
    assert prod_leaf.children == ()

    prepaid_leaf = _find(roots, ["3126", "p1", "FDE", "prod", "i-2"])
    assert prepaid_leaf.charge_type == "prepaid"
    assert prepaid_leaf.month_cost.render() == "60.00"
    assert prepaid_leaf.day_cost.render() == "0.00"
    assert prepaid_leaf.prev_month_cost.render() == "0.00"
    assert prepaid_leaf.mom_pct is None
    assert prepaid_leaf.yoy_pct is None
    assert prepaid_leaf.utilization_pct == Decimal("20.0")

    p2 = _find(roots, ["3126", "p2"])
    assert p2.month_cost.render() == "40.00"
    assert p2.day_cost.render() == "0.00"
    assert p2.prev_month_cost.render() == "0.00"
    assert p2.mom_pct is None
    assert p2.yoy_pct is None
    assert p2.budget_amount is None
    assert p2.budget_usage_pct is None
    assert p2.resource_count == 1
    assert p2.utilization_pct is None

    rds_leaf = _find(roots, ["3126", "p2", "CRM", "prod", "rm-1"])
    assert rds_leaf.level == "instance"
    assert rds_leaf.product_code == "rds"
    assert rds_leaf.product_name == "云数据库 RDS"
    assert rds_leaf.charge_type == "postpaid"
    assert rds_leaf.month_cost.render() == "40.00"
    assert rds_leaf.resource_count == 1
    assert rds_leaf.utilization_pct is None

    unallocated = roots[1]
    assert unallocated.level == "cost_center"
    assert unallocated.month_cost.render() == "20.00"
    assert unallocated.day_cost.render() == "0.00"
    assert unallocated.mom_pct is None
    assert unallocated.yoy_pct is None
    assert unallocated.budget_amount is None
    assert unallocated.resource_count == 0
    assert unallocated.utilization_pct is None
    leaf = _find(roots, ["__UNALLOCATED__", "__UNALLOCATED__", "__UNALLOCATED__",
                         "__UNALLOCATED__", "(account)"])
    assert leaf.instance_id is None
    assert leaf.product_code == "slb"
    assert leaf.product_name == "负载均衡 SLB"
    assert leaf.charge_type == "postpaid"
    assert leaf.month_cost.render() == "20.00"
    assert leaf.resource_count == 0
    assert leaf.utilization_pct is None

    # 所有节点 level 均在五级枚举内且 children 按成本降序
    def walk(nodes: Sequence[CostCenterNode], depth: int) -> None:
        assert len(nodes) <= 1 or all(
            nodes[index].month_cost.amount >= nodes[index + 1].month_cost.amount
            for index in range(len(nodes) - 1)
        )
        for node in nodes:
            assert node.level == TREE_LEVELS[depth]
            walk(node.children, depth + 1)

    walk(roots, 0)


def test_tree_dominant_product_and_cloud_name_priority() -> None:
    tags = {"cost_center": "3126", "project": "p1", "app_code": "FDE", "env": "prod"}
    records = [
        _bill(
            DAY,
            "50",
            product="ecs",
            instance_id="i-9",
            tags=tags,
            product_name="云服务器 ECS",
        ),
        _bill(
            DAY,
            "10",
            product="bailian",
            instance_id="i-9",
            tags=tags,
            product_name="自定义百炼",
        ),
        _bill(
            DAY,
            "30",
            product="agentteams",
            instance_id="i-10",
            tags=tags,
            product_name="智能体构建和治理平台 AgentCore",
            charge_type="prepaid",
        ),
    ]
    roots = CostCenterTreeBuilder.build(PERIOD, DAY, records)
    leaf = _find(roots, ["3126", "p1", "FDE", "prod", "i-9"])
    assert leaf.product_code == "ecs"  # 50 > 10，主产品取最大成本
    assert leaf.product_name == "云服务器 ECS"
    assert leaf.month_cost.render() == "60.00"

    # 云上 product_name 优先于内置映射
    other = CostCenterTreeBuilder.build(
        PERIOD, DAY, [records[2]]
    )
    cloud_leaf = _find(other, ["3126", "p1", "FDE", "prod", "i-10"])
    assert cloud_leaf.product_code == "agentteams"
    assert cloud_leaf.product_name == "智能体构建和治理平台 AgentCore"
    assert cloud_leaf.charge_type == "prepaid"


def test_tree_builder_rejects_empty_records() -> None:
    with pytest.raises(DomainError) as excinfo:
        CostCenterTreeBuilder.build(PERIOD, DAY, [])
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.message == "该账期尚未同步账单，请先执行 make sync"


class FakeBillingRepository:
    def __init__(
        self,
        records: Sequence[BillRecord] = (),
        failing_periods: Sequence[Period] = (),
    ) -> None:
        self.records = list(records)
        self.failing = {period.bounds() for period in failing_periods}
        self.windows: list[DateRange] = []

    def fetch_range(
        self, window: DateRange, product_code: str | None = None
    ) -> Sequence[BillRecord]:
        self.windows.append(window)
        if window in self.failing:
            raise RuntimeError("模拟历史账期查询失败")
        return [row for row in self.records if window.contains(row.bill_date)]

    def has_data(self, period: Period) -> bool:  # pragma: no cover
        raise AssertionError("costcenter 不直接调用 has_data")

    def total(self, period: Period) -> Money:  # pragma: no cover
        raise AssertionError("costcenter 不直接调用 total")

    def sum_by_product(  # pragma: no cover
        self, period: Period
    ) -> Sequence[tuple[str, str, Money]]:
        raise AssertionError("costcenter 不直接调用 sum_by_product")

    def daily_trend(self, window: DateRange) -> Mapping[date, Money]:  # pragma: no cover
        raise AssertionError("costcenter 不直接调用 daily_trend")

    def top_instances(  # pragma: no cover
        self, period: Period, limit: int, descending: bool
    ) -> Sequence[tuple[str, str, str, Money]]:
        raise AssertionError("costcenter 不直接调用 top_instances")

    def upsert_many(self, records: Sequence[BillRecord]) -> int:  # pragma: no cover
        raise AssertionError("costcenter 不直接调用 upsert_many")


class FakeResourceRepository:
    def __init__(self, resources: Sequence[ResourceRecord]) -> None:
        self.resources = list(resources)

    def iter_all(self, resource_type: str | None = None) -> Sequence[ResourceRecord]:
        return tuple(self.resources)


class FakeBudgetRepository:
    def __init__(self, budgets: Sequence[BudgetRecord]) -> None:
        self.budgets = list(budgets)
        self.periods: list[Period] = []

    def list_budgets(self, period: Period | None = None) -> Sequence[BudgetRecord]:
        if period is not None:
            self.periods.append(period)
        return [
            budget
            for budget in self.budgets
            if period is None or budget.period == period.label
        ]


def _service_fixture():
    tags = {"cost_center": "3126"}
    resources = [
        ResourceRecord(
            resource_id="i-1",
            resource_type="ecs",
            region_id="cn-hangzhou",
            status="Running",
            tags={
                "cost_center": "3126",
                "project": "p1",
                "app_code": "FDE",
                "env": "prod",
            },
            metrics={"cpu_avg_pct": 50.0},
        )
    ]
    records = [
        _bill(date(2020, 1, 10), "70", tags=tags),
        _bill(date(2020, 1, 31), "30", tags=tags),
        _bill(date(2019, 12, 20), "80", tags=tags),
        _bill(date(2019, 1, 20), "50", tags=tags),
    ]
    billing = FakeBillingRepository(records)
    budgets = FakeBudgetRepository(
        [
            _budget("cost_center", "3126", "200.00", period="2020-01"),
            _budget("cost_center", "4001", "100.00", period="2020-01", budget_id="b-x"),
        ]
    )
    service = CostCenterService(
        billing, FakeResourceRepository(resources), budgets
    )
    return service, billing, budgets


def test_service_overview_builds_tree_with_history_budget_and_fallback_tags() -> None:
    service, billing, budgets = _service_fixture()
    out = service.overview("2020-01")

    assert out.period == "2020-01"
    assert out.date == date(2020, 1, 31)  # 历史账期默认最后一天
    assert out.total_month == "100.00"
    assert out.total_day == "30.00"
    assert out.unallocated_month == "0.00"
    assert [center.cost_center for center in out.cost_centers] == ["3126"]
    assert out.cost_centers[0].month_cost == "100.00"
    assert out.cost_centers[0].day_cost == "30.00"
    assert out.cost_centers[0].app_code_count == 1
    assert budgets.periods == [Period(2020, 1)]

    month = Period(2020, 1)
    assert billing.windows == [
        month.bounds(),
        month.previous().bounds(),
        Period(2019, 1).bounds(),
    ]
    assert len(out.tree) == 1
    root = out.tree[0]
    assert root.level == "cost_center"
    assert root.key == "3126"
    assert root.month_cost == "100.00"
    assert root.day_cost == "30.00"
    assert root.prev_month_cost == "80.00"
    assert root.last_year_cost == "50.00"
    assert root.mom_pct == "25.0"
    assert root.yoy_pct == "100.0"
    assert root.budget_amount == "200.00"
    assert root.budget_usage_pct == "50.0"
    assert root.resource_count == 1
    assert root.utilization_pct == "50.0"
    child = root.children[0]
    assert child.level == "project"
    assert child.key == "p1"
    app_node = child.children[0]
    assert (app_node.level, app_node.key) == ("app", "FDE")
    env_node = app_node.children[0]
    assert (env_node.level, env_node.key) == ("env", "prod")
    leaf = env_node.children[0]
    assert leaf.level == "instance"
    assert leaf.key == "i-1"
    assert leaf.instance_id == "i-1"
    assert leaf.product_code == "ecs"
    assert leaf.product_name == "云服务器 ECS"
    assert leaf.charge_type == "postpaid"

    # 显式指定历史账期内的某一天
    partial = service.overview("2020-01", day=date(2020, 1, 10))
    assert partial.date == date(2020, 1, 10)
    assert partial.total_day == "70.00"


def test_service_overview_defaults_to_today_in_current_period() -> None:
    today = date.today()
    period_label = f"{today.year:04d}-{today.month:02d}"
    records = [_bill(today, "10", tags={"cost_center": "3126"})]
    service = CostCenterService(FakeBillingRepository(records))
    out = service.overview(period_label)
    assert out.period == period_label
    assert out.date == today
    assert out.total_month == "10.00"
    assert out.total_day == "10.00"


def test_service_overview_degrades_when_previous_period_query_fails() -> None:
    service, billing, _ = _service_fixture()
    billing.failing = {Period(2019, 12).bounds()}
    out = service.overview("2020-01")
    root = out.tree[0]
    assert root.month_cost == "100.00"
    assert root.prev_month_cost == "0.00"
    assert root.mom_pct is None
    assert root.last_year_cost == "50.00"
    assert root.yoy_pct == "100.0"


def test_service_overview_error_paths() -> None:
    service, _, _ = _service_fixture()

    with pytest.raises(AppError) as excinfo:
        service.overview("2020-01", day=date(2020, 2, 1))
    assert excinfo.value.code == "INVALID_DATE"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "日期 2020-02-01 不在账期 2020-01 内"

    with pytest.raises(AppError) as excinfo:
        service.overview("2020-13")
    assert excinfo.value.code == "INVALID_PERIOD"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "账期格式应为 YYYY-MM，收到 '2020-13'"

    empty_service = CostCenterService(FakeBillingRepository())
    with pytest.raises(AppError) as excinfo:
        empty_service.overview("2020-01")
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.http_status == 409
    assert excinfo.value.message == "账期 2020-01 尚未同步账单，请先执行 make sync 或 make seed"
