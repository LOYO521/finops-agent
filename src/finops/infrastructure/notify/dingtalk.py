"""钉钉机器人通知通道：POST webhook，未配置返回 skipped。"""

from __future__ import annotations

from typing import Any

import httpx

from finops.domain.budget.model import NotificationChannelResult, NotificationMessage

CHANNEL_NAME = "dingtalk"
_TIMEOUT_SECONDS = 5.0


class DingTalkNotifier:
    """钉钉自定义机器人（text 消息）；失败不抛出且不泄露 webhook 地址。"""

    def __init__(self, webhook_url: str) -> None:
        self._webhook_url = (webhook_url or "").strip()

    def send(self, message: NotificationMessage) -> NotificationChannelResult:
        if not self._webhook_url:
            return NotificationChannelResult(
                channel=CHANNEL_NAME, ok=False, skipped=True, detail="未配置钉钉 Webhook"
            )
        payload: dict[str, Any] = {
            "msgtype": "text",
            "text": {"content": f"{message.title}\n{message.content}"},
        }
        try:
            response = httpx.post(self._webhook_url, json=payload, timeout=_TIMEOUT_SECONDS)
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
        try:
            body = response.json()
        except ValueError:
            body = {}
        errcode = body.get("errcode", 0) if isinstance(body, dict) else 0
        if errcode not in (0, None):
            return NotificationChannelResult(
                channel=CHANNEL_NAME, ok=False, detail=f"errcode={errcode}"
            )
        return NotificationChannelResult(channel=CHANNEL_NAME, ok=True, detail="已发送")


__all__ = ["DingTalkNotifier"]
