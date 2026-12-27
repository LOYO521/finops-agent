"""知识库检索/问答/文档目录模型（契约见 specs/003-api-contract.md §5）。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class KnowledgeFiltersIn(BaseModel):
    category: str | None = Field(default=None, max_length=64)
    product: str | None = Field(default=None, max_length=64)
    phase: str | None = Field(default=None, max_length=32)
    doc_id: str | None = Field(default=None, max_length=64)
    tags: list[str] | None = None

    def as_filter_dict(self) -> dict[str, Any]:
        data = self.model_dump(exclude_none=True)
        return {
            key: value
            for key, value in data.items()
            if value not in (None, "", [])
        }


class KnowledgeSearchIn(BaseModel):
    query: str = Field(min_length=1, max_length=512)
    top_k: int = Field(default=5, ge=1, le=20)
    filters: KnowledgeFiltersIn | None = None


class KnowledgeEmbeddingOut(BaseModel):
    provider: str = "hash"
    model: str = "hash-embedder"
    dim: int = 0
    degraded: bool = True


class KnowledgeHitOut(BaseModel):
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


class KnowledgeSearchOut(BaseModel):
    hits: list[KnowledgeHitOut]
    degraded: bool = False
    embedding: KnowledgeEmbeddingOut | None = None
    hint: str | None = None
    filters: dict[str, Any] = Field(default_factory=dict)


class KnowledgeAskIn(BaseModel):
    question: str = Field(min_length=1, max_length=512)
    top_k: int = Field(default=5, ge=1, le=20)
    filters: KnowledgeFiltersIn | None = None


class CitationOut(BaseModel):
    chunk_id: str | None = None
    doc_id: str | None = None
    source: str | None = None
    title: str | None = None
    url: str | None = None


class KnowledgeAskOut(BaseModel):
    answer: str
    citations: list[CitationOut]
    degraded: bool = False
    hint: str | None = None


class KnowledgeDocumentOut(BaseModel):
    source: str
    name: str
    title: str = ""
    url: str = ""
    kind: str
    size_bytes: int
    updated_at: str


class KnowledgeDocumentsOut(BaseModel):
    items: list[KnowledgeDocumentOut]
    total: int


class KnowledgeUploadOut(BaseModel):
    doc_id: str = ""
    source: str
    name: str
    title: str = ""
    url: str = ""
    kind: str
    size_bytes: int
    chunks: int
    chunk_count: int = 0
    category: str = ""
    product: str = ""
    phase: str = ""
    tags: list[str] = Field(default_factory=list)
    status: str = "indexed"
    failure_reason: str | None = None
    updated_at: str = ""


class KnowledgeDeleteOut(BaseModel):
    source: str
    removed: bool = True


class KnowledgeDocumentDeleteOut(BaseModel):
    doc_id: str
    source: str
    removed: bool = True


class KnowledgeCatalogDocumentOut(BaseModel):
    doc_id: str
    source: str
    name: str = ""
    title: str = ""
    url: str = ""
    kind: str = ""
    size_bytes: int = 0
    category: str = "general"
    product: str = "general"
    phase: str = "general"
    tags: list[str] = Field(default_factory=list)
    status: str = "pending"
    chunk_count: int = 0
    failure_reason: str | None = None
    created_at: str = ""
    updated_at: str = ""
    indexed_at: str | None = None


class KnowledgeCatalogOut(BaseModel):
    items: list[KnowledgeCatalogDocumentOut]
    total: int


class KnowledgeRebuildAcceptedOut(BaseModel):
    task_id: str
    status: str = "pending"


class KnowledgeTaskOut(BaseModel):
    task_id: str
    status: str
    total_files: int = 0
    processed_files: int = 0
    indexed_files: int = 0
    failed_files: int = 0
    total_chunks: int = 0
    detail: str | None = None
    created_at: str = ""
    updated_at: str = ""


class KnowledgeRebuildIn(BaseModel):
    pass
