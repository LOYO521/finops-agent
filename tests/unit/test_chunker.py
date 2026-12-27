"""Markdown 切片单测：二级标题、300–600 窗口、表格整表保留与上下文前缀。"""

from __future__ import annotations

from finops.rag.chunker import MAX_CHARS, MIN_CHARS, OVERLAP, chunk_markdown


def test_chunk_uses_nearest_heading_and_source() -> None:
    text = "# 标题\n\n## 标签规范\n部门标签用于分账。\n\n## 优化\n释放闲置资源。"
    chunks = chunk_markdown(text, "guide.md", url="https://help.aliyun.com/zh/ecs/savings-plans")
    assert [chunk.title for chunk in chunks] == ["标签规范", "优化"]
    assert all(chunk.source == "guide.md" for chunk in chunks)
    assert all(chunk.url == "https://help.aliyun.com/zh/ecs/savings-plans" for chunk in chunks)


def test_chunk_ids_are_stable() -> None:
    text = "## A\n内容一\n\n## B\n内容二"
    first = chunk_markdown(text, "a.md")
    second = chunk_markdown(text, "a.md")
    assert [chunk.chunk_id for chunk in first] == [chunk.chunk_id for chunk in second]
    assert len({chunk.chunk_id for chunk in first}) == len(first)


def test_long_section_is_windowed_without_exceeding_limit() -> None:
    text = "## 长文\n" + "成本优化" * 500
    chunks = chunk_markdown(text, "long.md")
    assert len(chunks) > 1
    assert all(len(chunk.text) <= MAX_CHARS for chunk in chunks)
    assert all(chunk.title == "长文" for chunk in chunks)


def test_long_section_windows_stay_in_range_and_overlap() -> None:
    body = "".join(f"第{i}段成本优化建议。" for i in range(260))
    text = f"# 成本优化指南\n\n## 闲置资源治理\n{body}"
    chunks = chunk_markdown(text, "aliyun/ecs-optimize.md", doc_id="doc-001")

    assert len(chunks) > 2
    assert all(MIN_CHARS <= len(chunk.text) <= MAX_CHARS for chunk in chunks)
    assert all(chunk.title == "闲置资源治理" for chunk in chunks)
    assert all(chunk.doc_title == "成本优化指南" for chunk in chunks)
    assert all(chunk.doc_id == "doc-001" for chunk in chunks)
    header = "成本优化指南 > 闲置资源治理\n"
    for previous, current in zip(chunks, chunks[1:], strict=False):
        previous_body = previous.text.split("\n", 1)[1]
        current_body = current.text.split("\n", 1)[1]
        assert current.text.startswith(header)
        assert previous_body[-OVERLAP:] == current_body[:OVERLAP]


def test_table_is_never_split() -> None:
    rows = [
        f"| 实例i-{index:03d} | 规格{index} | {index * 10}元/月 | 保留说明文本 |"
        for index in range(28)
    ]
    table = "\n".join(["| 实例 | 规格 | 费用 | 说明 |", "| --- | --- | --- | --- |", *rows])
    prose_before = "前置说明：" + "成本治理需要结合标签与账单。" * 12
    text = f"# FinOps 手册\n\n## 资源明细\n{prose_before}\n\n{table}\n\n收尾段落。"
    chunks = chunk_markdown(text, "table.md")

    assert len(table) > MAX_CHARS
    table_chunks = [chunk for chunk in chunks if "| 实例i-" in chunk.text]
    assert len(table_chunks) == 1
    table_text = table_chunks[0].text
    for row in rows:
        assert row in table_text
    assert "| 实例 | 规格 | 费用 | 说明 |" in table_text
    assert all(chunk.title == "资源明细" for chunk in chunks)


def test_chunk_prefix_contains_doc_and_section_titles() -> None:
    text = "# 云成本治理\n\n## 标签分账\n" + "标签用于分摊成本。" * 40
    chunks = chunk_markdown(text, "governance.md", category="aliyun", product="finops")

    assert chunks
    assert all(chunk.text.startswith("云成本治理 > 标签分账\n") for chunk in chunks)

    overridden = chunk_markdown(text, "governance.md", doc_title="财务视角 FinOps")
    assert overridden[0].text.startswith("财务视角 FinOps > 标签分账\n")
    assert overridden[0].doc_title == "财务视角 FinOps"
    assert overridden[0].category == "general"
    assert overridden[0].product == "general"


def test_chunk_propagates_metadata_fields() -> None:
    text = "# 文档\n## 章节\n" + "内容。" * 80
    chunks = chunk_markdown(
        text,
        "uploads/ecs-guide.md",
        url="https://example.com/ecs",
        doc_id="abcd1234abcd1234",
        category="upload",
        product="ecs",
        phase="optimize",
        tags=["ecs", "finops"],
        updated_at="2026-12-01T00:00:00+00:00",
    )

    assert chunks
    chunk = chunks[0]
    assert chunk.doc_id == "abcd1234abcd1234"
    assert chunk.category == "upload"
    assert chunk.product == "ecs"
    assert chunk.phase == "optimize"
    assert chunk.tags == ("ecs", "finops")
    assert chunk.updated_at == "2026-12-01T00:00:00+00:00"
    assert chunk.url == "https://example.com/ecs"
    assert chunk.index == 0


def test_default_doc_id_is_derived_from_source() -> None:
    chunks = chunk_markdown("## 标题\n正文内容", "aliyun/a.md")
    assert chunks[0].doc_id
    assert len(chunks[0].doc_id) == 16


def test_fenced_code_heading_is_not_split() -> None:
    code = "```markdown\n## 不是章节标题\n内容\n```"
    text = f"# 文档\n\n## 真实章节\n前言\n\n{code}\n\n结尾"
    chunks = chunk_markdown(text, "fenced.md")
    assert [chunk.title for chunk in chunks] == ["真实章节"]
    assert "## 不是章节标题" in chunks[0].text
