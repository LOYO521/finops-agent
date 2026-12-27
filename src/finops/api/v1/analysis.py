"""Agent 分析接口（specs/003-api-contract.md §6）。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Query, status
from fastapi.responses import StreamingResponse

from finops.composition.container import analysis_run_service, analysis_service
from finops.domain.shared.money import percent
from finops.schemas.analysis import (
    AnalysisRunIn,
    AnalysisRunOut,
    DailyAnomalyOut,
    DailyAnomalyReportOut,
    RunCreatedOut,
)
from finops.schemas.tags import PERIOD_PATTERN

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post("/runs", response_model=RunCreatedOut, status_code=status.HTTP_202_ACCEPTED)
async def create_run(payload: AnalysisRunIn) -> RunCreatedOut:
    run_id = analysis_run_service().create_run(payload.question)
    return RunCreatedOut(run_id=run_id)


@router.get("/runs/{run_id}", response_model=AnalysisRunOut)
async def get_run(run_id: str) -> AnalysisRunOut:
    return analysis_run_service().get_run_detail(run_id)


def _threshold_text(value: Decimal) -> str:
    return format(value.normalize(), "f")


@router.get("/anomalies/daily", response_model=DailyAnomalyReportOut)
async def daily_anomalies(
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
    dimension: str = Query(default="product"),
    mom_threshold_pct: Decimal = Query(default=Decimal("30"), gt=0),
    sigma_threshold: Decimal = Query(default=Decimal("3"), gt=0),
) -> DailyAnomalyReportOut:
    today = date.today()
    report = analysis_service().detect_daily_anomalies(
        period or f"{today.year:04d}-{today.month:02d}",
        dimension,
        mom_threshold_pct,
        sigma_threshold,
    )
    return DailyAnomalyReportOut(
        period=report.period.label,
        dimension=report.dimension,
        mom_threshold_pct=_threshold_text(report.mom_threshold_pct),
        sigma_threshold=_threshold_text(report.sigma_threshold),
        anomalies=[
            DailyAnomalyOut(
                date=finding.date,
                key=finding.key,
                product_code=finding.product_code,
                product_name=finding.product_name,
                instance_id=finding.instance_id,
                expected=finding.expected.render(),
                actual=finding.actual.render(),
                baseline_avg=finding.baseline_avg.render(),
                prev_day_cost=finding.prev_day_cost.render(),
                delta_pct=(
                    percent(finding.delta_pct) if finding.delta_pct is not None else None
                ),
                sigma=f"{finding.sigma:.2f}",
                triggers=list(finding.triggers),
                reason=finding.reason,
            )
            for finding in report.findings
        ],
    )


@router.get("/runs/{run_id}/stream")
async def stream_run(run_id: str, after: int = Query(default=0, ge=0)) -> StreamingResponse:
    analysis_run_service().get_run_detail(run_id)  # 不存在时直接 404
    return StreamingResponse(
        analysis_run_service().stream_events(run_id, after=after),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
