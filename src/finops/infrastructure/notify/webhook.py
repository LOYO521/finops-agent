"""通用 Webhook 通知通道：POST JSON，可选 Bearer Token。"""

from __future__ import annotations

from typing import Any

import httpx

from finops.domain.budget.model import NotificationChannelResult, NotificationMessage

CHANNEL_NAME = "webhook"
_TIMEOUT_SECONDS = 5.0


class WebhookNotifier:
    """通用 Webhook；失败不抛出且不泄露 URL/token。"""

    def __init__(self, url: str, token: str = "") -> None:
        self._url = (url or "").strip()
        self._token = (token or "").strip()

    def send(self, message: NotificationMessage) -> NotificationChannelResult:
        if not self._url:
            return NotificationChannelResult(
                channel=CHANNEL_NAME, ok=False, skipped=True, detail="未配置 Webhook"
            )
        payload: dict[str, Any] = {
            "title": message.title,
            "content": message.content,
            "owner": message.owner,
        }
        headers = {"Content-Type": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        try:
            response = httpx.post(
                self._url, json=payload, headers=headers, timeout=_TIMEOUT_SECONDS
            )
        except Exception as exc:  # noqa: BLE001 - 通知失败不能阻断主流程
            return NotificationChannelResult(
                channel=CHANNEL_NAME,
                ok=False,
                detail=f"请求失败: {type(exc).__name__}",
            )
        if response.status_code < 200 or response.status_code >= 300:
            return NotificationChannelResult(
                channel=CHANNEL_NAME, ok=False, detail=f"HTTP {response.status_code}"
            )
        return NotificationChannelResult(channel=CHANNEL_NAME, ok=True, detail="已发送")


__all__ = ["WebhookNotifier"]
