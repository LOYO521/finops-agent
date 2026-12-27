"""标签与标签治理接口（specs/003-api-contract.md §4、specs/009-tag-governance.md §6）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query, Response, status

from finops.composition.container import (
    cost_center_service,
    resource_tag_service,
    tag_allocation_service,
    tag_recompute_service,
    tag_sync_service,
)
from finops.domain.shared.period import previous_month
from finops.schemas.costcenter import CostCenterOverviewOut
from finops.schemas.governance import (
    TagBindOut,
    TagCoverageOut,
    TagKeysOut,
    TagSyncIn,
    UntaggedOut,
)
from finops.schemas.resources import TagRepairIn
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
    project_key: str = Query(default="project", min_length=1, max_length=64),
    app_code_key: str = Query(default="app_code", min_length=1, max_length=64),
    env_key: str = Query(default="env", min_length=1, max_length=64),
) -> CostCenterOverviewOut:
    today = date.today()
    return cost_center_service().overview(
        period or f"{today.year:04d}-{today.month:02d}",
        day,
        cost_center_key=cost_center_key,
        app_code_key=app_code_key,
        project_key=project_key,
        env_key=env_key,
    )


@router.post("/recompute", response_model=JobAcceptedOut, status_code=status.HTTP_202_ACCEPTED)
async def recompute_allocation(payload: RecomputeIn) -> JobAcceptedOut:
    job_id = await tag_recompute_service().recompute(payload.period, payload.tag_key)
    return JobAcceptedOut(job_id=job_id)


@router.get("/keys", response_model=TagKeysOut)
async def tag_keys() -> TagKeysOut:
    """必打标签键与策略（含白名单、覆盖率阈值与资源组兜底产品）。"""
    return resource_tag_service().keys()


@router.get("/coverage", response_model=TagCoverageOut)
async def tag_coverage(
    resource_type: str | None = Query(default=None, alias="type"),
    product: str | None = Query(default=None),
    account: str | None = Query(default=None),
    account_id: str | None = Query(default=None),
) -> TagCoverageOut:
    """各必打键覆盖率（已打标资源数/总资源数，<阈值标红）。"""
    return resource_tag_service().coverage(
        resource_type=resource_type,
        product=product,
        account=account or account_id,
    )


@router.get("/untagged", response_model=UntaggedOut)
async def tag_untagged(
    resource_type: str | None = Query(default=None, alias="type"),
    product: str | None = Query(default=None),
    account: str | None = Query(default=None),
    account_id: str | None = Query(default=None),
    key: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    format: str = Query(default="json", pattern="^(json|csv)$"),
) -> UntaggedOut | Response:
    """待补标清单：支持产品/账号筛选、分页与 CSV 导出（source=resource_group 为兜底）。"""
    service = resource_tag_service()
    resolved_account = account or account_id
    if format == "csv":
        content = service.untagged_csv(
            resource_type=resource_type,
            product=product,
            account=resolved_account,
            key=key,
        )
        filename = f"untagged-{date.today().isoformat()}.csv"
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    return service.untagged(
        resource_type=resource_type,
        product=product,
        account=resolved_account,
        key=key,
        page=page,
        page_size=page_size,
    )


@router.post("/batch-bind", response_model=TagBindOut)
async def batch_bind_tags(payload: TagRepairIn) -> TagBindOut:
    """批量打标：默认仅改本地快照；仅 apply_cloud=true 才调云 TagResources。"""
    return resource_tag_service().batch_bind(payload)


@router.post("/sync", response_model=JobAcceptedOut, status_code=status.HTTP_202_ACCEPTED)
async def sync_tag_inventory(payload: TagSyncIn | None = None) -> JobAcceptedOut:
    """异步从阿里云同步存量 ECS 标签（作业 tag_sync）。"""
    job_id = await tag_sync_service().sync(payload.region_id if payload else None)
    return JobAcceptedOut(job_id=job_id)
