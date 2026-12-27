"""日粒度成本异常检测：日环比骤增或相对滚动基线 3σ 上穿。纯计算、零 IO。

算法（与 specs/005 §2 analysis.detect_anomaly mode=daily 一致）：
1. 日成本较前一自然日环比 `> mom_threshold_pct`（前一日成本需 > 0）；
2. 实际较该日前最多 30 天滚动基线均值正向偏离 `> sigma_threshold`
   （总体标准差；标准差为 0 且实际高于均值记 999σ）；
3. 每条异常定位贡献最大的 product_code（含云上 product_name）与 instance_id；
4. 账期内无账单抛 BILL_NOT_SYNCED；daily 仅支持 product / instance 维度。
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

from finops.domain.analysis.model import DailyAnomalyFinding, DailyAnomalyReport
from finops.domain.billing.model import BillRecord
from finops.domain.billing.product_names import product_display_name
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money, as_decimal, percent
from finops.domain.shared.period import Period

DAILY_BASELINE_DAYS = 30
_ALLOWED_DIMENSIONS = ("product", "instance")
_ZERO = Decimal("0")
_HUNDRED = Decimal("100")


def _key_for(record: BillRecord, dimension: str) -> str:
    if dimension == "instance":
        return record.instance_id or "(account)"
    return record.product_code


def _dominant(
    entries: dict[tuple[str, str | None], Decimal],
) -> tuple[str, str | None]:
    ordered = sorted(
        entries.items(),
        key=lambda pair: (-pair[1], pair[0][0], pair[0][1] or ""),
    )
    (product_code, instance_id), _ = ordered[0]
    return product_code, instance_id or None


def _limit_text(value: Decimal) -> str:
    return format(value.normalize(), "f") if value == value.to_integral() else str(value)


class DailyAnomalyDetector:
    """逐日对比滚动基线与前一日成本，输出可定位到产品/实例的异常。"""

    @staticmethod
    def detect(
        period: Period,
        records: Sequence[BillRecord],
        dimension: str = "product",
        mom_threshold_pct: Decimal | float | int | str = Decimal("30"),
        sigma_threshold: Decimal | float | int | str = Decimal("3"),
    ) -> DailyAnomalyReport:
        window = period.bounds()
        period_records = [record for record in records if window.contains(record.bill_date)]
        if not period_records:
            raise DomainError("BILL_NOT_SYNCED", "该账期尚未同步账单，请先执行 make sync")
        if dimension not in _ALLOWED_DIMENSIONS:
            raise DomainError("INVALID_DIMENSION", f"不支持的维度: {dimension}")
        mom_limit = as_decimal(mom_threshold_pct)
        sigma_limit = as_decimal(sigma_threshold)

        series: dict[str, dict[date, Decimal]] = defaultdict(
            lambda: defaultdict(lambda: _ZERO)
        )
        contributors: dict[tuple[str, date], dict[tuple[str, str | None], Decimal]] = (
            defaultdict(lambda: defaultdict(lambda: _ZERO))
        )
        raw_names: dict[str, str] = {}
        for record in records:
            key = _key_for(record, dimension)
            series[key][record.bill_date] += record.cost
            contributors[(key, record.bill_date)][
                (record.product_code, record.instance_id)
            ] += record.cost
            if record.product_name and record.product_code not in raw_names:
                raw_names[record.product_code] = record.product_name

        findings: list[DailyAnomalyFinding] = []
        mom_text = _limit_text(mom_limit)
        sigma_text = _limit_text(sigma_limit)
        for key, days_map in series.items():
            for day in sorted(d for d in days_map if window.contains(d)):
                actual = days_map[day]
                if actual <= _ZERO:
                    continue
                prev = days_map.get(day - timedelta(days=1), _ZERO)
                mom_pct: Decimal | None = None
                triggers: list[str] = []
                if prev > _ZERO:
                    mom_pct = (actual - prev) / prev * _HUNDRED
                    if mom_pct > mom_limit:
                        triggers.append("mom")
                baseline_values = [
                    value
                    for d, value in days_map.items()
                    if day - timedelta(days=DAILY_BASELINE_DAYS) <= d < day
                ]
                baseline_avg = _ZERO
                sigma_value = _ZERO
                if baseline_values:
                    baseline_avg = sum(baseline_values, _ZERO) / Decimal(
                        len(baseline_values)
                    )
                    floats = [float(value) for value in baseline_values]
                    stdev = statistics.pstdev(floats) if len(floats) > 1 else 0.0
                    if stdev > 0:
                        sigma_f = (float(actual) - float(baseline_avg)) / stdev
                    else:
                        sigma_f = 999.0 if actual > baseline_avg else 0.0
                    sigma_value = Decimal(str(sigma_f))
                    if actual > baseline_avg and sigma_value > sigma_limit:
                        triggers.append("sigma")
                if not triggers:
                    continue
                product_code, instance_id = _dominant(contributors[(key, day)])
                reasons: list[str] = []
                if "mom" in triggers and mom_pct is not None:
                    reasons.append(
                        f"日环比上涨 {percent(mom_pct)}%（阈值 {mom_text}%）"
                    )
                if "sigma" in triggers:
                    reasons.append(
                        f"超出近 {DAILY_BASELINE_DAYS} 天基线 {sigma_value:.2f}σ"
                        f"（阈值 {sigma_text}σ，基线均值 "
                        f"{Money.of(baseline_avg).render()}）"
                    )
                findings.append(
                    DailyAnomalyFinding(
                        date=day,
                        key=key,
                        product_code=product_code,
                        product_name=product_display_name(
                            product_code, raw_names.get(product_code)
                        ),
                        instance_id=instance_id,
                        expected=Money.of(baseline_avg),
                        actual=Money.of(actual),
                        baseline_avg=Money.of(baseline_avg),
                        prev_day_cost=Money.of(prev),
                        delta_pct=mom_pct,
                        sigma=sigma_value,
                        triggers=tuple(triggers),
                        reason="；".join(reasons),
                    )
                )

        findings.sort(key=lambda finding: (finding.date, -finding.sigma, finding.key))
        return DailyAnomalyReport(
            period=period,
            dimension=dimension,
            mom_threshold_pct=mom_limit,
            sigma_threshold=sigma_limit,
            findings=tuple(findings),
        )


__all__ = ["DAILY_BASELINE_DAYS", "DailyAnomalyDetector"]
