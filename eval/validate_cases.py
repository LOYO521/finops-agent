#!/usr/bin/env python3
"""L2 用例集 schema 校验（agent-eval-kit 的一部分）。

目的：让「新用例必须过 schema 才能进 CI」这条规范真正落地。
在 CI 里跑：

    python3 eval/validate_cases.py            # 校验，不通过退出码 1
    python3 eval/validate_cases.py --json     # 输出 JSON 报告
    python3 eval/validate_cases.py --strict   # 额外检查用例 ID 是否重复、单词是否太短等

校验规则（对应 eval/README.md 的「用例规范」一节）：
  1. 顶层必须是 object，含 version / cases，cases 为 list 且非空
  2. 每条用例必须有：id（唯一，形如 A01）/ category / question（非空字符串）
  3. expected_skills 必须是 list[str]，且至少 1 个（否则等于没断言）
  4. forbidden_skills 必须是 list[str]，且与 expected_skills 不相交
  5. must_contain / min_md_len / note 若存在则类型正确
  6. expect_fail=True 时必须同时给 fail_note（否则已知缺陷没法追溯）
  7. --strict：id 必须符合 ^[A-Z]+[0-9]{2,}$；question 长度 >= 4；
     category 必须在允许集合内
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES_FILE = HERE / "cases" / "agent_cases.json"

ID_RE = re.compile(r"^[A-Z]+[0-9]{2,}$")
ALLOWED_CATEGORIES = {
    "billing", "tagging", "resource", "analysis",
    "knowledge", "multi", "guard",
}


def validate(spec: object, strict: bool = False) -> list[str]:
    """返回错误信息列表，空列表表示通过。"""
    errs: list[str] = []

    if not isinstance(spec, dict):
        return ["顶层必须是 JSON object"]

    if "version" not in spec:
        errs.append("缺少顶层字段 version")
    if not isinstance(spec.get("cases"), list):
        errs.append("缺少顶层字段 cases（必须是 list）")
        return errs
    if not spec["cases"]:
        errs.append("cases 为空")
        return errs

    seen_ids: dict[str, int] = {}
    for idx, case in enumerate(spec["cases"]):
        where = f"cases[{idx}]"
        if not isinstance(case, dict):
            errs.append(f"{where}: 必须是 object")
            continue

        cid = case.get("id")
        if not isinstance(cid, str) or not cid.strip():
            errs.append(f"{where}: id 缺失或不是字符串")
            cid = f"#{idx}"
        else:
            where = f"{cid}"
            if cid in seen_ids:
                errs.append(f"{where}: id 重复（首次出现在 cases[{seen_ids[cid]}]）")
            seen_ids[cid] = idx
            if strict and not ID_RE.match(cid):
                errs.append(f"{where}: id 必须形如 A01（^[A-Z]+[0-9]{{2,}}$）")

        cat = case.get("category")
        if not isinstance(cat, str) or not cat:
            errs.append(f"{where}: 缺少 category")
        elif strict and cat not in ALLOWED_CATEGORIES:
            errs.append(f"{where}: category={cat!r} 不在允许集合 {sorted(ALLOWED_CATEGORIES)}")

        q = case.get("question")
        if not isinstance(q, str) or not q.strip():
            errs.append(f"{where}: question 缺失或为空")
        elif strict and len(q.strip()) < 4 and cat != "guard":
            # guard 类专门测「越界输入」（如「你好」），短句是合理的
            errs.append(f"{where}: question 太短（{len(q.strip())} 字符）")

        exp = case.get("expected_skills")
        # guard 类（越界输入）允许 expected_skills 为空——断言点在 forbidden_skills
        # 或 expect_nonempty_toolcalls=false，而不是「必须调某个 skill」。
        allow_empty_exp = cat == "guard"
        if not isinstance(exp, list) or (not exp and not allow_empty_exp):
            errs.append(
                f"{where}: expected_skills 必须是非空 list[str]"
                + ("（guard 类除外）" if allow_empty_exp else "")
            )
        else:
            for s in exp:
                if not isinstance(s, str) or not s:
                    errs.append(f"{where}: expected_skills 含非法项 {s!r}")
            if cat == "guard" and not exp and not case.get("forbidden_skills") \
                    and case.get("expect_nonempty_toolcalls", True):
                errs.append(f"{where}: guard 类用例若 expected_skills 为空，必须给 forbidden_skills 或 expect_nonempty_toolcalls=false")

        forb = case.get("forbidden_skills", [])
        if not isinstance(forb, list):
            errs.append(f"{where}: forbidden_skills 必须是 list[str]")
            forb = []
        else:
            for s in forb:
                if not isinstance(s, str) or not s:
                    errs.append(f"{where}: forbidden_skills 含非法项 {s!r}")
            overlap = set(exp or []) & set(forb)
            if overlap:
                errs.append(f"{where}: expected_skills 与 forbidden_skills 冲突 {sorted(overlap)}")

        mc = case.get("must_contain", [])
        if not isinstance(mc, list):
            errs.append(f"{where}: must_contain 必须是 list[str]")
        else:
            for t in mc:
                if not isinstance(t, str) or not t:
                    errs.append(f"{where}: must_contain 含非法项 {t!r}")

        ml = case.get("min_md_len")
        if ml is not None and (not isinstance(ml, int) or isinstance(ml, bool) or ml < 1):
            errs.append(f"{where}: min_md_len 必须是正整数")

        if "note" in case and not isinstance(case["note"], str):
            errs.append(f"{where}: note 必须是字符串")

        ef = case.get("expect_fail", False)
        if not isinstance(ef, bool):
            errs.append(f"{where}: expect_fail 必须是 bool")
        elif ef and not (isinstance(case.get("fail_note"), str) and case["fail_note"].strip()):
            errs.append(f"{where}: expect_fail=true 时必须给 fail_note（已知缺陷需可追溯）")

    return errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(CASES_FILE))
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true", help="输出 JSON 报告")
    args = ap.parse_args()

    path = Path(args.file)
    if not path.exists():
        msg = f"用例文件不存在: {path}"
        print(msg, file=sys.stderr)
        return 2

    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"JSON 解析失败: {exc}", file=sys.stderr)
        return 2

    errs = validate(spec, strict=args.strict)
    n = len(spec.get("cases", [])) if isinstance(spec, dict) else 0

    if args.json:
        print(json.dumps({
            "ok": not errs, "file": str(path), "n_cases": n,
            "strict": args.strict, "errors": errs,
        }, ensure_ascii=False, indent=2))
    else:
        if errs:
            print(f"❌ schema 校验失败（{path.name}，{n} 条用例，{len(errs)} 个问题）")
            for e in errs:
                print(f"  - {e}")
        else:
            tag = "严格" if args.strict else "基础"
            print(f"✅ schema 校验通过（{path.name}，{n} 条用例，{tag}模式）")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
