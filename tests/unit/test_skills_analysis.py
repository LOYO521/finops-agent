"""analysis 域 Skill 薄适配器单测：输入输出映射、阈值文本与错误透传。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from finops.core.errors import AppError
from finops.domain.analysis.model import (
    AnomalyFinding,
    AnomalyReport,
    DailyAnomalyFinding,
    DailyAnomalyReport,
    RecommendationAction,
    RecommendationFinding,
    RecommendationPlan,
)
from finops.domain.shared.money import Money
from finops.domain.shared.period import Period
from finops.skills.analysis import detect_anomaly as detect_module
from finops.skills.analysis import recommendations as recommendations_module
from finops.skills.analysis.detect_anomaly import (
    DetectAnomalyInput,
    DetectAnomalySkill,
)
from finops.skills.analysis.recommendations import (
    FindingInput,
    RecommendationsInput,
    RecommendationsSkill,
)
from finops.skills.base import SkillError

PERIOD = Period(2026, 11)


class FakeAnalysisService:
    def __init__(self) -> None:
        self.daily_calls: list[tuple[str, str, Decimal, Decimal]] = []
        self.baseline_calls: list[tuple[str, str, float]] = []
        self.recommend_calls: list[tuple[str, list[RecommendationFinding]]] = []
        self.error: AppError | None = None
        self.daily_report: DailyAnomalyReport | None = None
        self.baseline_report: AnomalyReport | None = None
        self.recommend_plan: RecommendationPlan | None = None

    def detect_daily_anomalies(
        self,
        period_text: str,
        dimension: str,
        mom_threshold_pct: Decimal,
        sigma_threshold: Decimal,
    ) -> DailyAnomalyReport:
        if self.error is not None:
            raise self.error
        self.daily_calls.append((period_text, dimension, mom_threshold_pct, sigma_threshold))
        assert self.daily_report is not None
        return self.daily_report

    def detect_anomalies(
        self, period_text: str, dimension: str, threshold_sigma: float
    ) -> AnomalyReport:
        if self.error is not None:
            raise self.error
        self.baseline_calls.append((period_text, dimension, threshold_sigma))
        assert self.baseline_report is not None
        return self.baseline_report

    def recommend(
        self, period_text: str, findings: list[RecommendationFinding]
    ) -> RecommendationPlan:
        if self.error is not None:
            raise self.error
        self.recommend_calls.append((period_text, list(findings)))
        assert self.recommend_plan is not None
        return self.recommend_plan


def _fake_service(monkeypatch: pytest.MonkeyPatch) -> FakeAnalysisService:
    service = FakeAnalysisService()
    monkeypatch.setattr(detect_module, "analysis_service", lambda: service)
    monkeypatch.setattr(recommendations_module, "analysis_service", lambda: service)
    return service


async def test_detect_anomaly_daily_maps_fields_and_thresholds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = _fake_service(monkeypatch)
    service.daily_report = DailyAnomalyReport(
        period=PERIOD,
        dimension="product",
        mom_threshold_pct=Decimal("25.5"),
        sigma_threshold=Decimal("2.5"),
        findings=(
            DailyAnomalyFinding(
                date=date(2026, 11, 8),
                key="ecs",
                product_code="ecs",
                product_name="云服务器 ECS",
                instance_id="i-1",
                expected=Money.of("10.00"),
                actual=Money.of("20.50"),
                baseline_avg=Money.of("10.00"),
                prev_day_cost=Money.of("10.25"),
                delta_pct=Decimal("100.0"),
                sigma=Decimal("4.2"),
                triggers=("mom", "sigma"),
                reason="日环比上涨 100.0%（阈值 25.5%）；超出近 30 天基线 4.20σ",
            ),
            DailyAnomalyFinding(
                date=date(2026, 11, 9),
                key="rds",
                product_code="rds",
                product_name="云数据库 RDS",
                instance_id=None,
                expected=Money.of("5.00"),
                actual=Money.of("8.00"),
                baseline_avg=Money.of("5.00"),
                prev_day_cost=Money.of("0.00"),
                delta_pct=None,
                sigma=Decimal("3.0"),
                triggers=("sigma",),
                reason="超出近 30 天基线 3.00σ",
            ),
        ),
    )

    skill = DetectAnomalySkill()
    output = await skill.run(
        DetectAnomalyInput(
            period="2026-11",
            mode="daily",
            dimension="product",
            mom_threshold_pct=Decimal("25.5"),
            sigma_threshold=Decimal("2.5"),
        )
    )
    data: dict[str, Any] = output.model_dump()

    assert service.daily_calls == [
        ("2026-11", "product", Decimal("25.5"), Decimal("2.5"))
    ]
    assert service.baseline_calls == []
    assert data["period"] == "2026-11"
    assert data["dimension"] == "product"
    assert data["mode"] == "daily"
    assert data["mom_threshold_pct"] == "25.5"
    assert data["sigma_threshold"] == "2.5"

    first = data["anomalies"][0]
    assert first == {
        "key": "ecs",
        "expected": "10.00",
        "actual": "20.50",
        "delta_pct": "100.0",
        "sigma": "4.20",
        "date": "2026-11-08",
        "product_code": "ecs",
        "product_name": "云服务器 ECS",
        "instance_id": "i-1",
        "baseline_avg": "10.00",
        "prev_day_cost": "10.25",
        "triggers": ["mom", "sigma"],
        "reason": "日环比上涨 100.0%（阈值 25.5%）；超出近 30 天基线 4.20σ",
    }
    # None 字段在序列化时被剔除
    second = data["anomalies"][1]
    assert "delta_pct" not in second
    assert "instance_id" not in second
    assert second["triggers"] == ["sigma"]


async def test_detect_anomaly_daily_default_threshold_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = _fake_service(monkeypatch)
    service.daily_report = DailyAnomalyReport(
        period=PERIOD,
        dimension="instance",
        mom_threshold_pct=Decimal("30"),
        sigma_threshold=Decimal("3"),
        findings=(),
    )

    output = await DetectAnomalySkill().run(
        DetectAnomalyInput(period="2026-11", mode="daily", dimension="instance")
    )
    data = output.model_dump()

    assert service.daily_calls == [("2026-11", "instance", Decimal("30"), Decimal("3"))]
    assert data["mom_threshold_pct"] == "30"
    assert data["sigma_threshold"] == "3"
    assert data["anomalies"] == []


async def test_detect_anomaly_baseline_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _fake_service(monkeypatch)
    service.baseline_report = AnomalyReport(
        period=PERIOD,
        dimension="product",
        findings=(
            AnomalyFinding(
                key="ecs",
                expected=Money.of("10.00"),
                actual=Money.of("25.00"),
                delta_pct=Decimal("150.0"),
                sigma=Decimal("3.5"),
            ),
        ),
    )

    output = await DetectAnomalySkill().run(DetectAnomalyInput(period="2026-11"))
    data = output.model_dump()

    assert service.baseline_calls == [("2026-11", "product", 2.0)]
    assert service.daily_calls == []
    assert data == {
        "period": "2026-11",
        "dimension": "product",
        "mode": "baseline",
        "anomalies": [
            {
                "key": "ecs",
                "expected": "10.00",
                "actual": "25.00",
                "delta_pct": "150.0",
                "sigma": "3.50",
            }
        ],
    }
    assert "mom_threshold_pct" not in data
    assert "sigma_threshold" not in data


async def test_detect_anomaly_app_error_becomes_skill_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = _fake_service(monkeypatch)
    service.error = AppError("BILL_NOT_SYNCED", "该账期尚未同步账单，请先执行 make sync", 409)

    with pytest.raises(SkillError) as excinfo:
        await DetectAnomalySkill().run(
            DetectAnomalyInput(period="2026-11", mode="daily")
        )
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.message == "该账期尚未同步账单，请先执行 make sync"

    with pytest.raises(SkillError) as excinfo:
        await DetectAnomalySkill().run(DetectAnomalyInput(period="2026-11"))
    assert excinfo.value.code == "BILL_NOT_SYNCED"


def test_detect_anomaly_input_validation() -> None:
    with pytest.raises(ValidationError):
        DetectAnomalyInput(period="2026-11", mode="hour")
    with pytest.raises(ValidationError):
        DetectAnomalyInput(period="2026-13", mode="daily")
    with pytest.raises(ValidationError):
        DetectAnomalyInput(period="2026-11", mode="daily", sigma_threshold=Decimal("0"))
    with pytest.raises(ValidationError):
        DetectAnomalyInput(period="2026-11", mode="daily", mom_threshold_pct=Decimal("-1"))
    with pytest.raises(ValidationError):
        DetectAnomalyInput(period="2026-11", threshold_sigma=0)


async def test_recommendations_maps_findings_and_actions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = _fake_service(monkeypatch)
    service.recommend_plan = RecommendationPlan(
        period="2026-11",
        actions=(
            RecommendationAction(
                title="停机、降配或释放闲置实例",
                impact="停机 / 降配 / 释放",
                effort="低",
                evidence_ref="idle_detection:i-1",
                risk_level="mid",
                doc_id="doc-1",
                impact_amount="144.00",
            ),
        ),
    )

    output = await RecommendationsSkill().run(
        RecommendationsInput(
            period="2026-11",
            findings=[
                FindingInput(
                    kind="IDLE_INSTANCE",
                    summary="cpu 平均 3.1% 持续 16 天",
                    evidence_ref="idle_detection:i-1",
                    impact_hint="停机 / 降配 / 释放",
                    impact_amount="144.00",
                    risk_level="mid",
                    doc_id="doc-1",
                )
            ],
        )
    )

    assert len(service.recommend_calls) == 1
    period_text, findings = service.recommend_calls[0]
    assert period_text == "2026-11"
    assert findings == [
        RecommendationFinding(
            kind="IDLE_INSTANCE",
            summary="cpu 平均 3.1% 持续 16 天",
            evidence_ref="idle_detection:i-1",
            impact_hint="停机 / 降配 / 释放",
            impact_amount="144.00",
            risk_level="mid",
            doc_id="doc-1",
        )
    ]
    assert output.model_dump() == {
        "period": "2026-11",
        "actions": [
            {
                "title": "停机、降配或释放闲置实例",
                "impact": "停机 / 降配 / 释放",
                "effort": "低",
                "evidence_ref": "idle_detection:i-1",
                "risk_level": "mid",
                "doc_id": "doc-1",
                "impact_amount": "144.00",
            }
        ],
    }


async def test_recommendations_app_error_becomes_skill_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = _fake_service(monkeypatch)
    service.error = AppError("INVALID_INPUT", "缺少 findings", 422)

    with pytest.raises(SkillError) as excinfo:
        await RecommendationsSkill().run(
            RecommendationsInput(
                period="2026-11",
                findings=[
                    FindingInput(
                        kind="idle", summary="闲置", evidence_ref="idle_detection:i-1"
                    )
                ],
            )
        )
    assert excinfo.value.code == "INVALID_INPUT"
    assert excinfo.value.message == "缺少 findings"


def test_recommendations_input_validation() -> None:
    with pytest.raises(ValidationError):
        FindingInput(kind="idle", summary="闲置", evidence_ref="")
    with pytest.raises(ValidationError):
        FindingInput(kind="", summary="闲置", evidence_ref="ref")
    with pytest.raises(ValidationError):
        FindingInput(kind="idle", summary="", evidence_ref="ref")
