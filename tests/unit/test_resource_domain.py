"""IdleRuleEvaluator 领域单测：操作符、资源类型过滤、阈值覆盖与异常兜底。"""

from __future__ import annotations

from finops.domain.resource.idle import IdleRuleEvaluator
from finops.domain.resource.model import ResourceRecord

_RULES = [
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


def _resource(resource_id: str, resource_type: str, **metrics: object) -> ResourceRecord:
    return ResourceRecord(
        resource_id=resource_id,
        resource_type=resource_type,
        region_id="cn-hangzhou",
        status="Running",
        metrics=dict(metrics),
    )


def test_hit_reports_reason_and_evidence() -> None:
    report = IdleRuleEvaluator.evaluate([_resource("i-low", "ecs", cpu_avg_pct=2)], _RULES, {})
    assert report.rules_applied == len(_RULES)
    (candidate,) = report.candidates
    assert candidate.resource_id == "i-low"
    assert candidate.reason == "近 7 天 CPU 均值低于 5%"
    assert candidate.evidence == {
        "rule_id": "ecs_low_cpu",
        "field": "cpu_avg_pct",
        "value": 2,
        "threshold": 5,
    }


def test_resource_type_filter_excludes_other_types() -> None:
    report = IdleRuleEvaluator.evaluate(
        [
            _resource("eip-1", "eip", bound=False),
            _resource("rds-1", "rds", cpu_avg_pct=1),
        ],
        _RULES,
        {},
    )
    assert [candidate.evidence["rule_id"] for candidate in report.candidates] == ["eip_unbound"]


def test_override_replaces_rule_threshold() -> None:
    report = IdleRuleEvaluator.evaluate(
        [_resource("i-ok", "ecs", cpu_avg_pct=45)],
        _RULES,
        {"ecs_low_cpu": 50},
    )
    (candidate,) = report.candidates
    assert candidate.evidence["rule_id"] == "ecs_low_cpu"
    assert candidate.evidence["threshold"] == 50


def test_missing_field_does_not_match() -> None:
    report = IdleRuleEvaluator.evaluate([_resource("i-empty", "ecs")], _RULES, {})
    assert report.candidates == ()


def test_unknown_operator_does_not_match() -> None:
    rule = {"id": "weird", "field": "cpu_avg_pct", "op": "~=", "value": 1}
    report = IdleRuleEvaluator.evaluate([_resource("i-x", "ecs", cpu_avg_pct=0)], [rule], {})
    assert report.candidates == ()


def test_type_mismatch_does_not_match() -> None:
    rule = {"id": "cpu_str", "field": "cpu_avg_pct", "op": "<", "value": 5}
    report = IdleRuleEvaluator.evaluate(
        [_resource("i-x", "ecs", cpu_avg_pct="high")], [rule], {}
    )
    assert report.candidates == ()


def test_rule_without_type_applies_to_all_types() -> None:
    rule = {"id": "any_stopped", "field": "stopped_days", "op": ">", "value": 0}
    report = IdleRuleEvaluator.evaluate(
        [_resource("rds-1", "rds", stopped_days=3)], [rule], {}
    )
    (candidate,) = report.candidates
    assert candidate.resource_type == "rds"
    assert candidate.reason == "命中闲置规则"


def test_multiple_rules_can_hit_same_resource() -> None:
    report = IdleRuleEvaluator.evaluate(
        [_resource("i-bad", "ecs", cpu_avg_pct=1, stopped_days=10)], _RULES, {}
    )
    assert [candidate.evidence["rule_id"] for candidate in report.candidates] == [
        "ecs_low_cpu",
        "ecs_stopped",
    ]
