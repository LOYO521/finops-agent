"""AnalysisRunService 假仓储单测：任务执行、事件回放与 SSE 增量。"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import pytest

from finops.agent.schemas import AgentEvent
from finops.application import analysis_run_service as run_module
from finops.application.analysis_run_service import AnalysisRunService, RunRecord
from finops.core.errors import AppError
from finops.domain.enums import RunStatus


class FakeRunRepository:
    """RunRepositoryPort 的内存实现。"""

    def __init__(self) -> None:
        self.runs: dict[str, dict[str, Any]] = {}
        self.fail_detail: str | None = None

    def create(self, run_id: str, question: str) -> None:
        self.runs[run_id] = {
            "run_id": run_id,
            "question": question,
            "status": RunStatus.RUNNING.value,
            "result": None,
            "events": [],
            "created_at": datetime(2026, 11, 1, tzinfo=UTC),
        }

    def append_events(self, run_id: str, events) -> None:
        self.runs[run_id]["events"].extend(events)

    def finish(
        self, run_id: str, status: RunStatus, result: dict[str, Any] | None = None
    ) -> None:
        self.runs[run_id]["status"] = status.value
        if result is not None:
            self.runs[run_id]["result"] = result

    def get(self, run_id: str) -> RunRecord | None:
        data = self.runs.get(run_id)
        if data is None:
            return None
        return RunRecord(
            run_id=data["run_id"],
            question=data["question"],
            status=data["status"],
            result=data["result"],
            events=tuple(data["events"]),
            created_at=data["created_at"],
        )

    def fail_running(self, detail: str) -> int:
        self.fail_detail = detail
        count = 0
        for data in self.runs.values():
            if data["status"] == RunStatus.RUNNING.value:
                data["status"] = RunStatus.FAILED.value
                data["result"] = {"error": detail}
                count += 1
        return count


async def _wait_finished(repository: FakeRunRepository, run_id: str) -> RunRecord:
    for _ in range(200):
        record = repository.get(run_id)
        assert record is not None
        if record.status != RunStatus.RUNNING.value:
            return record
        await asyncio.sleep(0)
    raise AssertionError("分析任务未在预期轮次内结束")


def test_get_run_detail_unknown_raises_404() -> None:
    service = AnalysisRunService(FakeRunRepository())
    with pytest.raises(AppError) as excinfo:
        service.get_run_detail("missing")
    assert excinfo.value.code == "RUN_NOT_FOUND"
    assert excinfo.value.http_status == 404
    assert excinfo.value.message == "分析任务不存在: missing"


def test_get_run_detail_numbers_events_from_zero() -> None:
    repository = FakeRunRepository()
    repository.create("r-1", "问题")
    repository.append_events(
        "r-1",
        [
            {"event": "plan", "data": {"planner": "heuristic"}, "ts": "t1"},
            {"event": "done", "data": {}, "ts": "t2"},
        ],
    )
    repository.finish("r-1", RunStatus.DONE, {"answer_markdown": "ok"})

    detail = AnalysisRunService(repository).get_run_detail("r-1")
    assert detail.status == "done"
    assert [event.seq for event in detail.events] == [0, 1]
    assert detail.events[0].event == "plan"
    assert detail.result == {"answer_markdown": "ok"}


async def test_stream_events_replays_finished_run() -> None:
    repository = FakeRunRepository()
    repository.create("r-1", "问题")
    repository.append_events(
        "r-1", [{"event": "delta", "data": {"text": "第一段"}, "ts": "t1"}]
    )
    repository.finish("r-1", RunStatus.DONE)

    service = AnalysisRunService(repository)
    all_frames = [frame async for frame in service.stream_events("r-1")]
    assert "event: delta" in all_frames[0]
    assert "第一段" in all_frames[0]

    resumed = [frame async for frame in service.stream_events("r-1", after=1)]
    assert resumed == []


async def test_stream_events_unknown_run_emits_error_frame() -> None:
    service = AnalysisRunService(FakeRunRepository())
    frames = [frame async for frame in service.stream_events("missing")]
    assert len(frames) == 1
    assert "event: error" in frames[0]
    assert "RUN_NOT_FOUND" in frames[0]


async def test_create_run_executes_background_and_persists(monkeypatch) -> None:
    async def fake_run_analysis(question: str, run_id: str | None = None):
        yield AgentEvent(event="plan", data={"planner": "heuristic", "steps": []})
        yield AgentEvent(event="final", data={"answer_markdown": "结论", "tool_calls": 0})

    monkeypatch.setattr(run_module, "run_analysis", fake_run_analysis)
    repository = FakeRunRepository()
    service = AnalysisRunService(repository)

    run_id = service.create_run("最近成本如何")
    record = await _wait_finished(repository, run_id)

    assert record.status == "done"
    assert [event["event"] for event in record.events] == ["plan", "final"]
    assert record.result == {"answer_markdown": "结论", "tool_calls": 0}


async def test_create_run_records_failure_reason(monkeypatch) -> None:
    async def broken_run_analysis(question: str, run_id: str | None = None):
        yield AgentEvent(event="plan", data={})
        raise RuntimeError("boom")

    monkeypatch.setattr(run_module, "run_analysis", broken_run_analysis)
    repository = FakeRunRepository()
    service = AnalysisRunService(repository)

    run_id = service.create_run("会失败的问题")
    record = await _wait_finished(repository, run_id)

    assert record.status == "failed"
    assert [event["event"] for event in record.events] == ["plan", "error"]
    assert record.events[-1]["data"]["message"] == "分析执行失败：RuntimeError"
    assert record.result is not None
    assert "RuntimeError: boom" in record.result["error"]


def test_recover_stale_runs_marks_running_failed() -> None:
    repository = FakeRunRepository()
    repository.create("r-1", "遗留任务")
    service = AnalysisRunService(repository)

    count = service.recover_stale_runs()
    assert count == 1
    assert repository.fail_detail == "服务重启，运行中断，请重新发起分析"
    assert repository.get("r-1").status == "failed"
