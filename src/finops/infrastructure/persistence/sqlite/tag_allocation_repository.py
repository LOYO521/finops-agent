"""SQLite 标签分账仓储：TagAllocationRepositoryPort 的唯一实现（覆盖写）。"""

from __future__ import annotations

from sqlalchemy import delete

from finops.db.sqlite.models import TagAllocation
from finops.domain.tagging.model import Allocation
from finops.domain.tagging.ports import TagAllocationRepositoryPort
from finops.infrastructure.persistence.sqlite.scope import session_scope


class SqliteTagAllocationRepository(TagAllocationRepositoryPort):
    """分账结果仓储：同一 (账期, 标签键) 先删后插，保证幂等。"""

    def replace(self, allocation: Allocation) -> None:
        with session_scope() as session:
            try:
                session.execute(
                    delete(TagAllocation).where(
                        TagAllocation.period == allocation.period.label,
                        TagAllocation.tag_key == allocation.tag_key,
                    )
                )
                for item in allocation.items:
                    session.add(
                        TagAllocation(
                            period=allocation.period.label,
                            tag_key=allocation.tag_key,
                            tag_value=item.tag_value,
                            cost=item.cost.amount,
                        )
                    )
                session.commit()
            except Exception:
                session.rollback()
                raise
