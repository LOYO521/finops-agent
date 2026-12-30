"""评测运行服务：把 eval/agent_eval.py 的逐条用例做成可轮询的后台任务。

与项目既有模式保持一致（见 analysis_run_service）：
  1. POST /evals/run        → 创建任务，立即返回 run_id（202）
  2. GET  /evals/run/{id}   → 轮询进度（进度条用）
  3. 完成后结果落盘到 eval/results/，并被 /evals/overview 统计

设计要点：
- 判分口径复用 eval/agent_eval.py（import 它的 judge / summarize），不重复实现。
- 逐条跑、逐条判，每跑完一条就更新进度（total / done / passed / failed / current）。
- 单进程内全局 _TASKS 持状态；进程重启后任务丢失（这是可接受的：评测不幂等，重跑即可）。
- 并发保护：同一时刻只允许一个评测任务（避免多个 run 叠加打 DashScope 配额）。
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from finops.core.config import PROJECT_ROOT

EVAL_DIR = PROJECT_ROOT / "eval"
CASES_FILE = EVAL_DIR / "cases" / "agent_cases.json"
RESULTS_DIR = EVAL_DIR / "results"

# agent_eval.py 在 eval/ 目录下，import 前要把路径挂上
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

import agent_eval as ae

# ---------------------------------------------------------------- 任务状态

# 单进程内任务表；评测不幂等，进程重启后消失可接受
_TASKS: dict[str, EvalRun] = {}
_LOCK = asyncio.Lock()
_MAX_ROWS_KEPT = 60  # 状态里最多保留多少条用例明细（18 条用例足够，留余量）


@dataclass
class EvalRun:
    """一次评测任务的进度快照。"""

    run_id: str
    status: str = "running"  # running | done | failed
    total: int = 0
    done: int = 0
    passed: int = 0
    failed: int = 0
    current: str = ""  # 正在跑的用例 id
    current_question: str = ""
    message: str = ""
    started_at: str = ""
    finished_at: str | None = None
    result_file: str | None = None
    summary: dict[str, Any] = field(default_factory=dict)
    rows: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None

    @property
    def progress(self) -> float:
        return round(self.done / self.total, 4) if self.total else 0.0

    def snapshot(self, *, include_rows: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "run_id": self.run_id,
            "status": self.status,
            "total": self.total,
            "done": self.done,
            "passed": self.passed,
            "failed": self.failed,
            "progress": self.progress,
            "current": self.current,
            "current_question": self.current_question,
            "message": self.message,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "result_file": self.result_file,
            "summary": self.summary,
            "error": self.error,
        }
        if include_rows:
            data["rows"] = self.rows[-_MAX_ROWS_KEPT:]
        return data


# ---------------------------------------------------------------- 取数（单条）

def _run_one_question(question: str, timeout: int = 150) -> dict[str, Any]:
    """跑一条用例的原始结果（对齐 agent_eval.run_via_api 的字段结构）。

    走本机 finops-api 的 HTTP 接口（127.0.0.1:8000），需要 API_KEY 环境变量。
    容器内运行时 API_KEY 已注入；否则从 /app/.env 读。
    """
    import json as _json
    import os
    import urllib.request

    base = "http://127.0.0.1:8000/api/v1"
    key = os.environ.get("API_KEY", "")
    if not key:
        env_file = PROJECT_ROOT / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("API_KEY="):
                    key = line.split("=", 1)[1].strip().strip('"')
                    break

    def call(path: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
        req = urllib.request.Request(
            base + path,
            data=_json.dumps(data).encode() if data is not None else None,
            headers={"X-API-Key": key, "Content-Type": "application/json"},
        )
        return _json.loads(urllib.request.urlopen(req, timeout=60).read())

    rec: dict[str, Any] = {"q": question}
    try:
        rid = call("/analysis/runs", {"question": question})["run_id"]
        rec["run_id"] = rid
        deadline = time.time() + timeout
        while time.time() < deadline:
            d = call(f"/analysis/runs/{rid}")
            if str(d.get("status")) not in ("pending", "running"):
                ev = d.get("events") or []
                res = d.get("result") or {}
                rec.update(
                    {
                        "status": str(d.get("status")),
                        "planner": next(
                            (e["data"].get("planner") for e in ev if e["event"] == "plan"),
                            None,
                        ),
                        "plan_skills": next(
                            (
                                [s.get("skill") for s in (e["data"].get("steps") or [])]
                                for e in ev
                                if e["event"] == "plan"
                            ),
                            [],
                        ),
                        "tools": [
                            e["data"].get("skill") for e in ev if e["event"] == "tool"
                        ],
                        "tool_status": [
                            (
                                e["data"].get("skill"),
                                e["data"].get("status"),
                                e["data"].get("error_code"),
                            )
                            for e in ev
                            if e["event"] == "tool"
                        ],
                        "tool_calls": res.get("tool_calls"),
                        "warnings": res.get("warnings"),
                        "md_len": len(res.get("answer_markdown") or ""),
                        "md": res.get("answer_markdown") or "",
                    }
                )
                break
            time.sleep(1)
        else:
            rec["status"] = "timeout"
    except Exception as exc:  # noqa: BLE001 - 单条失败不拖垮整轮
        rec["status"] = "error"
        rec["error"] = f"{type(exc).__name__}: {exc}"
    return rec


# ---------------------------------------------------------------- 任务执行

def _create_run_id() -> str:
    return "eval_" + datetime.now().strftime("%Y%m%d_%H%M%S")


def create_run(case_ids: list[str] | None = None, timeout: int = 150) -> str:
    """开立评测任务并异步执行，立即返回 run_id。

    并发保护由调用方（router）做；这里只负责开立 + 调度。
    """
    spec = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    cases = spec["cases"]
    if case_ids:
        wanted = set(case_ids)
        cases = [c for c in cases if c.get("id") in wanted]

    run_id = _create_run_id()
    run = EvalRun(
        run_id=run_id,
        total=len(cases),
        started_at=datetime.now().isoformat(timespec="seconds"),
        message="排队中…",
    )
    _TASKS[run_id] = run
    task = asyncio.create_task(_execute(run, cases, timeout))

    def _on_done(_task: asyncio.Task[None]) -> None:
        if run.status == "running":  # 兜底：异常路径没看到 status 更新
            run.status = "failed"
            run.error = run.error or "内部错误：任务未正常收尾"

    task.add_done_callback(_on_done)
    return run_id


async def _execute(run: EvalRun, cases: list[dict[str, Any]], timeout: int) -> None:
    """逐条跑 + 逐条判，边跑边更新进度。"""
    try:
        run.message = "开始评测…"
        for idx, case in enumerate(cases, start=1):
            run.current = case.get("id", "")
            run.current_question = case.get("question", "")
            run.message = f"第 {idx}/{len(cases)} 条：{run.current}"
            rec = await asyncio.to_thread(_run_one_question, case["question"], timeout)
            row = ae.judge(rec, case)
            run.rows.append(row)
            if row.get("passed"):
                run.passed += 1
            else:
                run.failed += 1
            run.done = idx

        # 收尾：复用 agent_eval 的 summarize，保证口径一致
        summary = ae.summarize(run.rows)
        run.summary = summary
        run.status = "done"
        run.finished_at = datetime.now().isoformat(timespec="seconds")
        run.current = ""
        run.current_question = ""
        run.message = (
            f"完成：{summary['passed']}/{summary['total']} 通过，"
            f"成功率 {summary['success_rate']:.1%}"
        )

        # 落盘（与 agent_eval.py 的落盘格式一致，/evals/overview 才能统计到）
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        result = {
            "meta": {
                "ts": datetime.now().isoformat(timespec="seconds"),
                "cases_file": str(CASES_FILE),
                "n_cases": len(run.rows),
                "ssh": "",
                "source": "web",
            },
            "summary": summary,
            "rows": run.rows,
        }
        out = RESULTS_DIR / f"agent_eval_{run.run_id}.json"
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        run.result_file = out.name
    except Exception as exc:  # noqa: BLE001
        run.status = "failed"
        run.error = f"{type(exc).__name__}: {exc}"
        run.message = "评测执行失败"
        run.finished_at = datetime.now().isoformat(timespec="seconds")


async def run_guard() -> bool:
    """是否有正在跑的评测（并发保护用）。"""
    return any(r.status == "running" for r in _TASKS.values())


def get_run(run_id: str) -> EvalRun | None:
    return _TASKS.get(run_id)


def latest_runs(limit: int = 5) -> list[dict[str, Any]]:
    """最近的任务快照（不含 rows，体积小）。"""
    runs = sorted(_TASKS.values(), key=lambda r: r.started_at, reverse=True)
    return [r.snapshot(include_rows=False) for r in runs[:limit]]
