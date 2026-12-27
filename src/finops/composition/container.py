"""组合根：具体适配器 → 应用服务的装配。

工厂函数不缓存实例：SQLite 会话按调用创建，测试 reset_state 换库后立即生效。
"""

from __future__ import annotations

from finops.application.allocation_execution_service import AllocationExecutionService
from finops.application.allocation_rule_service import AllocationRuleService
from finops.application.analysis_run_service import AnalysisRunService
from finops.application.analysis_service import AnalysisService
from finops.application.billing_service import BillingService
from finops.application.budget_service import BudgetService
from finops.application.cost_center_tree_service import CostCenterTreeService
from finops.application.costcenter_service import CostCenterService
from finops.application.dashboard_service import DashboardService
from finops.application.graph_service import GraphService
from finops.application.insight_service import InsightsService
from finops.application.job_service import JobService
from finops.application.knowledge_service import KnowledgeService
from finops.application.optimization_service import OptimizationService
from finops.application.resource_service import ResourceService
from finops.application.resource_sync_service import ResourceSyncService
from finops.application.resource_tag_service import ResourceTagService
from finops.application.sync_service import SyncService
from finops.application.tag_allocation_service import TagAllocationService
from finops.application.tag_recompute_service import TagRecomputeService
from finops.application.tag_sync_service import TagSyncService
from finops.infrastructure.config.yaml_idle_rules import YamlIdleRuleProvider
from finops.infrastructure.config.yaml_optimization_rules import (
    YamlOptimizationRuleProvider,
)
from finops.infrastructure.config.yaml_tag_policy import YamlTagPolicyProvider
from finops.infrastructure.gateway.aliyun.client import AliyunCloudClient
from finops.infrastructure.gateway.graph.neo4j_gateway import Neo4jGraphGateway
from finops.infrastructure.gateway.rag.knowledge_gateway import RagKnowledgeGateway
from finops.infrastructure.notify import build_notifier
from finops.infrastructure.persistence.sqlite.billing_repository import SqliteBillingRepository
from finops.infrastructure.persistence.sqlite.budget_repository import SqliteBudgetRepository
from finops.infrastructure.persistence.sqlite.job_repository import SqliteJobRepository
from finops.infrastructure.persistence.sqlite.knowledge_repository import (
    SqliteKnowledgeRepository,
)
from finops.infrastructure.persistence.sqlite.optimization_task_repository import (
    SqliteOptimizationTaskRepository,
)
from finops.infrastructure.persistence.sqlite.resource_repository import (
    SqliteResourceRepository,
)
from finops.infrastructure.persistence.sqlite.run_repository import SqliteRunRepository
from finops.infrastructure.persistence.sqlite.tag_allocation_repository import (
    SqliteTagAllocationRepository,
)
from finops.infrastructure.persistence.sqlite.tagging_repository import (
    SqliteAllocationResultRepository,
    SqliteAllocationRuleRepository,
    SqliteCostCenterRepository,
    SqliteSharedSplitRepository,
)

__all__ = [
    "allocation_execution_service",
    "allocation_rule_service",
    "analysis_run_service",
    "analysis_service",
    "billing_service",
    "budget_service",
    "cost_center_service",
    "cost_center_tree_service",
    "dashboard_service",
    "graph_service",
    "insights_service",
    "job_service",
    "knowledge_service",
    "optimization_service",
    "resource_service",
    "resource_sync_service",
    "resource_tag_service",
    "sync_service",
    "tag_allocation_service",
    "tag_recompute_service",
    "tag_sync_service",
]


def billing_service() -> BillingService:
    return BillingService(SqliteBillingRepository())


def analysis_service() -> AnalysisService:
    return AnalysisService(SqliteBillingRepository())


def analysis_run_service() -> AnalysisRunService:
    return AnalysisRunService(SqliteRunRepository())


def sync_service() -> SyncService:
    return SyncService(AliyunCloudClient(), SqliteBillingRepository())


def resource_service() -> ResourceService:
    return ResourceService(SqliteResourceRepository(), YamlIdleRuleProvider())


def resource_tag_service() -> ResourceTagService:
    return ResourceTagService(
        SqliteResourceRepository(),
        YamlTagPolicyProvider(),
        AliyunCloudClient(),
        job_service(),
    )


def resource_sync_service() -> ResourceSyncService:
    return ResourceSyncService(
        AliyunCloudClient(), SqliteResourceRepository(), YamlTagPolicyProvider(), job_service()
    )


def tag_allocation_service() -> TagAllocationService:
    return TagAllocationService(
        SqliteBillingRepository(),
        SqliteTagAllocationRepository(),
        SqliteResourceRepository(),
        SqliteAllocationRuleRepository(),
        SqliteCostCenterRepository(),
    )


def tag_sync_service() -> TagSyncService:
    return TagSyncService(AliyunCloudClient(), SqliteResourceRepository(), job_service())


def cost_center_tree_service() -> CostCenterTreeService:
    return CostCenterTreeService(SqliteCostCenterRepository())


def allocation_rule_service() -> AllocationRuleService:
    return AllocationRuleService(
        SqliteAllocationRuleRepository(), SqliteCostCenterRepository()
    )


def allocation_execution_service() -> AllocationExecutionService:
    return AllocationExecutionService(
        SqliteBillingRepository(),
        SqliteResourceRepository(),
        SqliteCostCenterRepository(),
        SqliteAllocationRuleRepository(),
        SqliteAllocationResultRepository(),
        SqliteSharedSplitRepository(),
    )


def cost_center_service() -> CostCenterService:
    return CostCenterService(
        SqliteBillingRepository(), SqliteResourceRepository(), SqliteBudgetRepository()
    )


def dashboard_service() -> DashboardService:
    return DashboardService(
        SqliteBillingRepository(), resource_service(), SqliteBudgetRepository()
    )


def budget_service() -> BudgetService:
    return BudgetService(
        SqliteBudgetRepository(),
        SqliteBillingRepository(),
        SqliteResourceRepository(),
        build_notifier(),
    )


def optimization_service() -> OptimizationService:
    return OptimizationService(
        YamlOptimizationRuleProvider(),
        SqliteOptimizationTaskRepository(),
        SqliteBillingRepository(),
        SqliteResourceRepository(),
    )


def job_service() -> JobService:
    return JobService(SqliteJobRepository())


def tag_recompute_service() -> TagRecomputeService:
    return TagRecomputeService(tag_allocation_service(), job_service())


def knowledge_service() -> KnowledgeService:
    catalog = SqliteKnowledgeRepository()
    return KnowledgeService(RagKnowledgeGateway(catalog), job_service(), catalog=catalog)


def insights_service() -> InsightsService:
    return InsightsService(RagKnowledgeGateway(), SqliteRunRepository())


def graph_service() -> GraphService:
    return GraphService(Neo4jGraphGateway())
