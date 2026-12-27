"""优化规则引擎领域服务：8 条规则评估、影响金额计算与任务状态机。

纯计算、零 IO：
- 规则来自 config/idle_rules.yaml 的 `optimization_rules`（由基础设施适配器加载）；
- 条件字段取自 resources.metrics、resources.tags（键归一化匹配）或资源属性
  （status/resource_type/region_id/resource_id/age_days 等）；
- 影响金额 = 资源账期账单成本（缺账单回退 metrics.monthly_cost，仍无为 0.00）
  × 规则节省系数，Decimal 计算并量化到分（ROUND_HALF_UP）；
- 判定窗口使用 domain/resource/windows.lookback_window，日期不依赖运行日星期几。
"""

from __future__ import annotations

import operator
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from finops.domain.analysis.model import (
    RISK_LEVELS,
    TASK_STATUSES,
    TASK_TRANSITIONS,
    OptimizationFinding,
    OptimizationTaskRecord,
)
from finops.domain.resource.model import ResourceRecord
from finops.domain.resource.windows import lookback_window
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money, as_decimal, quantize_cent
from finops.domain.shared.tags import lookup_tag, normalize_tag_key

_ZERO = Decimal("0")
_DATE_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}")
_OPERATORS: dict[str, Callable[[Any, Any], bool]] = {
    ">=": operator.ge,
    ">": operator.gt,
    "<=": operator.le,
    "<": operator.lt,
    "==": operator.eq,
    "!=": operator.ne,
}
_ALLOWED_OPS = (*_OPERATORS.keys(), "in")
_ATTR_FIELDS = (
    "resource_id",
    "resource_type",
    "region_id",
    "status",
    "account_id",
    "resource_group_id",
)


@dataclass(frozen=True)
class RuleCondition:
    """单条判定条件：field op value（value 可为 `@as_of` 或列表用于 in）。"""

    field: str
    op: str
    value: Any

    def to_dict(self) -> dict[str, Any]:
        return {"field": self.field, "op": self.op, "value": self.value}


@dataclass(frozen=True)
class OptimizationRule:
    """优化规则（配置解析后的强类型表达）。"""

    code: str
    title: str
    problem: str
    resource_types: tuple[str, ...]
    conditions: tuple[RuleCondition, ...]
    window_days: int
    saving_ratio: Decimal
    action: str
    risk_level: str
    doc_id: str | None = None

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> OptimizationRule:
        code = str(raw.get("code") or "").strip().upper()
        if not code:
            raise ValueError("优化规则缺少 code")
        title = str(raw.get("title") or code).strip()
        problem = str(raw.get("problem") or title).strip()
        action = str(raw.get("action") or "").strip()
        risk = str(raw.get("risk_level") or "low").strip().lower()
        if risk not in RISK_LEVELS:
            raise ValueError(f"规则 {code} 风险等级非法: {risk}")
        types_raw = raw.get("resource_types") or []
        if isinstance(types_raw, str):
            types_raw = [types_raw]
        resource_types = tuple(
            str(item).strip().lower() for item in types_raw if str(item).strip()
        )
        conditions: list[RuleCondition] = []
        for item in raw.get("conditions") or []:
            if not isinstance(item, Mapping):
                raise ValueError(f"规则 {code} 条件格式非法")
            field_name = str(item.get("field") or "").strip()
            op = str(item.get("op") or "").strip()
            if not field_name or op not in _ALLOWED_OPS:
                raise ValueError(f"规则 {code} 条件非法: {field_name!r} {op!r}")
            conditions.append(
                RuleCondition(field=field_name, op=op, value=item.get("value"))
            )
        try:
            window_days = int(raw.get("window_days") or 0)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"规则 {code} 判定窗口非法") from exc
        saving_ratio = as_decimal(raw.get("saving_ratio", 0))
        if saving_ratio < _ZERO:
            raise ValueError(f"规则 {code} 节省系数不能为负")
        doc_id = raw.get("doc_id")
        return cls(
            code=code,
            title=title,
            problem=problem,
            resource_types=resource_types,
            conditions=tuple(conditions),
            window_days=window_days,
            saving_ratio=saving_ratio,
            action=action,
            risk_level=risk,
            doc_id=str(doc_id).strip() if doc_id else None,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "title": self.title,
            "problem": self.problem,
            "resource_types": list(self.resource_types),
            "conditions": [condition.to_dict() for condition in self.conditions],
            "window_days": self.window_days,
            "saving_ratio": str(self.saving_ratio),
            "action": self.action,
            "risk_level": self.risk_level,
            "doc_id": self.doc_id,
        }


def _resolve_expected(raw: Any, as_of: date) -> Any:
    if isinstance(raw, str) and raw.strip() == "@as_of":
        return as_of
    return raw


def _as_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        match = _DATE_PREFIX.match(value.strip())
        if match:
            try:
                return date.fromisoformat(match.group(0))
            except ValueError:
                return None
    return None


def _to_decimal(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    if isinstance(value, str):
        try:
            return Decimal(value.strip())
        except (InvalidOperation, ValueError):
            return None
    return None


def _to_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float, Decimal)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "1", "yes", "y", "on"):
            return True
        if text in ("false", "0", "no", "n", "off"):
            return False
    return None


def _apply_op(actual: Any, op: str, expected: Any) -> bool:
    compare = _OPERATORS.get(op)
    if compare is None:
        return False
    try:
        return bool(compare(actual, expected))
    except TypeError:
        return False


def _compare(actual: Any, op: str, expected: Any) -> bool:
    if actual is None or expected is None:
        return False
    if op == "in":
        if isinstance(expected, (list, tuple, set, frozenset)):
            options: list[Any] = list(expected)
        elif isinstance(expected, str):
            options = [item.strip() for item in expected.split(",") if item.strip()]
        else:
            options = [expected]
        return any(_compare(actual, "==", option) for option in options)
    if op not in _OPERATORS:
        return False
    if isinstance(expected, bool) or isinstance(actual, bool):
        left_bool = _to_bool(actual)
        right_bool = _to_bool(expected)
        if left_bool is None or right_bool is None or op not in ("==", "!="):
            return False
        return _apply_op(left_bool, op, right_bool)
    if isinstance(expected, date) or isinstance(actual, date):
        left_date = _as_date(actual)
        right_date = _as_date(expected)
        if left_date is None or right_date is None:
            return False
        return _apply_op(left_date, op, right_date)
    left_num = _to_decimal(actual)
    right_num = _to_decimal(expected)
    if left_num is not None and right_num is not None:
        return _apply_op(left_num, op, right_num)
    if isinstance(actual, str) and isinstance(expected, str):
        return _apply_op(actual, op, expected)
    return False


def _extract_field(resource: ResourceRecord, field: str, as_of: date) -> Any:
    """按 metrics 精确 → metrics/tags 归一化 → 资源属性的顺序读取条件字段。"""
    name = str(field or "").strip()
    if name.startswith("tag:"):
        return lookup_tag(resource.tags, name[4:])
    if name == "age_days":
        anchor = resource.created_at or resource.first_seen_at
        if anchor is None:
            return None
        return (as_of - anchor.date()).days
    metrics = resource.metrics or {}
    tags = resource.tags or {}
    if name in _ATTR_FIELDS:
        attr_value = getattr(resource, name, None)
        if attr_value not in (None, ""):
            return attr_value
    if name in metrics and metrics[name] is not None:
        return metrics[name]
    target = normalize_tag_key(name)
    if target:
        for key, value in metrics.items():
            if value is not None and normalize_tag_key(str(key)) == target:
                return value
        tag_value = lookup_tag(tags, name)
        if tag_value is not None:
            return tag_value
    return None


def _json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_json_safe(item) for item in value]
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    return value


def _base_cost(resource: ResourceRecord, period_costs: Mapping[str, Decimal]) -> Decimal:
    if resource.resource_id in period_costs:
        return as_decimal(period_costs[resource.resource_id])
    metrics = resource.metrics or {}
    candidates: list[Any] = []
    if "monthly_cost" in metrics:
        candidates.append(metrics["monthly_cost"])
    else:
        target = normalize_tag_key("monthly_cost")
        for key, value in metrics.items():
            if normalize_tag_key(str(key)) == target:
                candidates.append(value)
                break
    for candidate in candidates:
        number = _to_decimal(candidate)
        if number is not None:
            return number
    return _ZERO


class OptimizationRuleEngine:
    """按规则集评估资源快照，输出带影响金额与证据的优化发现。"""

    @staticmethod
    def parse_rules(raw_rules: Sequence[Mapping[str, Any]]) -> tuple[OptimizationRule, ...]:
        return tuple(OptimizationRule.from_mapping(raw) for raw in raw_rules)

    @staticmethod
    def match_resource(
        resource: ResourceRecord,
        rules: Sequence[OptimizationRule],
        *,
        as_of: date,
        period_costs: Mapping[str, Decimal] | None = None,
    ) -> tuple[OptimizationFinding, ...]:
        findings: list[OptimizationFinding] = []
        costs = period_costs or {}
        resource_type = (resource.resource_type or "").strip().lower()
        for rule in rules:
            if rule.resource_types and resource_type not in rule.resource_types:
                continue
            traces: list[dict[str, Any]] = []
            matched = True
            for condition in rule.conditions:
                expected = _resolve_expected(condition.value, as_of)
                actual = _extract_field(resource, condition.field, as_of)
                ok = _compare(actual, condition.op, expected)
                traces.append(
                    {
                        "field": condition.field,
                        "op": condition.op,
                        "expected": _json_safe(expected),
                        "actual": _json_safe(actual),
                        "matched": ok,
                    }
                )
                if not ok:
                    matched = False
                    break
            if not matched:
                continue
            base_cost = _base_cost(resource, costs)
            impact = quantize_cent(base_cost * rule.saving_ratio)
            evidence: dict[str, Any] = {
                "rule_code": rule.code,
                "as_of": as_of.isoformat(),
                "window_days": rule.window_days,
                "saving_ratio": str(rule.saving_ratio),
                "base_cost": str(quantize_cent(base_cost)),
                "conditions": traces,
            }
            if rule.window_days > 0:
                window = lookback_window(rule.window_days, as_of)
                evidence["window_start"] = window.start.isoformat()
                evidence["window_end"] = (window.end - timedelta(days=1)).isoformat()
            findings.append(
                OptimizationFinding(
                    rule_code=rule.code,
                    title=rule.title,
                    resource_id=resource.resource_id,
                    resource_type=resource.resource_type,
                    problem=rule.problem,
                    action=rule.action,
                    impact_amount=Money(impact),
                    currency="CNY",
                    risk_level=rule.risk_level,
                    doc_id=rule.doc_id,
                    owner=lookup_tag(resource.tags, "owner"),
                    evidence=evidence,
                )
            )
        return tuple(findings)


def merge_task(
    existing: OptimizationTaskRecord | None,
    finding: OptimizationFinding,
    *,
    period: str,
    task_id: str,
    now: datetime | None = None,
) -> tuple[OptimizationTaskRecord, str]:
    """按 (rule_code, resource_id) 幂等合并任务，返回 (任务, created|updated|unchanged)。

    未终态任务刷新金额与证据（保留 owner/status）；done/ignored 终态任务不重开。
    """
    stamp = now or datetime.now(UTC)
    if existing is None:
        return (
            OptimizationTaskRecord(
                task_id=task_id,
                rule_code=finding.rule_code,
                resource_id=finding.resource_id,
                resource_type=finding.resource_type,
                period=period,
                problem=finding.problem,
                recommendation=finding.action,
                impact_amount=finding.impact_amount,
                currency=finding.currency,
                risk_level=finding.risk_level,
                doc_id=finding.doc_id,
                owner=finding.owner,
                status="pending",
                ignore_reason=None,
                evidence=dict(finding.evidence),
                created_at=stamp,
                updated_at=stamp,
            ),
            "created",
        )
    if existing.status in ("done", "ignored"):
        return existing, "unchanged"
    updated = replace(
        existing,
        resource_type=finding.resource_type,
        period=period,
        problem=finding.problem,
        recommendation=finding.action,
        impact_amount=finding.impact_amount,
        currency=finding.currency,
        risk_level=finding.risk_level,
        doc_id=finding.doc_id,
        owner=existing.owner or finding.owner,
        evidence=dict(finding.evidence),
        updated_at=stamp,
    )
    return updated, "updated"


def update_task(
    task: OptimizationTaskRecord,
    *,
    status: str | None = None,
    owner: str | None = None,
    update_owner: bool = False,
    ignore_reason: str | None = None,
    update_ignore_reason: bool = False,
    now: datetime | None = None,
) -> OptimizationTaskRecord:
    """应用任务状态流转与 owner 指派；非法流转/忽略缺理由抛 VALIDATION_ERROR。"""
    stamp = now or datetime.now(UTC)
    target_status = task.status if status is None else str(status).strip()
    if target_status not in TASK_STATUSES:
        raise DomainError(
            "VALIDATION_ERROR",
            f"未知任务状态: {target_status}，可选：{'/'.join(TASK_STATUSES)}",
        )
    if status is not None and target_status != task.status:
        allowed = TASK_TRANSITIONS.get(task.status, ())
        if target_status not in allowed:
            raise DomainError(
                "VALIDATION_ERROR",
                f"任务状态不能从 {task.status} 变更为 {target_status}",
            )
    new_reason = task.ignore_reason
    if update_ignore_reason:
        cleaned_reason = (ignore_reason or "").strip()
        new_reason = cleaned_reason or None
    if status is not None and target_status != "ignored":
        new_reason = None
    if target_status == "ignored":
        if not new_reason:
            raise DomainError("VALIDATION_ERROR", "忽略任务必须提供非空 ignore_reason")
    new_owner = task.owner
    if update_owner:
        cleaned_owner = (owner or "").strip()
        new_owner = cleaned_owner or None
    changed = (
        target_status != task.status
        or new_reason != task.ignore_reason
        or new_owner != task.owner
    )
    if not changed:
        return task
    return replace(
        task,
        status=target_status,
        owner=new_owner,
        ignore_reason=new_reason,
        updated_at=stamp,
    )


__all__ = [
    "OptimizationRule",
    "OptimizationRuleEngine",
    "RuleCondition",
    "merge_task",
    "update_task",
]
