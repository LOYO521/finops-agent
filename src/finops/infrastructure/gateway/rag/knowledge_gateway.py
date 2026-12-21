"""RAG 知识库网关：包装检索/问答/索引重建/文档管理，Milvus 不可用时抛应用层异常。"""

from __future__ import annotations

import logging
import os
import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from finops.application.knowledge_service import (
    KnowledgeDocumentInvalid,
    KnowledgeDocumentNotFound,
    KnowledgeUnavailable,
)
from finops.core.config import get_settings
from finops.db.milvus.client import MilvusUnavailable
from finops.integrations.llm.client import LLMClient
from finops.rag import ingest, loader, pipeline, retriever
from finops.rag.loader import DocumentParseError

logger = logging.getLogger(__name__)


def _kind_of(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".md", ".markdown"}:
        return "md"
    return suffix.lstrip(".")


class RagKnowledgeGateway:
    """KnowledgeGatewayPort 的 RAG 实现（向量库 + LLM + 知识目录文件）。"""

    async def search(self, query: str, top_k: int) -> Sequence[Mapping[str, Any]]:
        try:
            return await retriever.search(query, top_k=top_k)
        except MilvusUnavailable as exc:
            raise KnowledgeUnavailable(str(exc)) from exc

    async def answer(self, question: str, top_k: int) -> Mapping[str, Any]:
        try:
            return await pipeline.answer(question, top_k=top_k)
        except MilvusUnavailable as exc:
            raise KnowledgeUnavailable(str(exc)) from exc

    async def build_index(self, *, reset: bool) -> Mapping[str, Any]:
        return await ingest.build_index(reset=reset)

    async def trace(
        self, query: str, top_k: int, *, generate: bool = False
    ) -> Mapping[str, Any]:
        """返回 RAG 召回/重排/提示词/生成的全链路追踪（技术透视页使用）。"""
        try:
            detail = await retriever.trace(query, top_k=top_k)
        except MilvusUnavailable as exc:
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

    async def upload_document(self, filename: str, content: bytes) -> Mapping[str, Any]:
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
        backup = target.read_bytes() if target.is_file() else None
        temp = uploads / f".upload-{uuid.uuid4().hex}{Path(name).suffix}"
        temp.write_bytes(content)
        try:
            os.replace(temp, target)
        except OSError as exc:
            temp.unlink(missing_ok=True)
            raise KnowledgeDocumentInvalid(f"文件保存失败: {exc}") from exc

        try:
            parsed = loader.parse_document(target)
            stats = await ingest.index_file(target, root)
        except DocumentParseError as exc:
            self._restore(target, backup)
            raise KnowledgeDocumentInvalid(f"文档解析失败：{exc}") from exc
        except MilvusUnavailable as exc:
            self._restore(target, backup)
            raise KnowledgeUnavailable(str(exc)) from exc
        except Exception as exc:  # noqa: BLE001 - 入库依赖失败统一提示知识库不可用
            self._restore(target, backup)
            raise KnowledgeUnavailable(f"文档入库失败: {exc}") from exc

        return {
            "source": target.relative_to(root).as_posix(),
            "name": target.name,
            "title": parsed.title,
            "url": parsed.url,
            "kind": _kind_of(target),
            "size_bytes": len(content),
            "chunks": int(stats.get("chunks", 0)),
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
