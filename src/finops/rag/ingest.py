"""知识库摄取管道：load → clean → chunk → embed → upsert（见 specs/006-rag-spec.md）。

- 全量重建 `build_index`：扫描知识目录内所有受支持文档（md/txt/pdf/docx），先 drop 再 upsert；
- 增量摄取 `index_file`：仅解析并重建单个文档的切片，先按 source 删除旧切片再 upsert；
- 删除 `remove_document`：按 source 清理向量切片。
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from finops.core.config import get_settings
from finops.db.milvus import client as milvus_client
from finops.rag.chunker import Chunk, chunk_markdown
from finops.rag.embedder import get_embedder
from finops.rag.loader import (
    SUPPORTED_EXTENSIONS,
    DocumentParseError,
    ParsedDocument,
    parse_document,
)

logger = logging.getLogger(__name__)


def _knowledge_root(knowledge_dir: Path | None = None) -> Path:
    return knowledge_dir or get_settings().knowledge_dir


def _document_files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        files.append(path)
    return files


def _rows_for_chunks(chunks: list[Chunk], vectors: list[list[float]]) -> list[dict[str, Any]]:
    return [
        {
            "id": chunk.chunk_id,
            "vector": vector,
            "text": chunk.text,
            "source": chunk.source,
            "title": chunk.title,
            "chunk_index": chunk.index,
            "url": chunk.url,
        }
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]


async def _index_one(
    path: Path,
    root: Path,
    embedder: Any,
    *,
    replace: bool,
) -> tuple[ParsedDocument, int]:
    source = path.relative_to(root).as_posix()
    parsed = parse_document(path)
    chunks = chunk_markdown(parsed.text, source, url=parsed.url)
    if not chunks:
        if replace:
            milvus_client.delete_chunks_by_source(source)
        return parsed, 0
    # 先算向量再改向量库：embedding 失败时不会删掉旧切片
    vectors = await embedder.embed([chunk.text for chunk in chunks])
    rows = _rows_for_chunks(chunks, vectors)
    if replace:
        milvus_client.delete_chunks_by_source(source)
    milvus_client.upsert_chunks(rows)
    logger.info("已索引 %s（%d chunks）", source, len(rows))
    return parsed, len(rows)


async def build_index(knowledge_dir: Path | None = None, reset: bool = True) -> dict[str, int]:
    """全量重建知识库，返回 {files, chunks} 统计。"""
    root = _knowledge_root(knowledge_dir)
    files = _document_files(root)

    dropped = reset
    if reset:
        milvus_client.reset_collection()
    elif milvus_client.needs_rebuild():
        # 集合缺失或 schema 过期：先清理旧集合，本轮逐文件 upsert 即为全量重建
        milvus_client.reset_collection()
        dropped = True

    embedder = get_embedder()
    total_chunks = 0
    indexed_files = 0
    for path in files:
        try:
            _parsed, count = await _index_one(path, root, embedder, replace=not dropped)
        except DocumentParseError as exc:
            logger.warning("跳过无法解析的文档 %s：%s", path, exc)
            continue
        indexed_files += 1
        total_chunks += count

    return {"files": indexed_files, "chunks": total_chunks}


async def index_file(path: Path, knowledge_dir: Path | None = None) -> dict[str, int]:
    """增量摄取单个文档（网页上传 / 导入脚本使用）。"""
    root = _knowledge_root(knowledge_dir)
    resolved_root = root.resolve()
    resolved = path.resolve()
    try:
        source = resolved.relative_to(resolved_root).as_posix()
    except ValueError as exc:
        raise DocumentParseError(f"文档不在知识库目录内: {path}") from exc

    embedder = get_embedder()
    if milvus_client.needs_rebuild():
        # 集合缺失或旧 schema：从磁盘全量重建（包含刚写入的新文档），避免丢失其他文档
        logger.warning("Milvus 集合缺失或 schema 过期，改为全量重建知识库")
        parsed = parse_document(resolved)
        chunks = chunk_markdown(parsed.text, source, url=parsed.url)
        stats = await build_index(root, reset=True)
        return {"files": 1, "chunks": len(chunks), "rebuilt": 1, **stats}

    _parsed, count = await _index_one(resolved, resolved_root, embedder, replace=True)
    return {"files": 1, "chunks": count, "rebuilt": 0}


def remove_document(source: str) -> int:
    """按 source 从向量库删除文档切片（返回删除计数）。"""
    return milvus_client.delete_chunks_by_source(source)
