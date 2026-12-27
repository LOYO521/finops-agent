"""知识文档上传/列表/删除与引用出处 API 集成测试（Milvus 用替身桩）。"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

import pymupdf
import pytest
from docx import Document

from finops.db.milvus.client import MilvusUnavailable


def _knowledge_dir() -> Path:
    from finops.core.config import get_settings

    return get_settings().knowledge_dir


def _pdf_bytes() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Release idle ECS instances and buy savings plans.", fontsize=12)
    document.set_metadata({"title": "Cost Guide PDF"})
    data = document.tobytes()
    document.close()
    return data


def _docx_bytes() -> bytes:
    document = Document()
    document.add_heading("成本治理手册", level=1)
    document.add_paragraph("优先释放闲置资源，再评估节省计划。")
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_list_documents_returns_metadata(client) -> None:
    root = _knowledge_dir()
    aliyun = root / "aliyun"
    aliyun.mkdir(parents=True)
    (aliyun / "ecs-savings-plans.md").write_text(
        "---\n"
        'title: "什么是节省计划"\n'
        'url: "https://help.aliyun.com/zh/ecs/savings-plans"\n'
        "---\n\n"
        "# 什么是节省计划\n\n正文内容。\n",
        encoding="utf-8",
    )
    uploads = root / "uploads"
    uploads.mkdir(parents=True)
    (uploads / "sample.txt").write_text("纯文本知识", encoding="utf-8")

    response = client.get("/api/v1/knowledge/documents")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    by_source = {item["source"]: item for item in data["items"]}
    savings = by_source["aliyun/ecs-savings-plans.md"]
    assert savings["title"] == "什么是节省计划"
    assert savings["url"] == "https://help.aliyun.com/zh/ecs/savings-plans"
    assert savings["kind"] == "md"
    assert savings["size_bytes"] > 0
    assert by_source["uploads/sample.txt"]["kind"] == "txt"
    assert by_source["uploads/sample.txt"]["title"] == "sample"


def test_upload_markdown_incremental_and_overwrite(client, monkeypatch) -> None:
    indexed: list[Path] = []

    async def fake_index(path: Path, knowledge_dir: Path | None = None) -> dict[str, int]:
        indexed.append(path)
        return {"files": 1, "chunks": 4, "rebuilt": 0}

    monkeypatch.setattr(
        "finops.infrastructure.gateway.rag.knowledge_gateway.ingest.index_file", fake_index
    )
    content = (
        "---\n"
        'title: "团队知识"\n'
        'url: "https://example.com/team-knowledge"\n'
        "---\n\n"
        "# 团队知识\n\n## 标签规范\n\n部门标签用于分账。\n"
    ).encode()
    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("团队 文档.md", content, "text/markdown")},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["source"] == "uploads/团队_文档.md"
    assert data["title"] == "团队知识"
    assert data["url"] == "https://example.com/team-knowledge"
    assert data["kind"] == "md"
    assert data["chunks"] == 4
    saved = _knowledge_dir() / "uploads" / "团队_文档.md"
    assert saved.read_text(encoding="utf-8") == content.decode()
    assert indexed == [saved]


def test_upload_pdf_and_docx_parse_real_documents(client, monkeypatch) -> None:
    async def fake_index(path: Path, knowledge_dir: Path | None = None) -> dict[str, int]:
        return {"files": 1, "chunks": 2, "rebuilt": 0}

    monkeypatch.setattr(
        "finops.infrastructure.gateway.rag.knowledge_gateway.ingest.index_file", fake_index
    )
    pdf = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("ecs-cost.pdf", _pdf_bytes(), "application/pdf")},
    )
    assert pdf.status_code == 201
    assert pdf.json()["kind"] == "pdf"
    assert pdf.json()["title"] == "Cost Guide PDF"
    assert (Path(_knowledge_dir()) / "uploads" / "ecs-cost.pdf").is_file()

    docx = client.post(
        "/api/v1/knowledge/documents",
        files={
            "file": (
                "cost.docx",
                _docx_bytes(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert docx.status_code == 201
    assert docx.json()["kind"] == "docx"
    assert docx.json()["title"] == "成本治理手册"


def test_upload_rejects_invalid_type_empty_and_corrupted(client, monkeypatch) -> None:
    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("tool.exe", b"MZ", "application/octet-stream")},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"

    empty = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("empty.md", b"", "text/markdown")},
    )
    assert empty.status_code == 422
    assert empty.json()["code"] == "VALIDATION_ERROR"

    broken = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("broken.pdf", b"not a pdf", "application/pdf")},
    )
    assert broken.status_code == 422
    assert broken.json()["code"] == "VALIDATION_ERROR"
    uploads = _knowledge_dir() / "uploads"
    assert not (uploads / "broken.pdf").exists()


def test_upload_parse_failure_restores_previous_document(client, monkeypatch) -> None:
    async def fake_index(path: Path, knowledge_dir: Path | None = None) -> dict[str, int]:
        return {"files": 1, "chunks": 1, "rebuilt": 0}

    monkeypatch.setattr(
        "finops.infrastructure.gateway.rag.knowledge_gateway.ingest.index_file", fake_index
    )
    good = "# 旧版本\n\n旧内容。\n".encode()
    first = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("guide.md", good, "text/markdown")},
    )
    assert first.status_code == 201

    bad = b"---\ntitle: empty\n---\n"
    second = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("guide.md", bad, "text/markdown")},
    )
    assert second.status_code == 422
    saved = _knowledge_dir() / "uploads" / "guide.md"
    assert saved.read_bytes() == good


def test_upload_milvus_unavailable_returns_503_and_rolls_back(client, monkeypatch) -> None:
    async def unavailable(path: Path, knowledge_dir: Path | None = None) -> dict[str, int]:
        raise MilvusUnavailable("connection refused")

    monkeypatch.setattr(
        "finops.infrastructure.gateway.rag.knowledge_gateway.ingest.index_file", unavailable
    )
    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("rollback.md", b"# Rollback\n\ncontent", "text/markdown")},
    )
    assert response.status_code == 503
    assert response.json()["code"] == "MILVUS_UNAVAILABLE"
    assert not (_knowledge_dir() / "uploads" / "rollback.md").exists()


def test_delete_document_removes_file_and_vectors(client, monkeypatch) -> None:
    removed: list[str] = []

    def fake_remove(source: str) -> int:
        removed.append(source)
        return 2

    monkeypatch.setattr(
        "finops.infrastructure.gateway.rag.knowledge_gateway.ingest.remove_document", fake_remove
    )
    uploads = _knowledge_dir() / "uploads"
    uploads.mkdir(parents=True)
    target = uploads / "old.md"
    target.write_text("# Old\n\n内容", encoding="utf-8")

    response = client.delete("/api/v1/knowledge/documents", params={"source": "uploads/old.md"})
    assert response.status_code == 200
    assert response.json() == {"source": "uploads/old.md", "removed": True}
    assert removed == ["uploads/old.md"]
    assert not target.exists()

    missing = client.delete("/api/v1/knowledge/documents", params={"source": "uploads/old.md"})
    assert missing.status_code == 404
    assert missing.json()["code"] == "NOT_FOUND"

    traversal = client.delete("/api/v1/knowledge/documents", params={"source": "../secret.md"})
    assert traversal.status_code == 422
    assert traversal.json()["code"] == "VALIDATION_ERROR"


def test_delete_document_milvus_failure_keeps_file(client, monkeypatch) -> None:
    def failing(source: str) -> int:
        raise MilvusUnavailable("connection refused")

    monkeypatch.setattr(
        "finops.infrastructure.gateway.rag.knowledge_gateway.ingest.remove_document", failing
    )
    uploads = _knowledge_dir() / "uploads"
    uploads.mkdir(parents=True)
    target = uploads / "keep.md"
    target.write_text("# Keep\n\n内容", encoding="utf-8")

    response = client.delete("/api/v1/knowledge/documents", params={"source": "uploads/keep.md"})
    assert response.status_code == 503
    assert response.json()["code"] == "MILVUS_UNAVAILABLE"
    assert target.exists()


def test_search_and_ask_expose_citation_url(client, monkeypatch) -> None:
    url = "https://help.aliyun.com/zh/ecs/savings-plans"

    async def fake_search(query: str, top_k: int = 5) -> list[dict[str, Any]]:
        return [
            {
                "chunk_id": "c-1",
                "text": "节省计划抵扣按量付费账单。",
                "source": "aliyun/ecs-savings-plans.md",
                "title": "什么是节省计划",
                "score": 0.91,
                "url": url,
            }
        ]

    async def fake_answer(question: str, top_k: int = 5) -> dict[str, Any]:
        return {
            "answer": "节省计划可以抵扣按量付费账单。[1]",
            "citations": [
                {
                    "chunk_id": "c-1",
                    "source": "aliyun/ecs-savings-plans.md",
                    "title": "什么是节省计划",
                    "url": url,
                }
            ],
        }

    monkeypatch.setattr("finops.rag.retriever.search", fake_search)
    monkeypatch.setattr("finops.rag.pipeline.answer", fake_answer)

    search = client.post("/api/v1/knowledge/search", json={"query": "节省计划", "top_k": 3})
    assert search.status_code == 200
    assert search.json()["hits"][0]["url"] == url

    ask = client.post("/api/v1/knowledge/ask", json={"question": "节省计划是什么？"})
    assert ask.status_code == 200
    assert ask.json()["citations"][0]["url"] == url


@pytest.mark.parametrize("source", ["", "../x.md", "/etc/passwd"])
def test_delete_rejects_bad_source(client, source: str) -> None:
    response = client.delete("/api/v1/knowledge/documents", params={"source": source})
    assert response.status_code in {422, 404}
