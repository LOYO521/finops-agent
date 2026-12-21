"""标签分账接口（specs/003-api-contract.md §4）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query, status

from finops.composition.container import (
    cost_center_service,
    tag_allocation_service,
    tag_recompute_service,
)
from finops.domain.shared.period import previous_month
from finops.schemas.costcenter import CostCenterOverviewOut
from finops.schemas.tags import PERIOD_PATTERN, AllocationOut, JobAcceptedOut, RecomputeIn

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("/allocation", response_model=AllocationOut)
async def tag_allocation(
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
    tag_key: str = Query(default="department", min_length=1, max_length=64),
) -> AllocationOut:
    return tag_allocation_service().allocate(period or previous_month(), tag_key, persist=True)


@router.get("/cost-centers", response_model=CostCenterOverviewOut)
async def cost_center_overview(
    period: str | None = Query(
        default=None, pattern=PERIOD_PATTERN, description="账期 YYYY-MM，默认当月"
    ),
    day: date | None = Query(default=None, description="统计当天消费的日期，默认今天"),
    cost_center_key: str = Query(default="cost_center", min_length=1, max_length=64),
    app_code_key: str = Query(default="app_code", min_length=1, max_length=64),
) -> CostCenterOverviewOut:
    today = date.today()
    return cost_center_service().overview(
        period or f"{today.year:04d}-{today.month:02d}", day, cost_center_key, app_code_key
    )


@router.post("/recompute", response_model=JobAcceptedOut, status_code=status.HTTP_202_ACCEPTED)
async def recompute_allocation(payload: RecomputeIn) -> JobAcceptedOut:
    job_id = await tag_recompute_service().recompute(payload.period, payload.tag_key)
    return JobAcceptedOut(job_id=job_id)
