"""资源用例：分页清单、闲置识别与规模统计。

闲置规则来源通过 IdleRulesProviderPort 注入（生产为 YAML 适配器），
判定逻辑在 domain/resource/idle.py，本层只做编排与输出映射。
"""

from __future__ import annotations

from finops.domain.resource.idle import IdleRuleEvaluator
from finops.domain.resource.model import IdleReport, ResourceRecord
from finops.domain.resource.ports import IdleRulesProviderPort, ResourceRepositoryPort
from finops.schemas.resources import IdleItemOut, IdleListOut, ResourceOut, ResourcePageOut

# 规则阈值覆盖键：cpu 阈值作用于 ecs_low_cpu，天数作用于 ecs_stopped
_CPU_RULE_ID = "ecs_low_cpu"
_STOPPED_RULE_ID = "ecs_stopped"


class ResourceService:
    """资源查询与闲置识别应用服务。"""

    def __init__(
        self, repository: ResourceRepositoryPort, rules_provider: IdleRulesProviderPort
    ) -> None:
        self._repository = repository
        self._rules_provider = rules_provider

    def list_page(
        self,
        resource_type: str | None = None,
        region_id: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> ResourcePageOut:
        rows, total = self._repository.list_page(
            resource_type=resource_type,
            region_id=region_id,
            page=page,
            page_size=page_size,
        )
        return ResourcePageOut(
            items=[
                ResourceOut(
                    resource_id=row.resource_id,
                    resource_type=row.resource_type,
                    region_id=row.region_id,
                    status=row.status,
                    tags=dict(row.tags or {}),
                    account_id=row.account_id,
                    resource_group_id=row.resource_group_id,
                )
                for row in rows
            ],
            total=total,
            page=page,
            page_size=page_size,
        )

    def idle(
        self,
        resource_type: str | None = None,
        cpu_threshold_pct: float = 5.0,
        days: int = 7,
    ) -> IdleListOut:
        report = self._idle_report(resource_type, cpu_threshold_pct, days)
        return IdleListOut(
            items=[
                IdleItemOut(
                    resource_id=candidate.resource_id,
                    resource_type=candidate.resource_type,
                    reason=candidate.reason,
                    evidence=candidate.evidence,
                )
                for candidate in report.candidates
            ],
            rules_applied=report.rules_applied,
        )

    def count(self) -> int:
        _, total = self._repository.list_page(page=1, page_size=1)
        return total

    def tag_map(self) -> dict[str, dict[str, str]]:
        """全量资源快照的标签映射（resource_id → tags），用于账单标签兜底。"""
        return {row.resource_id: dict(row.tags or {}) for row in self._repository.iter_all()}

    def all_resources(self) -> dict[str, ResourceRecord]:
        """全量资源快照（resource_id → 记录），供地域/利用率与优化扫描使用。"""
        return {row.resource_id: row for row in self._repository.iter_all()}

    def _idle_report(
        self,
        resource_type: str | None,
        cpu_threshold_pct: float,
        days: int,
    ) -> IdleReport:
        rules = self._rules_provider.load()
        overrides = {_CPU_RULE_ID: cpu_threshold_pct, _STOPPED_RULE_ID: float(days)}
        # 资源类型在库内统一小写，兼容 LLM/调用方传入的 ECS、Ecs 等写法
        normalized = (resource_type or "").strip().lower() or None
        resources = self._repository.iter_all(normalized)
        return IdleRuleEvaluator.evaluate(resources, rules, overrides)
