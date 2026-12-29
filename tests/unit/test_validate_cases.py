"""eval/validate_cases.py 的单元测试。

校验器自身也要有回归——否则「schema 校验」变成假门禁。
跑法：uv run pytest tests/unit/test_validate_cases.py -q
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = ROOT / "eval"
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

import validate_cases as vc


def _good_case(**over) -> dict:
    base = {
        "id": "A01",
        "category": "billing",
        "question": "2026-12 总成本是多少",
        "expected_skills": ["summarize_cost"],
        "forbidden_skills": ["idle_detection"],
        "must_contain": ["289.32"],
        "min_md_len": 80,
    }
    base.update(over)
    return base


def _spec(cases) -> dict:
    return {"version": 1, "cases": cases}


def test_valid_spec_passes():
    assert vc.validate(_spec([_good_case()])) == []


def test_top_level_must_be_object():
    errs = vc.validate([_good_case()])
    assert errs and "object" in errs[0]


def test_cases_missing_or_empty():
    assert "cases" in " ".join(vc.validate({"version": 1}))
    errs = vc.validate({"version": 1, "cases": []})
    assert any("为空" in e for e in errs)


def test_duplicate_id_rejected():
    errs = vc.validate(_spec([_good_case(), _good_case()]))
    assert any("重复" in e for e in errs)


def test_expected_and_forbidden_conflict():
    errs = vc.validate(_spec([_good_case(forbidden_skills=["summarize_cost"])]))
    assert any("冲突" in e for e in errs)


def test_expected_skills_empty_non_guard_rejected():
    errs = vc.validate(_spec([_good_case(expected_skills=[])]))
    assert any("expected_skills" in e for e in errs)


def test_guard_case_may_have_empty_expected_skills():
    case = _good_case(
        id="A17", category="guard", question="你好",
        expected_skills=[], forbidden_skills=[],
        expect_nonempty_toolcalls=False,
    )
    assert vc.validate(_spec([case])) == []
    # guard 类空 expected 且没有其他断言 -> 报错
    bad = _good_case(
        id="A18", category="guard", question="你好",
        expected_skills=[], forbidden_skills=[],
    )
    bad.pop("expect_nonempty_toolcalls", None)
    errs = vc.validate(_spec([bad]))
    assert any("guard" in e for e in errs)


def test_expect_fail_requires_fail_note():
    errs = vc.validate(_spec([_good_case(expect_fail=True)]))
    assert any("fail_note" in e for e in errs)
    ok = vc.validate(_spec([_good_case(expect_fail=True, fail_note="LLM 跳过 tool-calling")]))
    assert ok == []


def test_strict_id_and_category_and_short_question():
    strict_errs = vc.validate(
        _spec([_good_case(id="a01", category="unknown", question="hi")]), strict=True
    )
    joined = " ".join(strict_errs)
    assert "id 必须形如" in joined
    assert "category" in joined
    assert "question 太短" in joined
    # guard 类短句在 strict 下允许
    guard = _good_case(id="A17", category="guard", question="你好",
                       expected_skills=[], expect_nonempty_toolcalls=False,
                       forbidden_skills=[])
    assert vc.validate(_spec([guard]), strict=True) == []


def test_real_cases_file_passes_strict():
    """仓库里真实的 agent_cases.json 必须过严格校验。"""
    spec = json.loads((EVAL_DIR / "cases" / "agent_cases.json").read_text(encoding="utf-8"))
    assert vc.validate(spec, strict=True) == []


def test_min_md_len_type_checked():
    errs = vc.validate(_spec([_good_case(min_md_len=0)]))
    assert any("min_md_len" in e for e in errs)


def test_must_contain_must_be_list_of_str():
    errs = vc.validate(_spec([_good_case(must_contain="289.32")]))
    assert any("must_contain" in e for e in errs)


@pytest.mark.parametrize("n_cases", [1, 3])
def test_summary_counts(n_cases):
    cases = [_good_case(id=f"A{i:02d}") for i in range(1, n_cases + 1)]
    spec = _spec(cases)
    assert len(spec["cases"]) == n_cases
    assert vc.validate(spec) == []
