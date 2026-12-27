"""邮件（SMTP）通知通道：未配置主机或收件人返回 skipped。"""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from finops.domain.budget.model import NotificationChannelResult, NotificationMessage

CHANNEL_NAME = "email"
_TIMEOUT_SECONDS = 5


class EmailNotifier:
    """SMTP 邮件通知；失败不抛出且不泄露账号密码。"""

    def __init__(
        self,
        *,
        host: str,
        port: int = 465,
        username: str = "",
        password: str = "",
        use_tls: bool = True,
        sender: str = "",
        recipients: str = "",
    ) -> None:
        self._host = (host or "").strip()
        self._port = int(port)
        self._username = (username or "").strip()
        self._password = password or ""
        self._use_tls = bool(use_tls)
        self._sender = (sender or "").strip() or self._username
        self._recipients = [item.strip() for item in (recipients or "").split(",") if item.strip()]

    def send(self, message: NotificationMessage) -> NotificationChannelResult:
        if not self._host or not self._recipients:
            return NotificationChannelResult(
                channel=CHANNEL_NAME, ok=False, skipped=True, detail="未配置 SMTP 或收件人"
            )
        mail = EmailMessage()
        mail["Subject"] = message.title
        mail["From"] = self._sender or "finops-agent@localhost"
        mail["To"] = ", ".join(self._recipients)
        mail.set_content(message.content)
        try:
            if self._use_tls:
                with smtplib.SMTP_SSL(
                    self._host, self._port, timeout=_TIMEOUT_SECONDS
                ) as client:
                    if self._username and self._password:
                        client.login(self._username, self._password)
                    client.send_message(mail)
            else:
                with smtplib.SMTP(self._host, self._port, timeout=_TIMEOUT_SECONDS) as client:
                    if self._username and self._password:
                        client.login(self._username, self._password)
                    client.send_message(mail)
        except Exception as exc:  # noqa: BLE001 - 通知失败不能阻断主流程
            return NotificationChannelResult(
                channel=CHANNEL_NAME,
                ok=False,
                detail=f"发送失败: {type(exc).__name__}",
            )
        return NotificationChannelResult(channel=CHANNEL_NAME, ok=True, detail="已发送")


__all__ = ["EmailNotifier"]
