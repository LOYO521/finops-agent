"""知识库检索/问答模型（契约见 specs/003-api-contract.md §5）。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class KnowledgeSearchIn(BaseModel):
    query: str = Field(min_length=1, max_length=512)
    top_k: int = Field(default=5, ge=1, le=20)


class KnowledgeHitOut(BaseModel):
    chunk_id: str
    text: str
    source: str
    title: str
    score: float
    url: str = ""
    graph: bool = False
    rrf_score: float | None = None
    rrf_rank: int | None = None


class KnowledgeSearchOut(BaseModel):
    hits: list[KnowledgeHitOut]


class KnowledgeAskIn(BaseModel):
    question: str = Field(min_length=1, max_length=512)
    top_k: int = Field(default=5, ge=1, le=20)


class CitationOut(BaseModel):
    chunk_id: str | None = None
    source: str | None = None
    title: str | None = None
    url: str | None = None


class KnowledgeAskOut(BaseModel):
    answer: str
    citations: list[CitationOut]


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
    source: str
    name: str
    title: str = ""
    url: str = ""
    kind: str
    size_bytes: int
    chunks: int


class KnowledgeDeleteOut(BaseModel):
    source: str
    removed: bool = True
