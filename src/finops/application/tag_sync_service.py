"""存量标签异步同步编排：从阿里云拉取 ECS 实例与标签落库（作业类型 tag_sync）。"""

from __future__ import annotations

import asyncio
import logging
from datetime import date

from finops.application.job_service import JobService
from finops.domain.enums import SyncStatus
from finops.domain.resource.ports import ResourceInventoryPort, ResourceRepositoryPort

logger = logging.getLogger(__name__)

_TASKS: set[asyncio.Task[None]] = set()


class TagSyncService:
    """异步标签同步应用服务（经 /jobs/{job_id} 查询进度）。"""

    def __init__(
        self,
        source: ResourceInventoryPort,
        repository: ResourceRepositoryPort,
        jobs: JobService,
    ) -> None:
        self._source = source
        self._repository = repository
        self._jobs = jobs

    async def sync(self, region_id: str | None = None) -> str:
        """开立 tag_sync 作业并调度后台任务，返回 job_id。"""
        today = date.today()
        job_id = self._jobs.open("tag_sync", today, today)
        task = asyncio.create_task(self._run(job_id, region_id))
        _TASKS.add(task)
        task.add_done_callback(_TASKS.discard)
        return job_id

    async def _run(self, job_id: str, region_id: str | None) -> None:
        try:
            records = list(self._source.list_ecs_instances(region_id))
            stored = self._repository.upsert_many(records)
            regions = sorted({record.region_id for record in records})
            detail = f"resources={stored} regions={','.join(regions) or '-'}"
            self._jobs.close(job_id, SyncStatus.SUCCESS, detail)
        except Exception as exc:  # noqa: BLE001 - 后台作业需记录所有失败
            logger.warning("存量标签同步失败: %s", exc)
            self._jobs.close(job_id, SyncStatus.FAILED, f"{type(exc).__name__}: {exc}"[:500])


__all__ = ["TagSyncService"]
