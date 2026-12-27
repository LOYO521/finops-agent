"""分账规则用例：CRUD + 校验 + 优先级排序（手动 > 关联资源 > 自动）。"""

from __future__ import annotations

import uuid
from datetime import datetime

from finops.core.errors import AppError
from finops.domain.shared.errors import DomainError
from finops.domain.tagging.governance import (
    AllocationRule,
    RuleConditions,
    rule_sort_key,
)
from finops.domain.tagging.ports import (
    AllocationRuleRepositoryPort,
    CostCenterRepositoryPort,
)
from finops.schemas.governance import (
    AllocationRuleDeleteOut,
    AllocationRuleIn,
    AllocationRuleListOut,
    AllocationRuleOut,
    RuleConditionsOut,
)


def _to_out(rule: AllocationRule) -> AllocationRuleOut:
    conditions = rule.conditions.to_dict()
    return AllocationRuleOut(
        rule_id=rule.rule_id,
        name=rule.name,
        cost_center_id=rule.cost_center_id,
        allocation_type=rule.allocation_type,
        match_mode=rule.match_mode,
        conditions=RuleConditionsOut(
            account_ids=list(conditions["account_ids"]),
            resource_group_ids=list(conditions["resource_group_ids"]),
            region_ids=list(conditions["region_ids"]),
            tags=dict(conditions["tags"]),
        ),
        priority=rule.priority,
        enabled=rule.enabled,
        created_at=rule.created_at,
        updated_at=rule.updated_at,
    )


class AllocationRuleService:
    """分账规则应用服务。"""

    def __init__(
        self,
        rule_repository: AllocationRuleRepositoryPort,
        cost_center_repository: CostCenterRepositoryPort,
    ) -> None:
        self._rules = rule_repository
        self._cost_centers = cost_center_repository

    def list(
        self,
        *,
        enabled: bool | None = None,
        cost_center_id: str | None = None,
    ) -> AllocationRuleListOut:
        rules = list(self._rules.list_rules())
        filtered = [
            rule
            for rule in rules
            if (enabled is None or rule.enabled == enabled)
            and (not cost_center_id or rule.cost_center_id == cost_center_id)
        ]
        filtered.sort(key=rule_sort_key)
        return AllocationRuleListOut(
            items=[_to_out(rule) for rule in filtered], total=len(filtered)
        )

    def get(self, rule_id: str) -> AllocationRuleOut:
        rule = self._rules.get(rule_id)
        if rule is None:
            raise AppError("NOT_FOUND", f"分账规则不存在: {rule_id}", 404)
        return _to_out(rule)

    def _build(
        self,
        payload: AllocationRuleIn,
        *,
        rule_id: str,
        created_at: datetime | None = None,
    ) -> AllocationRule:
        if not payload.cost_center_id.strip():
            raise AppError("INVALID_TAG_VALUE", "规则目标成本中心不能为空", 422)
        if self._cost_centers.get(payload.cost_center_id.strip()) is None:
            raise AppError(
                "NOT_FOUND", f"目标成本中心不存在: {payload.cost_center_id}", 404
            )
        try:
            conditions = RuleConditions.parse(payload.conditions.model_dump())
            rule = AllocationRule(
                rule_id=rule_id,
                name=payload.name.strip(),
                cost_center_id=payload.cost_center_id.strip(),
                allocation_type=payload.allocation_type.strip(),
                match_mode=payload.match_mode.strip(),
                conditions=conditions,
                priority=payload.priority,
                enabled=payload.enabled,
                created_at=created_at,
            )
            rule.validate()
        except DomainError as exc:
            raise AppError(exc.code, exc.message, 422) from exc
        return rule

    def create(self, payload: AllocationRuleIn) -> AllocationRuleOut:
        rule = self._build(payload, rule_id=str(uuid.uuid4()))
        return _to_out(self._rules.save(rule))

    def update(self, rule_id: str, payload: AllocationRuleIn) -> AllocationRuleOut:
        existing = self._rules.get(rule_id)
        if existing is None:
            raise AppError("NOT_FOUND", f"分账规则不存在: {rule_id}", 404)
        rule = self._build(payload, rule_id=rule_id, created_at=existing.created_at)
        return _to_out(self._rules.save(rule))

    def delete(self, rule_id: str) -> AllocationRuleDeleteOut:
        if self._rules.get(rule_id) is None:
            raise AppError("NOT_FOUND", f"分账规则不存在: {rule_id}", 404)
        self._rules.delete(rule_id)
        return AllocationRuleDeleteOut(rule_id=rule_id, deleted=True)


__all__ = ["AllocationRuleService"]
