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
) -> DashboardOverviewOut:
    return dashboard_service().overview(period)
