"""标签治理应用服务单测：覆盖率、待补标、批量打标（只读原则）与 tag_audit skill。"""

from __future__ import annotations

import csv
import io
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime, time, timedelta

import pytest

from finops.application.resource_tag_service import ResourceTagService
from finops.core.errors import AppError
from finops.domain.enums import SyncStatus
from finops.domain.resource.model import ResourceRecord
from finops.schemas.resources import TagRepairIn

_POLICY = {
    "coverage_threshold": 90,
    "required": {
        "AppCode": {"description": "应用编码"},
        "AppName": {"description": "应用名称"},
        "BU": {"description": "业务单元"},
        "CostCenter": {"description": "成本中心"},
        "Environment": {
            "description": "运行环境",
            "allowed_values": ["prod", "staging", "test", "dev"],
        },
    },
    "resource_group_fallback_products": ["slb"],
}


class FakeRepository:
    def __init__(self, records: Sequence[ResourceRecord]) -> None:
        self.records = {record.resource_id: record for record in records}

    def iter_all(self, resource_type: str | None = None) -> Sequence[ResourceRecord]:
        items = sorted(self.records.values(), key=lambda record: record.resource_id)
        if resource_type:
            items = [record for record in items if record.resource_type == resource_type]
        return items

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
        self.calls = 0
        self.tagged: list[tuple[str, str, list[str], dict[str, str]]] = []
        self.untagged: list[tuple[str, str, list[str], list[str]]] = []

    def tag_resources(
        self,
        region_id: str,
        resource_type: str,
        resource_ids: Sequence[str],
        tags: Mapping[str, str],
    ) -> None:
        self.calls += 1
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
        self.calls += 1
        if self.fail:
            raise RuntimeError("mock deny")
        self.untagged.append((region_id, resource_type, list(resource_ids), list(tag_keys)))


class FakeJobs:
    def __init__(self) -> None:
        self.events: list[tuple[object, ...]] = []
        self._seq = 0

    def open(self, job_type: str, range_start: date, range_end: date) -> str:
        self._seq += 1
        job_id = f"job-{self._seq}"
        self.events.append(("open", job_id, job_type, range_start, range_end))
        return job_id

    def close(self, job_id: str, status: SyncStatus, detail: str | None = None) -> None:
        self.events.append(("close", job_id, status, detail))


def _full_tags(**overrides: str) -> dict[str, str]:
    tags = {
        "AppCode": "FDE",
        "AppName": "FDE",
        "BU": "CD",
        "CostCenter": "3126",
        "Environment": "prod",
    }
    tags.update(overrides)
    return tags


def _record(
    resource_id: str,
    *,
    resource_type: str = "ecs",
    region: str = "cn-hangzhou",
    tags: Mapping[str, str] | None = None,
    account_id: str = "100001",
    resource_group_id: str = "rg-a",
    created_at: datetime | None = None,
    first_seen_at: datetime | None = None,
) -> ResourceRecord:
    return ResourceRecord(
        resource_id=resource_id,
        resource_type=resource_type,
        region_id=region,
        status="Running",
        tags=dict(tags or {}),
        created_at=created_at,
        first_seen_at=first_seen_at,
        account_id=account_id,
        resource_group_id=resource_group_id,
    )


def _tagged_records() -> list[ResourceRecord]:
    return [
        _record("r1", tags=_full_tags()),
        _record("r2", tags={"AppCode": "FDE", "AppName": "FDE", "CostCenter": "3126"}),
        _record(
            "lb-1",
            resource_type="slb",
            tags={},
            account_id="100002",
            resource_group_id="rg-network",
        ),
        _record(
            "r4",
            resource_type="oss",
            region="cn-shanghai",
            tags=_full_tags(
                AppCode="DATA",
                AppName="DATA",
                CostCenter="4001",
                Environment="prd",
            ),
            account_id="100002",
            resource_group_id="rg-b",
        ),
    ]


def _service(
    records: Sequence[ResourceRecord],
    writer: FakeWriter | None = None,
    jobs: FakeJobs | None = None,
) -> ResourceTagService:
    return ResourceTagService(FakeRepository(records), FakePolicyProvider(), writer, jobs)


# ---------------------------------------------------------------------------
# 策略与覆盖率
# ---------------------------------------------------------------------------


def test_keys_returns_policy_specs() -> None:
    result = _service([]).keys()
    assert result.required_keys == ["AppCode", "AppName", "BU", "CostCenter", "Environment"]
    assert result.coverage_threshold == 90
    assert result.resource_group_fallback_products == ["slb"]
    env_rule = next(item for item in result.keys if item.key == "Environment")
    assert env_rule.allowed_values == ["prod", "staging", "test", "dev"]


def test_coverage_counts_by_key_and_marks_below_threshold() -> None:
    result = _service(_tagged_records()).coverage()
    assert result.total == 4
    assert result.total_resources == 4
    assert result.compliant == 1
    assert result.missing == 2
    assert result.invalid == 1
    assert result.threshold == 90
    assert result.alert is True
    assert result.below_threshold_keys == [
        "AppCode",
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]
    rows = {row.key: row for row in result.keys}

    app_code = rows["AppCode"]
    assert (app_code.tagged, app_code.valid, app_code.invalid, app_code.missing) == (3, 3, 0, 1)
    assert app_code.coverage == "75.00"
    assert app_code.below_threshold is True
    assert app_code.status == "red"

    bu = rows["BU"]
    assert (bu.tagged, bu.valid, bu.invalid, bu.missing) == (2, 2, 0, 2)
    assert bu.coverage == "50.00"
    assert bu.status == "red"

    env = rows["Environment"]
    assert (env.tagged, env.valid, env.invalid, env.missing) == (2, 1, 1, 2)
    assert env.coverage == "50.00"
    assert env.status == "red"


def test_coverage_filters_by_product_account_and_empty_result() -> None:
    service = _service(_tagged_records())

    slb = service.coverage(product="SLB")
    assert slb.total == 1
    assert slb.total_resources == 4
    assert slb.compliant == 0 and slb.missing == 1 and slb.invalid == 0
    assert slb.alert is True
    assert slb.below_threshold_keys == [
        "AppCode",
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]
    slb_app = next(row for row in slb.keys if row.key == "AppCode")
    assert slb_app.tagged == 0 and slb_app.total == 1
    assert slb_app.coverage == "0.00"
    assert slb_app.below_threshold is True and slb_app.status == "red"

    account = service.coverage(account="100001")
    assert account.total == 2
    assert account.total_resources == 4
    assert account.below_threshold_keys == ["BU", "Environment"]
    account_rows = {row.key: row for row in account.keys}
    assert account_rows["AppCode"].coverage == "100.00"
    assert account_rows["AppCode"].status == "ok"
    assert account_rows["Environment"].coverage == "50.00"
    assert account_rows["Environment"].status == "red"

    oss = service.coverage(resource_type="OSS")
    assert oss.total == 1
    assert oss.compliant == 0 and oss.missing == 0 and oss.invalid == 1
    oss_env = next(row for row in oss.keys if row.key == "Environment")
    assert (oss_env.tagged, oss_env.valid, oss_env.invalid) == (1, 0, 1)
    assert oss_env.coverage == "100.00" and oss_env.below_threshold is False

    empty = service.coverage(account="no-such")
    assert empty.total == 0
    assert empty.total_resources == 4
    assert empty.alert is False
    assert empty.below_threshold_keys == []
    assert all(row.coverage == "0" and row.status == "ok" for row in empty.keys)


# ---------------------------------------------------------------------------
# 待补标清单
# ---------------------------------------------------------------------------


def test_untagged_lists_sorted_with_resource_group_fallback() -> None:
    result = _service(_tagged_records()).untagged()
    assert result.total == 3
    assert result.page == 1 and result.page_size == 50
    assert result.threshold == 90
    assert [item.resource_id for item in result.items] == ["r2", "r4", "lb-1"]

    r2, r4, lb = result.items
    assert r2.missing == ["BU", "Environment"]
    assert r2.invalid == {}
    assert r2.source == "tag"
    assert r2.fallback_value is None
    assert r2.account_id == "100001"
    assert r2.resource_group_id == "rg-a"

    assert r4.missing == []
    assert r4.invalid == {"Environment": "prd"}
    assert r4.source == "tag"
    assert r4.fallback_value is None
    assert r4.account_id == "100002"

    assert lb.missing == ["AppCode", "AppName", "BU", "CostCenter", "Environment"]
    assert lb.invalid == {}
    assert lb.source == "resource_group"
    assert lb.fallback_value == "rg-network"
    assert lb.resource_group_id == "rg-network"
    assert lb.account_id == "100002"


def test_untagged_supports_filters_pagination_and_csv_export() -> None:
    service = _service(_tagged_records())

    slb = service.untagged(product="SLB")
    assert slb.total == 1
    assert [item.resource_id for item in slb.items] == ["lb-1"]

    account = service.untagged(account="100002")
    assert account.total == 2
    assert [item.resource_id for item in account.items] == ["r4", "lb-1"]

    bu = service.untagged(key="BU")
    assert bu.total == 2
    assert [item.resource_id for item in bu.items] == ["r2", "lb-1"]

    env = service.untagged(key="Environment")
    assert env.total == 3
    assert [item.resource_id for item in env.items] == ["r2", "r4", "lb-1"]

    second_page = service.untagged(page=2, page_size=2)
    assert second_page.total == 3
    assert second_page.page == 2 and second_page.page_size == 2
    assert [item.resource_id for item in second_page.items] == ["lb-1"]
    assert service.untagged(page=3, page_size=2).items == []

    content = service.untagged_csv(product="slb")
    rows = list(csv.reader(io.StringIO(content)))
    assert rows[0] == [
        "resource_id",
        "resource_type",
        "region_id",
        "status",
        "account_id",
        "resource_group_id",
        "source",
        "fallback_value",
        "missing",
        "invalid",
        "tags",
    ]
    assert len(rows) == 2
    assert rows[1] == [
        "lb-1",
        "slb",
        "cn-hangzhou",
        "Running",
        "100002",
        "rg-network",
        "resource_group",
        "rg-network",
        "AppCode|AppName|BU|CostCenter|Environment",
        "",
        "{}",
    ]
    assert len(service.untagged_csv().splitlines()) == 4


# ---------------------------------------------------------------------------
# 批量打标：默认本地、apply_cloud 才写云
# ---------------------------------------------------------------------------


def test_batch_bind_defaults_to_local_only_without_cloud_calls() -> None:
    repo = FakeRepository(
        [
            _record("r1", tags=_full_tags(owner="alice")),
            _record(
                "r2",
                tags={"AppCode": "FDE", "AppName": "FDE", "CostCenter": "3126"},
            ),
        ]
    )
    writer = FakeWriter()
    jobs = FakeJobs()
    service = ResourceTagService(repo, FakePolicyProvider(), writer, jobs)

    result = service.batch_bind(
        TagRepairIn(resource_ids=["r2"], set={"BU": " CD ", "Environment": "prod"})
    )
    assert result.updated == 1 and result.failed == 0
    assert result.apply_cloud is False
    assert result.job_id is None
    assert writer.calls == 0
    assert writer.tagged == [] and writer.untagged == []
    assert jobs.events == []
    item = result.results[0]
    assert item.status == "updated"
    assert item.tags == _full_tags()
    assert item.tag_health is not None
    assert item.tag_health.status == "ok"
    assert item.tag_health.missing == []

    removed = service.batch_bind(TagRepairIn(resource_ids=["r1"], remove=["owner", "AppName"]))
    assert removed.updated == 1 and removed.failed == 0
    assert writer.calls == 0
    assert jobs.events == []
    assert repo.records["r1"].tags == {
        "AppCode": "FDE",
        "BU": "CD",
        "CostCenter": "3126",
        "Environment": "prod",
    }
    assert removed.results[0].tag_health.missing == ["AppName"]


def test_batch_bind_apply_cloud_success_writes_cloud_and_closes_job() -> None:
    repo = FakeRepository(
        [
            _record("r1", tags=_full_tags(owner="alice")),
            _record(
                "r2",
                tags={"AppCode": "FDE", "AppName": "FDE", "CostCenter": "3126"},
            ),
        ]
    )
    writer = FakeWriter()
    jobs = FakeJobs()
    service = ResourceTagService(repo, FakePolicyProvider(), writer, jobs)

    result = service.batch_bind(
        TagRepairIn(
            resource_ids=["r1", "r2"],
            set={"BU": "CD"},
            remove=["owner"],
            apply_cloud=True,
        )
    )
    assert result.updated == 2 and result.failed == 0
    assert result.apply_cloud is True
    assert result.job_id == "job-1"
    assert writer.calls == 2
    assert writer.tagged == [("cn-hangzhou", "ecs", ["r1", "r2"], {"BU": "CD"})]
    assert writer.untagged == [("cn-hangzhou", "ecs", ["r1", "r2"], ["owner"])]
    assert jobs.events == [
        ("open", "job-1", "tag_bind", date.today(), date.today()),
        ("close", "job-1", SyncStatus.SUCCESS, "updated=2 failed=0 resources=2"),
    ]
    assert "owner" not in repo.records["r1"].tags
    assert repo.records["r2"].tags == {
        "AppCode": "FDE",
        "AppName": "FDE",
        "CostCenter": "3126",
        "BU": "CD",
    }
    assert [item.tag_health.status for item in result.results] == ["ok", "missing"]


def test_batch_bind_apply_cloud_failure_marks_failed_job_and_keeps_local() -> None:
    repo = FakeRepository(
        [
            _record(
                "r2",
                tags={"AppCode": "FDE", "AppName": "FDE", "CostCenter": "3126"},
            )
        ]
    )
    writer = FakeWriter(fail=True)
    jobs = FakeJobs()
    service = ResourceTagService(repo, FakePolicyProvider(), writer, jobs)

    with pytest.raises(AppError) as excinfo:
        service.batch_bind(
            TagRepairIn(
                resource_ids=["r2"],
                set={"BU": "CD", "Environment": "prod"},
                apply_cloud=True,
            )
        )
    assert excinfo.value.code == "CLOUD_TAG_FAILED"
    assert excinfo.value.http_status == 502
    assert repo.records["r2"].tags == {
        "AppCode": "FDE",
        "AppName": "FDE",
        "CostCenter": "3126",
    }
    assert writer.calls == 1
    assert jobs.events[0][0] == "open"
    close_event = jobs.events[1]
    assert close_event[:3] == ("close", "job-1", SyncStatus.FAILED)
    assert "CLOUD_TAG_FAILED" in str(close_event[3])
    assert "mock deny" in str(close_event[3])


def test_batch_bind_apply_cloud_without_writer_returns_unsupported() -> None:
    repo = FakeRepository([_record("r2", tags={"AppCode": "FDE"})])
    jobs = FakeJobs()
    service = ResourceTagService(repo, FakePolicyProvider(), None, jobs)

    with pytest.raises(AppError) as excinfo:
        service.batch_bind(TagRepairIn(resource_ids=["r2"], set={"BU": "CD"}, apply_cloud=True))
    assert excinfo.value.code == "CLOUD_TAG_UNSUPPORTED"
    assert excinfo.value.http_status == 422
    assert repo.records["r2"].tags == {"AppCode": "FDE"}
    assert jobs.events == [
        ("open", "job-1", "tag_bind", date.today(), date.today()),
        (
            "close",
            "job-1",
            SyncStatus.FAILED,
            "CLOUD_TAG_UNSUPPORTED: 未配置云侧标签写入能力",
        ),
    ]


@pytest.mark.parametrize(
    "set_tags",
    [
        {"Environment": "PROD"},
        {"Environment": "prd"},
        {"Environment": "生产"},
        {"AppCode": "bad value"},
        {"AppCode": "   "},
        {"BU": "中文"},
        {"owner": "a b"},
        {"owner": ""},
    ],
)
def test_batch_bind_rejects_invalid_values_before_cloud_or_job(
    set_tags: dict[str, str],
) -> None:
    repo = FakeRepository([_record("r2", tags={"AppCode": "FDE"})])
    writer = FakeWriter()
    jobs = FakeJobs()
    service = ResourceTagService(repo, FakePolicyProvider(), writer, jobs)

    with pytest.raises(AppError) as excinfo:
        service.batch_bind(TagRepairIn(resource_ids=["r2"], set=set_tags, apply_cloud=True))
    assert excinfo.value.code == "INVALID_TAG_VALUE"
    assert excinfo.value.http_status == 422
    assert writer.calls == 0
    assert jobs.events == []
    assert repo.records["r2"].tags == {"AppCode": "FDE"}


# ---------------------------------------------------------------------------
# 新增资源巡检与 tag_audit skill
# ---------------------------------------------------------------------------


def test_new_resources_reports_coverage_and_fallback_source() -> None:
    today = date(2026, 12, 16)
    records = [
        _record("r1", tags=_full_tags(), created_at=datetime(2026, 12, 16, 9, 0)),
        _record(
            "r2",
            tags={"AppCode": "FDE", "AppName": "FDE", "CostCenter": "3126"},
            created_at=datetime(2026, 12, 16, 9, 30),
        ),
        _record(
            "lb-1",
            resource_type="slb",
            tags={},
            account_id="100002",
            resource_group_id="rg-network",
            created_at=datetime(2026, 12, 16, 10, 0),
        ),
        _record(
            "r4",
            resource_type="oss",
            tags=_full_tags(
                AppCode="DATA",
                AppName="DATA",
                CostCenter="4001",
                Environment="prd",
            ),
            account_id="100002",
            resource_group_id="rg-b",
            created_at=datetime(2026, 12, 16, 11, 0),
        ),
        _record("old", tags=_full_tags(), created_at=datetime(2026, 11, 1, 9, 0)),
    ]
    result = _service(records).new_resources("today", today=today)

    assert result.total == 4
    assert result.compliant == 1
    assert result.missing == 2
    assert result.invalid == 1
    assert result.alert is True
    assert result.coverage_threshold == 90
    assert result.untagged_ids == ["r2", "lb-1", "r4"]
    assert result.below_threshold_keys == [
        "AppCode",
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]
    rows = {row.key: row for row in result.coverage}
    assert (rows["AppCode"].tagged, rows["AppCode"].total) == (3, 4)
    assert rows["AppCode"].coverage == "75.00"
    assert rows["AppCode"].status == "red"
    assert (
        rows["Environment"].tagged,
        rows["Environment"].valid,
        rows["Environment"].invalid,
        rows["Environment"].missing,
    ) == (2, 1, 1, 2)
    assert rows["Environment"].coverage == "50.00"
    assert rows["Environment"].status == "red"
    assert rows["BU"].coverage == "50.00"

    items = {item.resource_id: item for item in result.items}
    assert items["r1"].tag_health.status == "ok"
    assert items["r1"].source == "tag"
    assert items["r1"].fallback_value is None
    assert items["lb-1"].source == "resource_group"
    assert items["lb-1"].fallback_value == "rg-network"
    assert items["lb-1"].tag_health.missing == [
        "AppCode",
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]
    assert items["r4"].tag_health.status == "invalid"
    assert items["r4"].tag_health.invalid == {"Environment": "prd"}


async def test_tag_audit_skill_outputs_coverage_and_untagged(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    import finops.skills.resource.tag_audit as tag_audit_module
    from finops.skills import registry

    today = date.today()
    start = datetime.combine(today, time(9, 0))
    records = [
        _record("r1", tags=_full_tags(), created_at=start),
        _record(
            "r2",
            tags={"AppCode": "FDE", "AppName": "FDE", "CostCenter": "3126"},
            created_at=start + timedelta(minutes=30),
        ),
        _record(
            "lb-1",
            resource_type="slb",
            tags={},
            account_id="100002",
            resource_group_id="rg-network",
            created_at=start + timedelta(hours=1),
        ),
        _record(
            "r4",
            resource_type="oss",
            tags=_full_tags(
                AppCode="DATA",
                AppName="DATA",
                CostCenter="4001",
                Environment="prd",
            ),
            account_id="100002",
            resource_group_id="rg-b",
            created_at=start + timedelta(hours=2),
        ),
    ]
    service = _service(records)
    monkeypatch.setattr(tag_audit_module, "resource_tag_service", lambda: service)

    skill = registry.get("tag_audit")
    output = await skill.run(skill.input_model.model_validate({"window": "today"}))

    assert output.total == 4
    assert output.compliant == 1
    assert output.missing_count == 2
    assert output.invalid_count == 1
    assert output.required_keys == [
        "AppCode",
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]
    assert output.coverage_threshold == 90
    assert output.alert is True
    assert output.untagged_ids == ["r2", "lb-1", "r4"]
    assert output.below_threshold_keys == [
        "AppCode",
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]
    rows = {row.key: row for row in output.coverage}
    assert (rows["AppCode"].tagged, rows["AppCode"].total) == (3, 4)
    assert rows["AppCode"].coverage == "75.00"
    assert rows["AppCode"].status == "red"
    assert (
        rows["Environment"].total,
        rows["Environment"].tagged,
        rows["Environment"].valid,
        rows["Environment"].invalid,
        rows["Environment"].missing,
    ) == (4, 2, 1, 1, 2)
    assert rows["Environment"].coverage == "50.00"
    assert rows["Environment"].below_threshold is True
    assert rows["Environment"].status == "red"

    items = {item.resource_id: item for item in output.items}
    assert items["r1"].compliant is True
    assert items["r1"].source == "tag"
    assert items["r2"].missing == ["BU", "Environment"]
    assert items["r2"].compliant is False
    assert items["lb-1"].source == "resource_group"
    assert items["lb-1"].missing == [
        "AppCode",
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]
    assert items["lb-1"].compliant is False
    assert items["r4"].invalid == {"Environment": "prd"}
    assert items["r4"].compliant is False
