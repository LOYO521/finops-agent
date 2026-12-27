"""BudgetService 假端口单测：预算 CRUD、标签汇总、三级告警幂等与通知兜底。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

import pytest

from finops.application.budget_service import BudgetService
from finops.core.errors import AppError
from finops.domain.billing.model import BillRecord
from finops.domain.budget.model import (
    BudgetAlertRecord,
    BudgetRecord,
    NotificationChannelResult,
    NotificationMessage,
)
from finops.domain.shared.money import Money
from finops.domain.shared.period import DateRange, Period
from finops.infrastructure.notify import build_notifier
from finops.schemas.budgets import BudgetCreateIn, BudgetUpdateIn

PERIOD = "2026-11"


class InMemoryBudgetRepository:
    def __init__(self) -> None:
        self.budgets: dict[str, BudgetRecord] = {}
        self.alerts: dict[str, BudgetAlertRecord] = {}
        self.save_budget_calls = 0
        self.save_alert_calls = 0

    def list_budgets(self, period: Period | None = None) -> Sequence[BudgetRecord]:
        return [
            budget
            for budget in self.budgets.values()
            if period is None or budget.period == period.label
        ]

    def get_budget(self, budget_id: str) -> BudgetRecord | None:
        return self.budgets.get(budget_id)

    def find_by_scope(
        self, scope_type: str, scope_value: str, period: str
    ) -> BudgetRecord | None:
        for budget in self.budgets.values():
            if (
                budget.scope_type == scope_type
                and budget.scope_value == scope_value
                and budget.period == period
            ):
                return budget
        return None

    def save_budget(self, budget: BudgetRecord) -> BudgetRecord:
        self.save_budget_calls += 1
        self.budgets[budget.budget_id] = budget
        return budget

    def delete_budget(self, budget_id: str) -> bool:
        return self.budgets.pop(budget_id, None) is not None

    def list_alerts(self, period: Period) -> Sequence[BudgetAlertRecord]:
        return [
            alert for alert in self.alerts.values() if alert.period == period.label
        ]

    def get_alert(
        self, budget_id: str, period: str, threshold_pct: int
    ) -> BudgetAlertRecord | None:
        for alert in self.alerts.values():
            if (
                alert.budget_id == budget_id
                and alert.period == period
                and alert.threshold_pct == threshold_pct
            ):
                return alert
        return None

    def save_alert(self, alert: BudgetAlertRecord) -> BudgetAlertRecord:
        self.save_alert_calls += 1
        self.alerts[alert.alert_id] = alert
        return alert


class FakeBillingRepository:
    def __init__(
        self, records: Sequence[BillRecord] = (), *, synced: bool = True
    ) -> None:
        self.records = list(records)
        self.synced = synced
        self.windows: list[DateRange] = []

    def has_data(self, period: Period) -> bool:
        return self.synced

    def fetch_range(
        self, window: DateRange, product_code: str | None = None
    ) -> Sequence[BillRecord]:
        self.windows.append(window)
        return [row for row in self.records if window.contains(row.bill_date)]

    def total(self, period: Period) -> Money:  # pragma: no cover - 预算不调用
        raise AssertionError("预算服务不应调用 total")

    def sum_by_product(
        self, period: Period
    ) -> Sequence[tuple[str, str, Money]]:  # pragma: no cover
        raise AssertionError("预算服务不应调用 sum_by_product")

    def daily_trend(self, window: DateRange) -> Mapping[date, Money]:  # pragma: no cover
        raise AssertionError("预算服务不应调用 daily_trend")

    def top_instances(
        self, period: Period, limit: int, descending: bool
    ) -> Sequence[tuple[str, str, str, Money]]:  # pragma: no cover
        raise AssertionError("预算服务不应调用 top_instances")

    def upsert_many(self, records: Sequence[BillRecord]) -> int:  # pragma: no cover
        raise AssertionError("预算服务不应调用 upsert_many")


class FakeResourceRepository:
    def __init__(self, tags_by_id: Mapping[str, Mapping[str, str]]) -> None:
        self.tags_by_id = {key: dict(value) for key, value in tags_by_id.items()}

    def iter_all(self):
        from finops.domain.resource.model import ResourceRecord

        return tuple(
            ResourceRecord(
                _id, "ecs", "cn-hangzhou", "Running", tags=tags, metrics={}
            )
            for _id, tags in self.tags_by_id.items()
        )


class FakeNotifier:
    def __init__(self, *, results: Sequence[NotificationChannelResult] | None = None,
                 error: Exception | None = None) -> None:
        self.results = list(
            results
            if results is not None
            else [NotificationChannelResult(channel="dingtalk", ok=True, detail="已发送")]
        )
        self.error = error
        self.messages: list[NotificationMessage] = []

    def send(self, message: NotificationMessage) -> Sequence[NotificationChannelResult]:
        self.messages.append(message)
        if self.error is not None:
            raise self.error
        return self.results


def _bill(
    day: date,
    cost: str,
    *,
    instance_id: str | None = "i-1",
    tags: Mapping[str, str] | None = None,
    product: str = "ecs",
) -> BillRecord:
    return BillRecord(
        bill_date=day,
        product_code=product,
        cost=Decimal(cost),
        instance_id=instance_id,
        tags=dict(tags or {}),
    )


def _service(
    repo: InMemoryBudgetRepository | None = None,
    billing: FakeBillingRepository | None = None,
    resources: FakeResourceRepository | None = None,
    notifier: FakeNotifier | None = None,
) -> tuple[BudgetService, InMemoryBudgetRepository]:
    budget_repo = repo or InMemoryBudgetRepository()
    service = BudgetService(
        budget_repo,
        billing or FakeBillingRepository(),
        resources,
        notifier,
    )
    return service, budget_repo


def test_create_budget_normalizes_and_dedupes_scope() -> None:
    service, repo = _service()
    created = service.create_budget(
        BudgetCreateIn(
            scope_type=" Cost_Center ",
            scope_value=" 3126 ",
            period="2026-11",
            amount=Decimal("1000.00"),
            currency=" ",
            owner=" alice ",
        )
    )
    assert created.scope_type == "cost_center"
    assert created.scope_value == "3126"
    assert created.period == PERIOD
    assert created.amount == "1000.00"
    assert created.currency == "CNY"
    assert created.owner == "alice"
    assert created.thresholds == [50, 80, 100]
    assert created.created_at is not None
    assert created.updated_at is not None
    assert repo.save_budget_calls == 1

    again = service.create_budget(
        BudgetCreateIn(
            scope_type="cost_center",
            scope_value="3126",
            period=PERIOD,
            amount=Decimal("2000"),
            owner="bob",
            thresholds=[50, 90],
        )
    )
    assert again.budget_id == created.budget_id
    assert again.amount == "2000.00"
    assert again.owner == "bob"
    assert again.thresholds == [50, 90]
    assert again.created_at == created.created_at
    assert again.updated_at >= created.updated_at  # type: ignore[operator]

    listing = service.list_budgets(PERIOD)
    assert listing.period == PERIOD
    assert listing.total == 1
    assert listing.items[0].budget_id == created.budget_id


def test_create_budget_validation_errors() -> None:
    service, _ = _service()

    with pytest.raises(AppError) as excinfo:
        service.create_budget(
            BudgetCreateIn(scope_type="team", scope_value="x", amount=Decimal("1"))
        )
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert excinfo.value.http_status == 422
    assert "不支持的预算范围类型: team" in excinfo.value.message

    with pytest.raises(AppError) as excinfo:
        service.create_budget(
            BudgetCreateIn(scope_type="project", scope_value="  ", amount=Decimal("1"))
        )
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert excinfo.value.message == "预算范围值不能为空"

    for amount in (Decimal("0"), Decimal("-5")):
        with pytest.raises(AppError) as excinfo:
            service.create_budget(
                BudgetCreateIn(
                    scope_type="project", scope_value="p1", amount=amount
                )
            )
        assert excinfo.value.code == "INVALID_RANGE"
        assert excinfo.value.http_status == 422
        assert excinfo.value.message == "预算金额必须大于 0"

    invalid_thresholds = [
        ([], "预算阈值不能为空"),
        ([0], "预算阈值必须为 1..100 的整数"),
        ([True], "预算阈值必须为 1..100 的整数"),
        ([80, 50], "预算阈值必须严格升序"),
    ]
    for thresholds, message in invalid_thresholds:
        with pytest.raises(AppError) as excinfo:
            service.create_budget(
                BudgetCreateIn(
                    scope_type="project",
                    scope_value="p1",
                    amount=Decimal("1"),
                    thresholds=thresholds,
                )
            )
        assert excinfo.value.code == "INVALID_RANGE"
        assert excinfo.value.http_status == 422
        assert excinfo.value.message == message

    with pytest.raises(AppError) as excinfo:
        service.create_budget(
            BudgetCreateIn(
                scope_type="project",
                scope_value="p1",
                period="2026-13",
                amount=Decimal("1"),
            )
        )
    assert excinfo.value.code == "INVALID_PERIOD"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "账期格式应为 YYYY-MM，收到 '2026-13'"


def test_list_budgets_defaults_to_current_period_and_validates() -> None:
    service, _ = _service()
    today = date.today()
    expected = f"{today.year:04d}-{today.month:02d}"
    assert service.list_budgets().period == expected
    assert service.list_budgets(" ").period == expected
    for method in (service.list_budgets, service.list_alerts):
        with pytest.raises(AppError) as excinfo:
            method("2026-13")
        assert excinfo.value.code == "INVALID_PERIOD"
        assert excinfo.value.http_status == 422


def test_update_and_delete_budget() -> None:
    service, _ = _service()
    created = service.create_budget(
        BudgetCreateIn(
            scope_type="cost_center",
            scope_value="3126",
            period=PERIOD,
            amount=Decimal("100"),
            owner="alice",
        )
    )
    updated = service.update_budget(
        created.budget_id, BudgetUpdateIn(amount=Decimal("150.5"), owner="  bob  ")
    )
    assert updated.amount == "150.50"
    assert updated.owner == "bob"
    assert updated.thresholds == [50, 80, 100]
    assert updated.created_at == created.created_at

    thresholds_only = service.update_budget(
        created.budget_id, BudgetUpdateIn(thresholds=[50, 90])
    )
    assert thresholds_only.amount == "150.50"
    assert thresholds_only.owner == "bob"
    assert thresholds_only.thresholds == [50, 90]

    with pytest.raises(AppError) as excinfo:
        service.update_budget(created.budget_id, BudgetUpdateIn(amount=Decimal("0")))
    assert excinfo.value.code == "INVALID_RANGE"
    assert excinfo.value.http_status == 422

    with pytest.raises(AppError) as excinfo:
        service.update_budget(created.budget_id, BudgetUpdateIn(thresholds=[80, 50]))
    assert excinfo.value.code == "INVALID_RANGE"
    assert excinfo.value.http_status == 422

    with pytest.raises(AppError) as excinfo:
        service.update_budget("missing", BudgetUpdateIn(owner="x"))
    assert excinfo.value.code == "NOT_FOUND"
    assert excinfo.value.http_status == 404
    assert excinfo.value.message == "预算不存在: missing"

    deleted = service.delete_budget(created.budget_id)
    assert deleted.deleted is True
    assert deleted.budget_id == created.budget_id
    assert service.list_budgets(PERIOD).total == 0

    with pytest.raises(AppError) as excinfo:
        service.delete_budget(created.budget_id)
    assert excinfo.value.code == "NOT_FOUND"
    assert excinfo.value.http_status == 404
    assert excinfo.value.message == f"预算不存在: {created.budget_id}"


def test_evaluate_sums_by_tag_with_resource_fallback_and_notifies() -> None:
    billing = FakeBillingRepository(
        [
            _bill(
                date(2026, 11, 2),
                "40.00",
                instance_id="i-1",
                tags={"cost_center": "3126"},
            ),
            _bill(date(2026, 11, 3), "20.00", instance_id="i-2", tags={}),
            _bill(
                date(2026, 11, 4),
                "30.00",
                instance_id="i-3",
                tags={"cost_center": "9999"},
            ),
            _bill(
                date(2026, 11, 5),
                "15.00",
                instance_id=None,
                tags={"project": "p1"},
            ),
        ]
    )
    resources = FakeResourceRepository({"i-2": {"cost_center": "3126"}})
    notifier = FakeNotifier(
        results=[
            NotificationChannelResult(channel="dingtalk", ok=True, detail="已发送"),
            NotificationChannelResult(
                channel="webhook", ok=False, skipped=True, detail="未配置 Webhook"
            ),
        ]
    )
    service, repo = _service(billing=billing, resources=resources, notifier=notifier)
    created = service.create_budget(
        BudgetCreateIn(
            scope_type="cost_center",
            scope_value="3126",
            period=PERIOD,
            amount=Decimal("100"),
            owner="alice",
        )
    )

    result = service.evaluate(PERIOD)
    assert billing.windows == [Period.parse(PERIOD).bounds()]
    assert result.period == PERIOD
    assert result.total_budgets == 1
    assert result.triggered == 1
    assert len(result.alerts) == 1
    alert = result.alerts[0]
    assert alert.budget_id == created.budget_id
    assert alert.scope_type == "cost_center"
    assert alert.scope_value == "3126"
    assert alert.threshold_pct == 50
    assert alert.level == "warning"
    assert alert.level_label == "预警"
    assert alert.spent == "60.00"
    assert alert.amount == "100.00"
    assert alert.usage_pct == "60.00"
    assert alert.owner == "alice"
    assert alert.message == (
        "【预算告警】成本中心 3126 2026-11 预算使用率 60.00%（预警），"
        "已支出 60.00 元 / 预算 100.00 元 @alice"
    )
    assert [(c.channel, c.ok, c.skipped) for c in alert.channels] == [
        ("dingtalk", True, False),
        ("webhook", False, True),
    ]
    assert alert.notified_at is not None
    assert alert.created_at is not None

    assert len(notifier.messages) == 1
    message = notifier.messages[0]
    assert message.title == "预算告警：成本中心 3126 2026-11"
    assert message.content == alert.message
    assert message.owner == "alice"

    # 相同支出再次评估：不重复触发、不重复通知
    again = service.evaluate(PERIOD)
    assert again.triggered == 0
    assert len(again.alerts) == 1
    assert again.alerts[0].alert_id == alert.alert_id
    assert len(notifier.messages) == 1

    listing = service.list_alerts(PERIOD)
    assert listing.period == PERIOD
    assert listing.total == 1
    assert listing.items[0].alert_id == alert.alert_id
    assert repo.save_alert_calls == 2  # 首次新建 + 二次刷新


def test_evaluate_three_levels_trigger_once_each() -> None:
    def record(cost: str) -> BillRecord:
        return _bill(
            date(2026, 11, 2),
            cost,
            instance_id="i-1",
            tags={"cost_center": "3126"},
        )

    billing = FakeBillingRepository([record("60")])
    notifier = FakeNotifier()
    service, _ = _service(billing=billing, notifier=notifier)
    service.create_budget(
        BudgetCreateIn(
            scope_type="cost_center",
            scope_value="3126",
            period=PERIOD,
            amount=Decimal("100"),
        )
    )

    first = service.evaluate(PERIOD)
    assert first.triggered == 1
    assert [item.threshold_pct for item in first.alerts] == [50]
    assert first.alerts[0].level == "warning"

    billing.records = [record("90")]
    second = service.evaluate(PERIOD)
    assert second.triggered == 1
    assert sorted(item.threshold_pct for item in second.alerts) == [50, 80]
    assert {
        item.threshold_pct: item.level for item in second.alerts
    } == {50: "warning", 80: "critical"}

    billing.records = [record("120")]
    third = service.evaluate(PERIOD)
    assert third.triggered == 1
    assert sorted(item.threshold_pct for item in third.alerts) == [50, 80, 100]
    assert {
        item.threshold_pct: item.level for item in third.alerts
    } == {50: "warning", 80: "critical", 100: "exceeded"}
    exceeded = next(item for item in third.alerts if item.threshold_pct == 100)
    assert exceeded.level_label == "已超支"
    assert exceeded.usage_pct == "120.00"
    assert "预算使用率 120.00%（已超支）" in exceeded.message
    assert len(notifier.messages) == 3

    fourth = service.evaluate(PERIOD)
    assert fourth.triggered == 0
    assert len(fourth.alerts) == 3
    assert len(notifier.messages) == 3


def test_evaluate_notifier_failure_is_isolated() -> None:
    billing = FakeBillingRepository(
        [
            _bill(
                date(2026, 11, 2),
                "60.00",
                instance_id="i-1",
                tags={"cost_center": "3126"},
            )
        ]
    )
    notifier = FakeNotifier(error=RuntimeError("boom"))
    service, _ = _service(billing=billing, notifier=notifier)
    service.create_budget(
        BudgetCreateIn(
            scope_type="cost_center",
            scope_value="3126",
            period=PERIOD,
            amount=Decimal("100"),
        )
    )
    result = service.evaluate(PERIOD)
    assert result.triggered == 1
    channels = result.alerts[0].channels
    assert len(channels) == 1
    assert channels[0].channel == "notify"
    assert channels[0].ok is False
    assert channels[0].skipped is False
    assert channels[0].detail == "发送失败: RuntimeError"
    assert "boom" not in channels[0].detail


def test_evaluate_without_notifier_or_budgets() -> None:
    billing = FakeBillingRepository()
    service, _ = _service(billing=billing)
    result = service.evaluate(PERIOD)
    assert result.total_budgets == 0
    assert result.triggered == 0
    assert result.alerts == []
    assert billing.windows == []  # 无预算时不读取账单明细


def test_evaluate_unsynced_returns_409() -> None:
    service, _ = _service(billing=FakeBillingRepository(synced=False))
    with pytest.raises(AppError) as excinfo:
        service.evaluate(PERIOD)
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.http_status == 409
    assert excinfo.value.message == (
        "账期 2026-11 尚未同步账单，请先执行 make sync 或 make seed"
    )


def test_evaluate_invalid_period_returns_422() -> None:
    service, _ = _service()
    with pytest.raises(AppError) as excinfo:
        service.evaluate("2026-13")
    assert excinfo.value.code == "INVALID_PERIOD"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "账期格式应为 YYYY-MM，收到 '2026-13'"


def test_build_notifier_without_config_reports_skipped(app_env) -> None:
    results = build_notifier().send(
        NotificationMessage(title="标题", content="内容 @alice", owner="alice")
    )
    by_channel = {item.channel: item for item in results}
    assert set(by_channel) == {"dingtalk", "webhook", "email"}
    assert all(item.skipped and not item.ok for item in results)
    assert by_channel["dingtalk"].detail == "未配置钉钉 Webhook"
    assert by_channel["webhook"].detail == "未配置 Webhook"
    assert by_channel["email"].detail == "未配置 SMTP 或收件人"
