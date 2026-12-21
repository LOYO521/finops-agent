"""异步作业状态接口（分账重算 / 知识库重建）。"""

from __future__ import annotations

from fastapi import APIRouter

from finops.composition.container import job_service

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}")
async def get_job(job_id: str) -> dict[str, object]:
    record = job_service().describe(job_id)
    return {
        "job_id": record.job_id,
        "job_type": record.job_type,
        "status": record.status,
        "range_start": record.range_start.isoformat(),
        "range_end": record.range_end.isoformat(),
        "detail": record.detail,
    }
