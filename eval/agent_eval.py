#!/usr/bin/env python3
"""finops-agent L2 评测：Agent 分析成功率回归。

用法：
    python3 eval/agent_eval.py                     # 跑全部用例，打印汇总
    python3 eval/agent_eval.py --id A01,A07        # 只跑指定用例
    python3 eval/agent_eval.py --replay baseline.json   # 不跑 API，判分一份已有结果
    python3 eval/agent_eval.py --compare old.json  # 跑完并与旧结果对比
    python3 eval/agent_eval.py --fail-under 0.8    # 成功率低于阈值退出码 1（CI 用）

数据来源两种：
  1) --base-url 指向的 API（默认 http://127.0.0.1:8000，需 X-API-Key，从环境变量 API_KEY 或 .env 读）
  2) --ssh 模式（默认）：通过 ssh 在 ECS 宿主机的 finops-api 容器内跑（见 README）

判定 6 条（全过为 pass）见 eval/README.md。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES_FILE = HERE / "cases" / "agent_cases.json"
RESULTS_DIR = HERE / "results"

# ---------------------------------------------------------------- 判分

CHECKS = ["run_ok", "plan_ok", "tools_ok", "no_warning", "report_ok", "not_idle"]


def extract_skills(rec: dict) -> list[str]:
    """真实执行的 skill 列表（tool 事件的 skill）。"""
    return [s for s in (rec.get("tools") or [])]


def judge(rec: dict, case: dict) -> dict:
    """对一条用例结果判分，返回 {pass, checks, fail_reason}。"""
    checks = {k: True for k in CHECKS}
    reasons: list[str] = []

    # 1) 跑完
    if str(rec.get("status")) != "done":
        checks["run_ok"] = False
        reasons.append(f"run_ok: status={rec.get('status')}")

    skills = extract_skills(rec)
    plan_skills = rec.get("plan_skills") or []

    # 2) plan 正确
    missing = [s for s in case.get("expected_skills", []) if s not in skills]
    if missing:
        checks["plan_ok"] = False
        reasons.append(f"plan_ok: 缺少 {missing}（实际 {skills}）")
    forbidden = [s for s in case.get("forbidden_skills", []) if s in skills]
    if forbidden:
        checks["plan_ok"] = False
        reasons.append(f"plan_ok: 出现不该有的 {forbidden}（实际 {skills}）")

    # 3) 工具零失败
    bad = [t for t in (rec.get("tool_status") or []) if t[1] != "ok"]
    if bad:
        checks["tools_ok"] = False
        reasons.append(f"tools_ok: {bad}")

    # 4) 无警告
    if rec.get("warnings"):
        checks["no_warning"] = False
        reasons.append(f"no_warning: {rec['warnings']}")

    # 5) 报告有效
    md = rec.get("md") or rec.get("answer_markdown") or ""
    min_len = case.get("min_md_len", 80)
    if len(md) < min_len:
        checks["report_ok"] = False
        reasons.append(f"report_ok: 报告长度 {len(md)} < {min_len}")
    if "## 结论摘要" not in md:
        checks["report_ok"] = False
        reasons.append("report_ok: 缺『结论摘要』章节")
    if "未取得可用数据" in md:
        checks["report_ok"] = False
        reasons.append("report_ok: 报告为『未取得可用数据』空转")
    for token in case.get("must_contain", []):
        if token not in md:
            checks["report_ok"] = False
            reasons.append(f"report_ok: 报告缺关键数字 {token!r}")
    if case.get("expect_nonempty_toolcalls", True) and not skills:
        checks["not_idle"] = False
        reasons.append("not_idle: tool_calls=0")

    # 预期失败的用例（已知缺陷）：判定翻转的语义由 expect_fail 控制
    expect_fail = bool(case.get("expect_fail"))
    passed = all(checks.values())

    return {
        "id": case["id"],
        "category": case.get("category", ""),
        "question": case["question"],
        "passed": passed,
        "checks": checks,
        "fail_reason": "；".join(reasons),
        "skills": skills,
        "plan_skills": plan_skills,
        "planner": rec.get("planner"),
        "tool_calls": rec.get("tool_calls"),
        "warnings": rec.get("warnings") or [],
        "md_len": len(md),
        "expect_fail": expect_fail,
    }


# ---------------------------------------------------------------- 取数

def _read_api_key_local() -> str:
    key = os.environ.get("API_KEY", "")
    if key:
        return key
    for p in (Path("/opt/finops/.env"), HERE.parent / ".env"):
        if p.exists():
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"')
    return ""


def run_via_api(cases: list[dict], base_url: str, timeout: int = 120) -> list[dict]:
    """直接打 HTTP；适合本地/隧道。"""
    import urllib.request

    key = _read_api_key_local()
    headers = {"X-API-Key": key, "Content-Type": "application/json"}

    def post(path: str, body: dict) -> dict:
        req = urllib.request.Request(base_url + path, data=json.dumps(body).encode(),
                                     headers=headers)
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())

    def get(path: str) -> dict:
        req = urllib.request.Request(base_url + path, headers=headers)
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())

    out = []
    for case in cases:
        rec: dict = {"q": case["question"]}
        try:
            rid = post("/api/v1/analysis/runs", {"question": case["question"]})["run_id"]
            rec["run_id"] = rid
            deadline = time.time() + timeout
            while time.time() < deadline:
                d = get(f"/api/v1/analysis/runs/{rid}")
                if str(d.get("status")) not in ("pending", "running"):
                    ev = d.get("events") or []
                    res = d.get("result") or {}
                    rec.update({
                        "status": str(d.get("status")),
                        "planner": next((e["data"].get("planner") for e in ev
                                         if e["event"] == "plan"), None),
                        "plan_skills": next(([s.get("skill") for s in
                                              (e["data"].get("steps") or [])]
                                             for e in ev if e["event"] == "plan"), []),
                        "tools": [e["data"].get("skill") for e in ev
                                  if e["event"] == "tool"],
                        "tool_status": [(e["data"].get("skill"), e["data"].get("status"),
                                         e["data"].get("error_code"))
                                        for e in ev if e["event"] == "tool"],
                        "tool_calls": res.get("tool_calls"),
                        "warnings": res.get("warnings"),
                        "md_len": len(res.get("answer_markdown") or ""),
                        "md": res.get("answer_markdown") or "",
                    })
                    break
                time.sleep(1)
            else:
                rec["status"] = "timeout"
        except Exception as exc:  # noqa: BLE001
            rec["status"] = "error"
            rec["error"] = f"{type(exc).__name__}: {exc}"
        out.append(rec)
    return out


def run_via_ssh(cases: list[dict], ssh_script: str, container: str = "finops-api",
                timeout: int = 150) -> list[dict]:
    """在 ECS 容器内执行（容器无 curl，用 python urllib）。"""
    qs = json.dumps([c["question"] for c in cases], ensure_ascii=False)
    script = r'''
import json, urllib.request, os, time
base="http://127.0.0.1:8000/api/v1"
key=os.environ["API_KEY"]
def call(path, data=None):
    req=urllib.request.Request(base+path, data=json.dumps(data).encode() if data is not None else None,
                               headers={"X-API-Key":key,"Content-Type":"application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())
QS = QS_JSON
out=[]
for q in QS:
    try:
        r=call("/analysis/runs", {"question": q}); rid=r["run_id"]
    except Exception as e:
        out.append({"q": q, "status": "error", "error": str(e)}); continue
    rec={"q":q,"run_id":rid}
    for i in range(TIMEOUT_S):
        time.sleep(1)
        try:
            d=call("/analysis/runs/"+rid)
        except Exception as e:
            rec.update({"status":"error","error":str(e)}); break
        if str(d.get("status")) not in ("pending","running"):
            ev=d.get("events") or []
            res=d.get("result") or {}
            rec.update({"status":str(d.get("status")),
              "planner":next((e["data"].get("planner") for e in ev if e["event"]=="plan"),None),
              "plan_skills":next(([s.get("skill") for s in (e["data"].get("steps") or [])] for e in ev if e["event"]=="plan"),[]),
              "tools":[e["data"].get("skill") for e in ev if e["event"]=="tool"],
              "tool_status":[(e["data"].get("skill"),e["data"].get("status"),e["data"].get("error_code")) for e in ev if e["event"]=="tool"],
              "tool_calls":res.get("tool_calls"),"warnings":res.get("warnings"),
              "md_len":len(res.get("answer_markdown") or ""),
              "md":res.get("answer_markdown") or ""})
            break
    out.append(rec)
print("OUT " + json.dumps(out, ensure_ascii=False))
'''
    script = script.replace("QS_JSON", qs).replace("TIMEOUT_S", str(timeout))
    cmd = f"docker exec -i {container} python - <<'PYEOF'\n{script}\nPYEOF"
    p = subprocess.run(["bash", ssh_script, cmd], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True,
                       timeout=len(cases) * (timeout + 5))
    lines = [l for l in p.stdout.splitlines() if l.startswith("OUT ")]
    if not lines:
        sys.stderr.write(f"SSH 模式未取到输出：{p.stderr[-800:]}\n")
        return [{"q": c["question"], "status": "error", "error": "no ssh output"}
                for c in cases]
    return json.loads(lines[0][4:])


# ---------------------------------------------------------------- 汇总 / 对比

def summarize(rows: list[dict]) -> dict:
    total = len(rows)
    passed = sum(1 for r in rows if r["passed"])
    fail_reasons: dict[str, int] = {}
    for r in rows:
        for k, v in r["checks"].items():
            if not v:
                fail_reasons[k] = fail_reasons.get(k, 0) + 1
    tc = [r["tool_calls"] or 0 for r in rows]
    known_failed = [r for r in rows if not r["passed"] and r.get("expect_fail")]
    return {
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "success_rate": round(passed / total, 4) if total else 0.0,
        # 已登记 expect_fail 的失败单列，避免它们掩盖新回归
        "known_fail": len(known_failed),
        "new_fail": total - passed - len(known_failed),
        "avg_tool_calls": round(sum(tc) / total, 2) if total else 0,
        "fail_by_check": fail_reasons,
    }


def compare(old: dict, new: dict) -> str:
    lines = []
    o, n = old["summary"], new["summary"]
    delta = round(n["success_rate"] - o["success_rate"], 4)
    sign = "+" if delta >= 0 else ""
    lines.append(f"成功率 {o['success_rate']:.1%} → {n['success_rate']:.1%} ({sign}{delta:.1%})")
    old_fail = {r["id"] for r in old["rows"] if not r["passed"]}
    new_fail = {r["id"] for r in new["rows"] if not r["passed"]}
    fixed = sorted(old_fail - new_fail)
    broken = sorted(new_fail - old_fail)
    if fixed:
        lines.append(f"已修复：{', '.join(fixed)}")
    if broken:
        lines.append(f"新失败：{', '.join(broken)}")
    if not fixed and not broken:
        lines.append("失败集合无变化")
    return "\n".join(lines)


# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", default="", help="只跑指定用例，逗号分隔")
    ap.add_argument("--base-url", default="http://127.0.0.1:8000")
    ap.add_argument("--ssh", default="/root/.hermes/scripts/ecs_ssh.sh",
                    help="ssh 包装脚本路径；传空串则走 --base-url")
    ap.add_argument("--timeout", type=int, default=150)
    ap.add_argument("--replay", default="", help="不跑 API，判分一份已有原始结果 JSON")
    ap.add_argument("--compare", default="", help="与旧结果 JSON 对比")
    ap.add_argument("--fail-under", type=float, default=0.0)
    ap.add_argument("--out", default="", help="结果落盘路径")
    args = ap.parse_args()

    spec = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    cases = spec["cases"]
    if args.id:
        wanted = {s.strip() for s in args.id.split(",") if s.strip()}
        cases = [c for c in cases if c["id"] in wanted]

    if args.replay:
        raw = json.loads(Path(args.replay).read_text(encoding="utf-8"))
        if isinstance(raw, dict) and "rows" in raw:
            raw = raw["rows"]
        # replay 的模式：已有 rows 直接复用（需要含 q + 结果字段）
        rows = raw
    else:
        if args.ssh:
            recs = run_via_ssh(cases, args.ssh, "finops-api", args.timeout)
        else:
            recs = run_via_api(cases, args.base_url, args.timeout)
        rows = [judge(rec, case) for case, rec in zip(cases, recs)]

    summary = summarize(rows)
    result = {
        "meta": {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "cases_file": str(CASES_FILE),
            "n_cases": len(rows),
            "ssh": args.ssh,
        },
        "summary": summary,
        "rows": rows,
    }

    out_path = args.out or str(RESULTS_DIR / f"agent_eval_{datetime.now():%Y%m%d_%H%M%S}.json")
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    Path(out_path).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n用例 {summary['total']} | 通过 {summary['passed']} | 成功率 "
          f"{summary['success_rate']:.1%} | 平均工具调用 {summary['avg_tool_calls']}")
    if summary["fail_by_check"]:
        print("失败维度:", json.dumps(summary["fail_by_check"], ensure_ascii=False))
    fails = [r for r in rows if not r["passed"]]
    known = [r for r in fails if r.get("expect_fail")]
    new = [r for r in fails if not r.get("expect_fail")]
    if known:
        print(f"已知缺陷失败 {len(known)} 条（已登记 expect_fail，不计入新回归信号）:")
        for r in known:
            print(f"  {r['id']} [{r['category']}] {r['question'][:30]} → {r['fail_reason']}")
    if new:
        print("新失败:")
        for r in new:
            print(f"  {r['id']} [{r['category']}] {r['question'][:30]} → {r['fail_reason']}")
    print(f"结果已落盘: {out_path}")

    if args.compare:
        old = json.loads(Path(args.compare).read_text(encoding="utf-8"))
        print("--- 对比 ---")
        print(compare(old, result))

    if args.fail_under and summary["success_rate"] < args.fail_under:
        print(f"FAIL: 成功率 {summary['success_rate']:.1%} < 阈值 {args.fail_under:.0%}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
