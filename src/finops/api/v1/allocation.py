"""分账规则执行、多维结果与共享资源分摊接口（specs/009-tag-governance.md §4、§5、§6）。"""

from __future__ import annotations

from fastapi import APIRouter, Query

from finops.composition.container import allocation_execution_service
from finops.schemas.governance import (
    AllocationExecuteIn,
    AllocationExecuteOut,
    AllocationResultOut,
    SharedSplitIn,
    SharedSplitOut,
)
from finops.schemas.tags import PERIOD_PATTERN

router = APIRouter(prefix="/allocation", tags=["allocation"])


@router.post("/execute", response_model=AllocationExecuteOut)
async def execute_allocation(payload: AllocationExecuteIn | None = None) -> AllocationExecuteOut:
    """按规则优先级执行分账并写入四维结果（同账期幂等覆盖）。"""
    return allocation_execution_service().execute(payload.period if payload else None)


@router.get("/result", response_model=AllocationResultOut)
async def allocation_result(
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
    dimension: str | None = Query(
        default=None, description="cost_center / project / environment / department"
    ),
    group_by: str | None = Query(
        default=None,
        description="dimension 的别名（cost_center / project / environment / department）",
    ),
) -> AllocationResultOut:
    """按成本中心/项目/环境/部门查看分账结果。"""
    return allocation_execution_service().result(period, dimension or group_by)


@router.post("/shared-split", response_model=SharedSplitOut)
async def shared_split(payload: SharedSplitIn) -> SharedSplitOut:
    """共享资源分摊：equal 均摊 / usage 按用量比例 / custom 自定义比例（ratios 存 JSON）。"""
    return allocation_execution_service().shared_split(payload)
