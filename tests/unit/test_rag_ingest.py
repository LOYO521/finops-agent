"""知识摄取增量逻辑单测（不依赖真实 Milvus）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from finops.rag import ingest
from finops.rag.loader import DocumentParseError


class FakeEmbedder:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [[0.1, 0.2] for _ in texts]


def _setup_milvus(
    monkeypatch: pytest.MonkeyPatch,
    *,
    needs_rebuild: bool = False,
) -> dict[str, Any]:
    events: dict[str, Any] = {
        "reset": 0,
        "deleted": [],
        "upserted": [],
        "needs_rebuild": needs_rebuild,
    }

    def reset() -> None:
        events["reset"] += 1

    def needs() -> bool:
        return bool(events["needs_rebuild"])

    def delete(source: str) -> int:
        events["deleted"].append(source)
        return 1

    def upsert(rows: list[dict[str, Any]]) -> int:
        events["upserted"].extend(rows)
        return len(rows)

    monkeypatch.setattr(ingest.milvus_client, "reset_collection", reset)
    monkeypatch.setattr(ingest.milvus_client, "needs_rebuild", needs)
    monkeypatch.setattr(ingest.milvus_client, "delete_chunks_by_source", delete)
    monkeypatch.setattr(ingest.milvus_client, "upsert_chunks", upsert)
    monkeypatch.setattr(ingest, "get_embedder", lambda: FakeEmbedder())
    return events


async def test_index_file_replaces_old_chunks_and_keeps_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    events = _setup_milvus(monkeypatch)
    doc = tmp_path / "aliyun" / "savings.md"
    doc.parent.mkdir(parents=True)
    doc.write_text(
        "---\n"
        'title: "什么是节省计划"\n'
        'url: "https://help.aliyun.com/zh/ecs/savings-plans"\n'
        "---\n\n"
        "# 什么是节省计划\n\n## 抵扣机制\n\n抵扣按量付费实例。\n",
        encoding="utf-8",
    )
    stats = await ingest.index_file(doc, knowledge_dir=tmp_path)
    assert stats["files"] == 1
    assert stats["chunks"] >= 1
    assert stats["rebuilt"] == 0
    assert events["deleted"] == ["aliyun/savings.md"]
    rows = events["upserted"]
    assert rows and all(row["source"] == "aliyun/savings.md" for row in rows)
    assert all(row["url"] == "https://help.aliyun.com/zh/ecs/savings-plans" for row in rows)


async def test_index_file_rejects_path_outside_knowledge_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _setup_milvus(monkeypatch)
    outside = tmp_path.parent / "outside.md"
    outside.write_text("# 外部文档\n\n内容", encoding="utf-8")
    root = tmp_path / "knowledge"
    root.mkdir()
    with pytest.raises(DocumentParseError, match="不在知识库目录内"):
        await ingest.index_file(outside, knowledge_dir=root)


async def test_index_file_rebuilds_whole_index_when_schema_outdated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    events = _setup_milvus(monkeypatch, needs_rebuild=True)
    doc = tmp_path / "guide.md"
    doc.write_text("# 指南\n\n## 标签\n\n部门标签用于分账。", encoding="utf-8")
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"not a pdf")

    stats = await ingest.index_file(doc, knowledge_dir=tmp_path)
    assert stats["rebuilt"] == 1
    assert stats["files"] == 1
    assert events["reset"] == 1
    assert events["deleted"] == []
    rows = events["upserted"]
    assert rows and rows[0]["source"] == "guide.md"


async def test_build_index_incremental_replaces_each_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    events = _setup_milvus(monkeypatch)
    (tmp_path / "a.md").write_text("# A\n\n## 小节\n\n内容一。", encoding="utf-8")
    (tmp_path / "b.md").write_text("# B\n\n## 小节\n\n内容二。", encoding="utf-8")
    (tmp_path / ".hidden.md").write_text("# 隐藏\n\n不应被索引。", encoding="utf-8")
    (tmp_path / "skip.pdf").write_bytes(b"broken")

    stats = await ingest.build_index(tmp_path, reset=False)
    assert stats["files"] == 2
    assert events["reset"] == 0
    assert sorted(events["deleted"]) == ["a.md", "b.md"]
    assert {row["source"] for row in events["upserted"]} == {"a.md", "b.md"}


async def test_build_index_reset_skips_unparseable_documents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    events = _setup_milvus(monkeypatch)
    (tmp_path / "a.md").write_text("# A\n\n内容。", encoding="utf-8")
    (tmp_path / "empty.md").write_text("---\ntitle: x\n---\n", encoding="utf-8")

    stats = await ingest.build_index(tmp_path, reset=True)
    assert stats == {"files": 1, "chunks": stats["chunks"]}
    assert events["reset"] == 1
    assert events["deleted"] == []


def test_remove_document_delegates_to_milvus(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ingest.milvus_client, "delete_chunks_by_source", lambda source: 3)
    assert ingest.remove_document("uploads/a.md") == 3


def test_remove_document_by_doc_id_delegates_to_milvus(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ingest.milvus_client, "delete_chunks_by_doc_id", lambda doc_id: 5)
    assert ingest.remove_document_by_doc_id("abcd1234") == 5


async def test_index_file_writes_new_scalar_metadata_and_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from finops.rag.loader import doc_id_for

    events = _setup_milvus(monkeypatch)
    doc = tmp_path / "aliyun" / "governance.md"
    doc.parent.mkdir(parents=True)
    doc.write_text(
        "---\n"
        'title: "成本治理手册"\n'
        "tags: [finops, governance]\n"
        "---\n\n"
        "# 成本治理手册\n\n## 标签规范\n\n部门标签用于分账，确保每个资源可追溯。\n",
        encoding="utf-8",
    )

    stats = await ingest.index_file(
        doc,
        knowledge_dir=tmp_path,
        metadata_overrides={
            "category": "aliyun",
            "product": "finops",
            "phase": "operate",
            "tags": ["自定义", "finops"],
        },
    )

    assert stats["chunks"] >= 1
    rows = events["upserted"]
    assert rows
    row = rows[0]
    assert row["doc_id"] == doc_id_for("aliyun/governance.md")
    assert row["doc_title"] == "成本治理手册"
    assert row["title"] == "标签规范"
    assert row["category"] == "aliyun"
    assert row["product"] == "finops"
    assert row["phase"] == "operate"
    assert row["tags"] == ["自定义", "finops"]
    assert row["updated_at"]
    assert row["chunk_index"] == 0
    assert row["text"].startswith("成本治理手册 > 标签规范\n")


async def test_build_index_emits_progress_events_and_counts_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from finops.rag.loader import doc_id_for

    _setup_milvus(monkeypatch)
    (tmp_path / "aliyun").mkdir()
    (tmp_path / "aliyun" / "a.md").write_text(
        "---\ntitle: \"A 指南\"\ntags:\n  - finops\n---\n\n# A 指南\n\n## 章节\n\n成本优化内容。\n",
        encoding="utf-8",
    )
    (tmp_path / "empty.md").write_text("---\ntitle: x\n---\n", encoding="utf-8")

    progress: list[dict[str, Any]] = []
    stats = await ingest.build_index(tmp_path, reset=True, on_progress=progress.append)

    assert progress[0]["event"] == "start"
    assert progress[0]["total_files"] == 2
    file_events = [event for event in progress if event["event"] == "file"]
    assert [event["source"] for event in file_events] == ["aliyun/a.md", "empty.md"]
    ok_event, failed_event = file_events
    assert ok_event["ok"] is True
    assert ok_event["processed_files"] == 1
    assert ok_event["indexed_files"] == 1
    assert ok_event["failed_files"] == 0
    assert ok_event["chunks"] >= 1
    assert ok_event["meta"]["doc_id"] == doc_id_for("aliyun/a.md")
    assert ok_event["meta"]["category"] == "aliyun"
    assert ok_event["meta"]["tags"] == ["finops"]
    assert failed_event["ok"] is False
    assert failed_event["processed_files"] == 2
    assert failed_event["indexed_files"] == 1
    assert failed_event["failed_files"] == 1
    assert "内容为空" in failed_event["error"]
    assert stats["files"] == 1
    assert stats["chunks"] == ok_event["chunks"]


async def test_build_index_ignores_progress_callback_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _setup_milvus(monkeypatch)
    (tmp_path / "a.md").write_text("# A\n\n## 章节\n\n内容。\n", encoding="utf-8")

    def broken(_event: dict[str, Any]) -> None:
        raise RuntimeError("callback bug")

    stats = await ingest.build_index(tmp_path, reset=True, on_progress=broken)
    assert stats["files"] == 1
