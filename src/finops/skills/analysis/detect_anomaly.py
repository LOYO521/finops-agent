"""analysis.detect_anomaly —— 基于近 30 天基线的成本异常检测（薄适配器）。

计算逻辑在 domain/analysis/services.py，本层只做输入校验、应用服务调用与输出映射。
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from finops.composition.container import analysis_service
from finops.core.errors import AppError
from finops.domain.enums import AnomalyDimension
from finops.domain.shared.money import percent
from finops.skills.base import BaseSkill, SkillError
from finops.skills.registry import register


class DetectAnomalyInput(BaseModel):
    period: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    dimension: str = Field(default=AnomalyDimension.PRODUCT.value)
    threshold_sigma: float = Field(default=2.0, gt=0)


class AnomalyItem(BaseModel):
    key: str
    expected: str
    actual: str
    delta_pct: str
    sigma: str


class DetectAnomalyOutput(BaseModel):
    period: str
    dimension: str
    anomalies: list[AnomalyItem]


class DetectAnomalySkill(BaseSkill):
    name = "detect_anomaly"
    description = "以近 30 天为基线，按产品/实例/标签维度检测账期内的成本异常（sigma 偏离）。"
    input_model = DetectAnomalyInput
    output_model = DetectAnomalyOutput

    async def run(self, payload: DetectAnomalyInput) -> DetectAnomalyOutput:  # type: ignore[override]
        try:
            report = analysis_service().detect_anomalies(
                payload.period, payload.dimension, payload.threshold_sigma
            )
        except AppError as exc:
            raise SkillError(exc.code, exc.message) from exc
        return DetectAnomalyOutput(
            period=payload.period,
            dimension=payload.dimension,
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
