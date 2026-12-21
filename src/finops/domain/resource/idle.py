"""闲置识别领域服务：纯规则匹配，零 IO、可纯内存测试。

规则结构（来自 config/idle_rules.yaml 的 rules 项）：
    {id, resource_type?, field, op, value, reason}
op 支持 >= > <= < == !=；overrides 按规则 id 覆盖阈值（如 cpu 阈值、天数）。
"""

from __future__ import annotations

import operator
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from finops.domain.resource.model import IdleCandidate, IdleReport, ResourceRecord

_OPERATORS: dict[str, Callable[[Any, Any], bool]] = {
    ">=": operator.ge,
    ">": operator.gt,
    "<=": operator.le,
    "<": operator.lt,
    "==": operator.eq,
    "!=": operator.ne,
}


def _matches(
    rule: Mapping[str, Any], metrics: Mapping[str, Any], overrides: Mapping[str, float]
) -> bool:
    field = rule.get("field")
    if field not in metrics:
        return False
    expected = overrides.get(str(rule.get("id")), rule.get("value"))
    compare = _OPERATORS.get(str(rule.get("op")))
    if compare is None:
        return False
    try:
        return bool(compare(metrics[field], expected))
    except TypeError:
        return False


class IdleRuleEvaluator:
    """按规则集评估资源快照，返回命中详情。"""

    @staticmethod
    def evaluate(
        resources: Sequence[ResourceRecord],
        rules: Sequence[Mapping[str, Any]],
        overrides: Mapping[str, float],
    ) -> IdleReport:
        candidates: list[IdleCandidate] = []
        for resource in resources:
            metrics = dict(resource.metrics or {})
            for rule in rules:
                if rule.get("resource_type") not in (None, resource.resource_type):
                    continue
                if not _matches(rule, metrics, overrides):
                    continue
                field = rule.get("field")
                candidates.append(
                    IdleCandidate(
                        resource_id=resource.resource_id,
                        resource_type=resource.resource_type,
                        reason=str(rule.get("reason", "命中闲置规则")),
                        evidence={
                            "rule_id": rule.get("id"),
                            "field": field,
                            "value": metrics.get(field),
                            "threshold": overrides.get(
                                str(rule.get("id")), rule.get("value")
                            ),
                        },
                    )
                )
        return IdleReport(candidates=tuple(candidates), rules_applied=len(rules))
