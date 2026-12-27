"""知识库摄取管道：load → clean → chunk → embed → upsert（见 specs/006-rag-spec.md）。

- 全量重建 `build_index`：扫描知识目录内所有受支持文档（md/txt/pdf/docx），先 drop 再 upsert；
- 增量摄取 `index_file`：仅解析并重建单个文档的切片，先按 source 删除旧切片再 upsert；
- 删除 `remove_document` / `remove_document_by_doc_id`：清理向量切片。
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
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
    document_metadata,
    parse_document,
)

logger = logging.getLogger(__name__)
ProgressCallback = Callable[[dict[str, Any]], None]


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
            "doc_id": chunk.doc_id,
            "doc_title": chunk.doc_title or chunk.title,
            "title": chunk.title,
            "chunk_index": chunk.index,
            "url": chunk.url,
            "category": chunk.category,
            "product": chunk.product,
            "phase": chunk.phase,
            "tags": list(chunk.tags),
            "updated_at": chunk.updated_at,
        }
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]


def _chunks_for(
    parsed: ParsedDocument,
    source: str,
    meta: Mapping[str, Any],
) -> list[Chunk]:
    return chunk_markdown(
        parsed.text,
        source,
        url=str(meta.get("url") or parsed.url or ""),
        doc_title=str(meta.get("title") or parsed.title or ""),
        doc_id=str(meta.get("doc_id") or ""),
        category=str(meta.get("category") or "general"),
        product=str(meta.get("product") or "general"),
        phase=str(meta.get("phase") or "general"),
        tags=tuple(meta.get("tags") or ()),
        updated_at=str(meta.get("updated_at") or ""),
    )


async def _index_one(
    path: Path,
    root: Path,
    embedder: Any,
    *,
    replace: bool,
    metadata_overrides: Mapping[str, Any] | None = None,
) -> tuple[ParsedDocument, int, dict[str, Any]]:
    source = path.relative_to(root).as_posix()
    parsed = parse_document(path)
    meta = document_metadata(path, source, parsed, overrides=metadata_overrides)
    chunks = _chunks_for(parsed, source, meta)
    if not chunks:
        if replace:
            milvus_client.delete_chunks_by_source(source)
        return parsed, 0, meta
    # 先算向量再改向量库：embedding 失败时不会删掉旧切片
    vectors = await embedder.embed([chunk.text for chunk in chunks])
    rows = _rows_for_chunks(chunks, vectors)
    if replace:
        milvus_client.delete_chunks_by_source(source)
    milvus_client.upsert_chunks(rows)
    logger.info("已索引 %s（%d chunks）", source, len(rows))
    return parsed, len(rows), meta


def _emit(on_progress: ProgressCallback | None, event: dict[str, Any]) -> None:
    if on_progress is None:
        return
    try:
        on_progress(event)
    except Exception as exc:  # noqa: BLE001 - 进度回调异常不影响主流程
        logger.warning("知识库索引进度回调异常: %s", exc)


async def build_index(
    knowledge_dir: Path | None = None,
    reset: bool = True,
    *,
    on_progress: ProgressCallback | None = None,
) -> dict[str, int]:
    """全量重建知识库，返回 {files, chunks} 统计；进度经 on_progress 回调上报。"""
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
    failed_files = 0
    total_files = len(files)
    _emit(
        on_progress,
        {
            "event": "start",
            "total_files": total_files,
            "processed_files": 0,
            "indexed_files": 0,
            "failed_files": 0,
            "total_chunks": 0,
        },
    )
    for processed, path in enumerate(files, start=1):
        source = path.relative_to(root).as_posix()
        try:
            _parsed, count, meta = await _index_one(path, root, embedder, replace=not dropped)
        except DocumentParseError as exc:
            failed_files += 1
            logger.warning("跳过无法解析的文档 %s：%s", path, exc)
            _emit(
                on_progress,
                {
                    "event": "file",
                    "source": source,
                    "ok": False,
                    "chunks": 0,
                    "error": str(exc),
                    "total_files": total_files,
                    "processed_files": processed,
                    "indexed_files": indexed_files,
                    "failed_files": failed_files,
                    "total_chunks": total_chunks,
                    "meta": None,
                },
            )
            continue
        indexed_files += 1
        total_chunks += count
        _emit(
            on_progress,
            {
                "event": "file",
                "source": source,
                "ok": True,
                "chunks": count,
                "error": None,
                "total_files": total_files,
                "processed_files": processed,
                "indexed_files": indexed_files,
                "failed_files": failed_files,
                "total_chunks": total_chunks,
                "meta": meta,
            },
        )

    return {"files": indexed_files, "chunks": total_chunks}


async def index_file(
    path: Path,
    knowledge_dir: Path | None = None,
    metadata_overrides: Mapping[str, Any] | None = None,
) -> dict[str, int]:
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
        meta = document_metadata(resolved, source, parsed, overrides=metadata_overrides)
        chunks = _chunks_for(parsed, source, meta)
        stats = await build_index(root, reset=True)
        return {"files": 1, "chunks": len(chunks), "rebuilt": 1, **stats}

    _parsed, count, _meta = await _index_one(
        resolved,
        resolved_root,
        embedder,
        replace=True,
        metadata_overrides=metadata_overrides,
    )
    return {"files": 1, "chunks": count, "rebuilt": 0}


def remove_document(source: str) -> int:
    """按 source 从向量库删除文档切片（返回删除计数）。"""
    return milvus_client.delete_chunks_by_source(source)


def remove_document_by_doc_id(doc_id: str) -> int:
    """按 doc_id 从向量库删除文档切片（返回删除计数）。"""
    return milvus_client.delete_chunks_by_doc_id(doc_id)
