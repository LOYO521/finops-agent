"""看板聚合模型（契约见 specs/003-api-contract.md §7）。"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel


class KpiOut(BaseModel):
    key: str
    label: str
    value: str
    unit: str = ""
    delta_pct: str | None = None


class DashboardTrendPointOut(BaseModel):
    date: date
    cost: str


class DashboardTopProductOut(BaseModel):
    product_code: str
    product_name: str = ""
    product_category: str = ""
    cost: str
    share: str


class DashboardOverviewOut(BaseModel):
    period: str
    synced: bool
    kpis: list[KpiOut]
    trend: list[DashboardTrendPointOut]
    top_products: list[DashboardTopProductOut]
