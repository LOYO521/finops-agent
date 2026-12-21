"""Milvus 客户端：惰性导入/连接，确保未部署 Milvus 时应用仍可离线运行。"""

from __future__ import annotations

import logging
import time
from typing import Any

from finops.core import observability
from finops.core.config import get_settings

logger = logging.getLogger(__name__)


class MilvusUnavailable(RuntimeError):
    """Milvus 不可用（未启动、未安装 pymilvus 或集合缺失）。"""


def _connect() -> None:
    try:
        from pymilvus import connections
    except ImportError as exc:  # pragma: no cover - 依赖缺失场景
        raise MilvusUnavailable("pymilvus 未安装") from exc

    settings = get_settings()
    try:
        if not connections.has_connection("default"):
            connections.connect(
                alias="default",
                host=settings.milvus_host,
                port=str(settings.milvus_port),
                timeout=10,
            )
    except Exception as exc:  # pragma: no cover - 连接失败场景
        raise MilvusUnavailable(f"Milvus 连接失败: {exc}") from exc


def _has_url_field(collection: Any) -> bool:
    return "url" in {field.name for field in collection.schema.fields}


def _create_collection(name: str, dim: int) -> Any:
    from pymilvus import Collection, CollectionSchema, DataType, FieldSchema

    fields = [
        FieldSchema("id", DataType.VARCHAR, is_primary=True, max_length=64),
        FieldSchema("vector", DataType.FLOAT_VECTOR, dim=dim),
        FieldSchema("text", DataType.VARCHAR, max_length=4096),
        FieldSchema("source", DataType.VARCHAR, max_length=512),
        FieldSchema("title", DataType.VARCHAR, max_length=256),
        FieldSchema("chunk_index", DataType.INT32),
        FieldSchema("url", DataType.VARCHAR, max_length=1024),
    ]
    collection = Collection(
        name,
        CollectionSchema(fields, description="FinOps knowledge chunks"),
    )
    collection.create_index(
        "vector",
        {"index_type": "IVF_FLAT", "metric_type": "COSINE", "params": {"nlist": 1024}},
    )
    logger.info("已创建 Milvus 集合 %s", name)
    return collection


def get_collection(create: bool = False) -> Any:
    _connect()
    from pymilvus import Collection, utility

    settings = get_settings()
    if utility.has_collection(settings.milvus_collection):
        collection = Collection(settings.milvus_collection)
        if not _has_url_field(collection):
            if create:
                logger.warning(
                    "Milvus 集合 %s 缺少 url 字段（旧 schema），自动删除后重建",
                    settings.milvus_collection,
                )
                utility.drop_collection(settings.milvus_collection)
                collection = _create_collection(
                    settings.milvus_collection, settings.embedding_dim
                )
            else:
                # 旧 schema 仍可用于检索，search_chunks 会按字段是否存在降级
                collection.load()
                return collection
    elif create:
        collection = _create_collection(settings.milvus_collection, settings.embedding_dim)
    else:
        raise MilvusUnavailable(f"集合 {settings.milvus_collection} 不存在，请先执行 make index")
    collection.load()
    return collection


def is_available() -> bool:
    try:
        get_collection(create=False)
        return True
    except MilvusUnavailable:
        return False
    except Exception:  # pragma: no cover - 防御性兜底
        return False


def reset_collection() -> None:
    """重建前删除集合（幂等）。"""
    _connect()
    from pymilvus import utility

    settings = get_settings()
    if utility.has_collection(settings.milvus_collection):
        utility.drop_collection(settings.milvus_collection)
        logger.info("已删除 Milvus 集合 %s", settings.milvus_collection)


def needs_rebuild() -> bool:
    """集合缺失或 schema 过期（缺少 url 字段）时需要从磁盘全量重建。"""
    _connect()
    from pymilvus import Collection, utility

    settings = get_settings()
    if not utility.has_collection(settings.milvus_collection):
        return True
    return not _has_url_field(Collection(settings.milvus_collection))


def upsert_chunks(rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0
    collection = get_collection(create=True)
    collection.upsert(rows)
    collection.flush()
    return len(rows)


def delete_chunks_by_source(source: str) -> int:
    """按 source 删除切片（文档更新/删除时做增量维护）。"""
    _connect()
    from pymilvus import Collection, utility

    settings = get_settings()
    if not utility.has_collection(settings.milvus_collection):
        return 0
    collection = Collection(settings.milvus_collection)
    escaped = source.replace("\\", "\\\\").replace('"', '\\"')
    result = collection.delete(f'source == "{escaped}"')
    collection.flush()
    return int(getattr(result, "delete_count", 0) or 0)


def search_chunks(vector: list[float], top_k: int = 5) -> list[dict[str, Any]]:
    started = time.perf_counter()
    try:
        collection = get_collection(create=False)
        has_url = _has_url_field(collection)
        output_fields = ["text", "source", "title", "chunk_index"]
        if has_url:
            output_fields.append("url")
        results = collection.search(
            data=[vector],
            anns_field="vector",
            param={"metric_type": "COSINE", "params": {"nprobe": 16}},
            limit=top_k,
            output_fields=output_fields,
        )
    except Exception as exc:
        observability.record_milvus_search(
            ok=False,
            latency_ms=(time.perf_counter() - started) * 1000,
            error=f"{type(exc).__name__}: {exc}",
        )
        raise
    hits: list[dict[str, Any]] = []
    for group in results:
        for hit in group:
            entity = hit.entity
            hits.append(
                {
                    "chunk_id": hit.id,
                    "score": float(hit.score),
                    "text": entity.get("text"),
                    "source": entity.get("source"),
                    "title": entity.get("title"),
                    "chunk_index": entity.get("chunk_index"),
                    "url": entity.get("url") if has_url else "",
                }
            )
    observability.record_milvus_search(
        ok=True, latency_ms=(time.perf_counter() - started) * 1000, hits=len(hits)
    )
    return hits
