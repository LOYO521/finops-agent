"""RAG 问答与引用出处传播单测。"""

from __future__ import annotations

from finops.rag import pipeline
from finops.skills.knowledge.search_best_practice import KnowledgeHit


def test_citations_include_url() -> None:
    citations = pipeline._citations(
        [
            {
                "chunk_id": "c-1",
                "source": "aliyun/savings.md",
                "title": "什么是节省计划",
                "url": "https://help.aliyun.com/zh/ecs/savings-plans",
            },
            {"chunk_id": "c-2", "source": "a.md", "title": "无出处"},
        ]
    )
    assert citations[0]["url"] == "https://help.aliyun.com/zh/ecs/savings-plans"
    assert citations[1]["url"] is None


def test_source_line_contains_url_when_present() -> None:
    line = pipeline._source_line(
        {
            "source": "aliyun/savings.md",
            "title": "什么是节省计划",
            "url": "https://help.aliyun.com/zh/ecs/savings-plans",
        }
    )
    assert line == (
        "aliyun/savings.md / 什么是节省计划 / https://help.aliyun.com/zh/ecs/savings-plans"
    )
    assert pipeline._source_line({"source": "a.md", "title": "A"}) == "a.md / A"


def test_skill_hit_carries_url() -> None:
    hit = KnowledgeHit(
        chunk_id="c-1",
        text="内容",
        source="aliyun/savings.md",
        title="什么是节省计划",
        score=0.9,
        url="https://help.aliyun.com/zh/ecs/savings-plans",
    )
    assert hit.model_dump()["url"] == "https://help.aliyun.com/zh/ecs/savings-plans"


def test_citations_include_doc_id() -> None:
    citations = pipeline._citations(
        [
            {
                "chunk_id": "c-1",
                "doc_id": "doc-001",
                "source": "aliyun/savings.md",
                "title": "节省计划",
                "url": "",
            },
            {"chunk_id": "c-2", "source": "a.md", "title": "无 id"},
        ]
    )
    assert citations[0]["doc_id"] == "doc-001"
    assert citations[0]["url"] is None
    assert citations[1]["doc_id"] is None


async def test_answer_forwards_filters_and_reports_degraded_hint(
    app_env, monkeypatch
) -> None:
    calls: list[dict[str, object]] = []

    async def fake_search(query: str, top_k: int = 5, filters=None):
        calls.append({"query": query, "top_k": top_k, "filters": filters})
        return [
            {
                "chunk_id": "c-1",
                "doc_id": "doc-1",
                "source": "aliyun/a.md",
                "title": "低分片段",
                "url": "",
                "score": 0.4,
                "text": "上下文内容",
            }
        ]

    async def fake_generate(question: str, hits: list[dict]) -> dict:
        return {
            "answer": "基于上下文",
            "citations": pipeline._citations(hits),
            "mode": "grounded",
        }

    monkeypatch.setattr(pipeline.retriever, "search", fake_search)
    monkeypatch.setattr(pipeline, "generate", fake_generate)

    result = await pipeline.answer(
        "标签规范", top_k=3, filters={"category": "aliyun"}
    )

    assert calls == [
        {"query": "标签规范", "top_k": 3, "filters": {"category": "aliyun"}}
    ]
    assert result["answer"] == "基于上下文"
    assert result["citations"][0]["doc_id"] == "doc-1"
    assert result["degraded"] is True
    assert result["hint"] == "coverage_low"


async def test_answer_without_hits_returns_no_answer_and_coverage_low(
    app_env, monkeypatch
) -> None:
    async def empty_search(query: str, top_k: int = 5, filters=None):
        return []

    monkeypatch.setattr(pipeline.retriever, "search", empty_search)

    result = await pipeline.answer("不存在的问题", top_k=3)

    assert result["answer"] == pipeline.NO_ANSWER
    assert result["citations"] == []
    assert result["hint"] == "coverage_low"
