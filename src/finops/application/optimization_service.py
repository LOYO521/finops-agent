"""优化用例：规则清单、异步分批扫描生成优化任务与任务状态跟踪。"""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

from finops.application.common import parse_current_period_or_422, parse_period_or_422
from finops.core.errors import AppError
from finops.domain.analysis.model import (
    TASK_STATUSES,
    OptimizationFinding,
    OptimizationTaskRecord,
)
from finops.domain.analysis.optimization import (
    OptimizationRule,
    OptimizationRuleEngine,
    merge_task,
)
from finops.domain.analysis.optimization import update_task as transition_task
from finops.domain.analysis.ports import (
    OptimizationRulesProviderPort,
    OptimizationTaskRepositoryPort,
)
from finops.domain.billing.ports import BillingRepositoryPort
from finops.domain.resource.model import ResourceRecord
from finops.domain.resource.ports import ResourceRepositoryPort
from finops.domain.shared.errors import DomainError
from finops.schemas.optimization import (
    OptimizationFindingOut,
    OptimizationRuleListOut,
    OptimizationRuleOut,
    OptimizationScanOut,
    OptimizationTaskListOut,
    OptimizationTaskOut,
)

SCAN_TIMEOUT_SECONDS = 300
SCAN_BATCH_SIZE = 200
SCAN_MAX_CONCURRENCY = 10
_ZERO = Decimal("0")
_HTTP_BY_CODE = {"VALIDATION_ERROR": 422}


def _finding_out(finding: OptimizationFinding) -> OptimizationFindingOut:
    return OptimizationFindingOut(
        rule_code=finding.rule_code,
        title=finding.title,
        resource_id=finding.resource_id,
        resource_type=finding.resource_type,
        problem=finding.problem,
        action=finding.action,
        impact_amount=finding.impact_amount.render(),
        currency=finding.currency,
        risk_level=finding.risk_level,
        doc_id=finding.doc_id,
        owner=finding.owner,
        evidence=dict(finding.evidence),
    )


def _task_out(task: OptimizationTaskRecord) -> OptimizationTaskOut:
    return OptimizationTaskOut(
        task_id=task.task_id,
        rule_code=task.rule_code,
        resource_id=task.resource_id,
        resource_type=task.resource_type,
        period=task.period,
        problem=task.problem,
        recommendation=task.recommendation,
        impact_amount=task.impact_amount.render(),
        currency=task.currency,
        risk_level=task.risk_level,
        doc_id=task.doc_id,
        owner=task.owner,
        status=task.status,
        status_label=task.status_label,
        ignore_reason=task.ignore_reason,
        evidence=dict(task.evidence),
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def _evaluate_batch(
    batch: Sequence[ResourceRecord],
    rules: Sequence[OptimizationRule],
    as_of: date,
    period_costs: Mapping[str, Decimal],
) -> list[OptimizationFinding]:
    findings: list[OptimizationFinding] = []
    for resource in batch:
        findings.extend(
            OptimizationRuleEngine.match_resource(
                resource, rules, as_of=as_of, period_costs=period_costs
            )
        )
    return findings


class OptimizationService:
    """优化规则扫描与任务跟踪应用服务。"""

    def __init__(
        self,
        rules_provider: OptimizationRulesProviderPort,
        task_repository: OptimizationTaskRepositoryPort,
        billing_repository: BillingRepositoryPort,
        resource_repository: ResourceRepositoryPort,
    ) -> None:
        self._rules_provider = rules_provider
        self._tasks = task_repository
        self._billing = billing_repository
        self._resources = resource_repository

    def _load_rules(self) -> tuple[OptimizationRule, ...]:
        try:
            return OptimizationRuleEngine.parse_rules(self._rules_provider.load())
        except ValueError as exc:
            raise AppError(
                "INTERNAL_ERROR", f"优化规则配置非法：{exc}", 500
            ) from exc

    def list_rules(self) -> OptimizationRuleListOut:
        rules = self._load_rules()
        return OptimizationRuleListOut(
            items=[OptimizationRuleOut(**rule.to_dict()) for rule in rules],
            total=len(rules),
        )

    async def scan(
        self, period_text: str | None = None, *, as_of: date | None = None
    ) -> OptimizationScanOut:
        month = parse_current_period_or_422(period_text)
        rules = self._load_rules()
        scan_day = as_of or date.today()
        resources = list(self._resources.iter_all())
        period_costs: dict[str, Decimal] = defaultdict(lambda: _ZERO)
        for record in self._billing.fetch_range(month.bounds()):
            if record.instance_id:
                period_costs[record.instance_id] += record.cost
        batch_size = max(1, int(SCAN_BATCH_SIZE))
        chunks = [
            resources[index : index + batch_size]
            for index in range(0, len(resources), batch_size)
        ]
        semaphore = asyncio.Semaphore(SCAN_MAX_CONCURRENCY)
        started = time.monotonic()

        async def run_batch(
            batch: Sequence[ResourceRecord],
        ) -> list[OptimizationFinding]:
            async with semaphore:
                return await asyncio.to_thread(
                    _evaluate_batch, batch, rules, scan_day, period_costs
                )

        batch_results: list[list[OptimizationFinding]]
        try:
            async with asyncio.timeout(SCAN_TIMEOUT_SECONDS):
                if chunks:
                    batch_results = list(
                        await asyncio.gather(*(run_batch(batch) for batch in chunks))
                    )
                else:
                    batch_results = []
        except TimeoutError as exc:
            raise AppError(
                "INTERNAL_ERROR", "优化扫描超时（超过 5 分钟）", 500
            ) from exc

        findings: list[OptimizationFinding] = [
            finding for batch in batch_results for finding in batch
        ]
        created = 0
        updated = 0
        now = datetime.now(UTC)
        tasks: list[OptimizationTaskRecord] = []
        for finding in findings:
            existing = self._tasks.find_by_key(
                finding.rule_code, finding.resource_id
            )
            task_id = existing.task_id if existing is not None else uuid4().hex
            candidate, outcome = merge_task(
                existing,
                finding,
                period=month.label,
                task_id=task_id,
                now=now,
            )
            if outcome == "created":
                tasks.append(self._tasks.save(candidate))
                created += 1
            elif outcome == "updated":
                tasks.append(self._tasks.save(candidate))
                updated += 1
            else:
                tasks.append(candidate)
        duration_ms = int((time.monotonic() - started) * 1000)
        return OptimizationScanOut(
            period=month.label,
            rules_applied=len(rules),
            scanned_resources=len(resources),
            matched_findings=len(findings),
            tasks_created=created,
            tasks_updated=updated,
            duration_ms=duration_ms,
            batches=len(chunks),
            findings=[_finding_out(finding) for finding in findings],
            tasks=[_task_out(task) for task in tasks],
        )

    def list_tasks(
        self,
        *,
        status: str | None = None,
        owner: str | None = None,
        rule_code: str | None = None,
        period: str | None = None,
        limit: int = 100,
    ) -> OptimizationTaskListOut:
        cleaned_status = (status or "").strip().lower() or None
        if cleaned_status is not None and cleaned_status not in TASK_STATUSES:
            raise AppError(
                "VALIDATION_ERROR",
                f"未知任务状态: {cleaned_status}，可选：{'/'.join(TASK_STATUSES)}",
                422,
            )
        cleaned_owner = (owner or "").strip() or None
        cleaned_rule = (rule_code or "").strip().upper() or None
        cleaned_period = (period or "").strip() or None
        if cleaned_period is not None:
            parse_period_or_422(cleaned_period)
        if not 1 <= limit <= 500:
            raise AppError("VALIDATION_ERROR", "limit 必须在 1..500 之间", 422)
        tasks, total = self._tasks.list_tasks(
            status=cleaned_status,
            owner=cleaned_owner,
            rule_code=cleaned_rule,
            period=cleaned_period,
            limit=limit,
        )
        return OptimizationTaskListOut(
            items=[_task_out(task) for task in tasks], total=total
        )

    def get_task(self, task_id: str) -> OptimizationTaskOut:
        task = self._tasks.get(task_id)
        if task is None:
            raise AppError("NOT_FOUND", f"优化任务不存在: {task_id}", 404)
        return _task_out(task)

    def update_task(
        self,
        task_id: str,
        *,
        status: str | None = None,
        owner: str | None = None,
        update_owner: bool = False,
        ignore_reason: str | None = None,
        update_ignore_reason: bool = False,
    ) -> OptimizationTaskOut:
        task = self._tasks.get(task_id)
        if task is None:
            raise AppError("NOT_FOUND", f"优化任务不存在: {task_id}", 404)
        try:
            updated_task = transition_task(
                task,
                status=status,
                owner=owner,
                update_owner=update_owner,
                ignore_reason=ignore_reason,
                update_ignore_reason=update_ignore_reason,
            )
        except DomainError as exc:
            raise AppError(
                exc.code, exc.message, _HTTP_BY_CODE.get(exc.code, 400)
            ) from exc
        if updated_task != task:
            updated_task = self._tasks.save(updated_task)
        return _task_out(updated_task)


__all__ = [
    "SCAN_BATCH_SIZE",
    "SCAN_MAX_CONCURRENCY",
    "SCAN_TIMEOUT_SECONDS",
    "OptimizationService",
]
