"""TagRecomputeService 假端口单测：作业开立、后台执行与失败收尾。"""

from __future__ import annotations

import asyncio
from datetime import date

import pytest

from finops.application.tag_recompute_service import TagRecomputeService
from finops.core.errors import AppError
from finops.domain.enums import SyncStatus


class FakeJobService:
    """记录开立/收尾调用的作业服务替身。"""

    def __init__(self) -> None:
        self.opened: list[tuple[str, date, date]] = []
        self.closed: list[tuple[str, SyncStatus, str | None]] = []

    def open(self, job_type: str, range_start: date, range_end: date) -> str:
        self.opened.append((job_type, range_start, range_end))
        return "job-1"

    def close(self, job_id: str, status: SyncStatus, detail: str | None = None) -> None:
        self.closed.append((job_id, status, detail))


class FakeAllocationService:
    """记录调用并可注入异常的分账服务替身。"""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[str, str, bool]] = []

    def allocate(self, period: str, tag_key: str, *, persist: bool) -> None:
        self.calls.append((period, tag_key, persist))
        if self.error is not None:
            raise self.error


async def _wait_closed(jobs: FakeJobService) -> None:
    for _ in range(100):
        if jobs.closed:
            return
        await asyncio.sleep(0)
    raise AssertionError("后台任务未在预期轮次内收尾")


async def test_recompute_opens_job_with_period_bounds() -> None:
    jobs = FakeJobService()
    allocations = FakeAllocationService()
    service = TagRecomputeService(allocations, jobs)  # type: ignore[arg-type]

    job_id = await service.recompute("2026-11", "department")
    assert job_id == "job-1"
    assert jobs.opened == [("tag_recompute", date(2026, 11, 1), date(2026, 12, 1))]

    await _wait_closed(jobs)
    assert allocations.calls == [("2026-11", "department", True)]
    assert jobs.closed == [("job-1", SyncStatus.SUCCESS, None)]


async def test_recompute_invalid_period_raises_422() -> None:
    service = TagRecomputeService(  # type: ignore[arg-type]
        FakeAllocationService(), FakeJobService()
    )
    with pytest.raises(AppError) as excinfo:
        await service.recompute("2026-13", "department")
    assert excinfo.value.code == "INVALID_PERIOD"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "账期格式应为 YYYY-MM，收到 '2026-13'"


async def test_recompute_failure_records_job_detail() -> None:
    jobs = FakeJobService()
    service = TagRecomputeService(  # type: ignore[arg-type]
        FakeAllocationService(RuntimeError("boom")), jobs
    )

    await service.recompute("2026-11", "department")
    await _wait_closed(jobs)
    assert jobs.closed == [("job-1", SyncStatus.FAILED, "RuntimeError: boom")]
