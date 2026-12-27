"""BillingService / SyncService 假端口单测：验证用例编排、错误码与文案口径。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

import pytest

from finops.application.billing_service import BillingService
from finops.application.sync_service import SyncService
from finops.core.errors import AppError
from finops.domain.billing.model import BillRecord
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money
from finops.domain.shared.period import DateRange, Period


class InMemoryBillingRepository:
    """BillingRepositoryPort 的内存实现，查询语义对齐 SQLite 仓储。"""

    def __init__(self, records: Sequence[BillRecord] = ()) -> None:
        self.records: list[BillRecord] = list(records)

    def _in_window(self, window: DateRange) -> list[BillRecord]:
        return [r for r in self.records if window.contains(r.bill_date)]

    def has_data(self, period: Period) -> bool:
        return bool(self._in_window(period.bounds()))

    def fetch_range(
        self, window: DateRange, product_code: str | None = None
    ) -> Sequence[BillRecord]:
        rows = [
            r
            for r in self._in_window(window)
            if product_code is None or r.product_code == product_code
        ]
        return sorted(rows, key=lambda r: r.bill_date)

    def total(self, period: Period) -> Money:
        total = Money.zero()
        for row in self._in_window(period.bounds()):
            total = total + Money.of(row.cost)
        return total

    def sum_by_product(self, period: Period) -> Sequence[tuple[str, str, Money]]:
        sums: dict[str, Decimal] = {}
        names: dict[str, str] = {}
        for row in self._in_window(period.bounds()):
            sums[row.product_code] = sums.get(row.product_code, Decimal("0")) + row.cost
            if row.product_name and row.product_code not in names:
                names[row.product_code] = row.product_name
        ordered = sorted(sums.items(), key=lambda kv: kv[1], reverse=True)
        return [(code, names.get(code, ""), Money.of(cost)) for code, cost in ordered]

    def daily_trend(self, window: DateRange) -> Mapping[date, Money]:
        sums: dict[date, Decimal] = {}
        for row in self._in_window(window):
            sums[row.bill_date] = sums.get(row.bill_date, Decimal("0")) + row.cost
        return {day: Money.of(cost) for day, cost in sums.items()}

    def top_instances(
        self, period: Period, limit: int, descending: bool
    ) -> Sequence[tuple[str, str, str, Money]]:
        sums: dict[tuple[str, str], Decimal] = {}
        names: dict[tuple[str, str], str] = {}
        for row in self._in_window(period.bounds()):
            if row.instance_id is None:
                continue
            key = (row.instance_id, row.product_code)
            sums[key] = sums.get(key, Decimal("0")) + row.cost
            if row.product_name and key not in names:
                names[key] = row.product_name
        ordered = sorted(sums.items(), key=lambda kv: kv[1], reverse=descending)[:limit]
        return [
            (
                instance_id,
                product_code,
                names.get((instance_id, product_code), ""),
                Money.of(cost),
            )
            for (instance_id, product_code), cost in ordered
        ]

    def upsert_many(self, records: Sequence[BillRecord]) -> int:
        self.records.extend(records)
        return len(records)


def _record(
    day: date,
    product: str,
    cost: str,
    instance: str | None = None,
    product_name: str | None = None,
) -> BillRecord:
    return BillRecord(
        bill_date=day,
        product_code=product,
        product_name=product_name,
        cost=Decimal(cost),
        instance_id=instance,
    )


@pytest.fixture()
def repository() -> InMemoryBillingRepository:
    return InMemoryBillingRepository(
        [
            _record(date(2026, 11, 1), "ecs", "70", "i-1"),
            _record(date(2026, 11, 2), "ecs", "10", "i-2"),
            _record(date(2026, 11, 2), "oss", "30", "i-1"),
        ]
    )


def test_summary_orders_and_renders(repository: InMemoryBillingRepository) -> None:
    result = BillingService(repository).summary("2026-11")
    assert result.total == "110.00"
    assert [item.product_code for item in result.by_product] == ["ecs", "oss"]
    assert [item.product_name for item in result.by_product] == ["云服务器 ECS", "对象存储"]
    assert [item.product_category for item in result.by_product] == ["计算", "存储"]
    assert [item.share for item in result.by_product] == ["72.73", "27.27"]


def test_summary_prefers_cloud_product_name() -> None:
    repository = InMemoryBillingRepository(
        [
            _record(
                date(2026, 11, 1),
                "sfm",
                "12",
                product_name="云端百炼产品名",
            )
        ]
    )
    result = BillingService(repository).summary("2026-11")
    assert result.by_product[0].product_name == "云端百炼产品名"


def test_summary_missing_period_raises_409(repository: InMemoryBillingRepository) -> None:
    with pytest.raises(AppError) as excinfo:
        BillingService(repository).summary("2026-10")
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.http_status == 409
    assert excinfo.value.message == "账期 2026-10 尚未同步账单，请先执行 make sync 或 make seed"


def test_summary_invalid_period(repository: InMemoryBillingRepository) -> None:
    with pytest.raises(AppError) as excinfo:
        BillingService(repository).summary("2026-13")
    assert excinfo.value.code == "INVALID_PERIOD"
    assert excinfo.value.http_status == 422
    assert "2026-13" in excinfo.value.message


def test_trend_closed_interval_zero_fill(repository: InMemoryBillingRepository) -> None:
    result = BillingService(repository).trend(date(2026, 11, 1), date(2026, 11, 3))
    assert [point.date for point in result.series] == [
        date(2026, 11, 1),
        date(2026, 11, 2),
        date(2026, 11, 3),
    ]
    assert [point.cost for point in result.series] == ["70.00", "40.00", "0.00"]


def test_trend_reversed_range(repository: InMemoryBillingRepository) -> None:
    with pytest.raises(AppError) as excinfo:
        BillingService(repository).trend(date(2026, 11, 3), date(2026, 11, 1))
    assert excinfo.value.code == "INVALID_RANGE"
    assert excinfo.value.message == "start 不能晚于 end"


def test_trend_too_long(repository: InMemoryBillingRepository) -> None:
    with pytest.raises(AppError) as excinfo:
        BillingService(repository).trend(date(2025, 1, 1), date(2026, 1, 2))
    assert excinfo.value.code == "INVALID_RANGE"
    assert excinfo.value.message == "趋势区间不能超过 366 天"


def test_trend_missing_raises_409(repository: InMemoryBillingRepository) -> None:
    with pytest.raises(AppError) as excinfo:
        BillingService(repository).trend(date(2026, 10, 1), date(2026, 10, 31))
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.message == (
        "账期 2026-10-01~2026-10-31 尚未同步账单，请先执行 make sync 或 make seed"
    )


def test_top_instances_desc_and_asc(repository: InMemoryBillingRepository) -> None:
    service = BillingService(repository)
    desc = service.top_instances("2026-11", n=3)
    assert [(i.instance_id, i.product_code, i.cost) for i in desc.items] == [
        ("i-1", "ecs", "70.00"),
        ("i-1", "oss", "30.00"),
        ("i-2", "ecs", "10.00"),
    ]
    assert [i.product_name for i in desc.items] == [
        "云服务器 ECS",
        "对象存储",
        "云服务器 ECS",
    ]
    assert [i.product_category for i in desc.items] == ["计算", "存储", "计算"]
    asc = service.top_instances("2026-11", n=2, order="asc")
    assert [i.instance_id for i in asc.items] == ["i-2", "i-1"]


def test_top_instances_invalid_order(repository: InMemoryBillingRepository) -> None:
    with pytest.raises(AppError) as excinfo:
        BillingService(repository).top_instances("2026-11", order="best")
    assert excinfo.value.code == "INVALID_ORDER"
    assert excinfo.value.message == "order 仅支持 asc / desc"


def test_details_filters_and_totals(repository: InMemoryBillingRepository) -> None:
    service = BillingService(repository)
    window = DateRange.closed(date(2026, 11, 1), date(2026, 11, 2))
    details = service.details(window, instance_id="i-1")
    assert [row.bill_date for row in details.bills] == [date(2026, 11, 1), date(2026, 11, 2)]
    assert details.total.render() == "100.00"


def test_details_empty_raises_domain_error(repository: InMemoryBillingRepository) -> None:
    service = BillingService(repository)
    with pytest.raises(DomainError) as excinfo:
        service.details(DateRange.closed(date(2026, 10, 1), date(2026, 10, 31)))
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.message == "该账期尚未同步账单，请先执行 make sync"


class FakeBillingSource:
    def __init__(self) -> None:
        self.requested: list[Period] = []

    def query_instance_bill(self, period: Period) -> Sequence[BillRecord]:
        self.requested.append(period)
        return [
            _record(date(2026, 11, 5), "ecs", "1.5", "i-9"),
            _record(date(2026, 11, 5), "oss", "2.5"),
        ]


def test_sync_service_pulls_and_upserts() -> None:
    repository = InMemoryBillingRepository()
    source = FakeBillingSource()
    count = SyncService(source, repository).sync_bills(Period.parse("2026-11"))
    assert count == 2
    assert source.requested[0].label == "2026-11"
    assert repository.has_data(Period.parse("2026-11"))
