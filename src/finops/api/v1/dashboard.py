"""看板聚合接口（specs/003-api-contract.md §7）。"""

from __future__ import annotations

from fastapi import APIRouter, Query

from finops.composition.container import dashboard_service
from finops.schemas.dashboard import DashboardOverviewOut
from finops.schemas.tags import PERIOD_PATTERN

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview", response_model=DashboardOverviewOut)
async def overview(
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
    granularity: str = Query(default="day", pattern="^(day|week|month)$"),
    dimension: str = Query(default="product", pattern="^(cost_center|product|tag|region)$"),
    tag_key: str = Query(default="department", min_length=1, max_length=64),
    n: int = Query(default=5, ge=1, le=20),
) -> DashboardOverviewOut:
    return dashboard_service().overview(
        period,
        granularity=granularity,
        dimension=dimension,
        tag_key=tag_key,
        n=n,
    )
