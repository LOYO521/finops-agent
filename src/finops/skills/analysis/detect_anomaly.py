"""analysis.detect_anomaly —— 账期成本异常检测（baseline/daily 双模式）。

计算逻辑在 domain/analysis/services.py 与 domain/analysis/daily_anomaly.py，
本层只做输入校验、应用服务调用与输出映射。
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, model_serializer

from finops.composition.container import analysis_service
from finops.core.errors import AppError
from finops.domain.enums import AnomalyDimension
from finops.domain.shared.money import percent
from finops.skills.base import BaseSkill, SkillError
from finops.skills.registry import register

_MODE_PATTERN = r"^(baseline|daily)$"


def _threshold_text(value: Decimal) -> str:
    return format(value.normalize(), "f")


class DetectAnomalyInput(BaseModel):
    period: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    mode: str = Field(default="baseline", pattern=_MODE_PATTERN)
    dimension: str = Field(default=AnomalyDimension.PRODUCT.value)
    threshold_sigma: float = Field(default=2.0, gt=0)
    mom_threshold_pct: Decimal = Field(default=Decimal("30"), gt=0)
    sigma_threshold: Decimal = Field(default=Decimal("3"), gt=0)


class AnomalyItem(BaseModel):
    key: str
    expected: str
    actual: str
    delta_pct: str | None = None
    sigma: str
    date: str | None = None
    product_code: str | None = None
    product_name: str | None = None
    instance_id: str | None = None
    baseline_avg: str | None = None
    prev_day_cost: str | None = None
    triggers: list[str] | None = None
    reason: str | None = None

    @model_serializer(mode="wrap")
    def _compact(self, handler: Any) -> dict[str, Any]:
        data = handler(self)
        return {key: value for key, value in data.items() if value is not None}


class DetectAnomalyOutput(BaseModel):
    period: str
    dimension: str
    mode: str = "baseline"
    mom_threshold_pct: str | None = None
    sigma_threshold: str | None = None
    anomalies: list[AnomalyItem] = Field(default_factory=list)

    @model_serializer(mode="wrap")
    def _compact(self, handler: Any) -> dict[str, Any]:
        data = handler(self)
        return {key: value for key, value in data.items() if value is not None}


class DetectAnomalySkill(BaseSkill):
    name = "detect_anomaly"
    description = (
        "检测账期成本异常：baseline 模式以近 30 天为基线做 sigma 偏离；"
        "daily 模式逐日检测日环比骤增与滚动基线 3σ 上穿。"
    )
    input_model = DetectAnomalyInput
    output_model = DetectAnomalyOutput

    async def run(self, payload: DetectAnomalyInput) -> DetectAnomalyOutput:  # type: ignore[override]
        try:
            service = analysis_service()
            if payload.mode == "daily":
                daily = service.detect_daily_anomalies(
                    payload.period,
                    payload.dimension,
                    payload.mom_threshold_pct,
                    payload.sigma_threshold,
                )
                return DetectAnomalyOutput(
                    period=payload.period,
                    dimension=payload.dimension,
                    mode="daily",
                    mom_threshold_pct=_threshold_text(daily.mom_threshold_pct),
                    sigma_threshold=_threshold_text(daily.sigma_threshold),
                    anomalies=[
                        AnomalyItem(
                            key=finding.key,
                            expected=finding.expected.render(),
                            actual=finding.actual.render(),
                            delta_pct=(
                                percent(finding.delta_pct)
                                if finding.delta_pct is not None
                                else None
                            ),
                            sigma=f"{finding.sigma:.2f}",
                            date=finding.date.isoformat(),
                            product_code=finding.product_code,
                            product_name=finding.product_name,
                            instance_id=finding.instance_id,
                            baseline_avg=finding.baseline_avg.render(),
                            prev_day_cost=finding.prev_day_cost.render(),
                            triggers=list(finding.triggers),
                            reason=finding.reason,
                        )
                        for finding in daily.findings
                    ],
                )
            report = service.detect_anomalies(
                payload.period, payload.dimension, payload.threshold_sigma
            )
        except AppError as exc:
            raise SkillError(exc.code, exc.message) from exc
        return DetectAnomalyOutput(
            period=payload.period,
            dimension=payload.dimension,
            mode="baseline",
            anomalies=[
                AnomalyItem(
                    key=finding.key,
                    expected=finding.expected.render(),
                    actual=finding.actual.render(),
                    delta_pct=percent(finding.delta_pct),
                    sigma=f"{finding.sigma:.2f}",
                )
                for finding in report.findings
            ],
        )


register(DetectAnomalySkill())
