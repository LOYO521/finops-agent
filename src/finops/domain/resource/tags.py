"""标签策略与健康度：必填键、值白名单、单资源健康评估与修复赋值校验。

策略来源是 config/tag_policy.yaml（经 TagPolicyProviderPort 注入），
本模块只做纯计算，不依赖任何框架或存储。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from finops.domain.resource.model import ResourceRecord
from finops.domain.shared.errors import DomainError


@dataclass(frozen=True)
class TagRule:
    """单个必填标签键的约束：allowed_values 非空时校验取值白名单。"""

    key: str
    allowed_values: tuple[str, ...] = ()


@dataclass(frozen=True)
class TagPolicy:
    """资源标签合规策略。"""

    rules: tuple[TagRule, ...] = ()

    @classmethod
    def parse(cls, data: Mapping[str, Any] | None) -> TagPolicy:
        """兼容两种 YAML 写法：required 为映射（键 → 约束）或列表（键或含 key 的映射）。"""
        raw = (data or {}).get("required") or {}
        rules: list[TagRule] = []
        if isinstance(raw, Mapping):
            for key, spec in raw.items():
                allowed = tuple(str(item) for item in ((spec or {}).get("allowed_values") or ()))
                rules.append(TagRule(str(key), allowed))
        else:
            for item in raw:
                if isinstance(item, str):
                    rules.append(TagRule(item))
                elif isinstance(item, Mapping) and item.get("key"):
                    allowed = tuple(str(v) for v in (item.get("allowed_values") or ()))
                    rules.append(TagRule(str(item["key"]), allowed))
        return cls(tuple(rules))

    def rule_of(self, key: str) -> TagRule | None:
        for rule in self.rules:
            if rule.key == key:
                return rule
        return None

    @property
    def required_keys(self) -> tuple[str, ...]:
        return tuple(rule.key for rule in self.rules)


@dataclass(frozen=True)
class TagHealth:
    """单资源标签健康度：缺失的必填键 + 取值不合规的键（键 → 当前值）。"""

    resource_id: str
    missing: tuple[str, ...]
    invalid: tuple[tuple[str, str], ...]

    @property
    def status(self) -> str:
        if self.missing:
            return "missing"
        if self.invalid:
            return "invalid"
        return "ok"

    @property
    def compliant(self) -> bool:
        return not self.missing and not self.invalid


def evaluate_tag_health(record: ResourceRecord, policy: TagPolicy) -> TagHealth:
    """按策略评估单资源标签：缺失与非法值互不掩盖，均完整上报。"""
    missing: list[str] = []
    invalid: list[tuple[str, str]] = []
    for rule in policy.rules:
        value = (record.tags or {}).get(rule.key)
        if value is None or str(value).strip() == "":
            missing.append(rule.key)
        elif rule.allowed_values and value not in rule.allowed_values:
            invalid.append((rule.key, str(value)))
    return TagHealth(record.resource_id, tuple(missing), tuple(invalid))


def validate_tag_assignment(policy: TagPolicy, key: str, value: str) -> None:
    """修复赋值校验：策略内键的值不能为空且必须命中白名单；策略外键放行（自定义标签）。"""
    rule = policy.rule_of(key)
    if rule is None:
        return
    if not value.strip():
        raise DomainError("INVALID_TAG_VALUE", f"必打标签 {key} 的值不能为空")
    if rule.allowed_values and value not in rule.allowed_values:
        allowed = ", ".join(rule.allowed_values)
        raise DomainError(
            "INVALID_TAG_VALUE",
            f"标签 {key} 的值 {value!r} 不合法，可选：{allowed}",
        )


__all__ = [
    "TagHealth",
    "TagPolicy",
    "TagRule",
    "evaluate_tag_health",
    "validate_tag_assignment",
]
