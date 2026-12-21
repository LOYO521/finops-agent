"""标签分账上下文领域模型。"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money, Share
from finops.domain.shared.period import Period


@dataclass(frozen=True)
class TagBucket:
    """单个标签值的成本归集结果。"""

    tag_value: str
    business_unit: str
    cost: Money
    share: Share


@dataclass(frozen=True)
class UnallocatedItem:
    """未分配成本拆解条目：按 (产品, 实例) 聚合。"""

    product_code: str
    product_name: str
    product_category: str
    instance_id: str | None
    cost: Money
    share: Share


@dataclass(frozen=True)
class TagKeyStat:
    """账单标签键动态发现统计。"""

    tag_key: str
    covered_cost: Money
    coverage: Share
    value_count: int


@dataclass(frozen=True)
class Allocation:
    """账期分账结果。

    不变式：各桶成本之和必须等于总成本（由 CostAllocator 保证）。
    """

    period: Period
    tag_key: str
    items: tuple[TagBucket, ...]
    unallocated: Money
    total: Money
    unallocated_items: tuple[UnallocatedItem, ...] = ()

    def __post_init__(self) -> None:
        parts = Money.zero()
        for item in self.items:
            parts = parts + item.cost
        if parts.amount != self.total.amount:
            raise DomainError("ALLOCATION_INVARIANT", "各标签桶成本之和必须等于总成本")

    def cost_by_tag(self) -> dict[str, Decimal]:
        """持久化视图：标签值 → 成本。"""
        return {item.tag_value: item.cost.amount for item in self.items}
