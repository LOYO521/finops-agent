"""RAG 知识库网关：包装检索/问答/索引重建/文档管理，Milvus 不可用时抛应用层异常。"""

from __future__ import annotations

import inspect
import logging
import os
import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from finops.application.knowledge_service import (
    KnowledgeCatalogPort,
    KnowledgeDocumentInvalid,
    KnowledgeDocumentNotFound,
    KnowledgeUnavailable,
)
from finops.core.config import get_settings
from finops.db.milvus.client import MilvusUnavailable
from finops.integrations.llm.client import LLMClient
from finops.rag import ingest, loader, pipeline, retriever
from finops.rag.loader import DocumentParseError
from finops.rag.sag2 import Sag2Unavailable

logger = logging.getLogger(__name__)


def _kind_of(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".md", ".markdown"}:
        return "md"
    return suffix.lstrip(".")


def _accepts_param(func: Any, name: str) -> bool:
    try:
        signature = inspect.signature(func)
    except (TypeError, ValueError):
        return False
    if name in signature.parameters:
        return True
    return any(
        param.kind == inspect.Parameter.VAR_KEYWORD
        for param in signature.parameters.values()
    )


def _clean_overrides(metadata: Mapping[str, Any] | None) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    if not metadata:
        return overrides
    for key in ("category", "product", "phase"):
        value = metadata.get(key)
        if value is not None and str(value).strip():
            overrides[key] = str(value).strip()
    tags = metadata.get("tags")
    if tags:
        parsed = loader.parse_tags(tags)
        if parsed:
            overrides["tags"] = list(parsed)
    return overrides


class RagKnowledgeGateway:
    """KnowledgeGatewayPort 的 RAG 实现（向量库 + LLM + 知识目录文件）。"""

    def __init__(self, catalog: KnowledgeCatalogPort | None = None) -> None:
        self._catalog = catalog

    async def search(
        self,
        query: str,
        top_k: int,
        filters: Mapping[str, Any] | None = None,
    ) -> Sequence[Mapping[str, Any]]:
        try:
            if filters:
                return await retriever.search(query, top_k=top_k, filters=filters)
            return await retriever.search(query, top_k=top_k)
        except (MilvusUnavailable, Sag2Unavailable) as exc:
            raise KnowledgeUnavailable(str(exc)) from exc

    async def search_detail(
        self,
        query: str,
        top_k: int,
        filters: Mapping[str, Any] | None = None,
    ) -> Mapping[str, Any]:
        hits = await self.search(query, top_k, filters=filters)
        hit_list = [dict(hit) for hit in hits]
        embedding = retriever.embedding_info()
        return {
            "hits": hit_list,
            "embedding": embedding,
            "degraded": retriever.search_degraded(),
            "hint": retriever.coverage_hint(hit_list),
            "filters": dict(filters or {}),
        }

    async def answer(
        self,
        question: str,
        top_k: int,
        filters: Mapping[str, Any] | None = None,
    ) -> Mapping[str, Any]:
        try:
            if filters:
                result = await pipeline.answer(question, top_k=top_k, filters=filters)
            else:
                result = await pipeline.answer(question, top_k=top_k)
        except (MilvusUnavailable, Sag2Unavailable) as exc:
            raise KnowledgeUnavailable(str(exc)) from exc
        data = dict(result)
        if "degraded" not in data:
            data["degraded"] = retriever.search_degraded()
        if "hint" not in data:
            data["hint"] = "coverage_low" if not data.get("citations") else None
        return data

    async def build_index(
        self,
        *,
        reset: bool,
        on_progress: Any = None,
    ) -> Mapping[str, Any]:
        if on_progress is not None and _accepts_param(ingest.build_index, "on_progress"):
            return await ingest.build_index(reset=reset, on_progress=on_progress)
        return await ingest.build_index(reset=reset)

    async def trace(
        self, query: str, top_k: int, *, generate: bool = False
    ) -> Mapping[str, Any]:
        """返回 RAG 召回/重排/提示词/生成的全链路追踪（技术透视页使用）。"""
        try:
            detail = await retriever.trace(query, top_k=top_k)
        except (MilvusUnavailable, Sag2Unavailable) as exc:
            raise KnowledgeUnavailable(str(exc)) from exc
        selected = list((detail.get("rerank") or {}).get("selected") or [])
        result: dict[str, Any] = dict(detail)
        result["prompt"] = (
            {
                "name": pipeline.RAG_PROMPT_NAME,
                "system": pipeline.RAG_SYSTEM_PROMPT,
                "user": pipeline.build_prompt(query, selected),
            }
            if selected
            else None
        )
        llm = LLMClient()
        info = {
            "llm_configured": llm.configured,
            "provider": llm.provider,
            "model": get_settings().chat_model,
        }
        if generate:
            generated = await pipeline.generate(query, selected)
            result["generation"] = {**generated, **info}
        else:
            result["generation"] = {
                "mode": "not_requested",
                "answer": "",
                "citations": [],
                **info,
            }
        return result

    def _scan_documents_sync(self) -> list[dict[str, Any]]:
        root = get_settings().knowledge_dir
        if not root.is_dir():
            return []
        items: list[dict[str, Any]] = []
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in loader.SUPPORTED_EXTENSIONS:
                continue
            relative = path.relative_to(root)
            if any(part.startswith(".") for part in relative.parts):
                continue
            try:
                items.append(loader.document_metadata(path, relative.as_posix()))
            except OSError:
                continue
        return items

    async def scan_documents(self) -> Sequence[Mapping[str, Any]]:
        """扫描知识目录，返回带 doc_id/category/product/phase/tags 的文档元数据。"""
        return self._scan_documents_sync()

    def resolve_source_by_doc_id(self, doc_id: str) -> str | None:
        for item in self._scan_documents_sync():
            if str(item.get("doc_id") or "") == doc_id or str(item.get("source")) == doc_id:
                return str(item.get("source"))
        return None

    async def list_documents(self) -> Sequence[Mapping[str, Any]]:
        root = get_settings().knowledge_dir
        if not root.is_dir():
            return []
        items: list[dict[str, Any]] = []
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in loader.SUPPORTED_EXTENSIONS:
                continue
            relative = path.relative_to(root)
            if any(part.startswith(".") for part in relative.parts):
                continue
            stat = path.stat()
            title, url = loader.document_meta(path)
            items.append(
                {
                    "source": relative.as_posix(),
                    "name": path.name,
                    "title": title or path.stem,
                    "url": url,
                    "kind": _kind_of(path),
                    "size_bytes": stat.st_size,
                    "updated_at": datetime.fromtimestamp(stat.st_mtime, tz=UTC).isoformat(),
                }
            )
        return items

    @staticmethod
    def _restore(target: Path, backup: bytes | None) -> None:
        """入库失败时恢复原文件（或删除新上传的文件），保持磁盘与向量库一致。"""
        try:
            if backup is None:
                target.unlink(missing_ok=True)
            else:
                target.write_bytes(backup)
        except OSError:  # pragma: no cover - 防御性兜底
            logger.warning("回滚上传文件失败: %s", target)

    def _catalog_update(self, doc_id: str, fields: Mapping[str, Any]) -> None:
        if self._catalog is None:
            return
        try:
            self._catalog.update_document(doc_id, fields)
        except Exception as exc:  # noqa: BLE001 - 目录更新失败不掩盖主流程异常
            logger.warning("更新知识文档目录失败 %s: %s", doc_id, exc)

    async def upload_document(
        self,
        filename: str,
        content: bytes,
        metadata: Mapping[str, Any] | None = None,
    ) -> Mapping[str, Any]:
        settings = get_settings()
        if not filename:
            raise KnowledgeDocumentInvalid("缺少文件名")
        try:
            name = loader.safe_upload_name(filename)
        except DocumentParseError as exc:
            raise KnowledgeDocumentInvalid(str(exc)) from exc
        if not content:
            raise KnowledgeDocumentInvalid("上传文件为空")
        max_bytes = settings.knowledge_upload_max_mb * 1024 * 1024
        if len(content) > max_bytes:
            raise KnowledgeDocumentInvalid(
                f"文件过大（上限 {settings.knowledge_upload_max_mb} MB）"
            )

        root = settings.knowledge_dir
        uploads = root / "uploads"
        uploads.mkdir(parents=True, exist_ok=True)
        target = uploads / name
        source = f"uploads/{name}"
        doc_id = loader.doc_id_for(source)
        overrides = _clean_overrides(metadata)

        if self._catalog is not None:
            # 状态机起点 pending：先落库再写盘/解析，失败也能追溯原因
            self._catalog.upsert_document(
                {
                    "doc_id": doc_id,
                    "source": source,
                    "name": name,
                    "title": Path(name).stem,
                    "url": "",
                    "kind": _kind_of(target),
                    "size_bytes": len(content),
                    "category": str(overrides.get("category") or "upload"),
                    "product": str(overrides.get("product") or "general"),
                    "phase": str(overrides.get("phase") or "general"),
                    "tags": list(overrides.get("tags") or []),
                    "status": "pending",
                    "failure_reason": None,
                    "chunk_count": 0,
                    "indexed_at": None,
                }
            )

        backup = target.read_bytes() if target.is_file() else None
        temp = uploads / f".upload-{uuid.uuid4().hex}{Path(name).suffix}"
        temp.write_bytes(content)
        try:
            os.replace(temp, target)
        except OSError as exc:
            temp.unlink(missing_ok=True)
            self._catalog_update(
                doc_id,
                {"status": "failed", "failure_reason": f"文件保存失败: {exc}"},
            )
            raise KnowledgeDocumentInvalid(f"文件保存失败: {exc}") from exc

        self._catalog_update(doc_id, {"status": "parsing"})
        meta: dict[str, Any] = {
            "doc_id": doc_id,
            "source": source,
            "name": name,
            "title": Path(name).stem,
            "url": "",
            "kind": _kind_of(target),
            "size_bytes": len(content),
            "category": str(overrides.get("category") or "upload"),
            "product": str(overrides.get("product") or "general"),
            "phase": str(overrides.get("phase") or "general"),
            "tags": list(overrides.get("tags") or []),
            "updated_at": datetime.now(UTC).isoformat(),
        }
        try:
            parsed = loader.parse_document(target)
            meta = loader.document_metadata(target, source, parsed, overrides=overrides)
            meta["doc_id"] = doc_id
            meta["size_bytes"] = len(content)
            if self._catalog is not None:
                self._catalog_update(
                    doc_id,
                    {
                        "name": name,
                        "title": meta.get("title") or parsed.title,
                        "url": meta.get("url") or parsed.url,
                        "kind": meta.get("kind") or _kind_of(target),
                        "size_bytes": len(content),
                        "category": meta.get("category") or "upload",
                        "product": meta.get("product") or "general",
                        "phase": meta.get("phase") or "general",
                        "tags": list(meta.get("tags") or []),
                        "status": "parsing",
                    },
                )
            if overrides and _accepts_param(ingest.index_file, "metadata_overrides"):
                stats = await ingest.index_file(
                    target, root, metadata_overrides=overrides
                )
            else:
                stats = await ingest.index_file(target, root)
        except DocumentParseError as exc:
            self._restore(target, backup)
            reason = f"文档解析失败：{exc}"
            self._catalog_update(
                doc_id,
                {"status": "failed", "failure_reason": reason, "chunk_count": 0},
            )
            raise KnowledgeDocumentInvalid(reason) from exc
        except MilvusUnavailable as exc:
            self._restore(target, backup)
            self._catalog_update(
                doc_id,
                {
                    "status": "failed",
                    "failure_reason": f"知识库不可用: {exc}",
                    "chunk_count": 0,
                },
            )
            raise KnowledgeUnavailable(str(exc)) from exc
        except Exception as exc:  # noqa: BLE001 - 入库依赖失败统一提示知识库不可用
            self._restore(target, backup)
            reason = f"文档入库失败: {exc}"
            self._catalog_update(
                doc_id,
                {
                    "status": "failed",
                    "failure_reason": reason,
                    "chunk_count": 0,
                },
            )
            raise KnowledgeUnavailable(reason) from exc

        chunks = int(stats.get("chunks", 0))
        if self._catalog is not None:
            self._catalog_update(
                doc_id,
                {
                    "status": "indexed",
                    "failure_reason": None,
                    "chunk_count": chunks,
                    "indexed_at": datetime.now(UTC),
                },
            )
        return {
            "doc_id": doc_id,
            "source": source,
            "name": target.name,
            "title": meta.get("title") or parsed.title,
            "url": meta.get("url") or parsed.url,
            "kind": meta.get("kind") or _kind_of(target),
            "size_bytes": len(content),
            "chunks": chunks,
            "chunk_count": chunks,
            "category": meta.get("category") or "upload",
            "product": meta.get("product") or "general",
            "phase": meta.get("phase") or "general",
            "tags": list(meta.get("tags") or []),
            "status": "indexed",
            "updated_at": meta.get("updated_at") or "",
        }

    async def delete_document(self, source: str) -> Mapping[str, Any]:
        root = get_settings().knowledge_dir.resolve()
        raw = (source or "").strip()
        if not raw:
            raise KnowledgeDocumentInvalid("缺少文档 source")
        candidate = Path(raw.replace("\\", "/").lstrip("/"))
        if candidate.is_absolute() or ".." in candidate.parts:
            raise KnowledgeDocumentInvalid(f"非法的文档路径: {source}")
        path = (root / candidate).resolve()
        try:
            relative = path.relative_to(root)
        except ValueError as exc:
            raise KnowledgeDocumentInvalid(f"非法的文档路径: {source}") from exc
        if not path.is_file():
            raise KnowledgeDocumentNotFound(f"文档不存在: {raw}")
        if path.suffix.lower() not in loader.SUPPORTED_EXTENSIONS:
            raise KnowledgeDocumentInvalid(f"不支持删除该类型文件: {raw}")

        rel_source = relative.as_posix()
        try:
            ingest.remove_document(rel_source)
        except MilvusUnavailable as exc:
            raise KnowledgeUnavailable(str(exc)) from exc
        except Exception as exc:  # noqa: BLE001 - Milvus 删除失败统一按不可用处理
            raise KnowledgeUnavailable(f"向量库删除失败: {exc}") from exc
        try:
            path.unlink()
        except OSError as exc:
            raise KnowledgeDocumentInvalid(f"删除文件失败: {exc}") from exc
        return {"source": rel_source, "removed": True}


__all__ = ["RagKnowledgeGateway"]
