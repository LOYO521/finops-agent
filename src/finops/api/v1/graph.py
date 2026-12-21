"""知识图谱接口（B 档）：/api/v1/graph/*。"""

from __future__ import annotations

from fastapi import APIRouter

from finops.composition.container import graph_service
from finops.schemas.graph import (
    CostCenterAllocationOut,
    GraphHealthOut,
    ResourceChainOut,
    ResourceTagsOut,
    UntaggedOut,
)

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("/health", response_model=GraphHealthOut)
async def graph_health() -> GraphHealthOut:
    return graph_service().health()


@router.get("/resources/{resource_id}/tags", response_model=ResourceTagsOut)
async def resource_tags(resource_id: str) -> ResourceTagsOut:
    return graph_service().resource_tags(resource_id)


@router.get("/allocation", response_model=CostCenterAllocationOut)
async def allocation(period: str | None = None) -> CostCenterAllocationOut:
    return graph_service().cost_center_allocation(period)


@router.get("/resources/{resource_id}/chain", response_model=ResourceChainOut)
async def resource_chain(resource_id: str) -> ResourceChainOut:
    return graph_service().resource_chain(resource_id)


@router.get("/untagged", response_model=UntaggedOut)
async def untagged(limit: int = 10) -> UntaggedOut:
    return graph_service().untagged_resources(limit)
