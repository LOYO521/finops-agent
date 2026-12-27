"""Agent 分析接口模型（契约见 specs/003-api-contract.md §6）。"""

from __future__ import annotations

from datetime import date, datetime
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


class DailyAnomalyOut(BaseModel):
    """单日成本异常：定位到产品/实例，附环比、sigma 与触发原因。"""

    date: date
    key: str
    product_code: str
    product_name: str = ""
    instance_id: str | None = None
    expected: str
    actual: str
    baseline_avg: str
    prev_day_cost: str
    delta_pct: str | None = None
    sigma: str
    triggers: list[str] = Field(default_factory=list)
    reason: str = ""


class DailyAnomalyReportOut(BaseModel):
    period: str
    dimension: str
    mom_threshold_pct: str
    sigma_threshold: str
    anomalies: list[DailyAnomalyOut] = Field(default_factory=list)
