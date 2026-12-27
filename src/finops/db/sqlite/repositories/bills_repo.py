"""账单仓储：唯一入口为 SQLAlchemy Session，返回 Decimal 金额。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from finops.db.sqlite.models import Bill
from finops.domain.billing.model import BillRecord


def has_data(session: Session, start: date, end: date) -> bool:
    stmt = select(Bill.id).where(Bill.bill_date >= start, Bill.bill_date < end).limit(1)
    return session.scalar(stmt) is not None


def total_cost(session: Session, start: date, end: date) -> Decimal:
    stmt = select(func.coalesce(func.sum(Bill.cost), 0)).where(
        Bill.bill_date >= start, Bill.bill_date < end
    )
    return Decimal(str(session.scalar(stmt) or 0))


def sum_by_product(
    session: Session, start: date, end: date
) -> list[tuple[str, str, Decimal]]:
    total = func.sum(Bill.cost)
    name = func.max(Bill.product_name)
    stmt = (
        select(Bill.product_code, name, total)
        .where(Bill.bill_date >= start, Bill.bill_date < end)
        .group_by(Bill.product_code)
        .order_by(total.desc())
    )
    return [
        (row[0], row[1] or "", Decimal(str(row[2] or 0)))
        for row in session.execute(stmt).all()
    ]


def daily_trend(session: Session, start: date, end: date) -> dict[date, Decimal]:
    total = func.sum(Bill.cost)
    stmt = (
        select(Bill.bill_date, total)
        .where(Bill.bill_date >= start, Bill.bill_date < end)
        .group_by(Bill.bill_date)
    )
    return {row[0]: Decimal(str(row[1] or 0)) for row in session.execute(stmt).all()}


def top_instances(
    session: Session, start: date, end: date, limit: int = 10, descending: bool = True
) -> list[tuple[str, str, str, Decimal]]:
    total = func.sum(Bill.cost)
    name = func.max(Bill.product_name)
    stmt = (
        select(Bill.instance_id, Bill.product_code, name, total)
        .where(
            Bill.bill_date >= start,
            Bill.bill_date < end,
            Bill.instance_id.is_not(None),
        )
        .group_by(Bill.instance_id, Bill.product_code)
        .order_by(total.desc() if descending else total.asc())
        .limit(limit)
    )
    return [
        (row[0] or "", row[1], row[2] or "", Decimal(str(row[3] or 0)))
        for row in session.execute(stmt).all()
    ]


def fetch_bills(
    session: Session, start: date, end: date, product_code: str | None = None
) -> list[Bill]:
    stmt = select(Bill).where(Bill.bill_date >= start, Bill.bill_date < end)
    if product_code:
        stmt = stmt.where(Bill.product_code == product_code)
    return list(session.scalars(stmt.order_by(Bill.bill_date)).all())


def upsert_bill(session: Session, record: BillRecord) -> None:
    existing = session.scalar(
        select(Bill).where(
            Bill.bill_date == record.bill_date,
            Bill.product_code == record.product_code,
            Bill.instance_id == record.instance_id,
        )
    )
    if existing is None:
        session.add(
            Bill(
                bill_date=record.bill_date,
                product_code=record.product_code,
                product_name=record.product_name,
                instance_id=record.instance_id,
                cost=record.cost,
                currency=record.currency,
                charge_type=record.charge_type,
                tags=record.tags,
            )
        )
        return
    existing.cost = record.cost
    existing.currency = record.currency
    existing.tags = record.tags
    if record.charge_type:
        existing.charge_type = record.charge_type
    if record.product_name:
        existing.product_name = record.product_name
