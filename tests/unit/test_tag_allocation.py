"""标签分账一致性（AC-03）。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from finops.db.sqlite.repositories import bills_repo
from finops.db.sqlite.session import get_session_factory, init_db
from finops.domain.billing.model import BillRecord
from finops.skills import registry


def _seed_bills() -> None:
    init_db()
    session = get_session_factory()()
    try:
        bills_repo.upsert_bill(
            session,
            BillRecord(
                bill_date=date(2026, 11, 3),
                product_code="ecs",
                instance_id="i-1",
                cost=Decimal("100.00"),
                tags={"department": "platform"},
            ),
        )
        bills_repo.upsert_bill(
            session,
            BillRecord(
                bill_date=date(2026, 11, 4),
                product_code="rds",
                instance_id="rm-1",
                cost=Decimal("50.50"),
                tags={},
            ),
        )
        session.commit()
    finally:
        session.close()


async def test_allocation_sums_to_period_total(app_env) -> None:
    _seed_bills()
    skill = registry.get("allocate_cost")
    output = await skill.run(
        skill.input_model.model_validate({"period": "2026-11", "tag_key": "department"})
    )

    assert Decimal(output.total) == Decimal("150.50")
    assert Decimal(output.unallocated_cost) == Decimal("50.50")
    assert sum(Decimal(item.cost) for item in output.items) == Decimal("150.50")
    assert abs(sum(Decimal(item.share) for item in output.items) - Decimal("100")) < Decimal("0.01")


async def test_allocation_maps_business_unit_and_keeps_amounts(app_env) -> None:
    _seed_bills()
    skill = registry.get("allocate_cost")
    output = await skill.run(
        skill.input_model.model_validate(
            {
                "period": "2026-11",
                "tag_key": "department",
                "mapping": {"platform": "平台组"},
            }
        )
    )
    units = {item.tag_value: item.business_unit for item in output.items}
    assert units["platform"] == "平台组"
    assert units["__UNALLOCATED__"] == "未分配"
    assert Decimal(output.unallocated_cost) == Decimal("50.50")


async def test_allocation_raises_when_period_has_no_data(app_env) -> None:
    from finops.skills.base import SkillError

    init_db()
    skill = registry.get("allocate_cost")
    try:
        await skill.run(
            skill.input_model.model_validate({"period": "2020-01", "tag_key": "department"})
        )
    except SkillError as exc:
        assert exc.code == "BILL_NOT_SYNCED"
        return
    raise AssertionError("空账期应当抛出 BILL_NOT_SYNCED")
