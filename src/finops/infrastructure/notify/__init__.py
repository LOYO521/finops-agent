"""预算告警通知适配器：钉钉 / 邮件 / Webhook 组合，配置从环境变量读取。"""

from __future__ import annotations

from finops.core.config import get_settings
from finops.domain.budget.ports import NotificationPort
from finops.infrastructure.notify.composite import CompositeNotifier
from finops.infrastructure.notify.dingtalk import DingTalkNotifier
from finops.infrastructure.notify.email import EmailNotifier
from finops.infrastructure.notify.webhook import WebhookNotifier


def build_notifier() -> NotificationPort:
    """按 settings 组装三通道通知器（未配置的通道运行期如实返回 skipped）。"""
    settings = get_settings()
    return CompositeNotifier(
        [
            DingTalkNotifier(settings.notify_dingtalk_webhook),
            WebhookNotifier(settings.notify_webhook_url, settings.notify_webhook_token),
            EmailNotifier(
                host=settings.notify_smtp_host,
                port=settings.notify_smtp_port,
                username=settings.notify_smtp_user,
                password=settings.notify_smtp_password,
                use_tls=settings.notify_smtp_use_tls,
                sender=settings.notify_email_from,
                recipients=settings.notify_email_to,
            ),
        ]
    )


__all__ = [
    "CompositeNotifier",
    "DingTalkNotifier",
    "EmailNotifier",
    "WebhookNotifier",
    "build_notifier",
]
