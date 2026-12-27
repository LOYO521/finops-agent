"""search_best_practice Skill 单测：过滤条件透传、新输出字段与错误翻译。"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from finops.core.errors import AppError
from finops.skills.base import SkillError
from finops.skills.knowledge import search_best_practice as module
from finops.skills.knowledge.search_best_practice import (
    KnowledgeFiltersInput,
    SearchBestPracticeInput,
    SearchBestPracticeSkill,
)


class FakeSearchService:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.fail: Exception | None = None
        self.result = SimpleNamespace(
            hits=[
                SimpleNamespace(
                    chunk_id="c-1",
                    text="正文",
                    source="aliyun/a.md",
                    title="标签规范",
                    score=0.82,
                    url="https://example.com/a",
                    doc_id="doc-1",
                    doc_title="成本治理手册",
                    rrf_score=0.031,
                    vector_score=0.82,
                    bm25_score=1.5,
                    category="aliyun",
                    product="ecs",
                    phase="optimize",
                    tags=["finops"],
                    updated_at="2026-12-01T00:00:00+00:00",
                )
            ],
            degraded=True,
            hint="coverage_low",
            embedding=SimpleNamespace(
                provider="hash",
                model="hash-embedder",
                dim=1024,
                degraded=True,
            ),
        )

    async def search(
        self,
        query: str,
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> Any:
        if self.fail is not None:
            raise self.fail
        self.calls.append({"query": query, "top_k": top_k, "filters": filters})
        return self.result


async def test_skill_maps_hits_and_degraded_metadata(monkeypatch) -> None:
    service = FakeSearchService()
    monkeypatch.setattr(module, "knowledge_service", lambda: service)
    skill = SearchBestPracticeSkill()

    output = await skill.run(
        SearchBestPracticeInput(
            query="标签规范",
            top_k=4,
            filters=KnowledgeFiltersInput(
                category="aliyun",
                product=" ",
                phase="optimize",
                tags=["finops", " "],
            ),
        )
    )

    assert service.calls == [
        {
            "query": "标签规范",
            "top_k": 4,
            "filters": {
                "category": "aliyun",
                "phase": "optimize",
                "tags": ["finops"],
            },
        }
    ]
    assert output.degraded is True
    assert output.hint == "coverage_low"
    assert output.embedding is not None
    assert output.embedding.provider == "hash"
    assert output.embedding.degraded is True
    assert output.embedding.dim == 1024
    hit = output.hits[0]
    assert hit.doc_id == "doc-1"
    assert hit.doc_title == "成本治理手册"
    assert hit.rrf_score == pytest.approx(0.031)
    assert hit.vector_score == pytest.approx(0.82)
    assert hit.bm25_score == pytest.approx(1.5)
    assert hit.category == "aliyun"
    assert hit.product == "ecs"
    assert hit.phase == "optimize"
    assert hit.tags == ["finops"]
    assert hit.updated_at == "2026-12-01T00:00:00+00:00"


async def test_skill_without_filters_uses_two_arg_search(monkeypatch) -> None:
    service = FakeSearchService()
    monkeypatch.setattr(module, "knowledge_service", lambda: service)
    skill = SearchBestPracticeSkill()

    output = await skill.run(SearchBestPracticeInput(query="降配", top_k=3))

    assert service.calls == [{"query": "降配", "top_k": 3, "filters": None}]
    assert output.hits[0].chunk_id == "c-1"


async def test_skill_translates_app_error(monkeypatch) -> None:
    service = FakeSearchService()
    service.fail = AppError(
        "MILVUS_UNAVAILABLE",
        "知识库暂不可用（connection refused），请先启动 Milvus 并执行 make index",
        503,
    )
    monkeypatch.setattr(module, "knowledge_service", lambda: service)
    skill = SearchBestPracticeSkill()

    with pytest.raises(SkillError) as excinfo:
        await skill.run(SearchBestPracticeInput(query="标签规范"))

    assert excinfo.value.code == "MILVUS_UNAVAILABLE"
    assert "Milvus" in excinfo.value.message


def test_skill_input_validation_and_filter_serialization() -> None:
    payload = SearchBestPracticeInput(
        query="成本",
        filters=KnowledgeFiltersInput(category=" aliyun ", tags=["finops", "ecs"]),
    )
    assert payload.filters is not None
    assert payload.filters.as_filter_dict() == {
        "category": "aliyun",
        "tags": ["finops", "ecs"],
    }
    with pytest.raises(ValueError):
        SearchBestPracticeInput(query="", top_k=1)
    with pytest.raises(ValueError):
        SearchBestPracticeInput(query="x", top_k=21)
