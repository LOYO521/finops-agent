"""分析运行仓储：事件流持久化，支撑 SSE 回放。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from finops.db.sqlite.models import AnalysisRun
from finops.domain.enums import RunStatus


def create_run(session: Session, run_id: str, question: str) -> AnalysisRun:
    run = AnalysisRun(
        run_id=run_id,
        question=question,
        status=RunStatus.RUNNING.value,
        events=[],
    )
    session.add(run)
    session.flush()
    return run


def append_events(session: Session, run_id: str, events: list[dict[str, Any]]) -> None:
    run = session.get(AnalysisRun, run_id)
    if run is None:
        return
    # JSON 列需要整体赋值，原地 append 不会被 SQLAlchemy 检测到
    run.events = list(run.events or []) + events


def finish_run(
    session: Session,
    run_id: str,
    status: RunStatus,
    result: dict[str, Any] | None = None,
) -> None:
    run = session.get(AnalysisRun, run_id)
    if run is None:
        return
    run.status = status.value
    if result is not None:
        run.result = result


def get_run(session: Session, run_id: str) -> AnalysisRun | None:
    return session.get(AnalysisRun, run_id)


def list_recent(session: Session, limit: int = 10) -> list[AnalysisRun]:
    """按创建时间倒序返回最近的分析任务。"""
    stmt = select(AnalysisRun).order_by(AnalysisRun.created_at.desc()).limit(limit)
    return list(session.scalars(stmt).all())


def fail_running(session: Session, detail: str) -> int:
    """服务重启后把遗留的 running 任务标记为失败，避免 SSE 永久等待。"""
    stmt = select(AnalysisRun).where(AnalysisRun.status == RunStatus.RUNNING.value)
    runs = list(session.scalars(stmt).all())
    for run in runs:
        run.status = RunStatus.FAILED.value
        run.result = {"error": detail}
    return len(runs)
