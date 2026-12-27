"""优化规则引擎领域单测：8 条规则边界、Decimal 金额、证据与任务状态机。"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from finops.domain.analysis.model import OptimizationFinding, OptimizationTaskRecord
from finops.domain.analysis.optimization import (
    OptimizationRule,
    OptimizationRuleEngine,
    merge_task,
    update_task,
)
from finops.domain.resource.model import ResourceRecord
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money
from finops.infrastructure.config.yaml_optimization_rules import YamlOptimizationRuleProvider

AS_OF = date(2026, 12, 15)

EXPECTED_RATIOS: dict[str, Decimal] = {
    "IDLE_INSTANCE": Decimal("0.8"),
    "RIGHTSIZING": Decimal("0.4"),
    "UNMOUNTED_DISK": Decimal("1.0"),
    "IDLE_EIP": Decimal("1.0"),
    "PRICING_CONVERT": Decimal("0.3"),
    "SPOT_REPLACE": Decimal("0.75"),
    "SNAPSHOT_REDUNDANT": Decimal("0.6"),
    "TEMP_EXPIRED": Decimal("1.0"),
}


def _resource(
    resource_id: str,
    resource_type: str,
    *,
    status: str = "Running",
    metrics: Mapping[str, object] | None = None,
    tags: Mapping[str, str] | None = None,
) -> ResourceRecord:
    return ResourceRecord(
        resource_id=resource_id,
        resource_type=resource_type,
        region_id="cn-hangzhou",
        status=status,
        tags=dict(tags or {}),
        metrics=dict(metrics or {}),
        snapshot_at=datetime(2026, 12, 15, 8, 0, tzinfo=UTC),
    )


@pytest.fixture
def rules(app_env) -> tuple[OptimizationRule, ...]:
    raw = YamlOptimizationRuleProvider().load()
    return OptimizationRuleEngine.parse_rules(raw)


def _rule(rules: tuple[OptimizationRule, ...], code: str) -> OptimizationRule:
    return next(item for item in rules if item.code == code)


def _hits(
    rules: tuple[OptimizationRule, ...],
    code: str,
    resource: ResourceRecord,
    *,
    period_costs: Mapping[str, Decimal] | None = None,
) -> list[OptimizationFinding]:
    return list(
        OptimizationRuleEngine.match_resource(
            resource, [_rule(rules, code)], as_of=AS_OF, period_costs=period_costs
        )
    )


def test_yaml_rules_define_eight_codes_and_ratios(rules) -> None:
    assert {rule.code for rule in rules} == set(EXPECTED_RATIOS)
    for rule in rules:
        assert rule.saving_ratio == EXPECTED_RATIOS[rule.code]
        assert rule.risk_level in ("high", "mid", "low")
        assert rule.title and rule.problem and rule.action
        assert rule.doc_id
        assert rule.to_dict()["saving_ratio"] == str(rule.saving_ratio)
        assert isinstance(rule.to_dict()["resource_types"], list)


def test_idle_instance_boundaries_and_evidence(rules) -> None:
    # cpu_avg == 5 是严格小于，不命中
    assert not _hits(
        rules,
        "IDLE_INSTANCE",
        _resource("i-1", "ecs", metrics={"cpu_avg_pct": 5.0, "cpu_low_days": 14}),
    )
    # 低天数不足 14 天不命中
    assert not _hits(
        rules,
        "IDLE_INSTANCE",
        _resource("i-2", "ecs", metrics={"cpu_avg_pct": 4.99, "cpu_low_days": 13}),
    )
    (finding,) = _hits(
        rules,
        "IDLE_INSTANCE",
        _resource(
            "i-3",
            "ecs",
            metrics={"cpu_avg_pct": 4.99, "cpu_low_days": 14, "monthly_cost": 100},
            tags={"owner": "alice"},
        ),
    )
    assert finding.impact_amount == Money.of("80.00")
    assert finding.impact_amount.amount == Decimal("80.00")
    assert finding.owner == "alice"
    assert finding.risk_level == "mid"
    assert finding.doc_id == "bd456d8fc556855d"
    assert finding.action == "停机 / 降配 / 释放"
    assert finding.currency == "CNY"
    assert finding.rule_code == "IDLE_INSTANCE"
    assert finding.resource_id == "i-3"
    evidence = finding.evidence
    assert evidence["rule_code"] == "IDLE_INSTANCE"
    assert evidence["as_of"] == "2026-12-15"
    assert evidence["window_days"] == 14
    assert evidence["saving_ratio"] == "0.8"
    assert evidence["base_cost"] == "100.00"
    assert evidence["window_start"] == "2026-12-02"
    assert evidence["window_end"] == "2026-12-15"
    assert [item["matched"] for item in evidence["conditions"]] == [True, True]

    # RDS 同样适用
    (rds_finding,) = _hits(
        rules,
        "IDLE_INSTANCE",
        _resource(
            "rm-1", "rds", metrics={"cpu_avg_pct": 1.0, "cpu_low_days": 20, "monthly_cost": 50}
        ),
    )
    assert rds_finding.impact_amount.render() == "40.00"
    # 非 ecs/rds 不命中
    assert not _hits(
        rules,
        "IDLE_INSTANCE",
        _resource("oss-1", "oss", metrics={"cpu_avg_pct": 1.0, "cpu_low_days": 20}),
    )


def test_rightsizing_boundaries(rules) -> None:
    assert not _hits(
        rules,
        "RIGHTSIZING",
        _resource("i-1", "ecs", metrics={"cpu_max_pct": 30.0, "cpu_max_window_days": 30}),
    )
    assert not _hits(
        rules,
        "RIGHTSIZING",
        _resource("i-2", "ecs", metrics={"cpu_max_pct": 29.99, "cpu_max_window_days": 29}),
    )
    (finding,) = _hits(
        rules,
        "RIGHTSIZING",
        _resource(
            "i-3",
            "ecs",
            metrics={"cpu_max_pct": 29.99, "cpu_max_window_days": 30, "monthly_cost": 100},
        ),
    )
    assert finding.impact_amount.render() == "40.00"
    assert finding.risk_level == "low"
    assert finding.evidence["window_start"] == "2026-11-16"
    assert finding.evidence["window_end"] == "2026-12-15"


def test_unmounted_disk_boundaries(rules) -> None:
    disk = _resource(
        "d-1", "disk", status="Available", metrics={"unmounted_days": 7, "monthly_cost": 100}
    )
    assert not _hits(rules, "UNMOUNTED_DISK", disk)
    disk8 = _resource(
        "d-2", "disk", status="Available", metrics={"unmounted_days": 8, "monthly_cost": 100}
    )
    (finding,) = _hits(rules, "UNMOUNTED_DISK", disk8)
    assert finding.impact_amount.render() == "100.00"
    assert finding.risk_level == "mid"
    in_use = _resource(
        "d-3", "disk", status="In_use", metrics={"unmounted_days": 8, "monthly_cost": 100}
    )
    assert not _hits(rules, "UNMOUNTED_DISK", in_use)


def test_idle_eip_instant_rule_has_no_window(rules) -> None:
    assert not _hits(
        rules, "IDLE_EIP", _resource("eip-1", "eip", metrics={"bound": True, "monthly_cost": 12})
    )
    (finding,) = _hits(
        rules, "IDLE_EIP", _resource("eip-2", "eip", metrics={"bound": False, "monthly_cost": 12.3})
    )
    assert finding.impact_amount.render() == "12.30"
    assert finding.evidence["window_days"] == 0
    assert "window_start" not in finding.evidence
    assert "window_end" not in finding.evidence


def test_pricing_convert_requires_postpaid_stable_three_months(rules) -> None:
    base = {"cpu_max_pct": 80, "monthly_cost": 100}
    prepaid = _resource("i-1", "ecs", metrics={**base, "charge_type": "prepaid",
                                                 "postpaid_months": 6, "stable": True})
    assert not _hits(rules, "PRICING_CONVERT", prepaid)
    unstable = _resource("i-2", "ecs", metrics={**base, "charge_type": "postpaid",
                                                 "postpaid_months": 6, "stable": False})
    assert not _hits(rules, "PRICING_CONVERT", unstable)
    short = _resource("i-3", "ecs", metrics={**base, "charge_type": "postpaid",
                                              "postpaid_months": 2, "stable": True})
    assert not _hits(rules, "PRICING_CONVERT", short)
    stable = _resource("i-4", "ecs", metrics={**base, "charge_type": "postpaid",
                                               "postpaid_months": 3, "stable": True})
    (finding,) = _hits(rules, "PRICING_CONVERT", stable)
    assert finding.impact_amount.render() == "30.00"
    assert finding.risk_level == "low"
    assert finding.doc_id == "4efc8a92481f1603"
    assert finding.evidence["window_start"] == "2026-09-17"


def test_spot_replace_only_ecs_batch(rules) -> None:
    assert not _hits(
        rules, "SPOT_REPLACE", _resource("rm-1", "rds", metrics={"workload_type": "batch"})
    )
    (finding,) = _hits(
        rules,
        "SPOT_REPLACE",
        _resource("i-1", "ecs", metrics={"workload_type": "batch", "monthly_cost": 95}),
    )
    assert finding.impact_amount.render() == "71.25"
    assert finding.risk_level == "high"
    assert finding.doc_id == "b82044eb80dfd262"


def test_snapshot_redundant_threshold(rules) -> None:
    assert not _hits(
        rules,
        "SNAPSHOT_REDUNDANT",
        _resource("s-1", "snapshot", metrics={"auto_snapshot_retention_days": 90}),
    )
    (snap,) = _hits(
        rules,
        "SNAPSHOT_REDUNDANT",
        _resource(
            "s-2",
            "snapshot",
            metrics={"auto_snapshot_retention_days": 91, "monthly_cost": 100},
        ),
    )
    assert snap.impact_amount.render() == "60.00"
    (disk,) = _hits(
        rules,
        "SNAPSHOT_REDUNDANT",
        _resource(
            "d-1",
            "disk",
            metrics={"auto_snapshot_retention_days": 91, "monthly_cost": 50},
        ),
    )
    assert disk.impact_amount.render() == "30.00"
    assert not _hits(
        rules,
        "SNAPSHOT_REDUNDANT",
        _resource("i-1", "ecs", metrics={"auto_snapshot_retention_days": 91}),
    )


def test_temp_expired_compares_expire_date_strictly(rules) -> None:
    tags = {"lifecycle": "temp", "owner": "bob"}
    due_today = _resource(
        "oss-1", "oss", tags={**tags, "expire-at": "2026-12-15"}, metrics={"monthly_cost": 30}
    )
    assert not _hits(rules, "TEMP_EXPIRED", due_today)
    expired = _resource(
        "oss-2", "oss", tags={**tags, "ExpireAt": "2026-12-14"}, metrics={"monthly_cost": 30}
    )
    (finding,) = _hits(rules, "TEMP_EXPIRED", expired)
    assert finding.impact_amount.render() == "30.00"
    assert finding.owner == "bob"
    assert finding.evidence["window_days"] == 0
    not_temp = _resource(
        "oss-3",
        "oss",
        tags={"lifecycle": "prod", "expire-at": "2026-12-14"},
        metrics={"monthly_cost": 30},
    )
    assert not _hits(rules, "TEMP_EXPIRED", not_temp)


def test_period_cost_overrides_monthly_cost_and_zero_base_renders(rules) -> None:
    resource = _resource(
        "i-1",
        "ecs",
        metrics={"cpu_max_pct": 10, "cpu_max_window_days": 30, "monthly_cost": 100},
    )
    (finding,) = _hits(
        rules,
        "RIGHTSIZING",
        resource,
        period_costs={"i-1": Decimal("200")},
    )
    assert finding.impact_amount.render() == "80.00"
    assert finding.evidence["base_cost"] == "200.00"

    no_cost = _resource("i-2", "ecs", metrics={"cpu_max_pct": 10, "cpu_max_window_days": 30})
    (zero_finding,) = _hits(rules, "RIGHTSIZING", no_cost)
    assert zero_finding.impact_amount.render() == "0.00"
    assert zero_finding.evidence["base_cost"] == "0.00"


def test_rule_parsing_rejects_invalid_config() -> None:
    with pytest.raises(ValueError, match="优化规则缺少 code"):
        OptimizationRule.from_mapping({"title": "x"})
    with pytest.raises(ValueError, match="规则 X 风险等级非法: urgent"):
        OptimizationRule.from_mapping({"code": "X", "risk_level": "urgent"})
    with pytest.raises(ValueError, match="规则 X 条件非法"):
        OptimizationRule.from_mapping(
            {"code": "X", "conditions": [{"field": "cpu", "op": "~", "value": 1}]}
        )
    with pytest.raises(ValueError, match="规则 X 条件格式非法"):
        OptimizationRule.from_mapping({"code": "X", "conditions": ["bad"]})
    with pytest.raises(ValueError, match="规则 X 判定窗口非法"):
        OptimizationRule.from_mapping({"code": "X", "window_days": "abc"})
    with pytest.raises(ValueError, match="规则 X 节省系数不能为负"):
        OptimizationRule.from_mapping({"code": "X", "saving_ratio": -0.1})


def _finding(**overrides: object) -> OptimizationFinding:
    base: dict[str, object] = {
        "rule_code": "IDLE_INSTANCE",
        "title": "闲置实例",
        "resource_id": "i-1",
        "resource_type": "ecs",
        "problem": "CPU 低",
        "action": "停机",
        "impact_amount": Money.of("80.00"),
        "risk_level": "mid",
        "doc_id": "doc-1",
        "owner": "bob",
        "evidence": {"rule_code": "IDLE_INSTANCE"},
    }
    base.update(overrides)
    return OptimizationFinding(**base)


def _task(**overrides: object) -> OptimizationTaskRecord:
    base: dict[str, object] = {
        "task_id": "t-1",
        "rule_code": "IDLE_INSTANCE",
        "resource_id": "i-1",
        "resource_type": "ecs",
        "period": "2026-11",
        "problem": "CPU 低",
        "recommendation": "停机",
        "impact_amount": Money.of("80.00"),
        "owner": "alice",
        "status": "pending",
        "created_at": datetime(2026, 12, 1, tzinfo=UTC),
        "updated_at": datetime(2026, 12, 1, tzinfo=UTC),
    }
    base.update(overrides)
    return OptimizationTaskRecord(**base)


def test_merge_task_creates_updates_and_keeps_terminal_tasks() -> None:
    stamp = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
    finding = _finding()
    created_task, outcome = merge_task(
        None, finding, period="2026-11", task_id="t-new", now=stamp
    )
    assert outcome == "created"
    assert created_task.task_id == "t-new"
    assert created_task.status == "pending"
    assert created_task.owner == "bob"
    assert created_task.created_at == stamp
    assert created_task.updated_at == stamp

    existing = _task(owner="alice", status="in_progress")
    changed_finding = _finding(impact_amount=Money.of("120.00"), action="释放", owner="carol")
    updated, outcome = merge_task(
        existing, changed_finding, period="2026-12", task_id="ignored-id", now=stamp
    )
    assert outcome == "updated"
    assert updated.task_id == "t-1"
    assert updated.status == "in_progress"
    assert updated.owner == "alice"  # 保留人工指派
    assert updated.period == "2026-12"
    assert updated.impact_amount == Money.of("120.00")
    assert updated.recommendation == "释放"
    assert updated.created_at == existing.created_at
    assert updated.updated_at == stamp

    empty_owner = _task(owner=None)
    filled, _ = merge_task(empty_owner, finding, period="2026-11", task_id="t-1", now=stamp)
    assert filled.owner == "bob"

    for terminal in ("done", "ignored"):
        reason = "已迁移" if terminal == "ignored" else None
        done_task = _task(status=terminal, ignore_reason=reason)
        result, outcome = merge_task(
            done_task, changed_finding, period="2026-12", task_id="t-1", now=stamp
        )
        assert outcome == "unchanged"
        assert result is done_task


def test_update_task_transitions_and_ignore_reason() -> None:
    task = _task()
    stamp = datetime(2026, 12, 16, tzinfo=UTC)
    moved = update_task(task, status="in_progress", now=stamp)
    assert moved.status == "in_progress"
    assert moved.updated_at == stamp

    with pytest.raises(DomainError) as excinfo:
        update_task(task, status="ignored", now=stamp)
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert excinfo.value.message == "忽略任务必须提供非空 ignore_reason"

    ignored = update_task(
        task,
        status="ignored",
        ignore_reason=" 已下线 ",
        update_ignore_reason=True,
        now=stamp,
    )
    assert ignored.status == "ignored"
    assert ignored.ignore_reason == "已下线"

    done = update_task(
        task,
        status="done",
        ignore_reason="无关理由",
        update_ignore_reason=True,
        now=stamp,
    )
    assert done.status == "done"
    assert done.ignore_reason is None

    for forbidden in ("pending", "in_progress"):
        with pytest.raises(DomainError, match=f"任务状态不能从 done 变更为 {forbidden}"):
            update_task(done, status=forbidden, now=stamp)
    for forbidden in ("pending", "in_progress", "done"):
        with pytest.raises(DomainError, match=f"任务状态不能从 ignored 变更为 {forbidden}"):
            update_task(ignored, status=forbidden, now=stamp)

    with pytest.raises(DomainError) as excinfo:
        update_task(task, status="closed", now=stamp)
    assert excinfo.value.message == "未知任务状态: closed，可选：pending/in_progress/done/ignored"


def test_update_task_owner_and_noop_returns_same_object() -> None:
    task = _task(owner="alice")
    assert update_task(task) is task
    assert update_task(task, owner="ignored-without-flag") is task
    assert update_task(task, status="pending") is task

    assigned = update_task(task, owner="  bob  ", update_owner=True)
    assert assigned.owner == "bob"
    cleared = update_task(assigned, owner="   ", update_owner=True)
    assert cleared.owner is None

    with pytest.raises(DomainError, match="忽略任务必须提供非空 ignore_reason"):
        update_task(_task(status="ignored", ignore_reason="原因"), update_ignore_reason=True,
                    ignore_reason="  ")
