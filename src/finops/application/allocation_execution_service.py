"""分账规则执行、多维结果查看与共享资源分摊用例。

- 规则命中由 domain/tagging/governance（AllocationRuleEvaluator）决定优先级；
- 未命中规则回退资源/账单标签 CostCenter，仍缺失归入 __UNALLOCATED__；
- 执行结果按 cost_center / project / environment / department 四维落库（先删后插幂等）；
- 共享资源分摊由 SharedCostSplitter 计算（分币守恒），ratios 存 JSON。
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from finops.application.common import not_synced_409, parse_period_or_422
from finops.core.errors import AppError
from finops.domain.billing.ports import BillingRepositoryPort
from finops.domain.billing.tags import apply_resource_tags
from finops.domain.enums import UNALLOCATED
from finops.domain.resource.ports import ResourceRepositoryPort
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import ZERO, Money, Share, as_decimal
from finops.domain.shared.period import Period
from finops.domain.shared.tags import lookup_tag
from finops.domain.tagging.governance import (
    ALLOCATION_DIMENSIONS,
    UNALLOCATED_LABEL,
    AllocationContext,
    AllocationResultRow,
    AllocationRule,
    AllocationRuleEvaluator,
    CostCenter,
    SharedCostSplitter,
    SharedSplitRecord,
    SharedSplitTarget,
)
from finops.domain.tagging.ports import (
    AllocationResultRepositoryPort,
    AllocationRuleRepositoryPort,
    CostCenterRepositoryPort,
    SharedSplitRepositoryPort,
)
from finops.schemas.governance import (
    AllocationExecuteItemOut,
    AllocationExecuteOut,
    AllocationResultItemOut,
    AllocationResultOut,
    SharedSplitIn,
    SharedSplitItemOut,
    SharedSplitOut,
)


def _current_period_text() -> str:
    today = date.today()
    return f"{today.year:04d}-{today.month:02d}"


def _period_or_default(period: str | None) -> Period:
    return parse_period_or_422(period or _current_period_text())


def _dimension_entry(
    dimension: str,
    cost_center_id: str,
    center: CostCenter | None,
    tags: dict[str, str],
) -> tuple[str, str]:
    """返回 (维度键, 展示名)。"""
    if dimension == "cost_center":
        if cost_center_id == UNALLOCATED:
            return UNALLOCATED, UNALLOCATED_LABEL
        if center is not None:
            return center.id, center.name
        return cost_center_id, cost_center_id
    if dimension == "project":
        value = (center.project.strip() if center and center.project else "") or (
            lookup_tag(tags, "project") or ""
        )
    elif dimension == "environment":
        value = lookup_tag(tags, "Environment") or ""
    else:  # department
        value = (center.department.strip() if center and center.department else "") or (
            lookup_tag(tags, "department") or ""
        )
    cleaned = value.strip()
    if not cleaned:
        return UNALLOCATED_LABEL, UNALLOCATED_LABEL
    return cleaned, cleaned


class AllocationExecutionService:
    """分账规则执行与共享分摊应用服务。"""

    def __init__(
        self,
        billing_repository: BillingRepositoryPort,
        resource_repository: ResourceRepositoryPort,
        cost_center_repository: CostCenterRepositoryPort,
        rule_repository: AllocationRuleRepositoryPort,
        result_repository: AllocationResultRepositoryPort,
        shared_split_repository: SharedSplitRepositoryPort,
    ) -> None:
        self._billing = billing_repository
        self._resources = resource_repository
        self._cost_centers = cost_center_repository
        self._rules = rule_repository
        self._results = result_repository
        self._splits = shared_split_repository

    def execute(self, period_text: str | None = None) -> AllocationExecuteOut:
        """按规则优先级执行分账并写入四维结果（同账期先删后插幂等）。"""
        month = _period_or_default(period_text)
        period = month.label
        bills = self._billing.fetch_range(month.bounds())
        if not bills:
            raise not_synced_409(period)
        resources = list(self._resources.iter_all())
        resource_tags = {row.resource_id: dict(row.tags or {}) for row in resources}
        snapshots = {row.resource_id: row for row in resources}
        enriched = apply_resource_tags(bills, resource_tags)
        centers = {center.id: center for center in self._cost_centers.list_all()}
        rules = AllocationRuleEvaluator.sort_rules(self._rules.list_rules(enabled_only=True))
        rule_rank = {rule.rule_id: index for index, rule in enumerate(rules)}

        bucket_costs: dict[str, Decimal] = {}
        bucket_rule: dict[str, tuple[int, AllocationRule]] = {}
        dimension_totals: dict[str, dict[str, Decimal]] = {
            dim: {} for dim in ALLOCATION_DIMENSIONS
        }
        dimension_labels: dict[str, dict[str, str]] = {
            dim: {} for dim in ALLOCATION_DIMENSIONS
        }
        total_amount = ZERO

        for record in enriched:
            snapshot = snapshots.get(record.instance_id) if record.instance_id else None
            context = AllocationContext(
                resource_id=record.instance_id,
                account_id=snapshot.account_id if snapshot else None,
                resource_group_id=snapshot.resource_group_id if snapshot else None,
                region_id=snapshot.region_id if snapshot else None,
                tags=dict(record.tags or {}),
            )
            matched = AllocationRuleEvaluator.select(rules, context) if rules else None
            if matched is not None:
                cost_center_id = matched.cost_center_id
                rank = rule_rank.get(matched.rule_id, len(rules))
                current = bucket_rule.get(cost_center_id)
                if current is None or rank < current[0]:
                    bucket_rule[cost_center_id] = (rank, matched)
            else:
                tag_center = lookup_tag(record.tags, "CostCenter")
                cost_center_id = tag_center if tag_center else UNALLOCATED
            cost = record.cost
            bucket_costs[cost_center_id] = bucket_costs.get(cost_center_id, ZERO) + cost
            total_amount += cost
            center = centers.get(cost_center_id)
            for dimension in ALLOCATION_DIMENSIONS:
                key, label = _dimension_entry(
                    dimension, cost_center_id, center, dict(record.tags or {})
                )
                dimension_totals[dimension][key] = (
                    dimension_totals[dimension].get(key, ZERO) + cost
                )
                dimension_labels[dimension].setdefault(key, label)

        items = [
            AllocationExecuteItemOut(
                cost_center_id=cost_center_id,
                cost=Money.of(cost).render(),
                share=Share.of(cost, total_amount).render(),
                rule_id=bucket_rule[cost_center_id][1].rule_id
                if cost_center_id in bucket_rule
                else None,
                allocation_type=bucket_rule[cost_center_id][1].allocation_type
                if cost_center_id in bucket_rule
                else None,
                matched=cost_center_id in bucket_rule,
            )
            for cost_center_id, cost in sorted(
                bucket_costs.items(), key=lambda pair: (-pair[1], pair[0])
            )
        ]
        unallocated_amount = bucket_costs.get(UNALLOCATED, ZERO)
        allocated_amount = total_amount - unallocated_amount

        computed_at = datetime.now(UTC)
        rows: list[AllocationResultRow] = []
        for dimension in ALLOCATION_DIMENSIONS:
            for key, cost in sorted(
                dimension_totals[dimension].items(), key=lambda pair: (-pair[1], pair[0])
            ):
                rule_meta = bucket_rule.get(key) if dimension == "cost_center" else None
                rows.append(
                    AllocationResultRow(
                        period=period,
                        dimension=dimension,
                        key=key,
                        label=dimension_labels[dimension].get(key, key),
                        cost=Money.of(cost),
                        cost_center_id=key if dimension == "cost_center" else None,
                        rule_id=rule_meta[1].rule_id if rule_meta else None,
                        allocation_type=rule_meta[1].allocation_type if rule_meta else None,
                        matched=rule_meta is not None,
                        computed_at=computed_at,
                    )
                )
        self._results.replace_period(period, rows)
        return AllocationExecuteOut(
            period=period,
            total=Money.of(total_amount).render(),
            allocated=Money.of(allocated_amount).render(),
            unallocated=Money.of(unallocated_amount).render(),
            items=items,
            executed=True,
        )

    def result(
        self, period_text: str | None = None, dimension: str | None = None
    ) -> AllocationResultOut:
        """查询某账期指定维度的分账结果；未执行过返回 executed=false。"""
        selected = (dimension or "cost_center").strip().lower()
        if selected not in ALLOCATION_DIMENSIONS:
            allowed = ", ".join(ALLOCATION_DIMENSIONS)
            raise AppError(
                "INVALID_TAG_VALUE",
                f"非法分账维度 {dimension!r}，可选：{allowed}",
                422,
            )
        month = _period_or_default(period_text)
        rows = list(self._results.list_period(month.label, selected))
        if not rows:
            return AllocationResultOut(
                period=month.label,
                dimension=selected,
                total=Money.zero().render(),
                items=[],
                executed=False,
            )
        total = sum((row.cost.amount for row in rows), ZERO)
        return AllocationResultOut(
            period=month.label,
            dimension=selected,
            total=Money.of(total).render(),
            items=[
                AllocationResultItemOut(
                    key=row.key,
                    label=row.label or row.key,
                    cost=row.cost.render(),
                    share=Share.of(row.cost.amount, total).render(),
                )
                for row in rows
            ],
            executed=True,
        )

    def shared_split(self, payload: SharedSplitIn) -> SharedSplitOut:
        """共享资源分摊：equal / usage / custom（ratios 存 JSON）。"""
        month = _period_or_default(payload.period)
        centers = {center.id: center for center in self._cost_centers.list_all()}
        targets: list[SharedSplitTarget] = []
        for target in payload.targets:
            center = centers.get(target.cost_center_id)
            name = target.name or (center.name if center else target.cost_center_id)
            targets.append(
                SharedSplitTarget(
                    cost_center_id=target.cost_center_id,
                    name=name,
                    usage=None if target.usage is None else as_decimal(target.usage),
                    ratio=None if target.ratio is None else as_decimal(target.ratio),
                )
            )
        ratios: dict[str, object] | None = None
        if payload.ratios is not None:
            ratios = {key: as_decimal(value) for key, value in payload.ratios.items()}
        try:
            result = SharedCostSplitter.split(
                cost=as_decimal(payload.cost),
                method=payload.method.strip(),
                targets=targets,
                ratios=ratios,
            )
        except DomainError as exc:
            raise AppError(exc.code, exc.message, 422) from exc
        record = SharedSplitRecord(
            period=month.label,
            resource_id=payload.resource_id,
            product_code=payload.product_code,
            cost=result.total,
            method=result.method,
            ratios=result.ratios,
            items=result.items,
            split_id=str(uuid.uuid4()),
            created_at=datetime.now(UTC),
        )
        saved = self._splits.save(record)
        return SharedSplitOut(
            split_id=saved.split_id or record.split_id or "",
            period=saved.period,
            resource_id=saved.resource_id,
            product_code=saved.product_code,
            cost=saved.cost.render(),
            method=saved.method,
            ratios=result.ratio_map,
            items=[
                SharedSplitItemOut(
                    cost_center_id=item.cost_center_id,
                    name=item.name,
                    cost=item.cost.render(),
                    share=item.share.render(),
                    ratio=str(item.ratio_pct),
                    usage=None if item.usage is None else str(item.usage),
                )
                for item in saved.items
            ],
            total=saved.cost.render(),
        )


__all__ = ["AllocationExecutionService"]
