"""ResourceSyncService 单测：云上同步编排、标签比对统计与作业状态（内存假件）。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime

import pytest

from finops.application.job_service import JobService
from finops.application.resource_sync_service import ResourceSyncService
from finops.core.errors import AppError
from finops.domain.enums import SyncStatus
from finops.domain.resource.model import ResourceRecord

_POLICY = {
    "required": {
        "AppCode": {},
        "AppName": {},
        "BU": {},
        "CostCenter": {},
        "Environment": {},
    }
}


class FakeSource:
    def __init__(self, records: Sequence[ResourceRecord] | Exception) -> None:
        self._records = records
        self.calls: list[str | None] = []

    def list_ecs_instances(self, region_id: str | None = None) -> Sequence[ResourceRecord]:
        self.calls.append(region_id)
        if isinstance(self._records, Exception):
            raise self._records
        return list(self._records)


class FakeRepository:
    def __init__(self) -> None:
        self.saved: list[ResourceRecord] = []

    def upsert_many(self, records: Sequence[ResourceRecord]) -> int:
        self.saved.extend(records)
        return len(records)


class FakePolicyProvider:
    def load(self) -> Mapping[str, object]:
        return _POLICY


class FakeJobRepository:
    def __init__(self) -> None:
        self.created: list[tuple[str, date, date]] = []
        self.finished: list[tuple[str, SyncStatus, str | None]] = []

    def create(self, job_type: str, range_start: date, range_end: date) -> str:
        self.created.append((job_type, range_start, range_end))
        return f"job-{len(self.created)}"

    def finish(self, job_id: str, status: SyncStatus, detail: str | None = None) -> None:
        self.finished.append((job_id, status, detail))

    def get(self, job_id: str):  # pragma: no cover - Protocol 占位
        return None


def _record(
    resource_id: str, tags: Mapping[str, str], region: str = "cn-chengdu"
) -> ResourceRecord:
    return ResourceRecord(
        resource_id=resource_id,
        resource_type="ecs",
        region_id=region,
        status="Running",
        tags=dict(tags),
        created_at=datetime(2026, 12, 11, 21, 54),
        first_seen_at=None,
    )


def _service(source):
    repository = FakeRepository()
    job_repo = FakeJobRepository()
    service = ResourceSyncService(source, repository, FakePolicyProvider(), JobService(job_repo))
    return service, repository, job_repo


def test_sync_ecs_stores_and_evaluates_cloud_tags() -> None:
    source = FakeSource(
        [
            _record(
                "i-ok",
                {
                    "AppCode": "FDE",
                    "AppName": "FDE",
                    "BU": "CD",
                    "CostCenter": "3126",
                    "Environment": "PROD",
                },
            ),
            _record("i-missing", {"AppCode": "FDE"}),
        ]
    )
    service, repository, job_repo = _service(source)

    result = service.sync_ecs()

    assert source.calls == [None]  # 缺省自动发现地域
    assert len(repository.saved) == 2
    assert result.total == 2
    assert result.compliant == 1
    assert result.missing == 1
    assert result.invalid == 0
    assert [rule.key for rule in result.policy] == [
        "AppCode",
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]

    items = {item.resource_id: item for item in result.items}
    assert items["i-ok"].tag_health.status == "ok"
    assert items["i-missing"].tag_health.status == "missing"
    assert items["i-missing"].tag_health.missing == [
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]
    assert items["i-missing"].tags == {"AppCode": "FDE"}

    assert job_repo.created[0][0] == "resource_sync"
    job_id, status, detail = job_repo.finished[0]
    assert job_id == result.job_id
    assert status == SyncStatus.SUCCESS
    assert detail is not None
    assert "resources=2" in detail
    assert "compliant=1" in detail
    assert "regions=cn-chengdu" in detail


def test_sync_ecs_translates_failure_and_marks_job_failed() -> None:
    service, repository, job_repo = _service(FakeSource(RuntimeError("Forbidden.RAM")))

    with pytest.raises(AppError) as excinfo:
        service.sync_ecs()

    assert excinfo.value.code == "RESOURCE_SYNC_FAILED"
    assert excinfo.value.http_status == 502
    assert "Forbidden.RAM" in excinfo.value.message
    assert repository.saved == []
    _, status, detail = job_repo.finished[0]
    assert status == SyncStatus.FAILED
    assert detail is not None and "Forbidden.RAM" in detail


def test_sync_ecs_forwards_region_hint() -> None:
    source = FakeSource([])
    service, _, _ = _service(source)

    result = service.sync_ecs(region_id="cn-chengdu")

    assert source.calls == ["cn-chengdu"]
    assert result.total == 0
    assert result.items == []
