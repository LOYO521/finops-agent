"""SQLite 作业台账仓储：JobRepositoryPort 的实现（短会话，出参为只读快照）。"""

from __future__ import annotations

from datetime import date

from finops.application.job_service import JobRecord, JobRepositoryPort
from finops.db.sqlite.repositories import jobs_repo
from finops.domain.enums import SyncStatus
from finops.infrastructure.persistence.sqlite.scope import session_scope


class SqliteJobRepository(JobRepositoryPort):
    """作业台账端口实现。"""

    def create(self, job_type: str, range_start: date, range_end: date) -> str:
        with session_scope() as session:
            job_id = jobs_repo.create_job(session, job_type, range_start, range_end)
            session.commit()
            return job_id

    def finish(self, job_id: str, status: SyncStatus, detail: str | None = None) -> None:
        with session_scope() as session:
            jobs_repo.finish_job(session, job_id, status, detail)
            session.commit()

    def get(self, job_id: str) -> JobRecord | None:
        with session_scope() as session:
            job = jobs_repo.get_job(session, job_id)
            if job is None:
                return None
            return JobRecord(
                job_id=job.job_id,
                job_type=job.job_type,
                status=job.status,
                range_start=job.range_start,
                range_end=job.range_end,
                detail=job.detail,
            )


__all__ = ["SqliteJobRepository"]
