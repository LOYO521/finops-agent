"""技术透视接口：Agent / LLM / RAG / Skills / OpenAPI 的真实链路与运行剖析。

契约见 specs/003-api-contract.md §9；元数据来自代码常量，不落库。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from finops.application.insight_service import InsightsService
from finops.composition.container import insights_service
from finops.schemas.insights import (
    InsightRunsOut,
    PlanPreviewIn,
    PlanPreviewOut,
    RagTraceIn,
    RagTraceOut,
)

router = APIRouter(prefix="/insights", tags=["insights"])


@router.get("/overview")
async def insights_overview() -> dict[str, Any]:
    service: InsightsService = insights_service()
    return service.overview()


@router.post("/rag-trace", response_model=RagTraceOut)
async def insights_rag_trace(payload: RagTraceIn) -> RagTraceOut:
    service: InsightsService = insights_service()
    return await service.rag_trace(payload)


@router.post("/plan-preview", response_model=PlanPreviewOut)
async def insights_plan_preview(payload: PlanPreviewIn) -> PlanPreviewOut:
    service: InsightsService = insights_service()
    return service.plan_preview(payload)


@router.get("/runs", response_model=InsightRunsOut)
async def insights_runs(limit: int = Query(default=10, ge=1, le=50)) -> InsightRunsOut:
    service: InsightsService = insights_service()
    return service.recent_runs(limit)
