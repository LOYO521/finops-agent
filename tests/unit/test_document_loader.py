"""多格式文档解析与上传文件名清洗单测。"""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest
from docx import Document

from finops.rag.loader import (
    DocumentParseError,
    document_meta,
    parse_document,
    safe_upload_name,
)


def _write_minimal_pdf(path: Path, text: str = "ECS savings plan guide", title: str = "") -> None:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), text, fontsize=12)
    if title:
        document.set_metadata({"title": title})
    document.save(path)
    document.close()


def _write_minimal_docx(path: Path) -> None:
    document = Document()
    document.add_heading("成本优化指南", level=1)
    document.add_paragraph("释放闲置 ECS 实例，优先使用节省计划抵扣按量付费。")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "资源"
    table.cell(0, 1).text = "建议"
    table.cell(1, 0).text = "闲置 ECS"
    table.cell(1, 1).text = "释放或降配"
    document.save(str(path))


def test_parse_markdown_with_front_matter_extracts_title_and_url(tmp_path: Path) -> None:
    path = tmp_path / "savings.md"
    path.write_text(
        "---\n"
        'title: "什么是节省计划"\n'
        'url: "https://help.aliyun.com/zh/ecs/savings-plans"\n'
        "---\n\n"
        "## 抵扣机制\n\n节省计划抵扣按量付费账单。\n",
        encoding="utf-8",
    )
    parsed = parse_document(path)
    assert parsed.title == "什么是节省计划"
    assert parsed.url == "https://help.aliyun.com/zh/ecs/savings-plans"
    assert parsed.text.startswith("## 抵扣机制")
    assert "title:" not in parsed.text
    assert document_meta(path) == ("什么是节省计划", "https://help.aliyun.com/zh/ecs/savings-plans")


def test_parse_markdown_without_any_heading_prepends_title(tmp_path: Path) -> None:
    path = tmp_path / "guide.md"
    path.write_text("正文第一段。\n\n第二段。", encoding="utf-8")
    parsed = parse_document(path)
    assert parsed.title == "guide"
    assert parsed.text == "# guide\n\n正文第一段。\n\n第二段。"


def test_parse_markdown_uses_first_heading_as_title(tmp_path: Path) -> None:
    path = tmp_path / "guide2.md"
    path.write_text("正文第一段。\n\n## 小节\n\n内容。", encoding="utf-8")
    parsed = parse_document(path)
    assert parsed.title == "小节"
    assert parsed.text.startswith("正文第一段。")


def test_parse_plain_text_keeps_content(tmp_path: Path) -> None:
    path = tmp_path / "note.txt"
    path.write_text("第一行\n第二行\n", encoding="utf-8")
    parsed = parse_document(path)
    assert parsed.title == "note"
    assert parsed.text == "第一行\n第二行"
    assert document_meta(path) == ("note", "")


def test_parse_pdf_extracts_text_and_metadata_title(tmp_path: Path) -> None:
    path = tmp_path / "ecs.pdf"
    _write_minimal_pdf(path, "ECS savings plan guide", "节省计划手册")
    parsed = parse_document(path)
    assert parsed.title == "节省计划手册"
    assert parsed.text.startswith("# 节省计划手册")
    assert "ECS savings plan guide" in parsed.text
    assert document_meta(path) == ("ecs", "")


def test_parse_pdf_without_text_reports_ocr_hint(tmp_path: Path) -> None:
    path = tmp_path / "scan.pdf"
    document = pymupdf.open()
    document.new_page()
    document.save(path)
    document.close()
    with pytest.raises(DocumentParseError, match="OCR"):
        parse_document(path)


def test_parse_corrupted_pdf_raises_parse_error(tmp_path: Path) -> None:
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"not a pdf")
    with pytest.raises(DocumentParseError, match="PDF 解析失败"):
        parse_document(path)


def test_parse_docx_converts_headings_paragraphs_and_tables(tmp_path: Path) -> None:
    path = tmp_path / "cost.docx"
    _write_minimal_docx(path)
    parsed = parse_document(path)
    assert parsed.title == "成本优化指南"
    assert parsed.text.startswith("# 成本优化指南")
    assert "释放闲置 ECS 实例" in parsed.text
    assert "| 资源 | 建议 |" in parsed.text
    assert "| 闲置 ECS | 释放或降配 |" in parsed.text
    assert document_meta(path) == ("cost", "")


def test_parse_empty_or_unsupported_files_raise(tmp_path: Path) -> None:
    empty = tmp_path / "empty.md"
    empty.write_text("---\ntitle: x\n---\n", encoding="utf-8")
    with pytest.raises(DocumentParseError, match="内容为空"):
        parse_document(empty)

    unsupported = tmp_path / "tool.exe"
    unsupported.write_bytes(b"MZ")
    with pytest.raises(DocumentParseError, match="不支持的文档类型"):
        parse_document(unsupported)


def test_safe_upload_name_sanitizes_and_validates() -> None:
    assert safe_upload_name("C:\\fakepath\\成本 报告.PDF") == "成本_报告.pdf"
    assert safe_upload_name("../../etc/passwd.MD") == "passwd.md"
    assert safe_upload_name("a.docx") == "a.docx"
    with pytest.raises(DocumentParseError, match="不支持的文件类型"):
        safe_upload_name("shell.exe")
    with pytest.raises(DocumentParseError):
        safe_upload_name("")


def test_document_metadata_reads_front_matter_and_infers_fields(tmp_path: Path) -> None:
    from finops.rag.loader import doc_id_for, document_metadata

    path = tmp_path / "aliyun" / "ecs-optimize.md"
    path.parent.mkdir(parents=True)
    path.write_text(
        "---\n"
        'title: "ECS 降配指南"\n'
        "category: aliyun\n"
        "product: ecs\n"
        "phase: optimize\n"
        "tags:\n"
        "  - ecs\n"
        "  - finops\n"
        "updated_at: 2026-12-01T00:00:00+00:00\n"
        "---\n\n"
        "# ECS 降配指南\n\n## 规格降配\n\n低利用率实例建议降配规格。\n",
        encoding="utf-8",
    )

    meta = document_metadata(path, "aliyun/ecs-optimize.md")

    assert meta["doc_id"] == doc_id_for("aliyun/ecs-optimize.md")
    assert meta["doc_title"] == "ECS 降配指南"
    assert meta["title"] == "ECS 降配指南"
    assert meta["category"] == "aliyun"
    assert meta["product"] == "ecs"
    assert meta["phase"] == "optimize"
    assert meta["tags"] == ["ecs", "finops"]
    assert meta["updated_at"] == "2026-12-01T00:00:00+00:00"
    assert meta["kind"] == "md"
    assert meta["size_bytes"] == path.stat().st_size


def test_document_metadata_overrides_take_precedence(tmp_path: Path) -> None:
    from finops.rag.loader import document_metadata

    path = tmp_path / "uploads" / "note.md"
    path.parent.mkdir(parents=True)
    path.write_text("# 上传文档\n\n标签治理与成本分摊指南。\n", encoding="utf-8")

    inferred = document_metadata(path, "uploads/note.md")
    assert inferred["category"] == "upload"
    assert inferred["product"] in {"finops", "billing"}
    assert inferred["phase"] in {"operate", "optimize", "inform"}

    meta = document_metadata(
        path,
        "uploads/note.md",
        overrides={
            "category": "custom",
            "product": "ecs",
            "phase": "optimize",
            "tags": ["自定义标签", "finops"],
        },
    )
    assert meta["category"] == "custom"
    assert meta["product"] == "ecs"
    assert meta["phase"] == "optimize"
    assert meta["tags"] == ["自定义标签", "finops"]


def test_document_metadata_front_matter_inline_tags(tmp_path: Path) -> None:
    from finops.rag.loader import document_metadata, parse_document, parse_tags

    path = tmp_path / "doc.md"
    path.write_text(
        "---\n"
        'title: "文档"\n'
        "tags: [ECS, FinOps, ecs]\n"
        "---\n\n"
        "## 内容\n正文。\n",
        encoding="utf-8",
    )
    parsed = parse_document(path)
    assert parse_tags(parsed.front_matter.get("tags")) == ("ECS", "FinOps")
    meta = document_metadata(path, "doc.md", parsed)
    assert meta["tags"] == ["ECS", "FinOps"]
    assert meta["category"] == "general"
