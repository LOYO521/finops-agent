"""Agent 数据契约：计划步骤、工具结果、事件与最终结论（见 specs/004-agent-design.md）。"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

EventName = Literal["plan", "tool", "delta", "citations", "final", "done", "error"]


class PlanStep(BaseModel):
    skill: str
    input: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""


class ToolResult(BaseModel):
    skill: str
    ok: bool
    input: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] | None = None
    error_code: str | None = None
    error: str | None = None
    elapsed_ms: int = 0


class AgentEvent(BaseModel):
    event: EventName
    data: dict[str, Any] = Field(default_factory=dict)
    ts: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())

    def to_sse(self) -> str:
        payload = json.dumps(self.data, ensure_ascii=False, default=str)
        return f"event: {self.event}\ndata: {payload}\n\n"


class AgentResult(BaseModel):
    answer_markdown: str
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    tool_calls: int = 0
    status: str = "done"
    warnings: list[str] = Field(default_factory=list)
