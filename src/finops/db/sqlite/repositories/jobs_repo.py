"""作业审计仓储：异步重算/重建任务的 job 记录。"""

from __future__ import annotations

from datetime import date
from uuid import uuid4

from sqlalchemy.orm import Session

from finops.db.sqlite.models import SyncJob
from finops.domain.enums import SyncStatus


def create_job(session: Session, job_type: str, range_start: date, range_end: date) -> str:
    job_id = uuid4().hex
    session.add(
        SyncJob(
            job_id=job_id,
            job_type=job_type,
            range_start=range_start,
            range_end=range_end,
            status=SyncStatus.RUNNING.value,
        )
    )
    return job_id


def finish_job(
    session: Session, job_id: str, status: SyncStatus, detail: str | None = None
) -> None:
    job = session.get(SyncJob, job_id)
    if job is None:
        return
    job.status = status.value
    job.detail = detail


def get_job(session: Session, job_id: str) -> SyncJob | None:
    return session.get(SyncJob, job_id)
