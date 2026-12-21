"""Agent 分析任务用例：后台执行、事件持久化、SSE 增量读取与断线回放。"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import uuid4

from finops.agent import run_analysis
from finops.core.errors import AppError
from finops.domain.enums import RunStatus
from finops.schemas.analysis import AnalysisEventOut, AnalysisRunOut

logger = logging.getLogger(__name__)

POLL_SECONDS = 0.2
STREAM_TIMEOUT_SECONDS = 180.0
_TASKS: dict[str, asyncio.Task[None]] = {}


@dataclass(frozen=True)
class RunRecord:
    """分析任务的只读快照（ORM 实体不离开适配器）。"""

    run_id: str
    question: str
    status: str
    result: dict[str, Any] | None
    events: tuple[dict[str, Any], ...]
    created_at: datetime | None = None


class RunRepositoryPort(Protocol):
    """分析任务持久化端口。"""

    def create(self, run_id: str, question: str) -> None: ...

    def append_events(self, run_id: str, events: Sequence[dict[str, Any]]) -> None: ...

    def finish(
        self, run_id: str, status: RunStatus, result: dict[str, Any] | None = None
    ) -> None: ...

    def get(self, run_id: str) -> RunRecord | None: ...

    def fail_running(self, detail: str) -> int: ...


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _sse(event: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, default=str)
    return f"event: {event}\ndata: {payload}\n\n"


class AnalysisRunService:
    """分析任务的创建、执行与回放编排。"""

    def __init__(self, repository: RunRepositoryPort) -> None:
        self._runs = repository

    async def _execute(self, run_id: str, question: str) -> None:
        result: dict[str, Any] | None = None
        try:
            async for event in run_analysis(question, run_id=run_id):
                if event.event == "final":
                    result = event.data
                self._runs.append_events(
                    run_id, [{"event": event.event, "data": event.data, "ts": event.ts}]
                )
            self._runs.finish(run_id, RunStatus.DONE, result)
        except Exception as exc:  # noqa: BLE001 - 后台任务必须落库失败原因
            logger.exception("分析任务失败 run_id=%s", run_id)
            try:
                self._runs.append_events(
                    run_id,
                    [
                        {
                            "event": "error",
                            "data": {"message": f"分析执行失败：{type(exc).__name__}"},
                            "ts": _now(),
                        }
                    ],
                )
                self._runs.finish(
                    run_id, RunStatus.FAILED, {"error": f"{type(exc).__name__}: {exc}"}
                )
            except Exception:  # pragma: no cover - 数据库不可用时的兜底
                logger.exception("分析任务失败原因写库失败 run_id=%s", run_id)

    def create_run(self, question: str) -> str:
        """创建分析任务并在后台执行，立即返回 run_id。"""
        run_id = uuid4().hex
        self._runs.create(run_id, question)
        task = asyncio.create_task(self._execute(run_id, question))
        _TASKS[run_id] = task

        def _on_done(_task: asyncio.Task[None]) -> None:
            _TASKS.pop(run_id, None)

        task.add_done_callback(_on_done)
        return run_id

    def get_run_detail(self, run_id: str) -> AnalysisRunOut:
        run = self._runs.get(run_id)
        if run is None:
            raise AppError("RUN_NOT_FOUND", f"分析任务不存在: {run_id}", 404)
        events = [
            AnalysisEventOut(
                seq=index,
                event=str(event.get("event")),
                data=event.get("data") or {},
                ts=event.get("ts"),
            )
            for index, event in enumerate(run.events)
        ]
        return AnalysisRunOut(
            run_id=run.run_id,
            question=run.question,
            status=run.status,
            result=run.result,
            events=events,
            created_at=run.created_at,
        )

    async def stream_events(self, run_id: str, after: int = 0) -> AsyncIterator[str]:
        """轮询数据库增量输出 SSE；任务结束或超时后关闭连接。"""
        cursor = max(after, 0)
        deadline = time.monotonic() + STREAM_TIMEOUT_SECONDS
        while True:
            run = self._runs.get(run_id)
            if run is None:
                yield _sse("error", {"code": "RUN_NOT_FOUND", "message": "分析任务不存在"})
                return

            while cursor < len(run.events):
                event = run.events[cursor]
                cursor += 1
                yield _sse(str(event.get("event")), event.get("data") or {})

            if run.status != RunStatus.RUNNING.value:
                return
            if time.monotonic() >= deadline:
                yield _sse(
                    "error",
                    {"message": "等待分析结果超时，请通过 GET /analysis/runs/{run_id} 回放"},
                )
                return
            await asyncio.sleep(POLL_SECONDS)

    def recover_stale_runs(self) -> int:
        """启动时清理遗留 running 任务（进程内任务在重启后已丢失）。"""
        return self._runs.fail_running("服务重启，运行中断，请重新发起分析")


__all__ = [
    "POLL_SECONDS",
    "STREAM_TIMEOUT_SECONDS",
    "AnalysisRunService",
    "RunRecord",
    "RunRepositoryPort",
]
