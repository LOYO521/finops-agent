"""ResourceTagService 单测：窗口查询、修复编排与云侧写入（内存假件）。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime

import pytest

from finops.application.resource_tag_service import ResourceTagService
from finops.core.errors import AppError
from finops.domain.resource.model import ResourceRecord
from finops.schemas.resources import TagRepairIn

_POLICY = {
    "required": {
        "department": {},
        "env": {"allowed_values": ["prod", "staging", "dev", "test"]},
    }
}


class FakeRepository:
    def __init__(self, records: Sequence[ResourceRecord]) -> None:
        self.records = {record.resource_id: record for record in records}

    def get(self, resource_id: str) -> ResourceRecord | None:
        return self.records.get(resource_id)

    def list_created_between(
        self, start: datetime, end: datetime, resource_type: str | None = None
    ) -> Sequence[ResourceRecord]:
        def effective(record: ResourceRecord) -> datetime | None:
            return record.created_at or record.first_seen_at

        items = [
            record
            for record in self.records.values()
            if (moment := effective(record)) is not None
            and start <= moment < end
            and (resource_type is None or record.resource_type == resource_type)
        ]
        return sorted(items, key=lambda record: (effective(record), record.resource_id))

    def update_tags(
        self,
        resource_id: str,
        set_tags: Mapping[str, str],
        remove_keys: Sequence[str],
    ) -> ResourceRecord | None:
        record = self.records.get(resource_id)
        if record is None:
            return None
        tags = dict(record.tags)
        tags.update(set_tags)
        for key in remove_keys:
            tags.pop(key, None)
        updated = replace(record, tags=tags)
        self.records[resource_id] = updated
        return updated


class FakePolicyProvider:
    def load(self) -> Mapping[str, object]:
        return _POLICY


class FakeWriter:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.tagged: list[tuple[str, str, list[str], dict[str, str]]] = []
        self.untagged: list[tuple[str, str, list[str], list[str]]] = []

    def tag_resources(
        self,
        region_id: str,
        resource_type: str,
        resource_ids: Sequence[str],
        tags: Mapping[str, str],
    ) -> None:
        if self.fail:
            raise RuntimeError("mock deny")
        self.tagged.append((region_id, resource_type, list(resource_ids), dict(tags)))

    def untag_resources(
        self,
        region_id: str,
        resource_type: str,
        resource_ids: Sequence[str],
        tag_keys: Sequence[str],
    ) -> None:
        if self.fail:
            raise RuntimeError("mock deny")
        self.untagged.append((region_id, resource_type, list(resource_ids), list(tag_keys)))


def _record(
    resource_id: str,
    created_at: datetime | None = None,
    tags: Mapping[str, str] | None = None,
    region: str = "cn-hangzhou",
    resource_type: str = "ecs",
    first_seen: datetime | None = None,
) -> ResourceRecord:
    return ResourceRecord(
        resource_id=resource_id,
        resource_type=resource_type,
        region_id=region,
        status="Running",
        tags=dict(tags or {}),
        created_at=created_at,
        first_seen_at=first_seen,
    )


def _service(records: Sequence[ResourceRecord], writer: FakeWriter | None = None):
    return ResourceTagService(FakeRepository(records), FakePolicyProvider(), writer)


def test_new_resources_filters_window_and_counts() -> None:
    today = date(2026, 12, 16)
    records = [
        _record("i-today", datetime(2026, 12, 16, 9), {"department": "platform", "env": "prod"}),
        _record("i-old", datetime(2026, 11, 20, 9), {"department": "data", "env": "prd"}),
        _record("i-seen", None, {"env": "dev"}, first_seen=datetime(2026, 12, 15, 10)),
    ]
    result = _service(records).new_resources("this_week", today=today)
    assert result.total == 2
    assert {item.resource_id for item in result.items} == {"i-today", "i-seen"}
    assert result.compliant == 1
    assert result.missing == 1
    assert result.invalid == 0
    assert [rule.key for rule in result.policy] == ["department", "env"]


def test_new_resources_invalid_window_raises_app_error() -> None:
    with pytest.raises(AppError) as excinfo:
        _service([]).new_resources("this_year", today=date(2026, 12, 16))
    assert excinfo.value.code == "INVALID_WINDOW"
    assert excinfo.value.http_status == 422


def test_new_resources_type_filter_case_insensitive() -> None:
    today = date(2026, 12, 16)
    records = [
        _record("i-ecs", datetime(2026, 12, 16, 9), {"department": "a", "env": "prod"}),
        _record(
            "oss-1",
            datetime(2026, 12, 16, 9),
            {"department": "a", "env": "prod"},
            resource_type="oss",
        ),
    ]
    result = _service(records).new_resources("today", resource_type="OSS", today=today)
    assert result.total == 1
    assert result.items[0].resource_id == "oss-1"


def test_repair_merges_and_removes_tags() -> None:
    records = [_record("lb-1", resource_type="slb")]
    result = _service(records).repair(
        TagRepairIn(resource_ids=["lb-1"], set={"department": "platform"}, remove=["owner"])
    )
    assert result.updated == 1 and result.failed == 0
    item = result.results[0]
    assert item.status == "updated"
    assert item.tags == {"department": "platform"}
    assert item.tag_health is not None
    assert item.tag_health.missing == ["env"]


def test_repair_invalid_value_rejected() -> None:
    with pytest.raises(AppError) as excinfo:
        _service([_record("i-1")]).repair(TagRepairIn(resource_ids=["i-1"], set={"env": "prd"}))
    assert excinfo.value.code == "INVALID_TAG_VALUE"
    assert excinfo.value.http_status == 422


def test_repair_reports_not_found() -> None:
    result = _service([]).repair(TagRepairIn(resource_ids=["nope"], set={"owner": "alice"}))
    assert result.updated == 0 and result.failed == 1
    assert result.results[0].status == "not_found"


def test_repair_apply_cloud_groups_by_region() -> None:
    writer = FakeWriter()
    records = [
        _record("i-1", region="cn-hangzhou"),
        _record("i-2", region="cn-shanghai"),
    ]
    result = _service(records, writer).repair(
        TagRepairIn(
            resource_ids=["i-1", "i-2"],
            set={"department": "data"},
            remove=["owner"],
            apply_cloud=True,
        )
    )
    assert result.updated == 2
    assert {call[0] for call in writer.tagged} == {"cn-hangzhou", "cn-shanghai"}
    assert sorted(ids[0] for _, _, ids, _ in writer.tagged) == ["i-1", "i-2"]
    assert len(writer.untagged) == 2


def test_repair_apply_cloud_failure_translated_to_502() -> None:
    writer = FakeWriter(fail=True)
    with pytest.raises(AppError) as excinfo:
        _service([_record("i-1")], writer).repair(
            TagRepairIn(resource_ids=["i-1"], set={"department": "data"}, apply_cloud=True)
        )
    assert excinfo.value.code == "CLOUD_TAG_FAILED"
    assert excinfo.value.http_status == 502


def test_repair_apply_cloud_requires_writer() -> None:
    with pytest.raises(AppError) as excinfo:
        _service([_record("i-1")]).repair(
            TagRepairIn(resource_ids=["i-1"], set={"department": "data"}, apply_cloud=True)
        )
    assert excinfo.value.code == "CLOUD_TAG_UNSUPPORTED"
    assert excinfo.value.http_status == 422
