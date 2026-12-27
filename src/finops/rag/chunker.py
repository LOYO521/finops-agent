"""Markdown 切片器：按二级标题切分、整表保留、带上下文前缀。"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

MIN_CHARS = 300
MAX_CHARS = 600
OVERLAP = 50

_H1_RE = re.compile(r"^#\s+(.+?)\s*#*\s*$")
_H2_RE = re.compile(r"^##\s+(.+?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*```")
_PREFIX_MAX = 120


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    text: str
    source: str
    title: str
    index: int
    url: str = ""
    doc_id: str = ""
    doc_title: str = ""
    category: str = "general"
    product: str = "general"
    phase: str = "general"
    tags: tuple[str, ...] = ()
    updated_at: str = ""


def _sha1(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()[:16]


def _first_h1(text: str) -> str:
    in_fence = False
    for line in text.splitlines():
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _H1_RE.match(line.strip())
        if match:
            return match.group(1).strip()
    return ""


def _sections(text: str, doc_title: str) -> list[tuple[str, str]]:
    """按二级标题（##）切分章节，围栏代码块内忽略标题行。"""
    sections: list[tuple[str, list[str]]] = []
    current_title = ""
    current_lines: list[str] = []
    preamble_lines: list[str] = []
    in_fence = False
    seen_h2 = False

    def flush() -> None:
        if current_title or any(line.strip() for line in current_lines):
            sections.append((current_title, current_lines))

    for raw_line in text.replace("\r\n", "\n").split("\n"):
        if _FENCE_RE.match(raw_line):
            in_fence = not in_fence
            if seen_h2:
                current_lines.append(raw_line)
            else:
                preamble_lines.append(raw_line)
            continue
        if not in_fence:
            match = _H2_RE.match(raw_line.strip())
            if match:
                if seen_h2:
                    flush()
                else:
                    has_intro = any(
                        line.strip() and not _H1_RE.match(line.strip())
                        for line in preamble_lines
                    )
                    if has_intro:
                        sections.append((doc_title, list(preamble_lines)))
                    preamble_lines = []
                seen_h2 = True
                current_title = match.group(1).strip()
                current_lines = []
                continue
        if seen_h2:
            current_lines.append(raw_line)
        else:
            preamble_lines.append(raw_line)

    if seen_h2:
        flush()
        if not sections:
            sections.append(("", preamble_lines))
    else:
        body_lines: list[str] = []
        fence = False
        for line in preamble_lines:
            if _FENCE_RE.match(line):
                fence = not fence
                body_lines.append(line)
                continue
            if not fence and _H1_RE.match(line.strip()):
                continue
            body_lines.append(line)
        sections.append((doc_title, body_lines))

    result: list[tuple[str, str]] = []
    for title, lines in sections:
        body = "\n".join(lines).strip()
        if not body and not title:
            continue
        # 仅含 H1 文档标题的前导内容不单独成片
        if not seen_h2 and not body:
            continue
        if not body and not seen_h2:
            continue
        result.append((title or doc_title, body))
    # 前导只有 H1 标题（无正文）时丢弃
    cleaned: list[tuple[str, str]] = []
    for title, body in result:
        if not body:
            continue
        if not seen_h2:
            only_heading = all(
                not line.strip() or _H1_RE.match(line.strip()) for line in body.split("\n")
            )
            if only_heading:
                continue
        cleaned.append((title, body))
    return cleaned


def _split_blocks(body: str) -> list[tuple[str, str]]:
    """把章节正文拆成 prose / table 块；连续以 | 开头的行组成完整表格块。"""
    blocks: list[tuple[str, str]] = []
    prose_lines: list[str] = []
    table_lines: list[str] = []
    in_fence = False

    def flush_prose() -> None:
        if prose_lines:
            text = "\n".join(prose_lines).strip("\n")
            if text.strip():
                blocks.append(("prose", text))
            prose_lines.clear()

    def flush_table() -> None:
        if table_lines:
            text = "\n".join(table_lines)
            if text.strip():
                blocks.append(("table", text))
            table_lines.clear()

    for line in body.split("\n"):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            flush_table()
            prose_lines.append(line)
            continue
        if in_fence:
            prose_lines.append(line)
            continue
        if line.strip().startswith("|"):
            flush_prose()
            table_lines.append(line)
            continue
        flush_table()
        prose_lines.append(line)

    flush_prose()
    flush_table()
    return blocks


def _windows(text: str, limit: int) -> list[str]:
    """把长文本切成受 limit 约束的窗口，相邻窗口重叠 OVERLAP 字。"""
    if len(text) <= limit:
        return [text]
    overlap = min(OVERLAP, max(1, limit // 4))
    step_max = max(1, limit - overlap)
    count = max(2, math.ceil((len(text) - overlap) / step_max))
    width = min(
        limit,
        max(
            min(MIN_CHARS, limit),
            math.ceil((len(text) + (count - 1) * overlap) / count),
        ),
    )
    step = max(1, width - overlap)
    return [
        text[start : start + width]
        for start in (index * step for index in range(count))
        if start < len(text)
    ]


def _body_chunks(body: str, body_limit: int) -> list[str]:
    pieces: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current.strip():
            pieces.append(current)
        current = ""

    def try_append(piece: str) -> bool:
        nonlocal current
        candidate = piece if not current else f"{current}\n{piece}"
        if len(candidate) <= body_limit:
            current = candidate
            return True
        return False

    for kind, block in _split_blocks(body):
        if kind == "table":
            if try_append(block):
                continue
            flush()
            if len(block) > body_limit:
                # 表格整体保留，不跨片切分
                pieces.append(block)
            else:
                current = block
            continue

        if try_append(block):
            continue
        flush()
        windows = _windows(block, body_limit)
        for window in windows[:-1]:
            if current and len(f"{current}\n{window}") <= body_limit:
                current = f"{current}\n{window}"
                flush()
            else:
                flush()
                pieces.append(window)
        last = windows[-1]
        if not try_append(last):
            flush()
            current = last

    flush()
    return pieces


def _prefix_for(doc_title: str, section_title: str) -> str:
    title = section_title or doc_title
    if doc_title and title and title != doc_title:
        prefix = f"{doc_title} > {title}"
    else:
        prefix = doc_title or title
    if len(prefix) > _PREFIX_MAX:
        prefix = prefix[: _PREFIX_MAX - 1] + "…"
    return prefix


def chunk_markdown(
    text: str,
    source: str,
    url: str = "",
    *,
    doc_title: str = "",
    doc_id: str = "",
    category: str = "general",
    product: str = "general",
    phase: str = "general",
    tags: Sequence[str] = (),
    updated_at: str = "",
) -> list[Chunk]:
    """按二级标题切分 Markdown，每片头部拼 `文档标题 > 章节标题` 上下文前缀。"""
    heading = _first_h1(text)
    resolved_doc_id = doc_id or _sha1(source)
    resolved_doc_title = (doc_title or heading or Path(source).stem).strip() or Path(source).stem
    chunks: list[Chunk] = []
    tag_tuple = tuple(str(tag) for tag in tags)
    for section_title, body in _sections(text, resolved_doc_title):
        prefix = _prefix_for(resolved_doc_title, section_title)
        header = f"{prefix}\n" if prefix else ""
        body_limit = max(MAX_CHARS - len(header), 100)
        for body_piece in _body_chunks(body, body_limit):
            full_text = f"{header}{body_piece}" if header else body_piece
            index = len(chunks)
            chunks.append(
                Chunk(
                    chunk_id=_sha1(f"{source}:{index}:{full_text[:64]}"),
                    text=full_text,
                    source=source,
                    title=section_title or resolved_doc_title,
                    index=index,
                    url=url,
                    doc_id=resolved_doc_id,
                    doc_title=resolved_doc_title,
                    category=category or "general",
                    product=product or "general",
                    phase=phase or "general",
                    tags=tag_tuple,
                    updated_at=updated_at,
                )
            )
    return chunks
