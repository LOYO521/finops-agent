"""作业台账用例：异步任务的开立、收尾与查询（进度经 /jobs/{job_id} 回看）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from finops.core.errors import AppError
from finops.domain.enums import SyncStatus


@dataclass(frozen=True)
class JobRecord:
    """作业只读快照（出参不携带 ORM 会话状态）。"""

    job_id: str
    job_type: str
    status: str
    range_start: date
    range_end: date
    detail: str | None = None


class JobRepositoryPort(Protocol):
    """作业台账端口：由基础设施实现持久化。"""

    def create(self, job_type: str, range_start: date, range_end: date) -> str: ...

    def finish(self, job_id: str, status: SyncStatus, detail: str | None = None) -> None: ...

    def get(self, job_id: str) -> JobRecord | None: ...


class JobService:
    """作业应用服务。"""

    def __init__(self, repository: JobRepositoryPort) -> None:
        self._repository = repository

    def open(self, job_type: str, range_start: date, range_end: date) -> str:
        """开立作业并返回 job_id。"""
        return self._repository.create(job_type, range_start, range_end)

    def close(self, job_id: str, status: SyncStatus, detail: str | None = None) -> None:
        """收尾作业（写入终态与明细）。"""
        self._repository.finish(job_id, status, detail)

    def describe(self, job_id: str) -> JobRecord:
        """查询作业详情；不存在时 404（文案与旧实现一致）。"""
        record = self._repository.get(job_id)
        if record is None:
            raise AppError("JOB_NOT_FOUND", f"作业不存在: {job_id}", 404)
        return record


__all__ = ["JobRecord", "JobRepositoryPort", "JobService"]
