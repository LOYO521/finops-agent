"""Markdown 切片：标题分节 + 滑窗，chunk_id 幂等。"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

MAX_CHARS = 800
OVERLAP = 100


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    text: str
    source: str
    title: str
    index: int
    url: str = ""


def _sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def _sections(text: str) -> list[tuple[str, str]]:
    """按 Markdown 标题切分，返回 (最近一级标题, 正文)。"""
    title = ""
    buffer: list[str] = []
    sections: list[tuple[str, str]] = []

    def flush() -> None:
        body = "\n".join(buffer).strip()
        if body:
            sections.append((title, body))

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            flush()
            buffer = []
            title = stripped.lstrip("#").strip()
        else:
            buffer.append(line)
    flush()
    return sections


def _windows(text: str) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    step = MAX_CHARS - OVERLAP
    windows: list[str] = []
    for start in range(0, len(text), step):
        window = text[start : start + MAX_CHARS]
        if not window.strip():
            continue
        # 末尾不足一个重叠长度的碎片并入上一片，避免重复内容
        if windows and len(window) <= OVERLAP:
            continue
        windows.append(window)
    return windows


def chunk_markdown(text: str, source: str, url: str = "") -> list[Chunk]:
    """将 Markdown 文本切为带来源、标题与出处 URL 的 chunk 列表。"""
    chunks: list[Chunk] = []
    for title, body in _sections(text):
        for window in _windows(body):
            index = len(chunks)
            chunk_id = _sha1(f"{source}:{index}:{window[:64]}")
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    text=window,
                    source=source,
                    title=title or Path(source).stem,
                    index=index,
                    url=url,
                )
            )
    return chunks
