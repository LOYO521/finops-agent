"""通知适配器单测：钉钉 / Webhook / 邮件 / 组合通道的降级、错误隔离与脱敏。"""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from finops.domain.budget.model import NotificationChannelResult, NotificationMessage
from finops.infrastructure.notify import dingtalk, email, webhook
from finops.infrastructure.notify.composite import CompositeNotifier
from finops.infrastructure.notify.dingtalk import DingTalkNotifier
from finops.infrastructure.notify.email import EmailNotifier
from finops.infrastructure.notify.webhook import WebhookNotifier

MESSAGE = NotificationMessage(
    title="预算告警：成本中心 3126 2026-11",
    content="【预算告警】成本中心 3126 2026-11 预算使用率 120.00%（已超支） @alice",
    owner="alice",
)


class FakeResponse:
    def __init__(self, status_code: int = 200, body: Any = None) -> None:
        self.status_code = status_code
        self._body = {"errcode": 0} if body is None else body

    def json(self) -> Any:
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


# ---------- 钉钉 ----------


def test_dingtalk_success_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []

    def fake_post(url: str, **kwargs: Any) -> FakeResponse:
        calls.append((url, kwargs))
        return FakeResponse(200, {"errcode": 0, "errmsg": "ok"})

    monkeypatch.setattr(dingtalk.httpx, "post", fake_post)
    notifier = DingTalkNotifier("https://oapi.dingtalk.com/robot/send?access_token=abc")

    result = notifier.send(MESSAGE)

    assert isinstance(result, NotificationChannelResult)
    assert (result.channel, result.ok, result.skipped) == ("dingtalk", True, False)
    assert result.detail == "已发送"
    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == "https://oapi.dingtalk.com/robot/send?access_token=abc"
    assert kwargs["timeout"] == 5.0
    assert kwargs["json"] == {
        "msgtype": "text",
        "text": {"content": f"{MESSAGE.title}\n{MESSAGE.content}"},
    }


def test_dingtalk_skipped_when_unconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_post(url: str, **kwargs: Any) -> FakeResponse:  # pragma: no cover
        raise AssertionError("未配置时不应发起请求")

    monkeypatch.setattr(dingtalk.httpx, "post", fake_post)

    for url in ("", "   "):
        result = DingTalkNotifier(url).send(MESSAGE)
        assert result.channel == "dingtalk"
        assert result.ok is False
        assert result.skipped is True
        assert result.detail == "未配置钉钉 Webhook"


def test_dingtalk_non_2xx_and_errcode_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        dingtalk.httpx, "post", lambda url, **kwargs: FakeResponse(500, {"errcode": 0})
    )
    result = DingTalkNotifier("https://example.com/hook").send(MESSAGE)
    assert (result.ok, result.skipped) == (False, False)
    assert result.detail == "HTTP 500"

    monkeypatch.setattr(
        dingtalk.httpx,
        "post",
        lambda url, **kwargs: FakeResponse(200, {"errcode": 310000, "errmsg": "keywords"}),
    )
    result = DingTalkNotifier("https://example.com/hook").send(MESSAGE)
    assert result.ok is False
    assert result.detail == "errcode=310000"


def test_dingtalk_invalid_json_body_treated_as_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        dingtalk.httpx,
        "post",
        lambda url, **kwargs: FakeResponse(200, ValueError("not json")),
    )
    result = DingTalkNotifier("https://example.com/hook").send(MESSAGE)
    assert (result.ok, result.detail) == (True, "已发送")


def test_dingtalk_exception_does_not_leak_webhook(monkeypatch: pytest.MonkeyPatch) -> None:
    secret_url = "https://oapi.dingtalk.com/robot/send?access_token=super-secret-token"

    def fake_post(url: str, **kwargs: Any) -> FakeResponse:
        raise httpx.ConnectError(f"failed to reach {secret_url}")

    monkeypatch.setattr(dingtalk.httpx, "post", fake_post)
    result = DingTalkNotifier(secret_url).send(MESSAGE)

    assert result.channel == "dingtalk"
    assert result.ok is False
    assert result.skipped is False
    assert result.detail == "请求失败: ConnectError"
    assert "super-secret-token" not in result.detail
    assert secret_url not in result.detail


# ---------- 通用 Webhook ----------


def test_webhook_success_without_and_with_token(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []

    def fake_post(url: str, **kwargs: Any) -> FakeResponse:
        calls.append((url, kwargs))
        return FakeResponse(204, {})

    monkeypatch.setattr(webhook.httpx, "post", fake_post)

    plain = WebhookNotifier("https://hook.example.com/notify").send(MESSAGE)
    assert (plain.channel, plain.ok, plain.skipped) == ("webhook", True, False)
    assert plain.detail == "已发送"
    url, kwargs = calls[0]
    assert url == "https://hook.example.com/notify"
    assert kwargs["json"] == {
        "title": MESSAGE.title,
        "content": MESSAGE.content,
        "owner": "alice",
    }
    assert kwargs["headers"] == {"Content-Type": "application/json"}
    assert kwargs["timeout"] == 5.0

    secured = WebhookNotifier("https://hook.example.com/notify", "tok-123").send(MESSAGE)
    assert secured.ok is True
    assert calls[1][1]["headers"] == {
        "Content-Type": "application/json",
        "Authorization": "Bearer tok-123",
    }


def test_webhook_skipped_and_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_if_called(url: str, **kwargs: Any) -> FakeResponse:  # pragma: no cover
        raise AssertionError("未配置时不应发起请求")

    monkeypatch.setattr(webhook.httpx, "post", fail_if_called)
    result = WebhookNotifier("  ", "tok").send(MESSAGE)
    assert result.channel == "webhook"
    assert (result.ok, result.skipped) == (False, True)
    assert result.detail == "未配置 Webhook"

    monkeypatch.setattr(
        webhook.httpx, "post", lambda url, **kwargs: FakeResponse(503, {})
    )
    result = WebhookNotifier("https://hook.example.com/notify").send(MESSAGE)
    assert (result.ok, result.skipped) == (False, False)
    assert result.detail == "HTTP 503"

    def raise_error(url: str, **kwargs: Any) -> FakeResponse:
        raise httpx.ReadTimeout(f"timeout calling {url} token=tok-secret")

    monkeypatch.setattr(webhook.httpx, "post", raise_error)
    result = WebhookNotifier("https://hook.example.com/notify", "tok-secret").send(MESSAGE)
    assert result.ok is False
    assert result.detail == "请求失败: ReadTimeout"
    assert "tok-secret" not in result.detail


# ---------- 邮件 ----------


class FakeSMTP:
    instances: list[FakeSMTP] = []
    error: Exception | None = None

    def __init__(self, host: str, port: int, timeout: int | None = None) -> None:
        if FakeSMTP.error is not None:
            raise FakeSMTP.error
        self.host = host
        self.port = port
        self.timeout = timeout
        self.login_args: tuple[str, str] | None = None
        self.sent: list[Any] = []
        FakeSMTP.instances.append(self)

    def __enter__(self) -> FakeSMTP:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        return False

    def login(self, username: str, password: str) -> None:
        self.login_args = (username, password)

    def send_message(self, mail: Any) -> None:
        self.sent.append(mail)


@pytest.fixture(autouse=True)
def _reset_fake_smtp(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeSMTP.instances = []
    FakeSMTP.error = None
    monkeypatch.setattr(email.smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setattr(email.smtplib, "SMTP", FakeSMTP)


def test_email_skipped_without_host_or_recipients() -> None:
    no_host = EmailNotifier(host="", recipients="a@example.com").send(MESSAGE)
    assert no_host.channel == "email"
    assert (no_host.ok, no_host.skipped) == (False, True)
    assert no_host.detail == "未配置 SMTP 或收件人"

    no_rcpt = EmailNotifier(host="smtp.example.com", recipients=" , ").send(MESSAGE)
    assert (no_rcpt.ok, no_rcpt.skipped) == (False, True)
    assert no_rcpt.detail == "未配置 SMTP 或收件人"
    assert FakeSMTP.instances == []


def test_email_smtp_ssl_success_with_login() -> None:
    notifier = EmailNotifier(
        host="smtp.example.com",
        port=465,
        username="bot@example.com",
        password="pw-secret",
        use_tls=True,
        sender="finops@example.com",
        recipients="a@example.com, b@example.com",
    )
    result = notifier.send(MESSAGE)

    assert (result.channel, result.ok, result.skipped) == ("email", True, False)
    assert result.detail == "已发送"
    assert len(FakeSMTP.instances) == 1
    client = FakeSMTP.instances[0]
    assert (client.host, client.port, client.timeout) == ("smtp.example.com", 465, 5)
    assert client.login_args == ("bot@example.com", "pw-secret")
    assert len(client.sent) == 1
    mail = client.sent[0]
    assert mail["Subject"] == MESSAGE.title
    assert mail["From"] == "finops@example.com"
    assert mail["To"] == "a@example.com, b@example.com"
    assert MESSAGE.content in mail.get_content()


def test_email_defaults_sender_and_skips_login_without_credentials() -> None:
    notifier = EmailNotifier(
        host="smtp.example.com",
        port=587,
        username="bot@example.com",
        password="",
        use_tls=False,
        recipients="ops@example.com",
    )
    result = notifier.send(MESSAGE)

    assert result.ok is True
    client = FakeSMTP.instances[0]
    assert (client.port, client.timeout) == (587, 5)
    assert client.login_args is None
    assert client.sent[0]["From"] == "bot@example.com"

    anon = EmailNotifier(
        host="smtp.example.com", use_tls=True, recipients="ops@example.com"
    ).send(MESSAGE)
    assert anon.ok is True
    assert FakeSMTP.instances[1].sent[0]["From"] == "finops-agent@localhost"


def test_email_exception_isolated_and_password_not_leaked() -> None:
    FakeSMTP.error = OSError("auth failed with pw-secret")
    notifier = EmailNotifier(
        host="smtp.example.com",
        username="bot@example.com",
        password="pw-secret",
        use_tls=True,
        recipients="ops@example.com",
    )
    result = notifier.send(MESSAGE)

    assert result.channel == "email"
    assert result.ok is False
    assert result.skipped is False
    assert result.detail == "发送失败: OSError"
    assert "pw-secret" not in result.detail


# ---------- 组合通道 ----------


class BrokenChannel:
    def send(self, message: NotificationMessage) -> NotificationChannelResult:
        raise ValueError("boom-internal")


class HealthyChannel:
    CHANNEL_NAME = "healthy"

    def send(self, message: NotificationMessage) -> NotificationChannelResult:
        return NotificationChannelResult(channel="healthy", ok=True, detail="已发送")


def test_composite_isolates_channel_exception_and_continues() -> None:
    results = CompositeNotifier([BrokenChannel(), HealthyChannel()]).send(MESSAGE)

    assert len(results) == 2
    broken, healthy = results
    assert broken.channel == "brokenchannel"
    assert broken.ok is False
    assert broken.skipped is False
    assert broken.detail == "发送失败: ValueError"
    assert "boom-internal" not in broken.detail
    assert healthy.channel == "healthy"
    assert healthy.ok is True
    assert healthy.detail == "已发送"
