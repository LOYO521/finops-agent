"""标签策略与健康度：必填键、值白名单、覆盖率、单资源健康评估与修复赋值校验。

策略来源是 config/tag_policy.yaml（经 TagPolicyProviderPort 注入），
本模块只做纯计算，不依赖任何框架或存储。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from finops.domain.resource.model import ResourceRecord
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Share


def _contains_cjk(value: str) -> bool:
    """判断是否含中文字符（标签键值约定：英文枚举为主，禁中文值）。"""
    return any(
        ("\u4e00" <= ch <= "\u9fff") or ("\u3400" <= ch <= "\u4dbf") or ("\uf900" <= ch <= "\ufaff")
        for ch in value
    )


def is_valid_tag_value(value: str) -> bool:
    """标签取值约定：非空、不得含空白或中文（英文枚举为主）。"""
    text = str(value or "")
    if not text or text.strip() != text:
        return False
    if any(ch.isspace() for ch in text):
        return False
    return not _contains_cjk(text)


@dataclass(frozen=True)
class TagRule:
    """单个必填标签键的约束：allowed_values 非空时校验取值白名单。"""

    key: str
    allowed_values: tuple[str, ...] = ()
    description: str = ""


@dataclass(frozen=True)
class TagPolicy:
    """资源标签合规策略。"""

    rules: tuple[TagRule, ...] = ()
    coverage_threshold: int = 90
    resource_group_fallback_products: tuple[str, ...] = ()

    @classmethod
    def parse(cls, data: Mapping[str, Any] | None) -> TagPolicy:
        """兼容两种 YAML 写法：required 为映射（键 → 约束）或列表（键或含 key 的映射）。"""
        payload = data or {}
        raw = payload.get("required") or {}
        rules: list[TagRule] = []
        if isinstance(raw, Mapping):
            for key, spec in raw.items():
                spec_map = spec if isinstance(spec, Mapping) else {}
                allowed = tuple(str(item) for item in (spec_map.get("allowed_values") or ()))
                description = str(spec_map.get("description") or "")
                rules.append(TagRule(str(key), allowed, description))
        else:
            for item in raw:
                if isinstance(item, str):
                    rules.append(TagRule(item))
                elif isinstance(item, Mapping) and item.get("key"):
                    allowed = tuple(str(v) for v in (item.get("allowed_values") or ()))
                    description = str(item.get("description") or "")
                    rules.append(TagRule(str(item["key"]), allowed, description))
        try:
            threshold = int(payload.get("coverage_threshold", 90))
        except (TypeError, ValueError):
            threshold = 90
        if threshold < 0 or threshold > 100:
            threshold = 90
        fallback = tuple(
            str(item).strip().lower()
            for item in (payload.get("resource_group_fallback_products") or ())
            if str(item).strip()
        )
        return cls(tuple(rules), threshold, fallback)

    def rule_of(self, key: str) -> TagRule | None:
        for rule in self.rules:
            if rule.key == key:
                return rule
        return None

    def uses_resource_group_fallback(self, resource_type: str) -> bool:
        return str(resource_type or "").strip().lower() in self.resource_group_fallback_products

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


@dataclass(frozen=True)
class TagKeyCoverage:
    """单个必打标签键的覆盖率：已打标资源数 / 总资源数，<阈值标红。"""

    key: str
    tagged: int
    valid: int
    invalid: int
    missing: int
    total: int
    coverage: Share
    threshold: int
    below_threshold: bool
    status: str

    @property
    def alert(self) -> bool:
        return self.below_threshold


def evaluate_tag_health(record: ResourceRecord, policy: TagPolicy) -> TagHealth:
    """按策略评估单资源标签：缺失与非法值互不掩盖，均完整上报。"""
    missing: list[str] = []
    invalid: list[tuple[str, str]] = []
    for rule in policy.rules:
        value = (record.tags or {}).get(rule.key)
        if value is None or str(value).strip() == "":
            missing.append(rule.key)
            continue
        text = str(value)
        allowed = rule.allowed_values
        if not is_valid_tag_value(text) or (allowed and text not in allowed):
            invalid.append((rule.key, text))
    return TagHealth(record.resource_id, tuple(missing), tuple(invalid))


def _rule_health(rule: TagRule, record: ResourceRecord) -> str:
    value = (record.tags or {}).get(rule.key)
    if value is None or str(value).strip() == "":
        return "missing"
    text = str(value)
    if not is_valid_tag_value(text) or (rule.allowed_values and text not in rule.allowed_values):
        return "invalid"
    return "valid"


def compute_tag_coverage(
    records: Sequence[ResourceRecord], policy: TagPolicy
) -> tuple[TagKeyCoverage, ...]:
    """计算各必打标签键覆盖率：已打标（存在且非空）资源数 / 总资源数。"""
    items = list(records)
    total = len(items)
    results: list[TagKeyCoverage] = []
    for rule in policy.rules:
        tagged = valid = invalid = missing = 0
        for record in items:
            status = _rule_health(rule, record)
            if status == "missing":
                missing += 1
                continue
            tagged += 1
            if status == "valid":
                valid += 1
            else:
                invalid += 1
        coverage = Share.of(Decimal(tagged), Decimal(total))
        # 用整数交叉相乘比较，避免舍入误差影响 90% 边界判定
        below = total > 0 and tagged * 100 < policy.coverage_threshold * total
        results.append(
            TagKeyCoverage(
                key=rule.key,
                tagged=tagged,
                valid=valid,
                invalid=invalid,
                missing=missing,
                total=total,
                coverage=coverage,
                threshold=policy.coverage_threshold,
                below_threshold=below,
                status="red" if below else "ok",
            )
        )
    return tuple(results)


def validate_tag_assignment(policy: TagPolicy, key: str, value: str) -> None:
    """修复赋值校验：非空、禁中文与空白；策略内键需命中白名单；策略外键（自定义标签）仅校验非空与格式。"""
    rule = policy.rule_of(key)
    cleaned = value.strip()
    if rule is None:
        if not cleaned:
            raise DomainError("INVALID_TAG_VALUE", f"标签 {key} 的值不能为空")
        if not is_valid_tag_value(cleaned):
            raise DomainError(
                "INVALID_TAG_VALUE",
                f"标签 {key} 的值 {value!r} 不合法：仅允许英文枚举值，不能包含中文或空白",
            )
        return
    if not cleaned:
        raise DomainError("INVALID_TAG_VALUE", f"必打标签 {key} 的值不能为空")
    if not is_valid_tag_value(cleaned):
        raise DomainError(
            "INVALID_TAG_VALUE",
            f"标签 {key} 的值 {value!r} 不合法：仅允许英文枚举值，不能包含中文或空白",
        )
    if rule.allowed_values and cleaned not in rule.allowed_values:
        allowed = ", ".join(rule.allowed_values)
        raise DomainError(
            "INVALID_TAG_VALUE",
            f"标签 {key} 的值 {value!r} 不合法，可选：{allowed}",
        )


__all__ = [
    "TagHealth",
    "TagKeyCoverage",
    "TagPolicy",
    "TagRule",
    "compute_tag_coverage",
    "evaluate_tag_health",
    "is_valid_tag_value",
    "validate_tag_assignment",
]
