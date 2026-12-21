"""knowledge.search_best_practice —— 检索 FinOps 最佳实践知识库。"""

from __future__ import annotations

from pydantic import BaseModel, Field

from finops.composition.container import knowledge_service
from finops.core.errors import AppError
from finops.skills.base import BaseSkill, SkillError
from finops.skills.registry import register


class SearchBestPracticeInput(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


class KnowledgeHit(BaseModel):
    chunk_id: str
    text: str
    source: str
    title: str
    score: float
    url: str = ""


class SearchBestPracticeOutput(BaseModel):
    hits: list[KnowledgeHit]


class SearchBestPracticeSkill(BaseSkill):
    name = "search_best_practice"
    description = "在 FinOps 知识库中检索最佳实践切片，返回文本、来源与相似度。"
    input_model = SearchBestPracticeInput
    output_model = SearchBestPracticeOutput

    async def run(  # type: ignore[override]
        self, payload: SearchBestPracticeInput
    ) -> SearchBestPracticeOutput:
        try:
            result = await knowledge_service().search(payload.query, top_k=payload.top_k)
        except AppError as exc:
            raise SkillError(exc.code, exc.message) from exc
        return SearchBestPracticeOutput(
            hits=[
                KnowledgeHit(
                    chunk_id=hit.chunk_id,
                    text=hit.text,
                    source=hit.source,
                    title=hit.title,
                    score=hit.score,
                    url=hit.url,
                )
                for hit in result.hits
            ]
        )


register(SearchBestPracticeSkill())
