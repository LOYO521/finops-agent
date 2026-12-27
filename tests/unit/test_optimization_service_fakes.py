"""OptimizationService 假端口单测：规则加载、扫描任务合并、分批并发与任务跟踪。"""

from __future__ import annotations

import threading
import time
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from finops.application import optimization_service as optimization_module
from finops.application.optimization_service import OptimizationService
from finops.core.errors import AppError
from finops.domain.analysis.model import OptimizationTaskRecord
from finops.domain.analysis.ports import OptimizationRulesProviderPort
from finops.domain.billing.model import BillRecord
from finops.domain.resource.model import ResourceRecord
from finops.domain.shared.money import Money
from finops.domain.shared.period import DateRange, Period
from finops.infrastructure.config.yaml_optimization_rules import YamlOptimizationRuleProvider
from finops.schemas.optimization import OptimizationScanIn

AS_OF = date(2026, 12, 15)
PERIOD = "2026-11"


class InMemoryTaskRepository:
    def __init__(self) -> None:
        self.tasks: dict[str, OptimizationTaskRecord] = {}
        self.save_calls = 0
        self.list_calls: list[dict[str, object]] = []

    def get(self, task_id: str) -> OptimizationTaskRecord | None:
        return self.tasks.get(task_id)

    def find_by_key(
        self, rule_code: str, resource_id: str
    ) -> OptimizationTaskRecord | None:
        for task in self.tasks.values():
            if task.rule_code == rule_code and task.resource_id == resource_id:
                return task
        return None

    def list_tasks(
        self,
        *,
        status: str | None = None,
        owner: str | None = None,
        rule_code: str | None = None,
        period: str | None = None,
        limit: int = 100,
    ) -> tuple[Sequence[OptimizationTaskRecord], int]:
        self.list_calls.append(
            {
                "status": status,
                "owner": owner,
                "rule_code": rule_code,
                "period": period,
                "limit": limit,
            }
        )
        matched = [
            task
            for task in self.tasks.values()
            if (status is None or task.status == status)
            and (owner is None or task.owner == owner)
            and (rule_code is None or task.rule_code == rule_code)
            and (period is None or task.period == period)
        ]
        return matched[:limit], len(matched)

    def save(self, task: OptimizationTaskRecord) -> OptimizationTaskRecord:
        self.save_calls += 1
        self.tasks[task.task_id] = task
        return task


class FakeRulesProvider:
    def __init__(self, payload: Sequence[Mapping[str, object]]) -> None:
        self.payload = list(payload)

    def load(self) -> Sequence[Mapping[str, object]]:
        return self.payload


class FakeBillingRepository:
    def __init__(self, records: Sequence[BillRecord] = ()) -> None:
        self.records = list(records)
        self.windows: list[DateRange] = []

    def fetch_range(
        self, window: DateRange, product_code: str | None = None
    ) -> Sequence[BillRecord]:
        self.windows.append(window)
        return [row for row in self.records if window.contains(row.bill_date)]

    def has_data(self, period: Period) -> bool:  # pragma: no cover - 扫描不调用
        raise AssertionError("scan 不应调用 has_data")

    def total(self, period: Period) -> Money:  # pragma: no cover
        raise AssertionError("scan 不应调用 total")

    def sum_by_product(
        self, period: Period
    ) -> Sequence[tuple[str, str, Money]]:  # pragma: no cover
        raise AssertionError("scan 不应调用 sum_by_product")

    def daily_trend(self, window: DateRange) -> Mapping[date, Money]:  # pragma: no cover
        raise AssertionError("scan 不应调用 daily_trend")

    def top_instances(
        self, period: Period, limit: int, descending: bool
    ) -> Sequence[tuple[str, str, str, Money]]:  # pragma: no cover
        raise AssertionError("scan 不应调用 top_instances")

    def upsert_many(self, records: Sequence[BillRecord]) -> int:  # pragma: no cover
        raise AssertionError("scan 不应调用 upsert_many")


class FakeResourceRepository:
    def __init__(self, resources: Sequence[ResourceRecord] = ()) -> None:
        self.resources = list(resources)

    def iter_all(self) -> Sequence[ResourceRecord]:
        return tuple(self.resources)


def _resource(
    resource_id: str,
    resource_type: str,
    *,
    metrics: Mapping[str, object] | None = None,
    tags: Mapping[str, str] | None = None,
) -> ResourceRecord:
    return ResourceRecord(
        resource_id=resource_id,
        resource_type=resource_type,
        region_id="cn-hangzhou",
        status="Running",
        tags=dict(tags or {}),
        metrics=dict(metrics or {}),
    )


def _service(
    resources: Sequence[ResourceRecord] = (),
    records: Sequence[BillRecord] = (),
    *,
    provider: OptimizationRulesProviderPort | None = None,
    repository: InMemoryTaskRepository | None = None,
    billing: FakeBillingRepository | None = None,
) -> tuple[OptimizationService, InMemoryTaskRepository, FakeBillingRepository]:
    repo = repository or InMemoryTaskRepository()
    billing_repo = billing or FakeBillingRepository(records)
    service = OptimizationService(
        provider or YamlOptimizationRuleProvider(),
        repo,
        billing_repo,
        FakeResourceRepository(resources),
    )
    return service, repo, billing_repo


def test_list_rules_returns_yaml_rules(app_env) -> None:
    service, _, _ = _service()
    output = service.list_rules()
    assert output.total == 8
    assert {item.code for item in output.items} == {
        "IDLE_INSTANCE",
        "RIGHTSIZING",
        "UNMOUNTED_DISK",
        "IDLE_EIP",
        "PRICING_CONVERT",
        "SPOT_REPLACE",
        "SNAPSHOT_REDUNDANT",
        "TEMP_EXPIRED",
    }
    eip = next(item for item in output.items if item.code == "IDLE_EIP")
    assert eip.saving_ratio == "1.0"
    assert eip.resource_types == ["eip"]


def test_invalid_rule_config_raises_internal_error(app_env) -> None:
    service, _, _ = _service(provider=FakeRulesProvider([{"title": "missing code"}]))
    with pytest.raises(AppError) as excinfo:
        service.list_rules()
    assert excinfo.value.code == "INTERNAL_ERROR"
    assert excinfo.value.http_status == 500
    assert excinfo.value.message.startswith("优化规则配置非法：优化规则缺少 code")


async def test_scan_creates_and_updates_tasks(app_env) -> None:
    resources = [
        _resource(
            "eip-1",
            "eip",
            metrics={"bound": False, "monthly_cost": 12.3},
            tags={"owner": "alice"},
        ),
        _resource("eip-2", "eip", metrics={"bound": True, "monthly_cost": 12.3}),
        _resource("i-batch", "ecs", metrics={"workload_type": "batch", "monthly_cost": 95}),
    ]
    records = [
        BillRecord(
            bill_date=date(2026, 11, 2),
            product_code="eip",
            cost=Decimal("20.00"),
            instance_id="eip-1",
        ),
        BillRecord(
            bill_date=date(2026, 11, 3),
            product_code="ecs",
            cost=Decimal("999.00"),
            instance_id=None,
        ),
        BillRecord(
            bill_date=date(2026, 12, 2),
            product_code="eip",
            cost=Decimal("888.00"),
            instance_id="eip-1",
        ),
    ]
    service, repo, billing = _service(resources, records)
    output = await service.scan(PERIOD, as_of=AS_OF)

    assert billing.windows == [Period.parse(PERIOD).bounds()]
    assert output.period == PERIOD
    assert output.rules_applied == 8
    assert output.scanned_resources == 3
    assert output.matched_findings == 2
    assert output.tasks_created == 2
    assert output.tasks_updated == 0
    assert output.batches == 1
    assert output.duration_ms >= 0
    findings = {(item.rule_code, item.resource_id): item for item in output.findings}
    assert set(findings) == {("IDLE_EIP", "eip-1"), ("SPOT_REPLACE", "i-batch")}
    eip = findings[("IDLE_EIP", "eip-1")]
    assert eip.impact_amount == "20.00"  # 账期账单成本优先于 monthly_cost
    assert eip.owner == "alice"
    assert eip.evidence["base_cost"] == "20.00"
    batch = findings[("SPOT_REPLACE", "i-batch")]
    assert batch.impact_amount == "71.25"
    assert batch.risk_level == "high"

    assert repo.save_calls == 2
    tasks = {(item.rule_code, item.resource_id): item for item in output.tasks}
    assert tasks[("IDLE_EIP", "eip-1")].status == "pending"
    assert tasks[("IDLE_EIP", "eip-1")].status_label == "待处理"
    assert tasks[("IDLE_EIP", "eip-1")].impact_amount == "20.00"
    assert tasks[("IDLE_EIP", "eip-1")].period == PERIOD
    first_task_id = tasks[("IDLE_EIP", "eip-1")].task_id
    assert len(first_task_id) == 32

    # 再次扫描：未终态任务刷新金额与证据
    service2, _, _ = _service(
        resources,
        [
            BillRecord(
                bill_date=date(2026, 11, 5),
                product_code="eip",
                cost=Decimal("30.00"),
                instance_id="eip-1",
            )
        ],
        repository=repo,
    )
    again = await service2.scan(PERIOD, as_of=AS_OF)
    assert again.tasks_created == 0
    assert again.tasks_updated == 2
    assert again.findings[0].rule_code == "IDLE_EIP"
    refreshed_eip = next(
        item for item in again.tasks if item.resource_id == "eip-1"
    )
    assert refreshed_eip.task_id == first_task_id
    assert refreshed_eip.impact_amount == "30.00"

    # 标记其中一个任务完成后再扫描：终态任务不重开、不刷新
    done = service2.update_task(first_task_id, status="done")
    assert done.status == "done"
    service3, _, _ = _service(resources, [], repository=repo)
    third = await service3.scan(PERIOD, as_of=AS_OF)
    assert third.tasks_created == 0
    assert third.tasks_updated == 1
    done_task = next(item for item in third.tasks if item.resource_id == "eip-1")
    assert done_task.status == "done"
    assert done_task.impact_amount == "30.00"  # 保留上次金额，未被 0 覆盖


async def test_scan_invalid_period_raises_422(app_env) -> None:
    service, _, _ = _service()
    with pytest.raises(AppError) as excinfo:
        await service.scan("2026-13")
    assert excinfo.value.code == "INVALID_PERIOD"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "账期格式应为 YYYY-MM，收到 '2026-13'"


async def test_scan_empty_resources(app_env) -> None:
    service, repo, _ = _service()
    output = await service.scan(PERIOD, as_of=AS_OF)
    assert output.rules_applied == 8
    assert output.scanned_resources == 0
    assert output.matched_findings == 0
    assert output.tasks_created == 0
    assert output.tasks_updated == 0
    assert output.batches == 0
    assert output.findings == []
    assert output.tasks == []
    assert repo.save_calls == 0


async def test_scan_batches_large_resource_set(app_env, monkeypatch) -> None:
    monkeypatch.setattr(optimization_module, "SCAN_BATCH_SIZE", 2)
    resources = [
        _resource(f"i-{index}", "ecs", metrics={"cpu_avg_pct": 50, "cpu_low_days": 0})
        for index in range(5)
    ]
    service, _, _ = _service(resources)
    output = await service.scan(PERIOD, as_of=AS_OF)
    assert output.scanned_resources == 5
    assert output.batches == 3


async def test_scan_over_thousand_resources_is_chunked(app_env, monkeypatch) -> None:
    resources = [
        _resource(f"i-{index}", "ecs", metrics={"cpu_avg_pct": 50})
        for index in range(1001)
    ]
    evaluated_sizes: list[int] = []

    def fake_evaluate(batch, rules, as_of, period_costs):
        evaluated_sizes.append(len(batch))
        return []

    monkeypatch.setattr(optimization_module, "_evaluate_batch", fake_evaluate)
    service, _, _ = _service(resources)
    output = await service.scan(PERIOD, as_of=AS_OF)
    assert output.scanned_resources == 1001
    assert output.batches == 6
    assert sorted(evaluated_sizes) == [1, 200, 200, 200, 200, 200]
    assert output.matched_findings == 0


async def test_scan_concurrency_is_bounded(app_env, monkeypatch) -> None:
    monkeypatch.setattr(optimization_module, "SCAN_BATCH_SIZE", 1)
    monkeypatch.setattr(optimization_module, "SCAN_MAX_CONCURRENCY", 2)
    resources = [
        _resource(f"i-{index}", "ecs", metrics={"cpu_avg_pct": 50}) for index in range(6)
    ]
    lock = threading.Lock()
    state = {"active": 0, "max_active": 0, "calls": 0}

    def fake_evaluate(batch, rules, as_of, period_costs):
        with lock:
            state["active"] += 1
            state["calls"] += 1
            state["max_active"] = max(state["max_active"], state["active"])
        time.sleep(0.02)
        with lock:
            state["active"] -= 1
        return []

    monkeypatch.setattr(optimization_module, "_evaluate_batch", fake_evaluate)
    service, _, _ = _service(resources)
    output = await service.scan(PERIOD, as_of=AS_OF)
    assert output.batches == 6
    assert state["calls"] == 6
    assert state["max_active"] <= 2


async def test_scan_timeout_raises_internal_error(app_env, monkeypatch) -> None:
    monkeypatch.setattr(optimization_module, "SCAN_TIMEOUT_SECONDS", 0.01)

    def slow_evaluate(batch, rules, as_of, period_costs):
        time.sleep(0.2)
        return []

    monkeypatch.setattr(optimization_module, "_evaluate_batch", slow_evaluate)
    service, _, _ = _service([_resource("i-1", "ecs")])
    with pytest.raises(AppError) as excinfo:
        await service.scan(PERIOD, as_of=AS_OF)
    assert excinfo.value.code == "INTERNAL_ERROR"
    assert excinfo.value.http_status == 500
    assert excinfo.value.message == "优化扫描超时（超过 5 分钟）"


def test_scan_input_schema_accepts_optional_period() -> None:
    assert OptimizationScanIn().period is None
    assert OptimizationScanIn(period="2026-11").period == "2026-11"


def _seed_task(repo: InMemoryTaskRepository, **overrides: object) -> OptimizationTaskRecord:
    base: dict[str, object] = {
        "task_id": "task-1",
        "rule_code": "IDLE_EIP",
        "resource_id": "eip-1",
        "resource_type": "eip",
        "period": PERIOD,
        "problem": "未绑定",
        "recommendation": "释放",
        "impact_amount": Money.of("12.30"),
        "owner": "alice",
        "status": "pending",
        "updated_at": datetime(2026, 12, 1, tzinfo=UTC),
    }
    base.update(overrides)
    task = OptimizationTaskRecord(**base)
    repo.tasks[task.task_id] = task
    return task


def test_list_tasks_validates_and_normalizes_filters(app_env) -> None:
    service, repo, _ = _service()
    _seed_task(repo)

    output = service.list_tasks(
        status=" PENDING ",
        owner=" alice ",
        rule_code=" idle_eip ",
        period=" 2026-11 ",
        limit=5,
    )
    assert output.total == 1
    assert output.items[0].task_id == "task-1"
    assert repo.list_calls[-1] == {
        "status": "pending",
        "owner": "alice",
        "rule_code": "IDLE_EIP",
        "period": PERIOD,
        "limit": 5,
    }

    with pytest.raises(AppError) as excinfo:
        service.list_tasks(status="closed")
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "未知任务状态: closed，可选：pending/in_progress/done/ignored"

    with pytest.raises(AppError) as excinfo:
        service.list_tasks(period="2026-13")
    assert excinfo.value.code == "INVALID_PERIOD"
    assert excinfo.value.http_status == 422

    for bad_limit in (0, 501):
        with pytest.raises(AppError) as excinfo:
            service.list_tasks(limit=bad_limit)
        assert excinfo.value.code == "VALIDATION_ERROR"
        assert excinfo.value.http_status == 422
        assert excinfo.value.message == "limit 必须在 1..500 之间"


def test_get_task_and_update_task_state_machine(app_env) -> None:
    service, repo, _ = _service()
    with pytest.raises(AppError) as excinfo:
        service.get_task("missing")
    assert excinfo.value.code == "NOT_FOUND"
    assert excinfo.value.http_status == 404
    assert excinfo.value.message == "优化任务不存在: missing"

    _seed_task(repo)
    assert service.get_task("task-1").task_id == "task-1"

    moved = service.update_task("task-1", status="in_progress")
    assert moved.status == "in_progress"
    assert moved.status_label == "处理中"

    with pytest.raises(AppError) as excinfo:
        service.update_task("task-1", status="ignored")
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert excinfo.value.http_status == 422
    assert "ignore_reason" in excinfo.value.message

    ignored = service.update_task(
        "task-1", status="ignored", ignore_reason="业务已下线", update_ignore_reason=True
    )
    assert ignored.status == "ignored"
    assert ignored.status_label == "已忽略"
    assert ignored.ignore_reason == "业务已下线"

    with pytest.raises(AppError) as excinfo:
        service.update_task("task-1", status="done")
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "任务状态不能从 ignored 变更为 done"

    saves_before = repo.save_calls
    noop = service.update_task("task-1", status="ignored", update_ignore_reason=False)
    assert noop.status == "ignored"
    assert repo.save_calls == saves_before

    assigned = service.update_task("task-1", owner=" bob ", update_owner=True)
    assert assigned.owner == "bob"
    assert repo.save_calls == saves_before + 1

    with pytest.raises(AppError) as excinfo:
        service.update_task("missing", status="done")
    assert excinfo.value.code == "NOT_FOUND"
    assert excinfo.value.http_status == 404
