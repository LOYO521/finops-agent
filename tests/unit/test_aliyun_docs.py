"""阿里云帮助文档解析、HTML→Markdown 与元信息单测。"""

from __future__ import annotations

import json
from pathlib import Path

from finops.rag import aliyun_docs
from finops.rag.loader import parse_document

SAMPLE_CONTENT = (
    '<div class="icms-help-docs-content"><main>'
    "<h2><b>抵扣机制</b></h2>"
    '<p>节省计划用于抵扣按量付费实例，详见<a href="https://help.aliyun.com/zh/ecs/x">规则</a>。</p>'
    '<div class="note note-important"><p><b>重要</b></p><p>承诺消费仍需支付。</p></div>'
    "<ul><li><p>第一项</p><ul><li>子项</li></ul></li></ul>"
    "<table><tr><td>A</td><td>B</td></tr><tr><td>1</td><td>2</td></tr></table>"
    '<img alt="image" src="https://img.example/hidden.png">'
    '<img alt="架构图" src="https://img.example/arch.png">'
    '<img alt="x" src="data:image/png;base64,AAAA">'
    "</main></div>"
)


def _props_html() -> str:
    payload = {
        "docDetailData": {
            "storeData": {
                "data": {
                    "docTitle": "什么是节省计划",
                    "title": "什么是节省计划",
                    "content": SAMPLE_CONTENT,
                    "lastModifiedTime": 1767225600000,
                }
            }
        }
    }
    return (
        "<html><head><title>什么是节省计划 - 阿里云帮助中心</title></head><body>"
        f"<script>window.__ICE_PAGE_PROPS__={json.dumps(payload, ensure_ascii=False)};</script>"
        "</body></html>"
    )


def test_extract_aliyun_document_from_page_props() -> None:
    title, content, last_modified = aliyun_docs.extract_aliyun_document(_props_html())
    assert title == "什么是节省计划"
    assert "抵扣机制" in content
    assert last_modified == "2026-01-01"


def test_extract_aliyun_document_falls_back_to_dom() -> None:
    html = (
        "<html><head><title>节省计划 - 阿里云帮助中心</title></head><body>"
        '<div class="markdown-body"><h1>节省计划</h1><p>正文内容</p></div>'
        "</body></html>"
    )
    title, content, last_modified = aliyun_docs.extract_aliyun_document(html)
    assert title == "节省计划"
    assert "正文内容" in content
    assert last_modified == ""


def test_extract_handles_missing_or_broken_props() -> None:
    assert aliyun_docs.extract_page_props("<html></html>") is None
    assert aliyun_docs.extract_page_props("window.__ICE_PAGE_PROPS__={broken") is None
    title, content, last_modified = aliyun_docs.extract_aliyun_document("<html></html>")
    assert (title, content, last_modified) == ("", "", "")


def test_html_to_markdown_structure_and_noise_removal() -> None:
    markdown = aliyun_docs.html_to_markdown(SAMPLE_CONTENT)
    assert "## 抵扣机制" in markdown
    assert "**抵扣机制**" not in markdown
    assert "[规则](https://help.aliyun.com/zh/ecs/x)" in markdown
    assert markdown.count("**重要**") == 1
    assert "> **重要**" in markdown
    assert "  - 子项" in markdown
    assert "| A | B |" in markdown
    assert "| --- | --- |" in markdown
    assert "| 1 | 2 |" in markdown
    assert "![架构图](https://img.example/arch.png)" in markdown
    assert "hidden.png" not in markdown
    assert "data:image" not in markdown


def test_html_to_markdown_empty() -> None:
    assert aliyun_docs.html_to_markdown("") == ""
    assert aliyun_docs.html_to_markdown("   ") == ""


def test_slug_and_markdown_roundtrip_through_loader(tmp_path: Path) -> None:
    assert (
        aliyun_docs.slug_for_url("https://help.aliyun.com/zh/ecs/savings-plans")
        == "ecs-savings-plans"
    )
    assert (
        aliyun_docs.slug_for_url("https://help.aliyun.com/document_detail/108477.htm")
        == "108477-htm"
    )
    url = "https://help.aliyun.com/zh/ecs/savings-plans"
    markdown = aliyun_docs.render_markdown(
        title='什么是"节省计划"',
        url=url,
        body_markdown="## 抵扣机制\n\n说明内容。",
        fetched_at="2026-12-15T00:00:00+00:00",
        last_modified="2026-01-01",
    )
    path = tmp_path / "ecs-savings-plans.md"
    path.write_text(markdown, encoding="utf-8")
    parsed = parse_document(path)
    assert parsed.title == "什么是'节省计划'"
    assert parsed.url == url
    assert parsed.text.startswith("## 抵扣机制")


def test_default_urls_are_unique_and_on_aliyun_help() -> None:
    urls = list(aliyun_docs.DEFAULT_URLS)
    assert len(urls) >= 20
    assert len(set(urls)) == len(urls)
    assert all(url.startswith("https://help.aliyun.com/") for url in urls)
