"""账单接口（specs/003-api-contract.md §2）。"""

from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Query

from finops.composition.container import billing_service
from finops.domain.shared.period import previous_month
from finops.schemas.bills import BillSummaryOut, BillTrendOut, TopInstancesOut
from finops.schemas.tags import PERIOD_PATTERN

router = APIRouter(prefix="/bills", tags=["bills"])


@router.get("/summary", response_model=BillSummaryOut)
async def bill_summary(
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN, description="账期 YYYY-MM"),
) -> BillSummaryOut:
    return billing_service().summary(period or previous_month())


@router.get("/trend", response_model=BillTrendOut)
async def bill_trend(
    start: date = Query(description="起始日期（含）"),
    end: date = Query(description="结束日期（含）"),
) -> BillTrendOut:
    return billing_service().trend(start, end)


@router.get("/top-instances", response_model=TopInstancesOut)
async def bill_top_instances(
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
    n: int = Query(default=10, ge=1, le=100),
    order: Literal["asc", "desc"] = "desc",
) -> TopInstancesOut:
    return billing_service().top_instances(period or previous_month(), n=n, order=order)
