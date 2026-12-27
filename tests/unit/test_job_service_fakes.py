"""JobService 假仓储单测：开立、收尾与 404 文案。"""

from __future__ import annotations

from datetime import date

import pytest

from finops.application.job_service import JobRecord, JobService
from finops.core.errors import AppError
from finops.domain.enums import SyncStatus


class FakeJobRepository:
    """JobRepositoryPort 的内存实现。"""

    def __init__(self) -> None:
        self.records: dict[str, JobRecord] = {}
        self.finished: list[tuple[str, SyncStatus, str | None]] = []

    def create(self, job_type: str, range_start: date, range_end: date) -> str:
        job_id = f"job-{len(self.records) + 1}"
        self.records[job_id] = JobRecord(
            job_id=job_id,
            job_type=job_type,
            status=SyncStatus.RUNNING.value,
            range_start=range_start,
            range_end=range_end,
        )
        return job_id

    def finish(self, job_id: str, status: SyncStatus, detail: str | None = None) -> None:
        self.finished.append((job_id, status, detail))
        record = self.records[job_id]
        self.records[job_id] = JobRecord(
            job_id=record.job_id,
            job_type=record.job_type,
            status=status.value,
            range_start=record.range_start,
            range_end=record.range_end,
            detail=detail,
        )

    def get(self, job_id: str) -> JobRecord | None:
        return self.records.get(job_id)


def test_open_creates_running_job() -> None:
    service = JobService(FakeJobRepository())
    job_id = service.open("tag_recompute", date(2026, 11, 1), date(2026, 12, 1))
    record = service.describe(job_id)
    assert record.status == "running"
    assert record.job_type == "tag_recompute"
    assert record.range_start == date(2026, 11, 1)
    assert record.range_end == date(2026, 12, 1)
    assert record.detail is None


def test_close_writes_terminal_status_and_detail() -> None:
    repository = FakeJobRepository()
    service = JobService(repository)
    job_id = service.open("knowledge_reindex", date(2026, 12, 13), date(2026, 12, 13))

    service.close(job_id, SyncStatus.SUCCESS, "files=1, chunks=2")

    assert repository.finished == [(job_id, SyncStatus.SUCCESS, "files=1, chunks=2")]
    record = service.describe(job_id)
    assert record.status == "success"
    assert record.detail == "files=1, chunks=2"


def test_describe_unknown_raises_404() -> None:
    service = JobService(FakeJobRepository())
    with pytest.raises(AppError) as excinfo:
        service.describe("missing")
    assert excinfo.value.code == "JOB_NOT_FOUND"
    assert excinfo.value.http_status == 404
    assert excinfo.value.message == "作业不存在: missing"
