"""Skills 目录接口：供前端与验收脚本核对能力清单。"""

from __future__ import annotations

from fastapi import APIRouter

from finops.schemas.skills import SkillListOut, SkillOut
from finops.skills import registry

router = APIRouter(tags=["skills"])


@router.get("/skills", response_model=SkillListOut)
async def list_skills() -> SkillListOut:
    return SkillListOut(
        items=[
            SkillOut(
                name=skill.name,
                description=skill.description,
                input_schema=skill.input_model.model_json_schema(),
                doc=f"docs/skills/{skill.name}.md",
            )
            for skill in registry.all_skills()
        ]
    )
