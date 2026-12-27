"""标签分账领域服务：按标签键归集账期成本，纯计算、零 IO。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal

from finops.domain.billing.model import BillRecord
from finops.domain.billing.product_categories import product_category
from finops.domain.billing.product_names import product_display_name
from finops.domain.enums import UNALLOCATED
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import ZERO, Money, Share, quantize_cent
from finops.domain.shared.period import Period
from finops.domain.shared.tags import is_system_tag_key, lookup_tag, normalize_tag_key
from finops.domain.tagging.governance import (
    AllocationContext,
    AllocationRule,
    AllocationRuleEvaluator,
)
from finops.domain.tagging.model import Allocation, TagBucket, TagKeyStat, UnallocatedItem

UNALLOCATED_LABEL = "未分配"


class CostAllocator:
    """成本归集：同一标签键的账单金额汇入桶，未打标金额进入 UNALLOCATED 桶。"""

    @staticmethod
    def allocate(
        period: Period,
        tag_key: str,
        records: Sequence[BillRecord],
        mapping: Mapping[str, str] | None = None,
        *,
        rules: Sequence[AllocationRule] = (),
        contexts: Mapping[str, AllocationContext] | None = None,
        labels: Mapping[str, str] | None = None,
    ) -> Allocation:
        if not records:
            raise DomainError("BILL_NOT_SYNCED", "该账期尚未同步账单，请先执行 make sync")
        sorted_rules = AllocationRuleEvaluator.sort_rules(rules) if rules else ()
        buckets: dict[str, Decimal] = {}
        unallocated_totals: dict[tuple[str, str], Decimal] = {}
        instance_by_key: dict[tuple[str, str], str | None] = {}
        names: dict[str, str] = {}
        for record in records:
            tag_value: str | None = None
            if sorted_rules:
                snapshot = (
                    contexts.get(record.instance_id)
                    if (contexts and record.instance_id)
                    else None
                )
                context = AllocationContext(
                    resource_id=record.instance_id,
                    account_id=snapshot.account_id if snapshot else None,
                    resource_group_id=snapshot.resource_group_id if snapshot else None,
                    region_id=snapshot.region_id if snapshot else None,
                    tags=dict(record.tags or {}),
                )
                matched = AllocationRuleEvaluator.select(sorted_rules, context)
                if matched is not None:
                    tag_value = matched.cost_center_id
            if tag_value is None:
                tag_value = lookup_tag(record.tags, tag_key) or UNALLOCATED
            buckets[tag_value] = buckets.get(tag_value, ZERO) + record.cost
            if record.product_name and record.product_code not in names:
                names[record.product_code] = record.product_name
            if tag_value == UNALLOCATED:
                key = (record.product_code, record.instance_id or "")
                unallocated_totals[key] = unallocated_totals.get(key, ZERO) + record.cost
                instance_by_key.setdefault(key, record.instance_id)
        total_amount = sum(buckets.values(), ZERO)
        business_units = mapping or {}
        label_map = labels or {}
        items = tuple(
            TagBucket(
                tag_value=tag_value,
                business_unit=(
                    UNALLOCATED_LABEL
                    if tag_value == UNALLOCATED
                    else business_units.get(tag_value, label_map.get(tag_value, tag_value))
                ),
                cost=Money.of(cost),
                share=Share.of(cost, total_amount),
            )
            for tag_value, cost in sorted(
                buckets.items(), key=lambda pair: pair[1], reverse=True
            )
        )
        unallocated_items = tuple(
            UnallocatedItem(
                product_code=product_code,
                product_name=product_display_name(product_code, names.get(product_code)),
                product_category=product_category(product_code, names.get(product_code)),
                instance_id=instance_by_key[(product_code, instance_ref)],
                cost=Money.of(cost),
                share=Share.of(cost, total_amount),
            )
            for (product_code, instance_ref), cost in sorted(
                unallocated_totals.items(),
                key=lambda pair: (-pair[1], pair[0][0], pair[0][1]),
            )
            # 零金额（含不足一分钱的极小金额）不进拆解表，避免治理列表被噪音淹没
            if quantize_cent(cost) != ZERO
        )
        return Allocation(
            period=period,
            tag_key=tag_key,
            items=items,
            unallocated=Money.of(buckets.get(UNALLOCATED, ZERO)),
            total=Money.of(total_amount),
            unallocated_items=unallocated_items,
        )


def discover_tag_keys(records: Sequence[BillRecord]) -> tuple[TagKeyStat, ...]:
    """发现账单（含兜底后标签）中实际出现的分账标签键，按覆盖金额降序。

    - 过滤 acs: 系统标签；
    - 大小写/分隔符归一化合并（CostCenter 与 cost_center 视为同一维度，
      展示键取出现次数最多的原始写法）；
    - 覆盖率 = 携带该标签的账单成本 / 账期总成本。
    """
    if not records:
        return ()
    total_amount = sum((record.cost for record in records), ZERO)
    groups: dict[str, list[str]] = {}
    for record in records:
        for key in (record.tags or {}):
            if is_system_tag_key(key):
                continue
            normalized = normalize_tag_key(key)
            if normalized:
                groups.setdefault(normalized, []).append(key)
    stats: list[TagKeyStat] = []
    for spellings in groups.values():
        counts: dict[str, int] = {}
        for spelling in spellings:
            counts[spelling] = counts.get(spelling, 0) + 1
        representative = max(dict.fromkeys(spellings), key=lambda key: counts[key])
        covered = ZERO
        values: set[str] = set()
        for record in records:
            value = lookup_tag(record.tags, representative)
            if value is None:
                continue
            covered += record.cost
            values.add(value)
        if not values:
            continue
        stats.append(
            TagKeyStat(
                tag_key=representative,
                covered_cost=Money.of(covered),
                coverage=Share.of(covered, total_amount),
                value_count=len(values),
            )
        )
    stats.sort(key=lambda item: (-item.covered_cost.amount, normalize_tag_key(item.tag_key)))
    return tuple(stats)
