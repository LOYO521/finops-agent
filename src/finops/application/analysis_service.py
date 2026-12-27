"""分析用例：异常检测（近 30 天 sigma 基线）与优化建议生成。"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from decimal import Decimal

from finops.core.errors import AppError
from finops.domain.analysis.daily_anomaly import DAILY_BASELINE_DAYS, DailyAnomalyDetector
from finops.domain.analysis.model import (
    AnomalyReport,
    DailyAnomalyReport,
    RecommendationFinding,
    RecommendationPlan,
)
from finops.domain.analysis.services import BASELINE_DAYS, AnomalyDetector, RecommendationPlanner
from finops.domain.billing.ports import BillingRepositoryPort
from finops.domain.shared.errors import DomainError
from finops.domain.shared.period import DateRange, Period

_HTTP_BY_CODE = {"INVALID_DIMENSION": 422, "BILL_NOT_SYNCED": 409}


class AnalysisService:
    """Agent 分析工具的应用服务。"""

    def __init__(self, billing_repository: BillingRepositoryPort) -> None:
        self._billing = billing_repository

    def detect_anomalies(
        self,
        period_text: str,
        dimension: str = "product",
        threshold_sigma: float = 2.0,
    ) -> AnomalyReport:
        try:
            month = Period.parse(period_text)
        except ValueError as exc:
            raise AppError("INVALID_PERIOD", str(exc), 422) from exc
        window = month.bounds()
        records = self._billing.fetch_range(
            DateRange(window.start - timedelta(days=BASELINE_DAYS), window.end)
        )
        try:
            return AnomalyDetector.detect(month, records, dimension, threshold_sigma)
        except DomainError as exc:
            raise AppError(exc.code, exc.message, _HTTP_BY_CODE.get(exc.code, 400)) from exc

    def recommend(
        self, period_text: str, findings: Sequence[RecommendationFinding]
    ) -> RecommendationPlan:
        return RecommendationPlanner.plan(period_text, findings)

    def detect_daily_anomalies(
        self,
        period_text: str,
        dimension: str = "product",
        mom_threshold_pct: Decimal | float | int | str = 30,
        sigma_threshold: Decimal | float | int | str = 3,
    ) -> DailyAnomalyReport:
        """日粒度异常：日环比 > 阈值或相对 30 天滚动基线偏离 > sigma。"""
        try:
            month = Period.parse(period_text)
        except ValueError as exc:
            raise AppError("INVALID_PERIOD", str(exc), 422) from exc
        window = month.bounds()
        records = self._billing.fetch_range(
            DateRange(window.start - timedelta(days=DAILY_BASELINE_DAYS), window.end)
        )
        try:
            return DailyAnomalyDetector.detect(
                month, records, dimension, mom_threshold_pct, sigma_threshold
            )
        except DomainError as exc:
            raise AppError(exc.code, exc.message, _HTTP_BY_CODE.get(exc.code, 400)) from exc


__all__ = ["AnalysisService"]
