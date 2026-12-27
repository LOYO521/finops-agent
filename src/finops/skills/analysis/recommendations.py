"""analysis.recommendations —— 将 findings 汇总为可执行优化动作（薄适配器）。

映射规则在 domain/analysis/services.py，本层只做架构转换。
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from finops.composition.container import analysis_service
from finops.core.errors import AppError
from finops.domain.analysis.model import RecommendationFinding
from finops.skills.base import BaseSkill, SkillError
from finops.skills.registry import register


class FindingInput(BaseModel):
    kind: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    evidence_ref: str = Field(min_length=1, description="对应工具调用或知识切片 ID")
    impact_hint: str | None = None
    impact_amount: str | None = None
    risk_level: str | None = None
    doc_id: str | None = None


class RecommendationsInput(BaseModel):
    period: str
    findings: list[FindingInput]


class RecommendationItem(BaseModel):
    title: str
    impact: str
    effort: str
    evidence_ref: str
    risk_level: str | None = None
    doc_id: str | None = None
    impact_amount: str | None = None


class RecommendationsOutput(BaseModel):
    period: str
    actions: list[RecommendationItem]


class RecommendationsSkill(BaseSkill):
    name = "recommendations"
    description = "把分析 findings 转成优化动作，每条动作必须引用 evidence_ref。"
    input_model = RecommendationsInput
    output_model = RecommendationsOutput

    async def run(  # type: ignore[override]
        self, payload: RecommendationsInput
    ) -> RecommendationsOutput:
        try:
            plan = analysis_service().recommend(
                payload.period,
                [
                    RecommendationFinding(
                        kind=finding.kind,
                        summary=finding.summary,
                        evidence_ref=finding.evidence_ref,
                        impact_hint=finding.impact_hint,
                        impact_amount=finding.impact_amount,
                        risk_level=finding.risk_level,
                        doc_id=finding.doc_id,
                    )
                    for finding in payload.findings
                ],
            )
        except AppError as exc:
            raise SkillError(exc.code, exc.message) from exc
        return RecommendationsOutput(
            period=payload.period,
            actions=[
                RecommendationItem(
                    title=action.title,
                    impact=action.impact,
                    effort=action.effort,
                    evidence_ref=action.evidence_ref,
                    risk_level=action.risk_level,
                    doc_id=action.doc_id,
                    impact_amount=action.impact_amount,
                )
                for action in plan.actions
            ],
        )


register(RecommendationsSkill())
