"""优化规则与优化任务接口（specs/003-api-contract.md §7.2）。"""

from __future__ import annotations

from fastapi import APIRouter, Query

from finops.composition.container import optimization_service
from finops.schemas.optimization import (
    OptimizationRuleListOut,
    OptimizationScanIn,
    OptimizationScanOut,
    OptimizationTaskListOut,
    OptimizationTaskOut,
    OptimizationTaskUpdateIn,
)

router = APIRouter(prefix="/optimization", tags=["optimization"])


@router.get("/rules", response_model=OptimizationRuleListOut)
async def list_rules() -> OptimizationRuleListOut:
    return optimization_service().list_rules()


@router.post("/scan", response_model=OptimizationScanOut)
async def scan_optimization(payload: OptimizationScanIn | None = None) -> OptimizationScanOut:
    return await optimization_service().scan(payload.period if payload else None)


@router.get("/tasks", response_model=OptimizationTaskListOut)
async def list_tasks(
    status: str | None = Query(default=None),
    owner: str | None = Query(default=None),
    rule_code: str | None = Query(default=None),
    period: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> OptimizationTaskListOut:
    return optimization_service().list_tasks(
        status=status,
        owner=owner,
        rule_code=rule_code,
        period=period,
        limit=limit,
    )


@router.get("/tasks/{task_id}", response_model=OptimizationTaskOut)
async def get_task(task_id: str) -> OptimizationTaskOut:
    return optimization_service().get_task(task_id)


@router.patch("/tasks/{task_id}", response_model=OptimizationTaskOut)
async def update_task(task_id: str, payload: OptimizationTaskUpdateIn) -> OptimizationTaskOut:
    fields = payload.model_fields_set
    return optimization_service().update_task(
        task_id,
        status=payload.status,
        owner=payload.owner,
        update_owner="owner" in fields,
        ignore_reason=payload.ignore_reason,
        update_ignore_reason="ignore_reason" in fields,
    )
