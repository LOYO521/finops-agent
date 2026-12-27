"""Milvus 客户端单测：schema/索引兼容、标量过滤、混合检索底座（不连真实 Milvus）。"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pymilvus
import pytest

from finops.db.milvus import client


class FakeField:
    def __init__(self, name: str, dtype: Any, **kwargs: Any) -> None:
        self.name = name
        self.dtype = dtype
        self.kwargs = kwargs


class FakeSchema:
    def __init__(self, fields: list[FakeField], description: str = "") -> None:
        self.fields = fields
        self.description = description


class FakeDataType:
    VARCHAR = "VARCHAR"
    FLOAT_VECTOR = "FLOAT_VECTOR"
    INT32 = "INT32"
    ARRAY = "ARRAY"


class FakeCollection:
    def __init__(self, name: str, schema: FakeSchema | None = None) -> None:
        self.name = name
        self.schema = schema or SimpleNamespace(fields=[])
        self.indexes: list[Any] = []
        self.loaded = False
        self.index_fail_fields: set[str] = set()
        self.upserted: list[list[dict[str, Any]]] = []
        self.flushed = 0
        self.deleted_exprs: list[str] = []
        self.deleted_count = 0

    def create_index(self, field_name: str, params: dict[str, Any]) -> None:
        if field_name in self.index_fail_fields:
            raise RuntimeError(f"index {field_name} unsupported")
        self.indexes.append(SimpleNamespace(field_name=field_name, params=params))

    def load(self) -> None:
        self.loaded = True

    def upsert(self, rows: list[dict[str, Any]]) -> None:
        self.upserted.append(rows)

    def flush(self) -> None:
        self.flushed += 1

    def delete(self, expr: str) -> Any:
        self.deleted_exprs.append(expr)
        return SimpleNamespace(delete_count=self.deleted_count)


def _collection_with_fields(
    fields: tuple[str, ...], indexes: list[Any] | None = None
) -> SimpleNamespace:
    return SimpleNamespace(
        schema=SimpleNamespace(fields=[SimpleNamespace(name=name) for name in fields]),
        indexes=indexes or [],
    )


def test_create_collection_builds_scalar_fields_hnsw_and_scalar_indexes(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    created: list[FakeCollection] = []

    def collection_factory(name: str, schema: FakeSchema) -> FakeCollection:
        collection = FakeCollection(name, schema)
        created.append(collection)
        return collection

    monkeypatch.setattr(pymilvus, "Collection", collection_factory)
    monkeypatch.setattr(pymilvus, "CollectionSchema", FakeSchema)
    monkeypatch.setattr(pymilvus, "FieldSchema", FakeField)
    monkeypatch.setattr(pymilvus, "DataType", FakeDataType)

    collection = client._create_collection("finops_knowledge", 1024)

    assert collection.name == "finops_knowledge"
    fields = {field.name: field for field in collection.schema.fields}
    assert tuple(fields) == client.REQUIRED_FIELDS
    assert set(client.REQUIRED_FIELDS) == {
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
    }
    assert fields["vector"].dtype == FakeDataType.FLOAT_VECTOR
    assert fields["vector"].kwargs["dim"] == 1024
    assert fields["tags"].dtype == FakeDataType.ARRAY
    assert fields["tags"].kwargs["element_type"] == FakeDataType.VARCHAR
    assert fields["tags"].kwargs["max_length"] == 128
    assert fields["tags"].kwargs["max_capacity"] == 32

    indexed = {index.field_name: index.params for index in collection.indexes}
    assert indexed["vector"] == {
        "index_type": "HNSW",
        "metric_type": "COSINE",
        "params": {"M": 16, "efConstruction": 200},
    }
    for field_name in client.SCALAR_INDEX_FIELDS:
        assert indexed[field_name] == {"index_type": "INVERTED"}


def test_create_collection_tolerates_scalar_index_failure(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    def collection_factory(name: str, schema: FakeSchema) -> FakeCollection:
        collection = FakeCollection(name, schema)
        collection.index_fail_fields = {"tags"}
        return collection

    monkeypatch.setattr(pymilvus, "Collection", collection_factory)
    monkeypatch.setattr(pymilvus, "CollectionSchema", FakeSchema)
    monkeypatch.setattr(pymilvus, "FieldSchema", FakeField)
    monkeypatch.setattr(pymilvus, "DataType", FakeDataType)

    collection = client._create_collection("finops_knowledge", 1024)
    indexed_fields = {index.field_name for index in collection.indexes}
    assert "tags" not in indexed_fields
    assert "category" in indexed_fields
    assert "vector" in indexed_fields


def test_schema_compatible_detects_missing_fields_and_old_index() -> None:
    complete = _collection_with_fields(
        client.REQUIRED_FIELDS, [SimpleNamespace(params={"index_type": "HNSW"})]
    )
    assert client._schema_compatible(complete) is True

    lowercase = _collection_with_fields(
        client.REQUIRED_FIELDS, [SimpleNamespace(params={"index_type": "hnsw"})]
    )
    assert client._schema_compatible(lowercase) is True

    missing_field = _collection_with_fields(
        tuple(name for name in client.REQUIRED_FIELDS if name != "doc_id"),
        [SimpleNamespace(params={"index_type": "HNSW"})],
    )
    assert client._schema_compatible(missing_field) is False

    old_index = _collection_with_fields(
        client.REQUIRED_FIELDS, [SimpleNamespace(params={"index_type": "IVF_FLAT"})]
    )
    assert client._schema_compatible(old_index) is False


def test_needs_rebuild_checks_collection_presence_and_schema(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client, "_connect", lambda: None)
    complete = _collection_with_fields(
        client.REQUIRED_FIELDS, [SimpleNamespace(params={"index_type": "HNSW"})]
    )
    old = _collection_with_fields(("id", "vector", "text", "source"))
    state = {"exists": False, "collection": complete}

    monkeypatch.setattr(pymilvus.utility, "has_collection", lambda name: state["exists"])
    monkeypatch.setattr(pymilvus, "Collection", lambda name: state["collection"])

    assert client.needs_rebuild() is True

    state["exists"] = True
    state["collection"] = complete
    assert client.needs_rebuild() is False

    state["collection"] = old
    assert client.needs_rebuild() is True


def test_get_collection_rebuilds_incompatible_schema_only_when_create(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client, "_connect", lambda: None)
    old = FakeCollection("finops_knowledge")
    old.schema = SimpleNamespace(
        fields=[SimpleNamespace(name=name) for name in ("id", "vector", "text", "source")]
    )
    old.indexes = []
    rebuilt = FakeCollection("finops_knowledge")
    rebuilt.schema = SimpleNamespace(
        fields=[SimpleNamespace(name=name) for name in client.REQUIRED_FIELDS]
    )
    rebuilt.indexes = [SimpleNamespace(params={"index_type": "HNSW"})]
    dropped: list[str] = []
    created: list[tuple[str, int]] = []

    monkeypatch.setattr(pymilvus.utility, "has_collection", lambda name: True)
    monkeypatch.setattr(pymilvus, "Collection", lambda name: old)
    monkeypatch.setattr(
        pymilvus.utility, "drop_collection", lambda name: dropped.append(name)
    )

    def fake_create(name: str, dim: int) -> FakeCollection:
        created.append((name, dim))
        return rebuilt

    monkeypatch.setattr(client, "_create_collection", fake_create)

    read_collection = client.get_collection(create=False)
    assert read_collection is old
    assert old.loaded is True
    assert dropped == []
    assert created == []

    write_collection = client.get_collection(create=True)
    assert write_collection is rebuilt
    assert dropped == ["finops_knowledge"]
    assert created and created[0][0] == "finops_knowledge"
    assert rebuilt.loaded is True


def test_get_collection_missing_without_create_raises(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client, "_connect", lambda: None)
    monkeypatch.setattr(pymilvus.utility, "has_collection", lambda name: False)
    with pytest.raises(client.MilvusUnavailable, match="不存在"):
        client.get_collection(create=False)


def test_build_filter_expr_supports_scalars_and_tags_array() -> None:
    assert client.build_filter_expr(None) == ""
    assert client.build_filter_expr({}) == ""
    assert client.build_filter_expr({"category": "  "}) == ""

    expr = client.build_filter_expr(
        {
            "category": "aliyun",
            "product": "ecs",
            "phase": "optimize",
            "doc_id": 'doc"1',
            "tags": ["finops", "ecs"],
            "ignored": "x",
        }
    )
    assert expr == (
        'doc_id == "doc\\"1" and category == "aliyun" and product == "ecs" '
        'and phase == "optimize" and ARRAY_CONTAINS(tags, "finops") '
        'and ARRAY_CONTAINS(tags, "ecs")'
    )
    assert client.build_filter_expr({"tags": "finops"}) == 'ARRAY_CONTAINS(tags, "finops")'
    assert client._escape("a\\b\"c") == 'a\\\\b\\"c'


def test_search_chunks_uses_filters_hnsw_ef_and_returns_metadata(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, Any] = {}
    entity = {
        "text": "正文",
        "source": "aliyun/a.md",
        "doc_id": "doc-1",
        "doc_title": "文档标题",
        "title": "章节标题",
        "chunk_index": 2,
        "url": "https://example.com/a",
        "category": "aliyun",
        "product": "ecs",
        "phase": "optimize",
        "tags": ["finops"],
        "updated_at": "2026-12-01T00:00:00+00:00",
    }
    fake_hit = SimpleNamespace(id="chunk-1", score=0.88, entity=entity)
    collection = FakeCollection("finops_knowledge")
    collection.schema = SimpleNamespace(
        fields=[SimpleNamespace(name=name) for name in client.REQUIRED_FIELDS]
    )

    def fake_search(**kwargs: Any) -> list[list[Any]]:
        captured.update(kwargs)
        return [[fake_hit]]

    collection.search = fake_search  # type: ignore[attr-defined]
    monkeypatch.setattr(client, "get_collection", lambda create=False: collection)

    hits = client.search_chunks(
        [0.1, 0.2], top_k=20, filters={"category": "aliyun", "product": "ecs"}
    )

    assert captured["limit"] == 20
    assert captured["param"] == {"metric_type": "COSINE", "params": {"ef": 64}}
    assert captured["expr"] == (
        'category == "aliyun" and product == "ecs"'
    )
    assert set(captured["output_fields"]) == set(client.OUTPUT_FIELDS)
    (hit,) = hits
    assert hit["chunk_id"] == "chunk-1"
    assert hit["score"] == 0.88
    assert hit["doc_id"] == "doc-1"
    assert hit["doc_title"] == "文档标题"
    assert hit["title"] == "章节标题"
    assert hit["tags"] == ["finops"]
    assert hit["category"] == "aliyun"
    assert hit["chunk_index"] == 2


def test_search_chunks_without_filters_omits_expr_and_scales_ef(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, Any] = {}
    collection = FakeCollection("finops_knowledge")
    collection.schema = SimpleNamespace(
        fields=[SimpleNamespace(name=name) for name in client.REQUIRED_FIELDS]
    )

    def fake_search(**kwargs: Any) -> list[list[Any]]:
        captured.update(kwargs)
        return []

    collection.search = fake_search  # type: ignore[attr-defined]
    monkeypatch.setattr(client, "get_collection", lambda create=False: collection)

    assert client.search_chunks([0.1], top_k=100) == []
    assert "expr" not in captured
    assert captured["param"]["params"]["ef"] == 100


def test_search_chunks_old_schema_with_filter_and_failures(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = FakeCollection("finops_knowledge")
    old.schema = SimpleNamespace(
        fields=[SimpleNamespace(name=name) for name in ("id", "vector", "text", "source")]
    )
    monkeypatch.setattr(client, "get_collection", lambda create=False: old)

    with pytest.raises(client.MilvusUnavailable, match="缺少标量字段"):
        client.search_chunks([0.1], filters={"category": "aliyun"})

    complete = FakeCollection("finops_knowledge")
    complete.schema = SimpleNamespace(
        fields=[SimpleNamespace(name=name) for name in client.REQUIRED_FIELDS]
    )

    def broken_search(**kwargs: Any) -> Any:
        raise RuntimeError("boom")

    complete.search = broken_search  # type: ignore[attr-defined]
    monkeypatch.setattr(client, "get_collection", lambda create=False: complete)
    with pytest.raises(client.MilvusUnavailable, match="检索失败"):
        client.search_chunks([0.1])

    def unavailable(create: bool = False) -> Any:
        raise client.MilvusUnavailable("not connected")

    monkeypatch.setattr(client, "get_collection", unavailable)
    with pytest.raises(client.MilvusUnavailable, match="not connected"):
        client.search_chunks([0.1])


def test_query_chunks_passes_filter_and_reads_rows(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, Any] = {}
    collection = FakeCollection("finops_knowledge")
    collection.schema = SimpleNamespace(
        fields=[SimpleNamespace(name=name) for name in client.REQUIRED_FIELDS]
    )
    rows = [
        {
            "id": "chunk-1",
            "text": "正文",
            "source": "aliyun/a.md",
            "doc_id": "doc-1",
            "doc_title": "文档",
            "title": "章节",
            "chunk_index": 0,
            "url": "",
            "category": "aliyun",
            "product": "ecs",
            "phase": "optimize",
            "tags": ["finops"],
            "updated_at": "",
        }
    ]

    def fake_query(expr: str, output_fields: list[str], limit: int) -> list[dict]:
        captured["expr"] = expr
        captured["output_fields"] = output_fields
        captured["limit"] = limit
        return rows

    collection.query = fake_query  # type: ignore[attr-defined]
    monkeypatch.setattr(client, "get_collection", lambda create=False: collection)

    hits = client.query_chunks(filters={"tags": ["finops"]}, limit=50)
    assert captured["expr"] == 'ARRAY_CONTAINS(tags, "finops")'
    assert "id" in captured["output_fields"]
    assert "text" in captured["output_fields"]
    assert captured["limit"] == 50
    assert hits[0]["chunk_id"] == "chunk-1"
    assert hits[0]["tags"] == ["finops"]
    assert hits[0]["score"] == 0.0

    client.query_chunks()
    assert captured["expr"] == 'id != ""'


def test_query_chunks_wraps_errors(app_env, monkeypatch: pytest.MonkeyPatch) -> None:
    complete = FakeCollection("finops_knowledge")
    complete.schema = SimpleNamespace(
        fields=[SimpleNamespace(name=name) for name in client.REQUIRED_FIELDS]
    )

    def broken_query(*args: Any, **kwargs: Any) -> list[dict]:
        raise RuntimeError("query boom")

    complete.query = broken_query  # type: ignore[attr-defined]
    monkeypatch.setattr(client, "get_collection", lambda create=False: complete)
    with pytest.raises(client.MilvusUnavailable, match="查询失败"):
        client.query_chunks()


def test_upsert_chunks_normalizes_rows(app_env, monkeypatch: pytest.MonkeyPatch) -> None:
    collection = FakeCollection("finops_knowledge")
    monkeypatch.setattr(client, "get_collection", lambda create=False: collection)

    assert client.upsert_chunks([]) == 0
    assert collection.upserted == []

    count = client.upsert_chunks(
        [
            {
                "id": "c1",
                "vector": [0.1],
                "text": "正文",
                "source": "a.md",
                "tags": "finops, ecs",
            }
        ]
    )
    assert count == 1
    assert collection.flushed == 1
    row = collection.upserted[0][0]
    assert row["tags"] == ["finops", "ecs"]
    assert row["url"] == ""
    assert row["doc_id"] == ""
    assert row["doc_title"] == ""
    assert row["category"] == "general"
    assert row["product"] == "general"
    assert row["phase"] == "general"
    assert row["updated_at"] == ""
    assert row["chunk_index"] == 0


def test_delete_chunks_by_source_and_doc_id(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = FakeCollection("finops_knowledge")
    old.schema = SimpleNamespace(
        fields=[SimpleNamespace(name=name) for name in ("id", "vector", "text", "source")]
    )
    state = {"exists": True, "collection": old}
    monkeypatch.setattr(client, "_connect", lambda: None)
    monkeypatch.setattr(
        pymilvus.utility, "has_collection", lambda name: state["exists"]
    )
    monkeypatch.setattr(pymilvus, "Collection", lambda name: state["collection"])

    with pytest.raises(client.MilvusUnavailable, match="缺少字段 doc_id"):
        client.delete_chunks_by_doc_id("doc-1")

    old.deleted_count = 3
    assert client.delete_chunks_by_source('aliyun/a"b.md') == 3
    assert old.deleted_exprs == ['source == "aliyun/a\\"b.md"']
    assert old.flushed == 1

    state["exists"] = False
    assert client.delete_chunks_by_source("aliyun/a.md") == 0
