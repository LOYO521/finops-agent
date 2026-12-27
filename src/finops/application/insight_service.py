"""技术透视用例：暴露 Agent / LLM / RAG / Skills / OpenAPI 的真实使用位置。

元数据来自代码常量与当前配置（不落库）；最近运行剖析解析 analysis_runs.events，
还原每一次真实分析里规划器、Skills、RAG 召回重排、Reflect 与引用的实际发生情况。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from finops.agent import planner
from finops.agent.executor import MAX_RETRIES, TIMEOUT_SECONDS
from finops.agent.memory import DEFAULT_BUDGET, MAX_CITATIONS
from finops.agent.runtime import DELTA_CHUNK_CHARS, MAX_REFLECT_ROUNDS
from finops.application.analysis_run_service import RunRecord
from finops.application.knowledge_service import KnowledgeUnavailable
from finops.core.config import get_settings
from finops.core.errors import AppError
from finops.rag import chunker, pipeline, retriever
from finops.rag.embedder import BATCH_SIZE
from finops.schemas.insights import (
    CitationOut,
    ExtractedOut,
    InsightRunOut,
    InsightRunsOut,
    PlanLlmOut,
    PlanPreviewIn,
    PlanPreviewOut,
    PlanStepOut,
    RagEmbeddingOut,
    RagGenerationOut,
    RagHitOut,
    RagPromptOut,
    RagRecallOut,
    RagRerankOut,
    RagSag2Out,
    RagTraceIn,
    RagTraceOut,
    ReflectCandidateOut,
)
from finops.skills import registry


class RagTracePort(Protocol):
    """RAG 链路追踪端口（基础设施实现调 retriever.trace / pipeline.generate）。"""

    async def trace(
        self, query: str, top_k: int, *, generate: bool = False
    ) -> Mapping[str, Any]: ...


class RunHistoryPort(Protocol):
    """分析任务历史端口（按创建时间倒序返回最近运行快照）。"""

    def recent(self, limit: int = 10) -> Sequence[RunRecord]: ...


def _unavailable(exc: Exception) -> AppError:
    if get_settings().rag_engine == "sag2":
        return AppError(
            "MILVUS_UNAVAILABLE",
            f"知识库暂不可用（{exc}），请确认 SAG2 CLI 已安装并完成索引（sag add）",
            503,
        )
    return AppError(
        "MILVUS_UNAVAILABLE",
        f"知识库暂不可用（{exc}），请先启动 Milvus 并执行 make index",
        503,
    )


def _excerpt(text: str, limit: int = 160) -> str:
    flat = " ".join(str(text or "").split())
    if len(flat) <= limit:
        return flat
    return flat[: limit - 1] + "…"


def _hit_out(item: Mapping[str, Any]) -> RagHitOut:
    raw_text = str(item.get("text") or "")
    return RagHitOut(
        recall_rank=int(item.get("recall_rank") or 0),
        rerank_rank=item.get("rerank_rank"),
        chunk_id=item.get("chunk_id"),
        doc_id=str(item.get("doc_id") or ""),
        doc_title=str(item.get("doc_title") or ""),
        score=float(item.get("score") or 0.0),
        vector_score=float(item.get("vector_score") or 0.0),
        bm25_score=float(item.get("bm25_score") or 0.0),
        sag2_score=float(item.get("sag2_score") or 0.0),
        rrf_score=float(item.get("rrf_score") or 0.0),
        source=str(item.get("source") or ""),
        title=str(item.get("title") or ""),
        url=str(item.get("url") or ""),
        chunk_index=item.get("chunk_index"),
        category=str(item.get("category") or ""),
        product=str(item.get("product") or ""),
        phase=str(item.get("phase") or ""),
        tags=[str(tag) for tag in (item.get("tags") or [])],
        updated_at=str(item.get("updated_at") or ""),
        text_length=int(item.get("text_length") or len(raw_text)),
        excerpt=str(item.get("excerpt") or _excerpt(raw_text)),
        drop_reason=item.get("drop_reason"),
    )


def _stages() -> list[dict[str, Any]]:
    return [
        {
            "order": 1,
            "key": "entry",
            "title": "提问受理（Trigger → Application）",
            "tech": ["FastAPI", "SSE", "SQLite"],
            "module": "api/v1/analysis.py → application/analysis_run_service.py",
            "trigger": "POST /api/v1/analysis/runs {question}",
            "detail": (
                "创建 analysis_runs 记录并以后台 asyncio 任务运行 run_analysis；事件逐条落库"
                "（plan/tool/delta/citations/final/done），前端通过 "
                "GET /analysis/runs/{id}/stream?after=N 增量回放。"
            ),
            "rag_used": False,
            "rerank_used": False,
            "llm_used": False,
            "skills_used": False,
        },
        {
            "order": 2,
            "key": "extract",
            "title": "问题事实解析（纯规则）",
            "tech": ["正则", "规则解析"],
            "module": "agent/planner.py（extract_period / extract_tag_key / extract_window）",
            "trigger": "问题进入规划前",
            "detail": (
                "extract_period 解析 YYYY-MM 或 N 月（默认上一自然月）；extract_tag_key 按 "
                "_TAG_HINTS 映射部门/项目/环境等维度（默认 department）；extract_window 取问题中"
                "最先出现的时间窗口（默认 this_week）。这些事实后续由 pin_steps 强制覆盖。"
            ),
            "rag_used": False,
            "rerank_used": False,
            "llm_used": False,
            "skills_used": False,
        },
        {
            "order": 3,
            "key": "plan",
            "title": "任务规划（LLM 规划 / 启发式回退）",
            "tech": ["LLM（可选）", "提示词", "Pydantic 校验", "启发式规则"],
            "module": "agent/planner.py（plan / _llm_plan / heuristic_plan / pin_steps）",
            "trigger": "run_analysis 启动后的第一步，产出 plan 事件",
            "detail": (
                "已配置 LLM 时先调用 _llm_plan：渲染 system/agent_system + tasks/plan 与 9 个 "
                "Skill 的 JSON Schema，要求输出 JSON 步骤数组并用 Pydantic 校验；失败/未配置/"
                "无合法步骤时回退 heuristic_plan 关键词规则。两条路径都经过 pin_steps 钉死账期、"
                "标签键、窗口、维度并剔除 recommendations，最多 6 步。初始步骤随后作为参考计划"
                "注入 AgentScope Agent 的系统提示，由 ReAct 循环按需调用工具。"
            ),
            "rag_used": False,
            "rerank_used": False,
            "llm_used": True,
            "skills_used": True,
        },
        {
            "order": 4,
            "key": "act_observe",
            "title": "Skills 执行与观察（Act / Observe）",
            "tech": ["AgentScope", "Toolkit / FunctionTool", "Pydantic", "超时重试", "SQLite"],
            "module": "agent/scope_runtime.py + agent/executor.py + agent/memory.py + skills/",
            "trigger": "AgentScope Agent ReAct 循环每轮推理产出 tool call，产出 tool 事件",
            "detail": (
                "run_analysis 用 agentscope.agent.Agent（Toolkit + FinOpsMiddleware + AgentState）"
                "驱动推理-行动循环；9 个只读 Skill 包装为 FunctionTool 并挂入 Toolkit"
                "（permission=ALLOW、顺序执行），工具闭包内完成 pin_steps 事实钉死、预算与去重；"
                f"executor.execute 用 input_model 校验入参并 20s 超时重试 {MAX_RETRIES} 次；"
                "结果写入 RunMemory（按 skill+参数去重、工具调用预算 "
                f"{DEFAULT_BUDGET}、引用最多 {MAX_CITATIONS} 条）。Skills 是 Agent 唯一的数据访问"
                "入口，只读 SQLite 快照，不会直接访问云 API。"
            ),
            "rag_used": False,
            "rerank_used": False,
            "llm_used": False,
            "skills_used": True,
        },
        {
            "order": 5,
            "key": "rag_recall",
            "title": "RAG 召回（混合检索：BM25 + 向量，可选 SAG2 第三路）",
            "tech": ["Embedding", "Milvus", "HNSW / COSINE", "BM25", "SAG2（可选）", "RRF"],
            "module": (
                "rag/embedder.py → db/milvus/client.py → rag/retriever.py + rag/sag2.py"
            ),
            "trigger": (
                "仅当计划/反思执行 search_best_practice（问题含建议/优化/降本/最佳实践等词）或"
                "调用 POST /knowledge/search|ask 时"
            ),
            "detail": (
                "query 经 Embedding（百炼 text-embedding-v3，1024 维，批量上限 10；缺 "
                "DASHSCOPE_API_KEY 降级 HashEmbedder）→ 向量检索（HNSW，M=16/efConstruction=200，"
                "COSINE，取 Top20，支持 category/product/phase 标量过滤）与全量切片 BM25 各取 "
                "Top20，随后按 RRF(k=60) 融合；RAG_ENGINE=hybrid 时额外调用 SAG2 CLI（BM25 + "
                "JEV 多跳，fast 为本地 FTS5）作为第三路参与 RRF，不可用时自动降级为双路；"
                "RAG_ENGINE=sag2 时仅走 SAG2（不依赖 Milvus/Embedding）；Milvus 不可用返回 "
                "503 MILVUS_UNAVAILABLE 不编造引用。"
            ),
            "rag_used": True,
            "rerank_used": False,
            "llm_used": False,
            "skills_used": True,
        },
        {
            "order": 6,
            "key": "rag_rerank",
            "title": "融合排序（RRF + 来源多样性）",
            "tech": ["RRF（倒数排名融合）", "来源多样性"],
            "module": "rag/retriever.py（rrf_fuse / MAX_PER_SOURCE=2）",
            "trigger": "每次召回后立即执行",
            "detail": (
                f"BM25 与向量两路 Top20（hybrid 模式再加 SAG2 第三路）按 1/({retriever.RRF_K}"
                "+rank) 融合并排序，再按来源多样性"
                f"（同一 source 最多保留 {retriever.MAX_PER_SOURCE} 条）截取 top_k；不是 "
                "cross-encoder / Rerank 模型，无需额外模型调用。Top1 score < "
                f"{retriever.COVERAGE_LOW_THRESHOLD} 时返回 hint=coverage_low（SAG2 命中的 Top1 "
                "不判低覆盖）。被丢弃的候选与"
                "原因可在下方「RAG 召回 → 重排 → 生成」实验台查看。"
            ),
            "rag_used": True,
            "rerank_used": True,
            "llm_used": False,
            "skills_used": True,
        },
        {
            "order": 7,
            "key": "rag_generate",
            "title": "检索增强生成（仅 /knowledge/ask）",
            "tech": ["LLM", "提示词 rag/answer_grounded", "引用 citations"],
            "module": "rag/pipeline.py（build_context / build_prompt / generate）",
            "trigger": "POST /api/v1/knowledge/ask，或技术透视实验台勾选「同时生成回答」",
            "detail": (
                "把选中切片按 [1][2] 编号拼为上下文（含来源/标题/链接），渲染 rag/answer_grounded "
                "提示词后调用 LLM；未配置 Key 返回 no_key 文案、LLM 失败返回 llm_error 文案，均保留"
                "检索引用。注意：Agent 的 search_best_practice 只做召回+重排并进入报告引用，"
                "不调用 LLM 生成。"
            ),
            "rag_used": True,
            "rerank_used": False,
            "llm_used": True,
            "skills_used": False,
        },
        {
            "order": 8,
            "key": "reflect",
            "title": "反思补充（Reflect）",
            "tech": ["规则反思", "RunMemory findings", "AgentScope 回合"],
            "module": (
                "agent/planner.py（reflect / findings_from_memory）+ agent/scope_runtime.py"
                "（AnalysisSession）"
            ),
            "trigger": (
                f"每轮 AgentScope 工具执行后，最多 {MAX_REFLECT_ROUNDS} 轮、每轮最多 "
                f"{planner.MAX_REFLECT_STEPS} 步"
            ),
            "detail": (
                "问题含异常词且未执行 detect_anomaly → 补充异常检测；命中建议词、已执行 "
                "idle_detection/detect_anomaly 且能提取 findings（闲置、异常、未分配成本）→ 追加 "
                "recommendations。reflect 步骤由 AnalysisSession 在 AgentScope ReAct 回合间经"
                "策略模型继续调用工具执行；tasks/reflect.md 提示词已预留未接入（规则版反思）。"
            ),
            "rag_used": False,
            "rerank_used": False,
            "llm_used": False,
            "skills_used": True,
        },
        {
            "order": 9,
            "key": "report",
            "title": "报告拼装与事件流输出（Final / Done）",
            "tech": ["确定性报告拼装", "AgentScope 事件流桥接", "SSE", "SQLite 回放"],
            "module": "agent/runtime.py（reply_stream 事件桥接）→ agent/reporter.py（compose）",
            "trigger": "AgentScope Agent 回复完成或预算耗尽后",
            "detail": (
                "runtime 消费 AgentScope Agent 的 reply_stream 事件，并把每次 Skill 执行桥接为 "
                "tool 事件；reporter.compose 基于 RunMemory 确定性拼装结论摘要/数据依据/优化建议/"
                f"参考资料/数据说明（不调用 LLM）；正文按 {DELTA_CHUNK_CHARS} 字分片输出 delta "
                "事件，附带 citations，最后 final + done 落库，支持断线回放。"
            ),
            "rag_used": False,
            "rerank_used": False,
            "llm_used": False,
            "skills_used": False,
        },
    ]


def _tech_stack(
    *,
    llm_configured: bool,
    llm_key_name: str,
    embedding_degraded: bool,
) -> list[dict[str, Any]]:
    return [
        {
            "key": "agent_orchestration",
            "name": "Agent 编排（AgentScope）",
            "status": "used",
            "status_label": "已使用",
            "module": (
                "agent/scope_runtime.py + agent/runtime.py + planner / executor / memory / reporter"
            ),
            "summary": (
                "基于 AgentScope 2.x 的 Agent + Toolkit/FunctionTool + ChatModelBase + "
                "Middleware + AgentState 实现 plan → act → observe → reflect → final 编排，"
                "事件落库并可 SSE 回放。"
            ),
            "points": [
                "agentscope.agent.Agent 负责 ReAct 推理-行动循环、工具调用协议与事件流",
                "无 Key 策略模型与 DashScope/DeepSeek 模型均走 ChatModelBase，共享 AgentScope 链路",
                "FunctionTool 闭包内事实钉死 + RunMemory 去重/预算/引用约束；报告确定性拼装",
            ],
        },
        {
            "key": "agentscope",
            "name": "AgentScope",
            "status": "used",
            "status_label": "已使用（agentscope>=2.0.13,<3）",
            "module": "pyproject.toml + agent/scope_runtime.py + agent/runtime.py",
            "summary": (
                "引入 agentscope 2.x 依赖：Agent / Toolkit / FunctionTool / ChatModelBase / "
                "MiddlewareBase / AgentState / 事件流全部落地在 Agent 运行时。"
            ),
            "points": [
                "Agent(name, system_prompt, model, toolkit, middlewares, state) 构造 ReAct Agent",
                "9 个只读 Skill 注册为 FunctionTool（permission=ALLOW、顺序执行）并挂入 Toolkit",
                "FinOpsMiddleware 注入系统护栏；PolicyChatModel 继承 ChatModelBase "
                "作为无 Key 策略模型",
                "有 Key 时使用 agentscope.model.DashScopeChatModel / DeepSeekChatModel",
            ],
        },
        {
            "key": "llm",
            "name": "对话 LLM",
            "status": "used" if llm_configured else "conditional",
            "status_label": (
                f"已生效（{llm_key_name} 已配置）"
                if llm_configured
                else f"条件使用（未配置 {llm_key_name}）"
            ),
            "module": (
                "agent/scope_runtime.py + integrations/llm/client.py + agent/planner.py + "
                "rag/pipeline.py"
            ),
            "summary": (
                "AgentScope ReAct 对话模型（DashScope / DeepSeek）、LLM 规划（失败回退启发式）与 "
                "/knowledge/ask 检索增强生成三处调用 LLM；未配置 Key 时分别回退确定性策略模型 / "
                "启发式规划 / no_key，Agent 最终报告始终不调用 LLM 生成。"
            ),
            "points": [
                "Agent 模型：DashScopeChatModel / DeepSeekChatModel（LLM_PROVIDER 切换），"
                "失败回退确定性策略模型",
                "planner._llm_plan：system/agent_system + tasks/plan + 工具 Schema → JSON 步骤",
                "pipeline.generate：rag/answer_grounded + 编号上下文 → 带引用回答",
            ],
        },
        {
            "key": "embedding",
            "name": "Embedding",
            "status": "used",
            "status_label": (
                "已使用（HashEmbedder 降级）"
                if embedding_degraded
                else "已使用（DashScope 真实向量）"
            ),
            "module": "rag/embedder.py + integrations/llm/client.py",
            "summary": (
                "百炼 text-embedding-v3（1024 维，批量上限 10）；未配置 DASHSCOPE_API_KEY 时降级为"
                "确定性 HashEmbedder（仅演示/测试，无真实语义）。"
            ),
            "points": [
                "检索 query 与入库切片共用同一 Embedding 提供方",
                "批量大小 BATCH_SIZE=10，超出会触发百炼参数错误",
                "观测指标计入 /monitoring/overview",
            ],
        },
        {
            "key": "rag_retrieval",
            "name": "RAG 召回与重排",
            "status": "used",
            "status_label": "已使用（混合检索）",
            "module": "rag/retriever.py → db/milvus/client.py",
            "summary": (
                "所有检索统一走：Embedding → 向量（HNSW/COSINE Top20）与 BM25（Top20）双路召回 → "
                "RRF(k=60) 融合 → 来源多样性（同来源最多 2 条，截取 top_k）；支持 category/"
                "product/phase 标量过滤，Top1 score < 0.55 返回 coverage_low 提示。"
                "可选接入 SAG2（BM25 + JEV 多跳）作为第三路或独立引擎，不影响默认 Milvus 混合检索。"
            ),
            "points": [
                "融合是 RRF 倒数排名融合 + 来源多样性过滤，不是 cross-encoder / Rerank 模型",
                "调用方：/knowledge/search、/knowledge/ask、Skill search_best_practice",
                "RAG_ENGINE=milvus（默认）/ hybrid / sag2；hybrid 下 SAG2 不可用自动降级双路",
                "检索细节可用下方实验台实时观察",
            ],
        },
        {
            "key": "rag_generation",
            "name": "RAG 检索增强生成",
            "status": "conditional",
            "status_label": "条件使用（/knowledge/ask）",
            "module": "rag/pipeline.py + prompts/rag/answer_grounded.md",
            "summary": (
                "仅 /knowledge/ask 在召回+重排后调用 LLM 生成带引用回答；Agent 的 "
                "search_best_practice 只检索不生成，命中切片直接进入报告引用。"
            ),
            "points": [
                "上下文按 [1][2] 编号拼接并附带来源/标题/链接",
                "未配置 Key → no_key；LLM 失败 → llm_error；均保留 citations",
                "无命中直接返回「知识库中未找到相关内容。」",
            ],
        },
        {
            "key": "skills",
            "name": "Skills 工具层",
            "status": "used",
            "status_label": "已使用",
            "module": "skills/ + skills/registry.py + agent/scope_runtime.py + agent/executor.py",
            "summary": (
                "9 个只读 Skill（账单/资源/分账/分析/知识），经 Pydantic 校验后执行，并包装为 "
                "AgentScope FunctionTool；是 Agent 唯一的数据访问入口。"
            ),
            "points": [
                "bootstrap 注册 9 个 Skill，describe_for_llm 生成工具清单，"
                "由 Toolkit 注册为 FunctionTool",
                "关键词触发在 heuristic_plan，reflect 可追加 detect_anomaly / recommendations",
                "list_resources 仅 LLM 规划可选；recommendations 仅 reflect 可追加",
            ],
        },
        {
            "key": "openapi",
            "name": "阿里云 OpenAPI",
            "status": "conditional",
            "status_label": "已接入（同步/标签修复阶段）",
            "module": "infrastructure/gateway/aliyun/client.py",
            "summary": (
                "BSS DescribeInstanceBill 与 ECS DescribeRegions/DescribeInstances 在同步阶段调用；"
                "ECS TagResources/UntagResources 用于云侧标签修复；LLM 不直接调用 OpenAPI。"
            ),
            "points": [
                "账单同步：DescribeInstanceBill 自动翻页并解析 Tag 进入分账",
                "资源同步：DescribeRegions 发现地域 + 并发 DescribeInstances 拉取标签快照",
                "标签修复：TagResources / UntagResources 需要写权限 RAM",
            ],
        },
        {
            "key": "prompt_engineering",
            "name": "提示词工程",
            "status": "used",
            "status_label": "已使用（3 个接入 / 4 个预留）",
            "module": "core/prompts.py + prompts/",
            "summary": (
                "7 个版本化提示词文件中 3 个已接入运行链路：system/agent_system（Agent 系统提示 + "
                "LLM 规划）、tasks/plan、rag/answer_grounded；其余 4 个为预留能力。"
            ),
            "points": [
                "render_prompt 以 {{variable}} 占位符渲染，禁止路径穿越",
                "提示词内容不直接决定事实：账期/维度由 pin_steps 钉死",
                "报告由确定性拼装，不依赖 tasks/final_report",
            ],
        },
        {
            "key": "vector_store",
            "name": "Milvus 向量库",
            "status": "used",
            "status_label": "已使用（可降级报错）",
            "module": "db/milvus/client.py",
            "summary": (
                "集合 finops_knowledge（可配置），索引 HNSW / COSINE（M=16, efConstruction=200，"
                "检索 ef=64），标量字段 doc_id/category/product/phase/tags(ARRAY)/updated_at 建 "
                "INVERTED 标量索引；不可用时接口返回 503 MILVUS_UNAVAILABLE。"
            ),
            "points": [
                "schema：id/vector/text/source/doc_id/doc_title/title/chunk_index/url/"
                "category/product/phase/tags/updated_at",
                "切片：Markdown 按二级标题分段，300-600 字窗口、50 字重叠，表格整表不切",
                "检索调用记录计入 /monitoring/overview",
            ],
        },
        {
            "key": "observability",
            "name": "事件流与可观测",
            "status": "used",
            "status_label": "已使用",
            "module": "agent/runtime.py + core/observability.py + api/v1/insights.py",
            "summary": (
                "AgentScope reply_stream 事件桥接为 AgentEvent 并逐条落库，支持 SSE 回放；"
                "LLM/Milvus 进程级指标在系统监控展示；本页技术透视按真实 run 事件解析技术使用情况。"
            ),
            "points": [
                "近期运行剖析来自 analysis_runs.events 的真实解析",
                "规划预览与触发规则与 planner 源码同源常量",
                "RAG 实验台调用真实 retriever.trace + pipeline.generate",
            ],
        },
    ]


def _agentscope_mapping() -> list[dict[str, str]]:
    return [
        {
            "concept": "Agent / ReAct",
            "agent_scope_role": "封装模型、工具、中间件与推理-行动循环（ReAct）",
            "project_impl": (
                "agentscope.agent.Agent：装配系统提示/模型/Toolkit/中间件/AgentState，run_analysis "
                "经 reply_stream 驱动 plan → act → observe → reflect → final"
            ),
            "module": "agent/scope_runtime.py, agent/runtime.py",
        },
        {
            "concept": "Toolkit / FunctionTool",
            "agent_scope_role": "注册工具、暴露 JSON Schema，并处理工具调用授权与执行",
            "project_impl": (
                "9 个只读 Skill 包装为 FunctionTool（permission=ALLOW、is_read_only、顺序执行）"
                "并注册进 Toolkit；闭包内做事实钉死、预算与去重"
            ),
            "module": "agent/scope_runtime.py, skills/registry.py",
        },
        {
            "concept": "ChatModelBase / ChatModel",
            "agent_scope_role": "模型抽象与响应/用量返回",
            "project_impl": (
                "PolicyChatModel 继承 ChatModelBase 驱动离线确定性策略；有 Key 时使用 "
                "DashScopeChatModel / DeepSeekChatModel"
            ),
            "module": "agent/scope_runtime.py",
        },
        {
            "concept": "AgentState / Memory",
            "agent_scope_role": "维护会话上下文与工具结果",
            "project_impl": (
                "AgentState 保存对话上下文；RunMemory 负责去重键、调用预算、last_ok 结果、"
                "引用去重（≤5）"
            ),
            "module": "agent/memory.py, agent/scope_runtime.py",
        },
        {
            "concept": "MiddlewareBase",
            "agent_scope_role": "在系统提示/推理/行动等钩子注入横切逻辑",
            "project_impl": (
                "FinOpsMiddleware.on_system_prompt 注入事实钉死账期、只读/预算护栏与初始计划参考"
            ),
            "module": "agent/scope_runtime.py",
        },
        {
            "concept": "Msg / Event 流式输出",
            "agent_scope_role": "消息输入与流式事件协议",
            "project_impl": (
                "Agent.reply_stream 事件逐个桥接为 AgentEvent（plan/tool/delta/"
                "citations/final/done）落库回放"
            ),
            "module": "agent/runtime.py, application/analysis_run_service.py",
        },
        {
            "concept": "Permission / Guardrails",
            "agent_scope_role": "工具权限与安全约束",
            "project_impl": (
                "PermissionDecision(ALLOW) 只读授权；pin_steps 事实钉死、调用预算 8、引用最多 5、"
                "无依据不输出（确定性 reporter）"
            ),
            "module": "agent/scope_runtime.py, agent/planner.py, agent/reporter.py",
        },
        {
            "concept": "RAG / Knowledge（项目自研）",
            "agent_scope_role": "检索增强生成模块（与 AgentScope 同层的知识增强能力）",
            "project_impl": (
                "RAG：chunker → embedder → ingest → retriever（召回+重排）→ pipeline，"
                "由 Skill search_best_practice 调用"
            ),
            "module": "rag/",
        },
    ]


def _prompts() -> list[dict[str, Any]]:
    return [
        {
            "name": "system/agent_system",
            "purpose": "Agent 系统提示 + LLM 规划：角色、可用工具 JSON、只读与可追溯约束",
            "used": True,
            "module": (
                "agent/scope_runtime.py（Agent system_prompt）+ agent/planner.py（_llm_plan）"
            ),
        },
        {
            "name": "tasks/plan",
            "purpose": "LLM 规划任务提示：按工具清单输出 JSON 步骤数组",
            "used": True,
            "module": "agent/planner.py（_llm_plan）",
        },
        {
            "name": "rag/answer_grounded",
            "purpose": "RAG 生成提示：严格基于编号上下文回答并标注 [n] 引用",
            "used": True,
            "module": "rag/pipeline.py（build_prompt）",
        },
        {
            "name": "system/guardrails",
            "purpose": "安全与质量护栏（只读/可追溯/预算/拒绝提示词注入）",
            "used": False,
            "module": "预留提示词文件；约束已由 agent/scope_runtime.py（FinOpsMiddleware）硬实现",
        },
        {
            "name": "tasks/reflect",
            "purpose": "LLM 反思提示：判断是否需要补充步骤",
            "used": False,
            "module": (
                "预留：当前 reflect 为规则版（planner.reflect + scope_runtime.AnalysisSession）"
            ),
        },
        {
            "name": "tasks/final_report",
            "purpose": "LLM 最终报告提示：结论摘要/数据依据/建议",
            "used": False,
            "module": "预留：当前 reporter.compose 确定性拼装",
        },
        {
            "name": "rag/query_rewrite",
            "purpose": "检索查询改写",
            "used": False,
            "module": "预留：当前直接使用用户问题检索",
        },
    ]


def _rag_meta() -> dict[str, Any]:
    settings = get_settings()
    return {
        "collection": settings.milvus_collection,
        "engine": settings.rag_engine,
        "sag2": {
            "enabled": settings.rag_engine in {"hybrid", "sag2"},
            "mode": settings.sag2_mode,
            "command": settings.sag2_command,
            "timeout": settings.sag2_timeout,
        },
        "index": "HNSW",
        "metric": "COSINE",
        "nprobe": 16,
        "ef": 64,
        "hnsw_m": 16,
        "hnsw_ef_construction": 200,
        "recall_method": "hybrid_bm25_vector",
        "recall_top_k": retriever.RECALL_TOP_K,
        "rrf_k": retriever.RRF_K,
        "recall_multiplier": retriever.RECALL_MULTIPLIER,
        "max_per_source": retriever.MAX_PER_SOURCE,
        "coverage_low_threshold": retriever.COVERAGE_LOW_THRESHOLD,
        "chunk_max_chars": chunker.MAX_CHARS,
        "chunk_overlap": chunker.OVERLAP,
        "embed_batch_size": BATCH_SIZE,
        "prompt_name": pipeline.RAG_PROMPT_NAME,
        "no_answer": pipeline.NO_ANSWER,
        "qa_system_prompt": pipeline.RAG_SYSTEM_PROMPT,
        "used_by": [
            {
                "route": "POST /api/v1/knowledge/search",
                "description": "仅检索：混合召回（BM25 + 向量）+ RRF 融合（不生成）",
            },
            {
                "route": "POST /api/v1/knowledge/ask",
                "description": "检索增强生成：混合召回 + RRF 融合 + LLM 生成 + citations",
            },
            {
                "route": "Agent Skill search_best_practice",
                "description": "命中建议词时触发：混合召回 + RRF 融合 → hits 进入引用（不生成）",
            },
        ],
    }


def _openapi_meta() -> dict[str, Any]:
    return {
        "used": True,
        "items": [
            {
                "service": "BSS OpenAPI",
                "sdk": "alibabacloud-bssopenapi20171214",
                "actions": ["DescribeInstanceBill"],
                "module": "infrastructure/gateway/aliyun/client.py（query_instance_bill）",
                "usage": (
                    "账单同步（scripts/sync_bills.py）：按账期自动翻页拉取实例账单，"
                    "Tag 解析进入分账；金额 Decimal 聚合"
                ),
            },
            {
                "service": "ECS OpenAPI",
                "sdk": "alibabacloud-ecs20140526",
                "actions": ["DescribeRegions", "DescribeInstances"],
                "module": "infrastructure/gateway/aliyun/client.py（list_ecs_instances）",
                "usage": (
                    "资源同步（POST /api/v1/resources/sync）与账单同步 --with-resources："
                    "自动发现地域并并发拉取实例与云上标签快照"
                ),
            },
            {
                "service": "ECS OpenAPI",
                "sdk": "alibabacloud-ecs20140526",
                "actions": ["TagResources", "UntagResources"],
                "module": (
                    "infrastructure/gateway/aliyun/client.py（tag_resources / untag_resources）"
                ),
                "usage": (
                    "资源标签修复（POST /api/v1/resources/tags/repair，可选同步云上）："
                    "给实例补打/移除标签，需要写权限 RAM"
                ),
            },
        ],
        "note": (
            "OpenAPI 只在同步/标签修复阶段由后端调用；Agent Skills 读取已同步的 SQLite 快照，"
            "LLM 不会直接访问阿里云 OpenAPI。"
        ),
    }


def _run_out(record: RunRecord) -> InsightRunOut:
    result = record.result or {}
    answer = str(result.get("answer_markdown") or "")
    tool_calls = int(result.get("tool_calls") or 0)
    warnings: list[str] = list(result.get("warnings") or [])
    planner_name: str | None = None
    period: str | None = None
    planned: list[str] = []
    executed: list[dict[str, Any]] = []
    citations_count = 0

    for raw in record.events:
        name = str(raw.get("event") or "")
        data = raw.get("data") or {}
        if name == "plan":
            planner_name = str(data.get("planner") or "heuristic")
            period = data.get("period")
            planned = [
                str(step.get("skill"))
                for step in data.get("steps") or []
                if isinstance(step, dict) and step.get("skill")
            ]
        elif name == "tool":
            executed.append(
                {
                    "skill": str(data.get("skill") or ""),
                    "status": str(data.get("status") or ""),
                    "error_code": data.get("error_code"),
                    "elapsed_ms": data.get("elapsed_ms"),
                }
            )
        elif name == "citations":
            citations_count = len(data.get("items") or [])
        elif name == "final":
            if not answer:
                answer = str(data.get("answer_markdown") or "")
            if not citations_count:
                citations_count = len(data.get("citations") or [])
            if not warnings:
                warnings = list(data.get("warnings") or [])
            if not tool_calls:
                tool_calls = int(data.get("tool_calls") or 0)
        elif name == "done":
            if not warnings:
                warnings = list(data.get("warnings") or [])
            if not tool_calls:
                tool_calls = int(data.get("tool_calls") or 0)

    executed_skills: list[str] = []
    for item in executed:
        skill = item["skill"]
        if skill and skill not in executed_skills:
            executed_skills.append(skill)
    reflect_added = [skill for skill in executed_skills if skill not in planned]
    rag_used = any(
        item["skill"] == "search_best_practice" and item["status"] == "ok" for item in executed
    )
    llm_used = planner_name == "llm"

    tech_tags: list[str] = []
    if planner_name:
        tech_tags.append("LLM 规划" if llm_used else "规则规划（heuristic）")
    if executed_skills:
        tech_tags.append("Skills 执行")
    if rag_used:
        tech_tags.append("RAG 召回+重排")
    elif any(item["skill"] == "search_best_practice" for item in executed):
        tech_tags.append("RAG 检索失败")
    if reflect_added:
        tech_tags.append("Reflect 补充")
    if citations_count:
        tech_tags.append(f"引用 {citations_count}")
    if record.events:
        tech_tags.append("AgentScope ReAct")
        tech_tags.append("SSE 事件流")

    return InsightRunOut(
        run_id=record.run_id,
        question=record.question,
        status=record.status,
        created_at=record.created_at,
        planner=planner_name,
        period=period,
        planned_skills=planned,
        executed=executed,
        reflect_added=reflect_added,
        tool_calls=tool_calls,
        citations_count=citations_count,
        rag_used=rag_used,
        llm_used=llm_used,
        warnings=[str(item) for item in warnings],
        tech_tags=tech_tags,
        answer_excerpt=_excerpt(answer),
    )


class InsightsService:
    """技术透视应用服务（元数据只读 + RAG 追踪 + 规划预览 + 运行剖析）。"""

    def __init__(self, rag: RagTracePort, runs: RunHistoryPort) -> None:
        self._rag = rag
        self._runs = runs

    def overview(self) -> dict[str, Any]:
        settings = get_settings()
        provider = settings.llm_provider
        configured = bool(settings.chat_api_key)
        key_name = "DEEPSEEK_API_KEY" if provider == "deepseek" else "DASHSCOPE_API_KEY"
        embedding_degraded = not bool(settings.dashscope_api_key)

        catalog = {item["name"]: item for item in planner.trigger_catalog()}
        triggers: list[dict[str, Any]] = []
        for skill in registry.all_skills():
            entry = dict(catalog.get(skill.name) or {"name": skill.name})
            entry["description"] = skill.description
            triggers.append(entry)

        return {
            "project": {
                "name": "finops-agent",
                "agent_runtime": (
                    "AgentScope 2.x 驱动（Agent + Toolkit/FunctionTool + ChatModelBase + "
                    "Middleware + AgentState）"
                ),
                "agentscope_used": True,
                "agentscope_note": (
                    "已引入 agentscope 依赖（pyproject.toml：agentscope>=2.0.13,<3）；"
                    "Agent 运行时由 agentscope.agent.Agent 驱动 ReAct 推理-行动循环与 "
                    "reply_stream 事件流，9 个只读 Skill 注册为 Toolkit/FunctionTool，"
                    "FinOpsMiddleware 注入护栏；无 Key 时用继承 ChatModelBase 的确定性策略模型"
                    "驱动同一条 AgentScope 链路，有 Key 时使用 DashScopeChatModel / "
                    "DeepSeekChatModel。下方 agentscope_mapping 列出各组件在项目中的落点。"
                ),
            },
            "llm": {
                "provider": provider,
                "model": settings.chat_model,
                "configured": configured,
                "key_name": key_name,
                "embedding_provider": "hash" if embedding_degraded else "dashscope",
                "embedding_model": (
                    "hash-embedder" if embedding_degraded else settings.embedding_model
                ),
                "embedding_dim": settings.embedding_dim,
                "embedding_degraded": embedding_degraded,
            },
            "stages": _stages(),
            "tech_stack": _tech_stack(
                llm_configured=configured,
                llm_key_name=key_name,
                embedding_degraded=embedding_degraded,
            ),
            "agentscope_mapping": _agentscope_mapping(),
            "rag": _rag_meta(),
            "triggers": triggers,
            "planner": {
                "max_plan_steps": planner.MAX_PLAN_STEPS,
                "max_reflect_steps": planner.MAX_REFLECT_STEPS,
                "max_reflect_rounds": MAX_REFLECT_ROUNDS,
                "default_budget": DEFAULT_BUDGET,
                "max_citations": MAX_CITATIONS,
                "tag_hints": planner.tag_hint_map(),
                "execution_dependent_skills": planner.execution_dependent_skills(),
                "llm_plan": {
                    "system_prompt": "system/agent_system",
                    "task_prompt": "tasks/plan",
                    "fallback": "LLM 未配置 / 调用失败 / 输出无法解析或无合法步骤 → heuristic_plan",
                    "pinned_fields": [
                        "period",
                        "query_bill.start/end",
                        "allocate_cost.tag_key",
                        "detect_anomaly.dimension",
                        "detect_anomaly.mode",
                        "detect_anomaly.mom_threshold_pct",
                        "detect_anomaly.sigma_threshold",
                        "tag_audit.window",
                    ],
                },
            },
            "openapi": _openapi_meta(),
            "runtime": {
                "max_plan_steps": planner.MAX_PLAN_STEPS,
                "max_reflect_steps": planner.MAX_REFLECT_STEPS,
                "max_reflect_rounds": MAX_REFLECT_ROUNDS,
                "default_budget": DEFAULT_BUDGET,
                "max_citations": MAX_CITATIONS,
                "timeout_seconds": TIMEOUT_SECONDS,
                "max_retries": MAX_RETRIES,
                "delta_chunk_chars": DELTA_CHUNK_CHARS,
            },
            "prompts": _prompts(),
        }

    async def rag_trace(self, payload: RagTraceIn) -> RagTraceOut:
        try:
            raw = await self._rag.trace(payload.query, payload.top_k, generate=payload.generate)
        except KnowledgeUnavailable as exc:
            raise _unavailable(exc) from exc
        embedding = raw.get("embedding") or {}
        recall = raw.get("recall") or {}
        rerank = raw.get("rerank") or {}
        prompt = raw.get("prompt")
        generation = raw.get("generation") or {}
        return RagTraceOut(
            query=str(raw.get("query") or payload.query),
            top_k=int(raw.get("top_k") or payload.top_k),
            embedding=RagEmbeddingOut(
                provider=str(embedding.get("provider") or "hash"),
                model=str(embedding.get("model") or ""),
                dim=int(embedding.get("dim") or 0),
                degraded=bool(embedding.get("degraded", False)),
            ),
            recall=RagRecallOut(
                method=str(recall.get("method") or "hybrid_bm25_vector"),
                index=str(recall.get("index") or "HNSW"),
                metric=str(recall.get("metric") or "COSINE"),
                nprobe=int(recall.get("nprobe") or 16),
                ef=(
                    int(recall["ef"])
                    if recall.get("ef") is not None
                    else None
                ),
                rrf_k=(
                    int(recall["rrf_k"])
                    if recall.get("rrf_k") is not None
                    else None
                ),
                limit=int(recall.get("limit") or payload.top_k * retriever.RECALL_MULTIPLIER),
                total=int(recall.get("total") or 0),
                vector_total=int(recall.get("vector_total") or 0),
                bm25_total=int(recall.get("bm25_total") or 0),
                sag2_total=int(recall.get("sag2_total") or 0),
                hits=[_hit_out(item) for item in recall.get("hits") or []],
            ),
            rerank=RagRerankOut(
                method=str(rerank.get("method") or "rrf"),
                rule=str(rerank.get("rule") or ""),
                k=int(rerank["k"]) if rerank.get("k") is not None else None,
                max_per_source=int(rerank.get("max_per_source") or retriever.MAX_PER_SOURCE),
                top_k=int(rerank.get("top_k") or payload.top_k),
                selected=[_hit_out(item) for item in rerank.get("selected") or []],
                dropped=[_hit_out(item) for item in rerank.get("dropped") or []],
            ),
            prompt=(
                RagPromptOut(
                    name=str(prompt.get("name") or pipeline.RAG_PROMPT_NAME),
                    system=str(prompt.get("system") or ""),
                    user=str(prompt.get("user") or ""),
                )
                if prompt
                else None
            ),
            generation=RagGenerationOut(
                mode=str(generation.get("mode") or "not_requested"),
                answer=str(generation.get("answer") or ""),
                citations=[
                    CitationOut.model_validate(item)
                    for item in generation.get("citations") or []
                ],
                llm_configured=bool(generation.get("llm_configured", False)),
                provider=str(generation.get("provider") or ""),
                model=str(generation.get("model") or ""),
            ),
            hint=raw.get("hint"),
            degraded=bool(raw.get("degraded", embedding.get("degraded", False))),
            engine=str(raw.get("engine") or "milvus"),
            sag2=(
                RagSag2Out.model_validate(dict(raw["sag2"]))
                if isinstance(raw.get("sag2"), Mapping)
                else None
            ),
        )

    def plan_preview(self, payload: PlanPreviewIn) -> PlanPreviewOut:
        settings = get_settings()
        question = payload.question
        period = planner.extract_period(question)
        tag_key = planner.extract_tag_key(question)
        window = planner.extract_window(question)
        steps = planner.pin_steps(planner.heuristic_plan(question), period, question)
        configured = bool(settings.chat_api_key)
        provider = settings.llm_provider
        if configured:
            note = (
                "已配置 LLM：真实分析时 planner 会先尝试 LLM 规划（system/agent_system + "
                "tasks/plan），失败或输出不合法时回退下方的启发式计划。本预览不调用 LLM，"
                "仅展示确定性规则结果。"
            )
        else:
            note = "未配置对话 LLM Key：真实分析会直接使用下方启发式计划。"
        return PlanPreviewOut(
            question=question,
            extracted=ExtractedOut(period=period, tag_key=tag_key, window=window),
            heuristic_steps=[
                PlanStepOut(skill=step.skill, input=step.input, reason=step.reason)
                for step in steps
            ],
            reflect_candidates=[
                ReflectCandidateOut.model_validate(item)
                for item in planner.reflect_candidates(question)
            ],
            llm=PlanLlmOut(
                configured=configured,
                provider=provider,
                model=settings.chat_model,
                will_try=configured,
                note=note,
            ),
            notes=[
                "所有计划（含 LLM 规划）都会经过 pin_steps 钉死账期/标签键/窗口/维度，"
                "并剔除 recommendations。",
                "summarize_cost 命中时排序置首；tag_audit 与 allocate_cost 互斥；"
                "无任何命中时默认 summarize_cost。",
                (
                    f"reflect 最多 {MAX_REFLECT_ROUNDS} 轮、每轮最多 {planner.MAX_REFLECT_STEPS} "
                    "步；recommendations 只能由 reflect 依据真实工具产出追加。"
                ),
            ],
        )

    def recent_runs(self, limit: int = 10) -> InsightRunsOut:
        clamped = max(1, min(int(limit), 50))
        records = list(self._runs.recent(clamped))
        return InsightRunsOut(items=[_run_out(record) for record in records])


__all__ = ["InsightsService", "RagTracePort", "RunHistoryPort"]
