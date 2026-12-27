"""预算与预算告警模型（契约见 specs/003-api-contract.md §7.3）。"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class BudgetOut(BaseModel):
    budget_id: str
    scope_type: str
    scope_value: str
    period: str
    amount: str
    currency: str = "CNY"
    owner: str = ""
    thresholds: list[int] = Field(default_factory=list)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class BudgetListOut(BaseModel):
    period: str
    items: list[BudgetOut] = Field(default_factory=list)
    total: int


class BudgetCreateIn(BaseModel):
    scope_type: str
    scope_value: str
    period: str | None = None
    amount: Decimal
    currency: str = "CNY"
    owner: str = ""
    # 阈值交由领域层校验，非法类型/范围统一返回 INVALID_RANGE
    thresholds: list[Any] | None = None


class BudgetUpdateIn(BaseModel):
    amount: Decimal | None = None
    owner: str | None = None
    thresholds: list[Any] | None = None


class BudgetEvaluateIn(BaseModel):
    period: str | None = None


class BudgetDeleteOut(BaseModel):
    budget_id: str
    deleted: bool = True


class BudgetAlertChannelOut(BaseModel):
    channel: str
    ok: bool
    skipped: bool = False
    detail: str = ""


class BudgetAlertOut(BaseModel):
    alert_id: str
    budget_id: str
    scope_type: str
    scope_value: str
    period: str
    threshold_pct: int
    level: str
    level_label: str
    spent: str
    amount: str
    usage_pct: str
    message: str
    channels: list[BudgetAlertChannelOut] = Field(default_factory=list)
    owner: str = ""
    notified_at: datetime | None = None
    created_at: datetime | None = None


class BudgetEvaluateOut(BaseModel):
    period: str
    total_budgets: int
    triggered: int
    alerts: list[BudgetAlertOut] = Field(default_factory=list)


class BudgetAlertListOut(BaseModel):
    period: str
    items: list[BudgetAlertOut] = Field(default_factory=list)
    total: int
