"""成本中心树接口（specs/009-tag-governance.md §3、§6）。"""

from __future__ import annotations

from fastapi import APIRouter, status

from finops.composition.container import cost_center_tree_service
from finops.schemas.governance import (
    CostCenterCreateIn,
    CostCenterDeleteOut,
    CostCenterListOut,
    CostCenterOut,
    CostCenterUpdateIn,
)

router = APIRouter(prefix="/cost-centers", tags=["cost-centers"])


@router.get("", response_model=CostCenterListOut)
async def list_cost_centers() -> CostCenterListOut:
    """全部成本中心（含层级树 tree）。"""
    return cost_center_tree_service().list()


@router.post("", response_model=CostCenterOut, status_code=status.HTTP_201_CREATED)
async def create_cost_center(payload: CostCenterCreateIn) -> CostCenterOut:
    """新增成本中心（层级 ≤4；父节点不存在/成环 422 INVALID_ORDER）。"""
    return cost_center_tree_service().create(payload)


@router.get("/{cost_center_id}", response_model=CostCenterOut)
async def get_cost_center(cost_center_id: str) -> CostCenterOut:
    return cost_center_tree_service().get(cost_center_id)


@router.put("/{cost_center_id}", response_model=CostCenterOut)
async def update_cost_center(cost_center_id: str, payload: CostCenterUpdateIn) -> CostCenterOut:
    """更新成本中心（id 不可改；变更父节点时同步下推子树层级）。"""
    return cost_center_tree_service().update(cost_center_id, payload)


@router.delete("/{cost_center_id}", response_model=CostCenterDeleteOut)
async def delete_cost_center(cost_center_id: str) -> CostCenterDeleteOut:
    """删除成本中心（存在子节点 422 INVALID_ORDER）。"""
    return cost_center_tree_service().delete(cost_center_id)
