"""预算与预算告警接口（specs/003-api-contract.md §7.3）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, status

from finops.composition.container import budget_service
from finops.schemas.budgets import (
    BudgetAlertListOut,
    BudgetCreateIn,
    BudgetDeleteOut,
    BudgetEvaluateIn,
    BudgetEvaluateOut,
    BudgetListOut,
    BudgetOut,
    BudgetUpdateIn,
)

router = APIRouter(prefix="/budgets", tags=["budgets"])


@router.get("", response_model=BudgetListOut)
async def list_budgets(
    period: str | None = Query(default=None),
) -> BudgetListOut:
    return budget_service().list_budgets(period)


@router.post("", response_model=BudgetOut, status_code=status.HTTP_201_CREATED)
async def create_budget(payload: BudgetCreateIn) -> BudgetOut:
    return budget_service().create_budget(payload)


@router.post("/evaluate", response_model=BudgetEvaluateOut)
async def evaluate_budgets(
    payload: BudgetEvaluateIn | None = None,
) -> BudgetEvaluateOut:
    return budget_service().evaluate(payload.period if payload else None)


@router.get("/alerts", response_model=BudgetAlertListOut)
async def list_alerts(period: str | None = Query(default=None)) -> BudgetAlertListOut:
    return budget_service().list_alerts(period)


@router.put("/{budget_id}", response_model=BudgetOut)
async def update_budget(budget_id: str, payload: BudgetUpdateIn) -> BudgetOut:
    return budget_service().update_budget(budget_id, payload)


@router.delete("/{budget_id}", response_model=BudgetDeleteOut)
async def delete_budget(budget_id: str) -> BudgetDeleteOut:
    return budget_service().delete_budget(budget_id)
