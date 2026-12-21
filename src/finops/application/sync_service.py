"""账单同步用例：从账单源拉取账期记录并幂等落库。"""

from __future__ import annotations

from finops.domain.billing.ports import BillingRepositoryPort
from finops.domain.shared.period import Period
from finops.domain.sync.ports import BillingSourcePort


class SyncService:
    """云账单同步应用服务。"""

    def __init__(self, source: BillingSourcePort, repository: BillingRepositoryPort) -> None:
        self._source = source
        self._repository = repository

    def sync_bills(self, period: Period) -> int:
        records = self._source.query_instance_bill(period)
        return self._repository.upsert_many(records)
