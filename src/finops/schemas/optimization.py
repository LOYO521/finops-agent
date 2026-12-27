"""优化规则、扫描结果与优化任务模型（契约见 specs/003-api-contract.md §7.2）。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class OptimizationConditionOut(BaseModel):
    field: str
    op: str
    value: Any


class OptimizationRuleOut(BaseModel):
    code: str
    title: str
    problem: str
    resource_types: list[str] = Field(default_factory=list)
    conditions: list[OptimizationConditionOut] = Field(default_factory=list)
    window_days: int = 0
    saving_ratio: str
    action: str
    risk_level: str
    doc_id: str | None = None


class OptimizationRuleListOut(BaseModel):
    items: list[OptimizationRuleOut]
    total: int


class OptimizationFindingOut(BaseModel):
    rule_code: str
    title: str
    resource_id: str
    resource_type: str
    problem: str
    action: str
    impact_amount: str
    currency: str = "CNY"
    risk_level: str = "low"
    doc_id: str | None = None
    owner: str | None = None
    evidence: dict[str, Any] = Field(default_factory=dict)


class OptimizationTaskOut(BaseModel):
    task_id: str
    rule_code: str
    resource_id: str
    resource_type: str
    period: str
    problem: str
    recommendation: str
    impact_amount: str
    currency: str = "CNY"
    risk_level: str = "low"
    doc_id: str | None = None
    owner: str | None = None
    status: str
    status_label: str = ""
    ignore_reason: str | None = None
    evidence: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class OptimizationScanIn(BaseModel):
    period: str | None = None


class OptimizationScanOut(BaseModel):
    period: str
    rules_applied: int
    scanned_resources: int
    matched_findings: int
    tasks_created: int
    tasks_updated: int
    duration_ms: int
    batches: int
    findings: list[OptimizationFindingOut] = Field(default_factory=list)
    tasks: list[OptimizationTaskOut] = Field(default_factory=list)


class OptimizationTaskListOut(BaseModel):
    items: list[OptimizationTaskOut] = Field(default_factory=list)
    total: int


class OptimizationTaskUpdateIn(BaseModel):
    status: str | None = None
    owner: str | None = None
    ignore_reason: str | None = None
