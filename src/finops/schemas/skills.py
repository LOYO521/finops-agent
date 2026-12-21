"""Skills 目录模型。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class SkillOut(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any]
    doc: str


class SkillListOut(BaseModel):
    items: list[SkillOut]
