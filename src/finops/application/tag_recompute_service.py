"""标签分账重算编排：作业台账 + 后台任务（进度经 /jobs/{job_id} 查询）。"""

from __future__ import annotations

import asyncio

from finops.application.common import parse_period_or_422
from finops.application.job_service import JobService
from finops.application.tag_allocation_service import TagAllocationService
from finops.domain.enums import SyncStatus

_TASKS: set[asyncio.Task[None]] = set()


class TagRecomputeService:
    """异步重算编排服务。"""

    def __init__(
        self, allocation_service: TagAllocationService, job_service: JobService
    ) -> None:
        self._allocation = allocation_service
        self._jobs = job_service

    async def recompute(self, period: str, tag_key: str) -> str:
        """异步重算分账，返回 job_id；进度通过 /jobs/{job_id} 查询。"""
        month = parse_period_or_422(period)
        window = month.bounds()
        job_id = self._jobs.open("tag_recompute", window.start, window.end)
        task = asyncio.create_task(self._run(job_id, period, tag_key))
        _TASKS.add(task)
        task.add_done_callback(_TASKS.discard)
        return job_id

    async def _run(self, job_id: str, period: str, tag_key: str) -> None:
        try:
            self._allocation.allocate(period, tag_key, persist=True)
        except Exception as exc:  # noqa: BLE001 - 后台作业需记录所有失败
            self._jobs.close(job_id, SyncStatus.FAILED, f"{type(exc).__name__}: {exc}")
            return
        self._jobs.close(job_id, SyncStatus.SUCCESS)


__all__ = ["TagRecomputeService"]
