"""Agent 分析接口模型（契约见 specs/003-api-contract.md §6）。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AnalysisRunIn(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class RunCreatedOut(BaseModel):
    run_id: str
    status: str = "running"


class AnalysisEventOut(BaseModel):
    seq: int
    event: str
    data: dict[str, Any]
    ts: str | None = None


class AnalysisRunOut(BaseModel):
    run_id: str
    question: str
    status: str
    result: dict[str, Any] | None = None
    events: list[AnalysisEventOut]
    created_at: datetime | None = None
