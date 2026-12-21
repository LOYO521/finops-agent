"""账单上下文端口：由基础设施层实现（SQLite 仓储 / 阿里云同步源）。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Protocol

from finops.domain.billing.model import BillRecord
from finops.domain.shared.money import Money
from finops.domain.shared.period import DateRange, Period


class BillingRepositoryPort(Protocol):
    """账单仓储端口。实现方：infrastructure/persistence/sqlite/billing_repository.py。"""

    def has_data(self, period: Period) -> bool: ...

    def fetch_range(
        self, window: DateRange, product_code: str | None = None
    ) -> Sequence[BillRecord]: ...

    def total(self, period: Period) -> Money: ...

    def sum_by_product(self, period: Period) -> Sequence[tuple[str, str, Money]]:
        """按产品汇总，返回 (product_code, product_name, cost)。"""
        ...

    def daily_trend(self, window: DateRange) -> Mapping[date, Money]: ...

    def top_instances(
        self, period: Period, limit: int, descending: bool
    ) -> Sequence[tuple[str, str, str, Money]]:
        """成本 Top 实例，返回 (instance_id, product_code, product_name, cost)。"""
        ...

    def upsert_many(self, records: Sequence[BillRecord]) -> int: ...
