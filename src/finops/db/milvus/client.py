"""Milvus 客户端：惰性导入/连接，确保未部署 Milvus 时应用仍可离线运行。"""

from __future__ import annotations

import logging
import time
from collections.abc import Mapping
from typing import Any

from finops.core import observability
from finops.core.config import get_settings

logger = logging.getLogger(__name__)

REQUIRED_FIELDS = (
    "id",
    "vector",
    "text",
    "source",
    "doc_id",
    "doc_title",
    "title",
    "chunk_index",
    "url",
    "category",
    "product",
    "phase",
    "tags",
    "updated_at",
)
VECTOR_INDEX_TYPE = "HNSW"
VECTOR_INDEX_PARAMS = {
    "index_type": "HNSW",
    "metric_type": "COSINE",
    "params": {"M": 16, "efConstruction": 200},
}
SCALAR_INDEX_FIELDS = ("doc_id", "category", "product", "phase", "updated_at", "tags")
OUTPUT_FIELDS = (
    "text",
    "source",
    "doc_id",
    "doc_title",
    "title",
    "chunk_index",
    "url",
    "category",
    "product",
    "phase",
    "tags",
    "updated_at",
)
FILTER_SCALAR_FIELDS = ("doc_id", "category", "product", "phase")
_KINDS_WITHOUT_VECTOR_INDEX = {"IVF_FLAT", "IVF_SQ8", "IVF_PQ", "FLAT", "DISKANN"}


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


def _field_names(collection: Any) -> set[str]:
    schema = getattr(collection, "schema", None)
    fields = getattr(schema, "fields", []) or []
    names: set[str] = set()
    for field in fields:
        name = getattr(field, "name", None)
        if name is None and isinstance(field, str):
            name = field
        if name:
            names.add(str(name))
    return names


def _has_url_field(collection: Any) -> bool:
    return "url" in _field_names(collection)


def _index_type(index: Any) -> str:
    params = getattr(index, "params", None)
    if isinstance(params, Mapping):
        value = params.get("index_type")
        if value:
            return str(value).upper()
    return ""


def _schema_compatible(collection: Any) -> bool:
    fields = _field_names(collection)
    if not set(REQUIRED_FIELDS).issubset(fields):
        return False
    indexes = getattr(collection, "indexes", None) or []
    if indexes:
        types = {_index_type(index) for index in indexes}
        types.discard("")
        if types and not any("HNSW" in value for value in types):
            if types & _KINDS_WITHOUT_VECTOR_INDEX:
                return False
    return True


def _create_collection(name: str, dim: int) -> Any:
    from pymilvus import Collection, CollectionSchema, DataType, FieldSchema

    fields = [
        FieldSchema("id", DataType.VARCHAR, is_primary=True, max_length=64),
        FieldSchema("vector", DataType.FLOAT_VECTOR, dim=dim),
        FieldSchema("text", DataType.VARCHAR, max_length=4096),
        FieldSchema("source", DataType.VARCHAR, max_length=512),
        FieldSchema("doc_id", DataType.VARCHAR, max_length=64),
        FieldSchema("doc_title", DataType.VARCHAR, max_length=256),
        FieldSchema("title", DataType.VARCHAR, max_length=256),
        FieldSchema("chunk_index", DataType.INT32),
        FieldSchema("url", DataType.VARCHAR, max_length=1024),
        FieldSchema("category", DataType.VARCHAR, max_length=64),
        FieldSchema("product", DataType.VARCHAR, max_length=64),
        FieldSchema("phase", DataType.VARCHAR, max_length=32),
        FieldSchema(
            "tags",
            DataType.ARRAY,
            element_type=DataType.VARCHAR,
            max_capacity=32,
            max_length=128,
        ),
        FieldSchema("updated_at", DataType.VARCHAR, max_length=40),
    ]
    collection = Collection(
        name,
        CollectionSchema(fields, description="FinOps knowledge chunks"),
    )
    collection.create_index("vector", VECTOR_INDEX_PARAMS)
    for field_name in SCALAR_INDEX_FIELDS:
        if field_name not in {field.name for field in fields}:
            continue
        try:
            collection.create_index(field_name, {"index_type": "INVERTED"})
        except Exception as exc:  # noqa: BLE001 - 不同 Milvus 版本对 ARRAY 标量索引支持不一
            logger.warning("创建 Milvus 标量索引 %s 失败（忽略）: %s", field_name, exc)
    logger.info("已创建 Milvus 集合 %s", name)
    return collection


def get_collection(create: bool = False) -> Any:
    _connect()
    from pymilvus import Collection, utility

    settings = get_settings()
    if utility.has_collection(settings.milvus_collection):
        collection = Collection(settings.milvus_collection)
        if not _schema_compatible(collection):
            if create:
                logger.warning(
                    "Milvus 集合 %s 字段或索引不兼容（旧 schema），自动删除后重建",
                    settings.milvus_collection,
                )
                utility.drop_collection(settings.milvus_collection)
                collection = _create_collection(
                    settings.milvus_collection, settings.embedding_dim
                )
            else:
                # 旧 schema 仍可用于检索，search_chunks / query_chunks 按字段降级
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
    """集合缺失或 schema/索引过期（缺标量字段或非 HNSW）时需要全量重建。"""
    _connect()
    from pymilvus import Collection, utility

    settings = get_settings()
    if not utility.has_collection(settings.milvus_collection):
        return True
    return not _schema_compatible(Collection(settings.milvus_collection))


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def build_filter_expr(filters: Mapping[str, Any] | None) -> str:
    """把 filters 字典翻译为 Milvus 标量过滤表达式。"""
    if not filters:
        return ""
    clauses: list[str] = []
    for field in FILTER_SCALAR_FIELDS:
        value = filters.get(field)
        if value is None:
            continue
        text = str(value).strip()
        if not text:
            continue
        clauses.append(f'{field} == "{_escape(text)}"')
    raw_tags = filters.get("tags")
    if raw_tags is not None:
        if isinstance(raw_tags, str):
            tag_values = [raw_tags]
        elif isinstance(raw_tags, (list, tuple, set)):
            tag_values = [str(item) for item in raw_tags]
        else:
            tag_values = [str(raw_tags)]
        for tag in tag_values:
            cleaned = tag.strip()
            if cleaned:
                clauses.append(f'ARRAY_CONTAINS(tags, "{_escape(cleaned)}")')
    return " and ".join(clauses)


def _ensure_filter_fields(collection: Any, filters: Mapping[str, Any] | None) -> None:
    if not filters:
        return
    fields = _field_names(collection)
    requested = [key for key in (*FILTER_SCALAR_FIELDS, "tags") if filters.get(key)]
    missing = [key for key in requested if key not in fields]
    if missing:
        raise MilvusUnavailable(
            f"Milvus 集合缺少标量字段 {', '.join(missing)}，"
            "请执行知识库重建（POST /knowledge/rebuild）"
        )


def _normalize_row(row: Mapping[str, Any]) -> dict[str, Any]:
    data = dict(row)
    data.setdefault("url", "")
    data.setdefault("doc_id", "")
    data.setdefault("doc_title", str(data.get("title") or ""))
    data.setdefault("title", "")
    data.setdefault("chunk_index", 0)
    data.setdefault("category", "general")
    data.setdefault("product", "general")
    data.setdefault("phase", "general")
    data.setdefault("updated_at", "")
    tags = data.get("tags")
    if tags is None:
        data["tags"] = []
    elif isinstance(tags, str):
        data["tags"] = [item.strip() for item in tags.split(",") if item.strip()]
    elif isinstance(tags, (list, tuple, set)):
        data["tags"] = [str(item) for item in tags]
    else:
        data["tags"] = [str(tags)]
    return data


def upsert_chunks(rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0
    collection = get_collection(create=True)
    normalized = [_normalize_row(row) for row in rows]
    collection.upsert(normalized)
    collection.flush()
    return len(normalized)


def _delete_by_expr(field: str, value: str) -> int:
    _connect()
    from pymilvus import Collection, utility

    settings = get_settings()
    if not utility.has_collection(settings.milvus_collection):
        return 0
    collection = Collection(settings.milvus_collection)
    if field not in _field_names(collection):
        raise MilvusUnavailable(
            f"Milvus 集合缺少字段 {field}，请执行知识库重建（POST /knowledge/rebuild）"
        )
    result = collection.delete(f'{field} == "{_escape(value)}"')
    collection.flush()
    return int(getattr(result, "delete_count", 0) or 0)


def delete_chunks_by_source(source: str) -> int:
    """按 source 删除切片（文档更新/删除时做增量维护）。"""
    return _delete_by_expr("source", source)


def delete_chunks_by_doc_id(doc_id: str) -> int:
    """按 doc_id 删除文档的全部切片。"""
    return _delete_by_expr("doc_id", doc_id)


def _entity_get(entity: Any, name: str) -> Any:
    if entity is None:
        return None
    if isinstance(entity, Mapping):
        return entity.get(name)
    getter = getattr(entity, "get", None)
    if callable(getter):
        try:
            return getter(name)
        except Exception:  # noqa: BLE001 - 不同版本 entity 行为差异
            return None
    return getattr(entity, name, None)


def _normalize_tags(value: Any) -> list[str]:
    if isinstance(value, (list, tuple, set)):
        return [str(item) for item in value]
    if isinstance(value, str) and value.strip():
        return [item.strip() for item in value.split(",") if item.strip()]
    return []


def _hit_from_entity(entity: Any, chunk_id: str, score: float) -> dict[str, Any]:
    title = _entity_get(entity, "title") or ""
    doc_title = _entity_get(entity, "doc_title") or title or ""
    return {
        "chunk_id": chunk_id,
        "score": float(score),
        "text": _entity_get(entity, "text") or "",
        "source": _entity_get(entity, "source") or "",
        "doc_id": _entity_get(entity, "doc_id") or "",
        "doc_title": doc_title,
        "title": title,
        "chunk_index": _entity_get(entity, "chunk_index") or 0,
        "url": _entity_get(entity, "url") or "",
        "category": _entity_get(entity, "category") or "",
        "product": _entity_get(entity, "product") or "",
        "phase": _entity_get(entity, "phase") or "",
        "tags": _normalize_tags(_entity_get(entity, "tags")),
        "updated_at": _entity_get(entity, "updated_at") or "",
    }


def _output_fields_for(collection: Any) -> list[str]:
    fields = _field_names(collection)
    return [name for name in OUTPUT_FIELDS if name in fields]


def search_chunks(
    vector: list[float],
    top_k: int = 20,
    filters: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    started = time.perf_counter()
    try:
        collection = get_collection(create=False)
        _ensure_filter_fields(collection, filters)
        expr = build_filter_expr(filters)
        output_fields = _output_fields_for(collection)
        kwargs: dict[str, Any] = {
            "data": [vector],
            "anns_field": "vector",
            "param": {
                "metric_type": "COSINE",
                "params": {"ef": max(64, int(top_k))},
            },
            "limit": top_k,
            "output_fields": output_fields,
        }
        if expr:
            kwargs["expr"] = expr
        results = collection.search(**kwargs)
    except Exception as exc:
        observability.record_milvus_search(
            ok=False,
            latency_ms=(time.perf_counter() - started) * 1000,
            error=f"{type(exc).__name__}: {exc}",
        )
        if isinstance(exc, MilvusUnavailable):
            raise
        raise MilvusUnavailable(f"Milvus 检索失败: {exc}") from exc
    hits: list[dict[str, Any]] = []
    for group in results:
        for hit in group:
            hits.append(_hit_from_entity(hit.entity, str(hit.id), float(hit.score)))
    observability.record_milvus_search(
        ok=True, latency_ms=(time.perf_counter() - started) * 1000, hits=len(hits)
    )
    return hits


def query_chunks(
    filters: Mapping[str, Any] | None = None,
    limit: int = 10000,
) -> list[dict[str, Any]]:
    """按标量条件拉取候选切片（供 BM25 关键词召回）。"""
    try:
        collection = get_collection(create=False)
        _ensure_filter_fields(collection, filters)
        expr = build_filter_expr(filters) or 'id != ""'
        output_fields = _output_fields_for(collection)
        if "id" not in output_fields:
            output_fields = ["id", *output_fields]
        rows = collection.query(expr, output_fields=output_fields, limit=limit)
    except Exception as exc:
        if isinstance(exc, MilvusUnavailable):
            raise
        raise MilvusUnavailable(f"Milvus 查询失败: {exc}") from exc
    hits: list[dict[str, Any]] = []
    for row in rows or []:
        chunk_id = str(
            _entity_get(row, "id") or _entity_get(row, "chunk_id") or ""
        )
        hits.append(_hit_from_entity(row, chunk_id, 0.0))
    return hits
