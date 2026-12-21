"""Skill 协议：所有能力单元继承 BaseSkill 并在 registry 注册。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

from pydantic import BaseModel


class SkillError(Exception):
    """skill 业务异常，错误码会进入 Agent 事件与 API 响应。"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class BaseSkill(ABC):
    name: ClassVar[str]
    description: ClassVar[str]
    input_model: ClassVar[type[BaseModel]]
    output_model: ClassVar[type[BaseModel]]

    @abstractmethod
    async def run(self, payload: BaseModel) -> BaseModel: ...

    def describe(self) -> dict[str, Any]:
        """生成 LLM 工具描述（name / description / JSON Schema）。"""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_model.model_json_schema(),
        }
