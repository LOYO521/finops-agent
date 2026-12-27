"""技术透视接口模型（契约见 specs/003-api-contract.md §9）。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from finops.schemas.knowledge import CitationOut


class RagTraceIn(BaseModel):
    query: str = Field(min_length=1, max_length=512)
    top_k: int = Field(default=5, ge=1, le=10)
    generate: bool = False


class PlanPreviewIn(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class RagEmbeddingOut(BaseModel):
    provider: str
    model: str
    dim: int
    degraded: bool


class RagHitOut(BaseModel):
    recall_rank: int
    rerank_rank: int | None = None
    chunk_id: str | None = None
    doc_id: str = ""
    doc_title: str = ""
    score: float = 0.0
    vector_score: float = 0.0
    bm25_score: float = 0.0
    sag2_score: float = 0.0
    rrf_score: float = 0.0
    source: str = ""
    title: str = ""
    url: str = ""
    chunk_index: int | None = None
    category: str = ""
    product: str = ""
    phase: str = ""
    tags: list[str] = Field(default_factory=list)
    updated_at: str = ""
    text_length: int = 0
    excerpt: str = ""
    drop_reason: str | None = None


class RagRecallOut(BaseModel):
    method: str
    index: str
    metric: str
    nprobe: int = 16
    ef: int | None = None
    rrf_k: int | None = None
    limit: int
    total: int
    vector_total: int = 0
    bm25_total: int = 0
    sag2_total: int = 0
    hits: list[RagHitOut] = Field(default_factory=list)


class RagRerankOut(BaseModel):
    method: str
    rule: str
    k: int | None = None
    max_per_source: int = 0
    top_k: int
    selected: list[RagHitOut] = Field(default_factory=list)
    dropped: list[RagHitOut] = Field(default_factory=list)


class RagPromptOut(BaseModel):
    name: str
    system: str
    user: str


class RagGenerationOut(BaseModel):
    mode: str
    answer: str = ""
    citations: list[CitationOut] = Field(default_factory=list)
    llm_configured: bool = False
    provider: str = ""
    model: str = ""


class RagSag2Out(BaseModel):
    enabled: bool = False
    mode: str = "fast"
    ok: bool = False
    total: int = 0
    error: str | None = None


class RagTraceOut(BaseModel):
    query: str
    top_k: int
    embedding: RagEmbeddingOut
    recall: RagRecallOut
    rerank: RagRerankOut
    prompt: RagPromptOut | None = None
    generation: RagGenerationOut
    hint: str | None = None
    degraded: bool = False
    engine: str = "milvus"
    sag2: RagSag2Out | None = None


class PlanStepOut(BaseModel):
    skill: str
    input: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""


class ExtractedOut(BaseModel):
    period: str
    tag_key: str
    window: str


class ReflectCandidateOut(BaseModel):
    skill: str
    matched: bool
    keywords: list[str] = Field(default_factory=list)
    condition: str = ""
    requires: list[str] = Field(default_factory=list)


class PlanLlmOut(BaseModel):
    configured: bool
    provider: str
    model: str
    will_try: bool
    note: str


class PlanPreviewOut(BaseModel):
    question: str
    extracted: ExtractedOut
    heuristic_steps: list[PlanStepOut] = Field(default_factory=list)
    reflect_candidates: list[ReflectCandidateOut] = Field(default_factory=list)
    llm: PlanLlmOut
    notes: list[str] = Field(default_factory=list)


class InsightRunOut(BaseModel):
    run_id: str
    question: str
    status: str
    created_at: datetime | None = None
    planner: str | None = None
    period: str | None = None
    planned_skills: list[str] = Field(default_factory=list)
    executed: list[dict[str, Any]] = Field(default_factory=list)
    reflect_added: list[str] = Field(default_factory=list)
    tool_calls: int = 0
    citations_count: int = 0
    rag_used: bool = False
    llm_used: bool = False
    warnings: list[str] = Field(default_factory=list)
    tech_tags: list[str] = Field(default_factory=list)
    answer_excerpt: str = ""


class InsightRunsOut(BaseModel):
    items: list[InsightRunOut] = Field(default_factory=list)
