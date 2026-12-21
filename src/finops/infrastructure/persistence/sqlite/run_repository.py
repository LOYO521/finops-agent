"""SQLite 分析任务仓储：RunRepositoryPort 的实现（短会话，出参为只读快照）。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from finops.application.analysis_run_service import RunRecord, RunRepositoryPort
from finops.db.sqlite.repositories import runs_repo
from finops.domain.enums import RunStatus
from finops.infrastructure.persistence.sqlite.scope import session_scope


class SqliteRunRepository(RunRepositoryPort):
    """分析任务仓储端口实现。"""

    def create(self, run_id: str, question: str) -> None:
        with session_scope() as session:
            runs_repo.create_run(session, run_id, question)
            session.commit()

    def append_events(self, run_id: str, events: Sequence[dict[str, Any]]) -> None:
        with session_scope() as session:
            runs_repo.append_events(session, run_id, list(events))
            session.commit()

    def finish(
        self, run_id: str, status: RunStatus, result: dict[str, Any] | None = None
    ) -> None:
        with session_scope() as session:
            runs_repo.finish_run(session, run_id, status, result)
            session.commit()

    def get(self, run_id: str) -> RunRecord | None:
        with session_scope() as session:
            run = runs_repo.get_run(session, run_id)
            if run is None:
                return None
            return RunRecord(
                run_id=run.run_id,
                question=run.question,
                status=run.status,
                result=run.result,
                events=tuple(run.events or ()),
                created_at=run.created_at,
            )

    def recent(self, limit: int = 10) -> list[RunRecord]:
        """最近的分析任务快照（按创建时间倒序）。"""
        with session_scope() as session:
            runs = runs_repo.list_recent(session, limit)
            return [
                RunRecord(
                    run_id=run.run_id,
                    question=run.question,
                    status=run.status,
                    result=run.result,
                    events=tuple(run.events or ()),
                    created_at=run.created_at,
                )
                for run in runs
            ]

    def fail_running(self, detail: str) -> int:
        with session_scope() as session:
            count = runs_repo.fail_running(session, detail)
            session.commit()
            return count


__all__ = ["SqliteRunRepository"]
