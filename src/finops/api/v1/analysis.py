"""Agent 分析接口（specs/003-api-contract.md §6）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, status
from fastapi.responses import StreamingResponse

from finops.composition.container import analysis_run_service
from finops.schemas.analysis import AnalysisRunIn, AnalysisRunOut, RunCreatedOut

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post("/runs", response_model=RunCreatedOut, status_code=status.HTTP_202_ACCEPTED)
async def create_run(payload: AnalysisRunIn) -> RunCreatedOut:
    run_id = analysis_run_service().create_run(payload.question)
    return RunCreatedOut(run_id=run_id)


@router.get("/runs/{run_id}", response_model=AnalysisRunOut)
async def get_run(run_id: str) -> AnalysisRunOut:
    return analysis_run_service().get_run_detail(run_id)


@router.get("/runs/{run_id}/stream")
async def stream_run(run_id: str, after: int = Query(default=0, ge=0)) -> StreamingResponse:
    analysis_run_service().get_run_detail(run_id)  # 不存在时直接 404
    return StreamingResponse(
        analysis_run_service().stream_events(run_id, after=after),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
