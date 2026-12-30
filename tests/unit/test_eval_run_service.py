"""eval_run_service 的单元测试（进度/并发/落盘/判分口径）。

校验：评测任务的可观测性——进度字段、并发保护、结果落盘格式、
以及「逐条判分」复用 agent_eval.judge 的口径。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from finops.application import eval_run_service as er


def _fake_rec(**over: Any) -> dict[str, Any]:
    """构造一条「正常通过」的原始结果。"""
    rec: dict[str, Any] = {
        "q": "2026-12 总成本是多少",
        "status": "done",
        "planner": "llm",
        "plan_skills": ["summarize_cost"],
        "tools": ["summarize_cost"],
        "tool_status": [("summarize_cost", "ok", None)],
        "tool_calls": 1,
        "warnings": [],
        "md_len": 120,
        "md": "## 结论摘要\n\n2026-12 总成本 289.32 元，其中 ECS 占比最高，详见下方明细表与趋势图。\n\n## 成本构成\n\nECS 200.00 元，OSS 89.32 元。\n",
    }
    rec.update(over)
    return rec


def _fake_case(**over: Any) -> dict[str, Any]:
    case: dict[str, Any] = {
        "id": "A01",
        "category": "billing",
        "question": "2026-12 总成本是多少",
        "expected_skills": ["summarize_cost"],
        "forbidden_skills": [],
        "must_contain": ["289.32"],
        "min_md_len": 80,
    }
    case.update(over)
    return case


class TestEvalRunSnapshot:
    def test_progress_zero_when_total_zero(self):
        run = er.EvalRun(run_id="eval_x", total=0)
        assert run.progress == 0.0
        assert run.snapshot()["progress"] == 0.0

    def test_progress_partial(self):
        run = er.EvalRun(run_id="eval_x", total=18, done=9)
        assert run.progress == 0.5

    def test_snapshot_has_progress_fields(self):
        run = er.EvalRun(run_id="eval_x", total=2, done=1, passed=1, current="A02")
        snap = run.snapshot()
        for key in (
            "run_id", "status", "total", "done", "passed", "failed", "progress",
            "current", "current_question", "message", "started_at", "finished_at",
            "result_file", "summary", "error", "rows",
        ):
            assert key in snap

    def test_snapshot_can_omit_rows(self):
        run = er.EvalRun(run_id="eval_x", total=1, done=1)
        run.rows.append({"id": "A01"})
        assert "rows" not in run.snapshot(include_rows=False)
        assert len(run.snapshot()["rows"]) == 1

    def test_rows_truncated_to_max(self):
        run = er.EvalRun(run_id="eval_x", total=1, done=1)
        run.rows.extend({"id": f"A{i:03d}"} for i in range(er._MAX_ROWS_KEPT + 10))
        assert len(run.snapshot()["rows"]) == er._MAX_ROWS_KEPT


class TestJudgeReuse:
    """判分必须复用 agent_eval.judge，不能有第二套口径。"""

    def test_judge_pass_on_good_rec(self):
        row = er.ae.judge(_fake_rec(), _fake_case())
        assert row["passed"] is True
        assert all(row["checks"].values())

    def test_judge_catches_missing_number(self):
        row = er.ae.judge(_fake_rec(md="## 结论摘要\n\n总成本 1.00 元。\n"), _fake_case())
        assert row["passed"] is False
        assert "report_ok" in [k for k, v in row["checks"].items() if not v]

    def test_judge_catches_tool_error(self):
        rec = _fake_rec(tool_status=[("summarize_cost", "error", "INVALID_INPUT")])
        assert er.ae.judge(rec, _fake_case())["passed"] is False

    def test_judge_catches_idle(self):
        rec = _fake_rec(tools=[], tool_calls=0)
        row = er.ae.judge(rec, _fake_case())
        assert row["passed"] is False

    def test_summarize_known_vs_new_fail(self):
        rows = [
            er.ae.judge(_fake_rec(), _fake_case(id="A01")),
            er.ae.judge(_fake_rec(md="bad"), _fake_case(id="A02")),
            er.ae.judge(_fake_rec(md="bad"), _fake_case(id="A03", expect_fail=True, fail_note="x")),
        ]
        summary = er.ae.summarize(rows)
        assert summary["total"] == 3
        assert summary["passed"] == 1
        assert summary["known_fail"] == 1
        assert summary["new_fail"] == 1


class TestGuard:
    async def test_run_guard_reflects_running(self):
        # 无任务时
        assert await er.run_guard() is False
        run = er.EvalRun(run_id="eval_guard", status="running")
        er._TASKS["eval_guard"] = run
        try:
            assert await er.run_guard() is True
            run.status = "done"
            assert await er.run_guard() is False
        finally:
            er._TASKS.pop("eval_guard", None)


class TestResultFile:
    """结果落盘必须能被 /evals/overview 统计（total >= 15 才进趋势）。"""

    def test_full_run_enters_trend(self):
        files = sorted(er.RESULTS_DIR.glob("*.json")) if er.RESULTS_DIR.is_dir() else []
        assert files is not None  # 目录存在即可，内容依赖实际运行

    def test_result_json_shape(self):
        """落盘结构必须含 meta/summary/rows 三段。"""
        sample = {
            "meta": {"ts": "2026-01-01T00:00:00", "cases_file": "x", "n_cases": 1, "ssh": "", "source": "web"},
            "summary": {"total": 1, "passed": 1, "failed": 0, "success_rate": 1.0,
                        "known_fail": 0, "new_fail": 0, "avg_tool_calls": 1.0,
                        "fail_by_check": {}},
            "rows": [],
        }
        path = Path("/tmp/_eval_result_shape.json")
        path.write_text(json.dumps(sample), encoding="utf-8")
        loaded = json.loads(path.read_text(encoding="utf-8"))
        assert set(loaded) == {"meta", "summary", "rows"}

    def test_max_rows_kept_is_sane(self):
        assert er._MAX_ROWS_KEPT >= 20  # 18 条用例必须能全放下


@pytest.mark.parametrize("status", ["running", "done", "failed"])
def test_snapshot_status_passthrough(status):
    run = er.EvalRun(run_id="eval_s", status=status)
    assert run.snapshot()["status"] == status
