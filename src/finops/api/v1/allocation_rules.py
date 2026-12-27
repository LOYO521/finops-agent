"""分账规则接口（specs/009-tag-governance.md §4、§6）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, status

from finops.composition.container import allocation_rule_service
from finops.schemas.governance import (
    AllocationRuleDeleteOut,
    AllocationRuleIn,
    AllocationRuleListOut,
    AllocationRuleOut,
)

router = APIRouter(prefix="/allocation-rules", tags=["allocation-rules"])


@router.get("", response_model=AllocationRuleListOut)
async def list_allocation_rules(
    enabled: bool | None = Query(default=None),
    cost_center_id: str | None = Query(default=None),
) -> AllocationRuleListOut:
    """规则列表（按优先级：manual > associated > auto，同类型 priority 降序）。"""
    return allocation_rule_service().list(enabled=enabled, cost_center_id=cost_center_id)


@router.post("", response_model=AllocationRuleOut, status_code=status.HTTP_201_CREATED)
async def create_allocation_rule(payload: AllocationRuleIn) -> AllocationRuleOut:
    """创建分账规则（AND/OR 条件：账号 + 资源组 + 地域 + 标签）。"""
    return allocation_rule_service().create(payload)


@router.get("/{rule_id}", response_model=AllocationRuleOut)
async def get_allocation_rule(rule_id: str) -> AllocationRuleOut:
    return allocation_rule_service().get(rule_id)


@router.put("/{rule_id}", response_model=AllocationRuleOut)
async def update_allocation_rule(rule_id: str, payload: AllocationRuleIn) -> AllocationRuleOut:
    return allocation_rule_service().update(rule_id, payload)


@router.delete("/{rule_id}", response_model=AllocationRuleDeleteOut)
async def delete_allocation_rule(rule_id: str) -> AllocationRuleDeleteOut:
    return allocation_rule_service().delete(rule_id)
