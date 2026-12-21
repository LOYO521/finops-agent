"""领域异常：不感知 HTTP 与传输层，由各边界负责翻译为 AppError / SkillError。"""

from __future__ import annotations


class DomainError(Exception):
    """领域规则被违反。code 供边界映射为 HTTP 状态或 Agent 事件错误码。"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
