"""RAG 问答流水线：检索 → 组装上下文 → LLM 生成（带引用）。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from finops.core.prompts import render_prompt
from finops.integrations.llm.client import LLMClient, LLMError
from finops.rag import retriever

NO_ANSWER = "知识库中未找到相关内容。"
RAG_PROMPT_NAME = "rag/answer_grounded"
RAG_SYSTEM_PROMPT = "你是 FinOps 知识库助手，严格基于给定上下文回答。"


def _citations(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "chunk_id": hit.get("chunk_id"),
            "doc_id": hit.get("doc_id") or None,
            "source": hit.get("source"),
            "title": hit.get("title"),
            "url": hit.get("url") or None,
        }
        for hit in hits
    ]


def _source_line(hit: dict[str, Any]) -> str:
    parts = [str(hit.get("source") or ""), str(hit.get("title") or "")]
    url = str(hit.get("url") or "")
    if url:
        parts.append(url)
    return " / ".join(part for part in parts if part)


def build_context(hits: list[dict[str, Any]]) -> str:
    return "\n\n".join(
        f"[{index}] {hit.get('text', '')}\n（来源：{_source_line(hit)}）"
        for index, hit in enumerate(hits, start=1)
    )


def build_prompt(question: str, hits: list[dict[str, Any]]) -> str:
    return render_prompt(RAG_PROMPT_NAME, context=build_context(hits), question=question)


async def generate(question: str, hits: list[dict[str, Any]]) -> dict[str, Any]:
    """在已选中的上下文切片上执行检索增强生成，返回 answer/citations/mode。"""
    if not hits:
        return {"answer": NO_ANSWER, "citations": [], "mode": "no_hits"}

    prompt = build_prompt(question, hits)
    llm = LLMClient()
    if not llm.configured:
        key_name = "DEEPSEEK_API_KEY" if llm.provider == "deepseek" else "DASHSCOPE_API_KEY"
        return {
            "answer": f"未配置 {key_name}，无法生成回答，请直接查看检索结果。",
            "citations": _citations(hits),
            "mode": "no_key",
        }
    try:
        text = await llm.complete(system=RAG_SYSTEM_PROMPT, user=prompt)
    except LLMError:
        return {
            "answer": "LLM 暂时不可用，请稍后重试或直接查看检索结果。",
            "citations": _citations(hits),
            "mode": "llm_error",
        }
    return {"answer": text.strip(), "citations": _citations(hits), "mode": "grounded"}


async def answer(
    question: str,
    top_k: int = 5,
    filters: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    if filters:
        hits = await retriever.search(question, top_k=top_k, filters=filters)
    else:
        hits = await retriever.search(question, top_k=top_k)
    result = await generate(question, hits)
    return {
        "answer": result["answer"],
        "citations": result["citations"],
        "degraded": retriever.search_degraded(),
        "hint": retriever.coverage_hint(hits),
    }
