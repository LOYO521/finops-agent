"""会话记忆：已执行工具、去重键、调用预算与知识引用。"""

from __future__ import annotations

import json
from typing import Any

from finops.agent.schemas import PlanStep, ToolResult

DEFAULT_BUDGET = 8
MAX_CITATIONS = 5


def _key(skill: str, payload: dict[str, Any]) -> str:
    return f"{skill}:{json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)}"


class RunMemory:
    """单次分析的中间状态；不持有数据库连接，便于单元测试。"""

    def __init__(self, question: str, period: str, budget: int = DEFAULT_BUDGET) -> None:
        self.question = question
        self.period = period
        self.budget = budget
        self.results: list[ToolResult] = []
        self.citations: list[dict[str, Any]] = []
        self._seen: set[str] = set()
        self._citation_ids: set[str] = set()

    def seen(self, skill: str, payload: dict[str, Any]) -> bool:
        return _key(skill, payload) in self._seen

    def record(self, step: PlanStep, result: ToolResult) -> None:
        self._seen.add(_key(step.skill, step.input))
        self.results.append(result)
        if result.skill == "search_best_practice" and result.ok and result.output:
            for hit in result.output.get("hits") or []:
                chunk_id = str(hit.get("chunk_id") or "")
                if not chunk_id or chunk_id in self._citation_ids:
                    continue
                if len(self.citations) >= MAX_CITATIONS:
                    break
                self._citation_ids.add(chunk_id)
                self.citations.append(
                    {
                        "chunk_id": chunk_id,
                        "source": hit.get("source"),
                        "title": hit.get("title"),
                        "url": hit.get("url") or None,
                    }
                )

    @property
    def calls(self) -> int:
        return len(self.results)

    @property
    def exhausted(self) -> bool:
        return self.calls >= self.budget

    @property
    def failures(self) -> list[ToolResult]:
        return [result for result in self.results if not result.ok]

    def last_ok(self, skill: str) -> dict[str, Any] | None:
        for result in reversed(self.results):
            if result.skill == skill and result.ok:
                return result.output
        return None

    def executed_skills(self) -> set[str]:
        return {result.skill for result in self.results}
