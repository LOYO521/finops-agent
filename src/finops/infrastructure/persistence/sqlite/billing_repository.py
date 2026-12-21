"""SQLite 账单仓储：BillingRepositoryPort 的唯一实现（对领域暴露领域语言，对内使用 SQLAlchemy）。

- 入参统一为 Period / DateRange，区间换算只在此处发生；
- 出参一律转换为 BillRecord / Money，ORM 实体不出适配器。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from finops.db.sqlite.models import Bill
from finops.db.sqlite.repositories import bills_repo
from finops.domain.billing.model import BillRecord
from finops.domain.billing.ports import BillingRepositoryPort
from finops.domain.shared.money import Money, as_decimal
from finops.domain.shared.period import DateRange, Period
from finops.infrastructure.persistence.sqlite.scope import session_scope


def _to_record(row: Bill) -> BillRecord:
    return BillRecord(
        bill_date=row.bill_date,
        product_code=row.product_code,
        product_name=row.product_name,
        instance_id=row.instance_id,
        cost=as_decimal(row.cost),
        currency=row.currency,
        tags=dict(row.tags or {}),
    )


class SqliteBillingRepository(BillingRepositoryPort):
    """账单仓储端口实现。"""

    def has_data(self, period: Period) -> bool:
        window = period.bounds()
        with session_scope() as session:
            return bills_repo.has_data(session, window.start, window.end)

    def fetch_range(
        self, window: DateRange, product_code: str | None = None
    ) -> Sequence[BillRecord]:
        with session_scope() as session:
            rows = bills_repo.fetch_bills(session, window.start, window.end, product_code)
            return [_to_record(row) for row in rows]

    def total(self, period: Period) -> Money:
        window = period.bounds()
        with session_scope() as session:
            return Money.of(bills_repo.total_cost(session, window.start, window.end))

    def sum_by_product(self, period: Period) -> Sequence[tuple[str, str, Money]]:
        window = period.bounds()
        with session_scope() as session:
            rows = bills_repo.sum_by_product(session, window.start, window.end)
        return [
            (product_code, product_name, Money.of(cost))
            for product_code, product_name, cost in rows
        ]

    def daily_trend(self, window: DateRange) -> Mapping[date, Money]:
        with session_scope() as session:
            rows = bills_repo.daily_trend(session, window.start, window.end)
        return {day: Money.of(cost) for day, cost in rows.items()}

    def top_instances(
        self, period: Period, limit: int, descending: bool
    ) -> Sequence[tuple[str, str, str, Money]]:
        window = period.bounds()
        with session_scope() as session:
            rows = bills_repo.top_instances(
                session, window.start, window.end, limit, descending
            )
        return [
            (instance_id, product_code, product_name, Money.of(cost))
            for instance_id, product_code, product_name, cost in rows
        ]

    def upsert_many(self, records: Sequence[BillRecord]) -> int:
        if not records:
            return 0
        with session_scope() as session:
            try:
                for record in records:
                    bills_repo.upsert_bill(session, record)
                session.commit()
            except Exception:
                session.rollback()
                raise
        return len(records)
