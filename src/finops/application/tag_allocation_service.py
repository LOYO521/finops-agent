"""标签分账用例：归集账单成本并按需持久化分账结果。

存在启用分账规则时按 manual > associated > auto 优先级命中成本中心，
未命中规则回退 tag_key 标签分桶（保持旧契约）；无规则时行为不变。
"""

from __future__ import annotations

from collections.abc import Mapping

from finops.application.common import not_synced_409, parse_period_or_422
from finops.domain.billing.ports import BillingRepositoryPort
from finops.domain.billing.tags import apply_resource_tags
from finops.domain.resource.ports import ResourceRepositoryPort
from finops.domain.shared.errors import DomainError
from finops.domain.tagging.governance import AllocationContext
from finops.domain.tagging.ports import (
    AllocationRuleRepositoryPort,
    CostCenterRepositoryPort,
    TagAllocationRepositoryPort,
)
from finops.domain.tagging.services import CostAllocator, discover_tag_keys
from finops.schemas.tags import (
    AllocationItemOut,
    AllocationOut,
    TagKeyStatOut,
    UnallocatedItemOut,
)


class TagAllocationService:
    """分账应用服务。"""

    def __init__(
        self,
        billing_repository: BillingRepositoryPort,
        allocation_repository: TagAllocationRepositoryPort,
        resource_repository: ResourceRepositoryPort | None = None,
        rule_repository: AllocationRuleRepositoryPort | None = None,
        cost_center_repository: CostCenterRepositoryPort | None = None,
    ) -> None:
        self._billing = billing_repository
        self._allocations = allocation_repository
        self._resources = resource_repository
        self._rules = rule_repository
        self._cost_centers = cost_center_repository

    def _resource_snapshot(self) -> tuple[dict[str, dict[str, str]], dict[str, AllocationContext]]:
        if self._resources is None:
            return {}, {}
        resources = list(self._resources.iter_all())
        tags = {row.resource_id: dict(row.tags or {}) for row in resources}
        contexts = {
            row.resource_id: AllocationContext(
                resource_id=row.resource_id,
                account_id=row.account_id,
                resource_group_id=row.resource_group_id,
                region_id=row.region_id,
            )
            for row in resources
        }
        return tags, contexts

    def _labels(self) -> dict[str, str]:
        if self._cost_centers is None:
            return {}
        return {center.id: center.name for center in self._cost_centers.list_all()}

    def allocate(
        self,
        period: str,
        tag_key: str,
        mapping: Mapping[str, str] | None = None,
        *,
        persist: bool,
    ) -> AllocationOut:
        month = parse_period_or_422(period)
        records = self._billing.fetch_range(month.bounds())
        resource_tags, contexts = self._resource_snapshot()
        enriched = apply_resource_tags(records, resource_tags)
        rules = (
            tuple(self._rules.list_rules(enabled_only=True)) if self._rules is not None else ()
        )
        try:
            allocation = CostAllocator.allocate(
                month,
                tag_key,
                enriched,
                mapping,
                rules=rules,
                contexts=contexts if rules else None,
                labels=self._labels() if rules else None,
            )
        except DomainError as exc:
            raise not_synced_409(period) from exc
        if persist:
            self._allocations.replace(allocation)
        return AllocationOut(
            period=period,
            tag_key=tag_key,
            items=[
                AllocationItemOut(
                    tag_value=item.tag_value,
                    business_unit=item.business_unit,
                    cost=item.cost.render(),
                    share=item.share.render(),
                )
                for item in allocation.items
            ],
            unallocated_cost=allocation.unallocated.render(),
            total=allocation.total.render(),
            available_keys=[
                TagKeyStatOut(
                    tag_key=stat.tag_key,
                    covered_cost=stat.covered_cost.render(),
                    coverage=stat.coverage.render(),
                    value_count=stat.value_count,
                )
                for stat in discover_tag_keys(enriched)
            ],
            unallocated_items=[
                UnallocatedItemOut(
                    product_code=item.product_code,
                    product_name=item.product_name,
                    product_category=item.product_category,
                    instance_id=item.instance_id,
                    cost=item.cost.render(),
                    share=item.share.render(),
                    in_snapshot=bool(
                        item.instance_id and item.instance_id in resource_tags
                    ),
                )
                for item in allocation.unallocated_items
            ],
        )
