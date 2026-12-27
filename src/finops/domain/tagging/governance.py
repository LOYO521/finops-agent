"""标签治理与分账规则领域模型/服务（纯计算，零 IO）。

包含：
- 成本中心树（沿用并扩展 ≤4 级层级）；
- 分账规则（AND/OR 条件：账号 + 资源组 + 地域 + 标签）与优先级（manual > associated > auto）；
- 共享资源分摊（均摊 / 按用量比例 / 自定义比例，金额以分币守恒）。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Any

from finops.domain.resource.tags import is_valid_tag_value
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import ZERO, Money, Share, as_decimal, quantize_cent
from finops.domain.shared.tags import lookup_tag

UNALLOCATED_LABEL = "未分配"

MAX_COST_CENTER_LEVEL = 4
ALLOCATION_TYPES = ("manual", "associated", "auto")
ALLOCATION_TYPE_WEIGHTS = {"manual": 3, "associated": 2, "auto": 1}
ALLOCATION_TYPE_LABELS = {
    "manual": "手动分配",
    "associated": "关联资源分配",
    "auto": "自动分配",
}
MATCH_MODES = ("and", "or")
ALLOCATION_DIMENSIONS = ("cost_center", "project", "environment", "department")
SHARED_SPLIT_METHODS = ("equal", "usage", "custom")
SHARED_PRODUCT_CODES = ("cen", "sls", "waf", "eip", "cbwp", "natgw")


# ---------------------------------------------------------------------------
# 成本中心树
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CostCenter:
    """成本中心节点：层级 1–4，parent_id 为空表示根节点。"""

    id: str
    name: str
    parent_id: str | None = None
    level: int = 1
    project: str = ""
    department: str = ""
    description: str = ""
    enabled: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def validate(self) -> None:
        if not self.id.strip():
            raise DomainError("INVALID_TAG_VALUE", "成本中心 ID 不能为空")
        if not self.name.strip():
            raise DomainError("INVALID_TAG_VALUE", "成本中心名称不能为空")
        if self.level < 1 or self.level > MAX_COST_CENTER_LEVEL:
            raise DomainError(
                "INVALID_RANGE",
                f"成本中心层级必须在 1-{MAX_COST_CENTER_LEVEL} 之间，当前为 {self.level}",
            )


def compute_cost_center_level(
    items: Sequence[CostCenter],
    *,
    item_id: str,
    parent_id: str | None,
) -> int:
    """依据现有节点计算新节点的层级并校验父子关系（缺失/自引用/成环）。"""
    if parent_id is None or parent_id == "":
        return 1
    if parent_id == item_id:
        raise DomainError("INVALID_ORDER", "成本中心不能以自身作为父节点")
    by_id = {item.id: item for item in items}
    parent = by_id.get(parent_id)
    if parent is None:
        raise DomainError("INVALID_ORDER", f"父成本中心不存在: {parent_id}")
    # 防环：沿 parent_id 向上追溯，若回到当前节点则成环
    seen: set[str] = {item_id}
    cursor: CostCenter | None = parent
    while cursor is not None:
        if cursor.id in seen:
            raise DomainError("INVALID_ORDER", f"成本中心层级存在循环引用: {item_id}")
        seen.add(cursor.id)
        cursor = by_id.get(cursor.parent_id) if cursor.parent_id else None
    level = parent.level + 1
    if level > MAX_COST_CENTER_LEVEL:
        raise DomainError(
            "INVALID_RANGE",
            f"成本中心最多支持 {MAX_COST_CENTER_LEVEL} 级，当前将产生第 {level} 级",
        )
    return level


def ensure_deletable(items: Sequence[CostCenter], item_id: str) -> None:
    """存在子节点时禁止删除（顺序/层级错误）。"""
    if any(item.parent_id == item_id for item in items):
        raise DomainError("INVALID_ORDER", f"成本中心 {item_id} 存在子节点，无法删除")


# ---------------------------------------------------------------------------
# 分账规则与条件匹配
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RuleConditions:
    """规则匹配条件：账号 / 资源组 / 地域 / 标签（各组可选，至少一项非空）。"""

    account_ids: tuple[str, ...] = ()
    resource_group_ids: tuple[str, ...] = ()
    region_ids: tuple[str, ...] = ()
    tags: tuple[tuple[str, str], ...] = ()

    @classmethod
    def parse(cls, data: Mapping[str, Any] | None) -> RuleConditions:
        payload = data or {}

        def _str_tuple(key: str) -> tuple[str, ...]:
            raw = payload.get(key) or ()
            if isinstance(raw, str):
                raw = [raw]
            values: list[str] = []
            for item in raw:
                text = str(item or "").strip()
                if text and text not in values:
                    values.append(text)
            return tuple(values)

        raw_tags = payload.get("tags") or {}
        tags: list[tuple[str, str]] = []
        if isinstance(raw_tags, Mapping):
            for key, value in raw_tags.items():
                tag_key = str(key or "").strip()
                tag_value = str(value if value is not None else "").strip()
                if not tag_key:
                    continue
                if not tag_value or not is_valid_tag_value(tag_value):
                    raise DomainError(
                        "INVALID_TAG_VALUE",
                        f"规则条件标签 {tag_key} 的值 {tag_value!r} 不合法：仅允许英文枚举值",
                    )
                tags.append((tag_key, tag_value))
        elif raw_tags:
            raise DomainError("INVALID_TAG_VALUE", "规则条件 tags 必须为键值映射")
        return cls(
            account_ids=_str_tuple("account_ids"),
            resource_group_ids=_str_tuple("resource_group_ids"),
            region_ids=_str_tuple("region_ids"),
            tags=tuple(tags),
        )

    @property
    def is_empty(self) -> bool:
        return not (self.account_ids or self.resource_group_ids or self.region_ids or self.tags)

    def to_dict(self) -> dict[str, Any]:
        return {
            "account_ids": list(self.account_ids),
            "resource_group_ids": list(self.resource_group_ids),
            "region_ids": list(self.region_ids),
            "tags": {key: value for key, value in self.tags},
        }


@dataclass(frozen=True)
class AllocationRule:
    """分账规则：命中后把账单归集到目标成本中心。"""

    rule_id: str
    name: str
    cost_center_id: str
    allocation_type: str
    match_mode: str
    conditions: RuleConditions
    priority: int = 0
    enabled: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def validate(self) -> None:
        if self.allocation_type not in ALLOCATION_TYPES:
            raise DomainError(
                "INVALID_TAG_VALUE",
                f"非法分配类型 {self.allocation_type!r}，可选：{', '.join(ALLOCATION_TYPES)}",
            )
        if self.match_mode not in MATCH_MODES:
            raise DomainError(
                "INVALID_TAG_VALUE",
                f"非法匹配模式 {self.match_mode!r}，可选：{', '.join(MATCH_MODES)}",
            )
        if not self.name.strip():
            raise DomainError("INVALID_TAG_VALUE", "规则名称不能为空")
        if not self.cost_center_id.strip():
            raise DomainError("INVALID_TAG_VALUE", "规则目标成本中心不能为空")
        if self.priority < 0:
            raise DomainError("INVALID_RANGE", "规则优先级 priority 不能为负数")
        if self.conditions.is_empty:
            raise DomainError(
                "INVALID_TAG_VALUE", "分账规则至少需要一个匹配条件（账号/资源组/地域/标签）"
            )


@dataclass(frozen=True)
class AllocationContext:
    """单条账单的匹配上下文（由账单与资源快照组装）。"""

    resource_id: str | None = None
    account_id: str | None = None
    resource_group_id: str | None = None
    region_id: str | None = None
    tags: Mapping[str, str] = field(default_factory=dict)

    def matches(self, conditions: RuleConditions, mode: str) -> bool:
        checks: list[bool] = []
        if conditions.account_ids:
            checks.append(bool(self.account_id) and self.account_id in conditions.account_ids)
        if conditions.resource_group_ids:
            checks.append(
                bool(self.resource_group_id)
                and self.resource_group_id in conditions.resource_group_ids
            )
        if conditions.region_ids:
            checks.append(bool(self.region_id) and self.region_id in conditions.region_ids)
        if conditions.tags:
            checks.append(
                all(lookup_tag(self.tags, key) == value for key, value in conditions.tags)
            )
        if not checks:
            return False
        return all(checks) if mode == "and" else any(checks)


def rule_sort_key(rule: AllocationRule) -> tuple[int, int, str]:
    """排序键：类型权重 manual(3) > associated(2) > auto(1)，同类型 priority 降序。"""
    return (
        -ALLOCATION_TYPE_WEIGHTS[rule.allocation_type],
        -rule.priority,
        rule.rule_id,
    )


class AllocationRuleEvaluator:
    """规则优先级评估：手动分配 > 关联资源分配 > 自动分配。"""

    @staticmethod
    def sort_rules(rules: Sequence[AllocationRule]) -> tuple[AllocationRule, ...]:
        enabled = [rule for rule in rules if rule.enabled]
        return tuple(sorted(enabled, key=rule_sort_key))

    @staticmethod
    def select(
        rules: Sequence[AllocationRule], context: AllocationContext
    ) -> AllocationRule | None:
        for rule in AllocationRuleEvaluator.sort_rules(rules):
            if context.matches(rule.conditions, rule.match_mode):
                return rule
        return None


# ---------------------------------------------------------------------------
# 共享资源分摊（CEN / SLS / WAF / 公网带宽）
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SharedSplitTarget:
    cost_center_id: str
    name: str = ""
    usage: Decimal | None = None
    ratio: Decimal | None = None


@dataclass(frozen=True)
class SharedSplitItem:
    cost_center_id: str
    name: str
    cost: Money
    share: Share
    ratio_pct: Decimal
    usage: Decimal | None = None


@dataclass(frozen=True)
class SharedSplitResult:
    """共享资源分摊结果：分项金额之和严格等于总成本（分币守恒）。"""

    method: str
    total: Money
    ratios: tuple[tuple[str, Decimal], ...]
    items: tuple[SharedSplitItem, ...]

    @property
    def ratio_map(self) -> dict[str, str]:
        return {key: _fmt_ratio(value) for key, value in self.ratios}


def _fmt_ratio(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _normalize_custom_ratios(
    targets: Sequence[SharedSplitTarget],
    ratios: Mapping[str, object] | None,
) -> list[Decimal]:
    values: list[Decimal] = []
    for target in targets:
        raw: object = None
        if ratios is not None:
            if target.cost_center_id not in ratios:
                raise DomainError(
                    "INVALID_RANGE", f"自定义比例缺少目标 {target.cost_center_id}"
                )
            raw = ratios[target.cost_center_id]
        elif target.ratio is not None:
            raw = target.ratio
        else:
            raise DomainError("INVALID_RANGE", f"自定义比例缺少目标 {target.cost_center_id} 的比例")
        value = as_decimal(raw)
        if value < ZERO:
            raise DomainError("INVALID_RANGE", "自定义比例不能为负数")
        values.append(value)
    if ratios is not None:
        unknown = set(ratios) - {target.cost_center_id for target in targets}
        if unknown:
            raise DomainError(
                "INVALID_RANGE", f"自定义比例包含未知目标: {', '.join(sorted(unknown))}"
            )
    total = sum(values, ZERO)
    # 支持百分比（总和 100）或小数（总和 1）两种写法
    if abs(total - Decimal("100")) <= Decimal("0.01"):
        return values
    if abs(total - Decimal("1")) <= Decimal("0.0001"):
        return [value * Decimal("100") for value in values]
    raise DomainError(
        "INVALID_RANGE",
        f"自定义比例之和必须为 100% 或 1，当前为 {total.normalize()}",
    )


class SharedCostSplitter:
    """共享资源分摊：equal 均摊 / usage 按用量比例 / custom 自定义比例。"""

    @staticmethod
    def split(
        cost: object,
        method: str,
        targets: Sequence[SharedSplitTarget],
        ratios: Mapping[str, object] | None = None,
    ) -> SharedSplitResult:
        if method not in SHARED_SPLIT_METHODS:
            raise DomainError(
                "INVALID_TAG_VALUE",
                f"非法分摊方式 {method!r}，可选：{', '.join(SHARED_SPLIT_METHODS)}",
            )
        if not targets:
            raise DomainError("INVALID_RANGE", "共享资源分摊至少需要一个分摊目标")
        seen: set[str] = set()
        for target in targets:
            if not target.cost_center_id.strip():
                raise DomainError("INVALID_RANGE", "分摊目标成本中心不能为空")
            if target.cost_center_id in seen:
                raise DomainError("INVALID_RANGE", f"分摊目标重复: {target.cost_center_id}")
            seen.add(target.cost_center_id)

        total_money = Money.of(cost)
        base = quantize_cent(total_money.amount)
        if base < ZERO:
            raise DomainError("INVALID_RANGE", "共享资源成本不能为负数")
        if as_decimal(cost) < ZERO:
            raise DomainError("INVALID_RANGE", "共享资源成本不能为负数")

        if method == "equal":
            weights = [Decimal("1") for _ in targets]
        elif method == "usage":
            weights = []
            for target in targets:
                usage = as_decimal(target.usage) if target.usage is not None else ZERO
                if target.usage is None or usage < ZERO:
                    raise DomainError(
                        "INVALID_RANGE", f"目标 {target.cost_center_id} 的用量必须为非负数"
                    )
                weights.append(usage)
            if sum(weights, ZERO) <= ZERO:
                raise DomainError("INVALID_RANGE", "按用量分摊时用量总和必须大于 0")
        else:
            weights = _normalize_custom_ratios(targets, ratios)
            if sum(weights, ZERO) <= ZERO:
                raise DomainError("INVALID_RANGE", "自定义比例之和必须大于 0")

        weight_total = sum(weights, ZERO)
        total_cents = int((base * Decimal("100")).to_integral_value(rounding=ROUND_HALF_UP))
        # 先向下取整，再按余数（小数部分）从大到小确定性补齐，保证分币守恒
        raw_cents = [Decimal(total_cents) * weight / weight_total for weight in weights]
        floor_cents = [int(value.to_integral_value(rounding=ROUND_DOWN)) for value in raw_cents]
        remainder = total_cents - sum(floor_cents)
        order = sorted(
            range(len(targets)),
            key=lambda index: (raw_cents[index] - floor_cents[index], -index),
            reverse=True,
        )
        for position in order[: max(remainder, 0)]:
            floor_cents[position] += 1

        items: list[SharedSplitItem] = []
        ratio_pairs: list[tuple[str, Decimal]] = []
        for index, target in enumerate(targets):
            item_cost = Decimal(floor_cents[index]) / Decimal("100")
            ratio_pct = (weights[index] / weight_total * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            ) if weight_total > ZERO else Decimal("0")
            ratio_pairs.append((target.cost_center_id, ratio_pct))
            items.append(
                SharedSplitItem(
                    cost_center_id=target.cost_center_id,
                    name=target.name or target.cost_center_id,
                    cost=Money.of(item_cost),
                    share=Share.of(item_cost, base),
                    ratio_pct=ratio_pct,
                    usage=target.usage,
                )
            )
        return SharedSplitResult(
            method=method,
            total=Money.of(base),
            ratios=tuple(ratio_pairs),
            items=tuple(items),
        )


def is_shared_product(product_code: str) -> bool:
    """判断产品是否属于共享资源类别（CEN/SLS/WAF/公网带宽等）。"""
    return str(product_code or "").strip().lower() in SHARED_PRODUCT_CODES


@dataclass(frozen=True)
class AllocationResultRow:
    """分账执行结果行（按维度聚合后持久化，供 /allocation/result 多维查看）。"""

    period: str
    dimension: str
    key: str
    label: str
    cost: Money
    cost_center_id: str | None = None
    rule_id: str | None = None
    allocation_type: str | None = None
    matched: bool = False
    computed_at: datetime | None = None


@dataclass(frozen=True)
class SharedSplitRecord:
    """共享分摊持久化记录（ratios 存 JSON）。"""

    period: str
    resource_id: str | None
    product_code: str | None
    cost: Money
    method: str
    ratios: tuple[tuple[str, Decimal], ...]
    items: tuple[SharedSplitItem, ...]
    split_id: str | None = None
    created_at: datetime | None = None


__all__ = [
    "ALLOCATION_DIMENSIONS",
    "ALLOCATION_TYPES",
    "ALLOCATION_TYPE_LABELS",
    "ALLOCATION_TYPE_WEIGHTS",
    "MAX_COST_CENTER_LEVEL",
    "MATCH_MODES",
    "SHARED_PRODUCT_CODES",
    "SHARED_SPLIT_METHODS",
    "AllocationContext",
    "AllocationResultRow",
    "AllocationRule",
    "AllocationRuleEvaluator",
    "CostCenter",
    "RuleConditions",
    "SharedCostSplitter",
    "SharedSplitItem",
    "SharedSplitRecord",
    "SharedSplitResult",
    "SharedSplitTarget",
    "UNALLOCATED_LABEL",
    "compute_cost_center_level",
    "ensure_deletable",
    "is_shared_product",
    "rule_sort_key",
]
