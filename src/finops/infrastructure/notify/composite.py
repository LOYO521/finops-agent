"""组合通知器：按顺序扇出到多个通道，确保单通道异常不影响其他通道。"""

from __future__ import annotations

from collections.abc import Sequence

from finops.domain.budget.model import NotificationChannelResult, NotificationMessage
from finops.domain.budget.ports import NotificationPort


class CompositeNotifier(NotificationPort):
    """依次调用各通道并汇总结果；通道实现应自带异常兜底，这里再防护一层。"""

    def __init__(self, channels: Sequence[object]) -> None:
        self._channels = list(channels)

    def send(self, message: NotificationMessage) -> Sequence[NotificationChannelResult]:
        results: list[NotificationChannelResult] = []
        for channel in self._channels:
            name = getattr(channel, "CHANNEL_NAME", None) or type(channel).__name__.lower()
            try:
                result = channel.send(message)  # type: ignore[attr-defined]
            except Exception as exc:  # noqa: BLE001 - 防御性兜底
                result = NotificationChannelResult(
                    channel=str(name), ok=False, detail=f"发送失败: {type(exc).__name__}"
                )
            results.append(result)
        return tuple(results)


__all__ = ["CompositeNotifier"]
