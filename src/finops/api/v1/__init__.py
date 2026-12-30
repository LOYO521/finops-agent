"""v1 路由汇总：统一挂载 /api/v1，除 /healthz 外均需 X-API-Key。"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from finops.api.v1 import (
    allocation,
    allocation_rules,
    analysis,
    bills,
    budgets,
    cost_centers,
    dashboard,
    graph,
    health,
    insights,
    jobs,
    knowledge,
    monitoring,
    optimization,
    resources,
    skills,
    tags,
    evals,
)
from finops.core.security import require_api_key

api_router = APIRouter()
_AUTH = [Depends(require_api_key)]

for module in (
    health,
    bills,
    resources,
    tags,
    cost_centers,
    allocation_rules,
    allocation,
    knowledge,
    analysis,
    dashboard,
    graph,
    optimization,
    budgets,
    skills,
    jobs,
    monitoring,
    insights,
    evals,
):
    api_router.include_router(module.router, dependencies=_AUTH)

__all__ = ["api_router"]
