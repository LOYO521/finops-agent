"""资源接口（specs/003-api-contract.md §3）：清单、闲置识别、标签新增窗口与修复。"""

from __future__ import annotations

from fastapi import APIRouter, Query

from finops.composition.container import (
    resource_service,
    resource_sync_service,
    resource_tag_service,
)
from finops.schemas.resources import (
    IdleListOut,
    NewResourcesOut,
    ResourcePageOut,
    ResourceSyncOut,
    TagRepairIn,
    TagRepairOut,
)

router = APIRouter(prefix="/resources", tags=["resources"])

_WINDOW_PATTERN = "^(today|this_week|this_month|last_month)$"


@router.get("", response_model=ResourcePageOut)
async def list_resources(
    resource_type: str | None = Query(default=None, alias="type"),
    region_id: str | None = Query(default=None, alias="region"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> ResourcePageOut:
    return resource_service().list_page(
        resource_type=resource_type, region_id=region_id, page=page, page_size=page_size
    )


@router.get("/idle", response_model=IdleListOut)
async def idle_resources(
    resource_type: str | None = Query(default=None, alias="type"),
    cpu_threshold: float = Query(default=5.0, ge=0, le=100),
    days: int = Query(default=7, ge=1, le=90),
) -> IdleListOut:
    return resource_service().idle(
        resource_type=resource_type, cpu_threshold_pct=cpu_threshold, days=days
    )


@router.get("/new", response_model=NewResourcesOut)
async def new_resources(
    window: str = Query(
        default="this_week",
        pattern=_WINDOW_PATTERN,
        description="today / this_week / this_month / last_month",
    ),
    resource_type: str | None = Query(default=None, alias="type"),
) -> NewResourcesOut:
    """命名窗口（今天/本周/本月/上月）内新增资源及其标签健康状况。"""
    return resource_tag_service().new_resources(window, resource_type)


@router.post("/sync", response_model=ResourceSyncOut)
async def sync_resources() -> ResourceSyncOut:
    """从阿里云同步 ECS 资源（自动发现地域）并逐条比对云上实际标签与标签标准。"""
    return resource_sync_service().sync_ecs()


@router.post("/tags/repair", response_model=TagRepairOut)
async def repair_resource_tags(payload: TagRepairIn) -> TagRepairOut:
    """批量修复资源标签：合并 set、移除 remove；apply_cloud=true 时同步写入云上。"""
    return resource_tag_service().repair(payload)
