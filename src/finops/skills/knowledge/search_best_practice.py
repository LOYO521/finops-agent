"""knowledge.search_best_practice —— 检索 FinOps 最佳实践知识库。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from finops.composition.container import knowledge_service
from finops.core.errors import AppError
from finops.skills.base import BaseSkill, SkillError
from finops.skills.registry import register


class KnowledgeFiltersInput(BaseModel):
    category: str | None = Field(default=None, max_length=64)
    product: str | None = Field(default=None, max_length=64)
    phase: str | None = Field(default=None, max_length=64)
    doc_id: str | None = Field(default=None, max_length=64)
    tags: list[str] = Field(default_factory=list)

    def as_filter_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {}
        for key in ("category", "product", "phase", "doc_id"):
            value = getattr(self, key)
            if value is not None and str(value).strip():
                data[key] = str(value).strip()
        tags = [item.strip() for item in self.tags if item and item.strip()]
        if tags:
            data["tags"] = tags
        return data


class SearchBestPracticeInput(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)
    filters: KnowledgeFiltersInput | None = None


class KnowledgeHit(BaseModel):
    chunk_id: str
    text: str
    source: str
    title: str
    score: float
    url: str = ""
    doc_id: str = ""
    doc_title: str = ""
    rrf_score: float = 0.0
    vector_score: float = 0.0
    bm25_score: float = 0.0
    sag2_score: float = 0.0
    category: str = ""
    product: str = ""
    phase: str = ""
    tags: list[str] = Field(default_factory=list)
    updated_at: str = ""


class SkillEmbeddingOut(BaseModel):
    provider: str = "hash"
    model: str = "hash-embedder"
    dim: int = 0
    degraded: bool = True


class SearchBestPracticeOutput(BaseModel):
    hits: list[KnowledgeHit]
    degraded: bool = False
    embedding: SkillEmbeddingOut | None = None
    hint: str | None = None


class SearchBestPracticeSkill(BaseSkill):
    name = "search_best_practice"
    description = (
        "在 FinOps 知识库中混合检索（BM25 + 向量 + 可选 SAG2 三路 RRF）最佳实践切片，"
        "返回文本、来源与相似度。"
    )
    input_model = SearchBestPracticeInput
    output_model = SearchBestPracticeOutput

    async def run(  # type: ignore[override]
        self, payload: SearchBestPracticeInput
    ) -> SearchBestPracticeOutput:
        service = knowledge_service()
        filters = payload.filters.as_filter_dict() if payload.filters else None
        try:
            if filters:
                result = await service.search(
                    payload.query, top_k=payload.top_k, filters=filters
                )
            else:
                result = await service.search(payload.query, top_k=payload.top_k)
        except AppError as exc:
            raise SkillError(exc.code, exc.message) from exc
        embedding = getattr(result, "embedding", None)
        return SearchBestPracticeOutput(
            hits=[
                KnowledgeHit(
                    chunk_id=hit.chunk_id,
                    text=hit.text,
                    source=hit.source,
                    title=hit.title,
                    score=hit.score,
                    url=hit.url,
                    doc_id=getattr(hit, "doc_id", "") or "",
                    doc_title=getattr(hit, "doc_title", "") or "",
                    rrf_score=float(getattr(hit, "rrf_score", 0.0) or 0.0),
                    vector_score=float(getattr(hit, "vector_score", 0.0) or 0.0),
                    bm25_score=float(getattr(hit, "bm25_score", 0.0) or 0.0),
                    sag2_score=float(getattr(hit, "sag2_score", 0.0) or 0.0),
                    category=getattr(hit, "category", "") or "",
                    product=getattr(hit, "product", "") or "",
                    phase=getattr(hit, "phase", "") or "",
                    tags=list(getattr(hit, "tags", []) or []),
                    updated_at=getattr(hit, "updated_at", "") or "",
                )
                for hit in result.hits
            ],
            degraded=bool(getattr(result, "degraded", False)),
            embedding=(
                SkillEmbeddingOut(
                    provider=str(getattr(embedding, "provider", "hash") or "hash"),
                    model=str(getattr(embedding, "model", "hash-embedder") or "hash-embedder"),
                    dim=int(getattr(embedding, "dim", 0) or 0),
                    degraded=bool(getattr(embedding, "degraded", True)),
                )
                if embedding is not None
                else None
            ),
            hint=getattr(result, "hint", None),
        )


register(SearchBestPracticeSkill())
