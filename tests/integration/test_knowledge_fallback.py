"""Milvus 不可用时的降级行为（AC-04.4）。"""

from __future__ import annotations

from finops.db.milvus.client import MilvusUnavailable


def test_search_returns_503(client, monkeypatch) -> None:
    async def unavailable(*_args, **_kwargs):
        raise MilvusUnavailable("connection refused")

    monkeypatch.setattr("finops.rag.retriever.search", unavailable)
    response = client.post("/api/v1/knowledge/search", json={"query": "标签规范"})
    assert response.status_code == 503
    assert response.json()["code"] == "MILVUS_UNAVAILABLE"


def test_ask_returns_503(client, monkeypatch) -> None:
    async def unavailable(*_args, **_kwargs):
        raise MilvusUnavailable("connection refused")

    monkeypatch.setattr("finops.rag.pipeline.answer", unavailable)
    response = client.post("/api/v1/knowledge/ask", json={"question": "怎么降本？"})
    assert response.status_code == 503
    assert response.json()["code"] == "MILVUS_UNAVAILABLE"


def test_reindex_job_records_failure(client, monkeypatch) -> None:
    async def unavailable(*_args, **_kwargs):
        raise MilvusUnavailable("connection refused")

    monkeypatch.setattr("finops.rag.ingest.build_index", unavailable)
    response = client.post("/api/v1/knowledge/reindex", json={})
    assert response.status_code == 202
    job_id = response.json()["job_id"]

    import time

    deadline = time.time() + 10
    status = "running"
    while time.time() < deadline:
        status = client.get(f"/api/v1/jobs/{job_id}").json()["status"]
        if status != "running":
            break
        time.sleep(0.1)
    assert status == "failed"
