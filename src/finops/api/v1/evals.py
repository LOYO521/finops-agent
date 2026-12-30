"""eval 结果 API：把 L2 评测的产出暴露给前端展示。

契约：只读。数据源是 eval/results/*.json（agent_eval.py 落盘的结果文件）。

给 ai.wuluyang.top 的「评测」页用：
  GET /api/v1/evals/overview   → 基线与趋势（按时间序列取最近 N 份结果）
  GET /api/v1/evals/latest     → 最新一份的明细（逐条用例）
  GET /api/v1/evals/cases      → 用例集（含 schema 校验结果）

注意：评测结果文件可能缺「旧格式」（字段不同），解析做容错，遇到坏的跳过。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Query
from finops.core.config import PROJECT_ROOT

router = APIRouter(prefix="/evals", tags=["evals"])

# 评测结果目录：src/finops/api/v1/ → 项目根
RESULTS_DIR = PROJECT_ROOT / "eval" / "results"
CASES_FILE = PROJECT_ROOT / "eval" / "cases" / "agent_cases.json"

# 只展示「全集」结果（18 条），单条跑的结果（--id）不进趋势
FULL_RUN_MIN_CASES = 15


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - 坏文件跳过，不阻塞接口
        return None


def _result_files() -> list[Path]:
    if not RESULTS_DIR.is_dir():
        return []
    files = [p for p in RESULTS_DIR.glob("*.json") if p.is_file()]
    # 按 mtime 升序（老→新）
    return sorted(files, key=lambda p: p.stat().st_mtime)


def _summarize_one(path: Path) -> dict[str, Any] | None:
    """把一份结果压缩成趋势点。非全集结果返回 None。"""
    data = _read_json(path)
    if not isinstance(data, dict):
        return None
    s = data.get("summary") or {}
    total = int(s.get("total") or 0)
    if total < FULL_RUN_MIN_CASES:
        return None
    meta = data.get("meta") or {}
    return {
        "file": path.name,
        "ts": meta.get("ts"),
        "total": total,
        "passed": int(s.get("passed") or 0),
        "success_rate": float(s.get("success_rate") or 0),
        "avg_tool_calls": float(s.get("avg_tool_calls") or 0),
        "known_fail": int(s.get("known_fail") or 0),
        "new_fail": int(s.get("new_fail") or 0),
        "fail_by_check": s.get("fail_by_check") or {},
    }


@router.get("/overview")
def evals_overview(limit: int = Query(default=20, ge=1, le=60)) -> dict[str, Any]:
    """基线与趋势：最近 limit 份全集结果的序列 + 中位数。"""
    points = [p for p in (_summarize_one(f) for f in _result_files()) if p]
    recent = points[-limit:]
    rates = sorted(p["success_rate"] for p in recent)
    median = 0.0
    if rates:
        n = len(rates)
        median = rates[n // 2] if n % 2 else (rates[n // 2 - 1] + rates[n // 2]) / 2

    checks_totals: dict[str, int] = {}
    for p in recent:
        for k, v in (p.get("fail_by_check") or {}).items():
            checks_totals[k] = checks_totals.get(k, 0) + int(v)

    return {
        "points": recent,
        "n_points": len(recent),
        "median_success_rate": round(median, 4),
        "range": [min(rates), max(rates)] if rates else [],
        "fail_by_check_totals": checks_totals,
        "gate_threshold": 0.9,
        "note": "仅统计全集结果（>=15 条用例）；单条 --id 跑的结果不进趋势。",
    }


@router.get("/latest")
def evals_latest() -> dict[str, Any]:
    """最新一份全集结果的逐条明细。"""
    files = _result_files()
    for path in reversed(files):
        data = _read_json(path)
        if not isinstance(data, dict):
            continue
        s = data.get("summary") or {}
        if int(s.get("total") or 0) < FULL_RUN_MIN_CASES:
            continue
        rows = []
        for r in data.get("rows") or []:
            rows.append({
                "id": r.get("id"),
                "category": r.get("category"),
                "question": r.get("question"),
                "passed": bool(r.get("passed")),
                "checks": r.get("checks") or {},
                "fail_reason": r.get("fail_reason") or "",
                "skills": r.get("skills") or [],
                "plan_skills": r.get("plan_skills") or [],
                "tool_calls": r.get("tool_calls"),
                "md_len": r.get("md_len"),
                "expect_fail": bool(r.get("expect_fail")),
                "warnings": r.get("warnings") or [],
            })
        return {
            "file": path.name,
            "ts": (data.get("meta") or {}).get("ts"),
            "summary": s,
            "rows": rows,
        }
    return {"file": None, "ts": None, "summary": {}, "rows": []}


@router.get("/cases")
def evals_cases() -> dict[str, Any]:
    """用例集（含 schema 校验结果）。"""
    data = _read_json(CASES_FILE)
    if not isinstance(data, dict):
        return {"ok": False, "error": "cases file missing", "cases": []}

    # 复用 eval/validate_cases.py 的规则（若可用）
    errors: list[str] = []
    try:
        import sys
        eval_dir = str(PROJECT_ROOT / "eval")
        if eval_dir not in sys.path:
            sys.path.insert(0, eval_dir)
        import validate_cases  # type: ignore
        errors = validate_cases.validate(data, strict=True)
    except Exception as exc:  # noqa: BLE001
        errors = [f"validator unavailable: {exc}"]

    return {
        "ok": not errors,
        "version": data.get("version"),
        "updated": data.get("updated"),
        "n_cases": len(data.get("cases") or []),
        "errors": errors,
        "cases": data.get("cases") or [],
    }
