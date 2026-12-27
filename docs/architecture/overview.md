# 系统架构

> 状态：与当前代码一致（2026-12）· 关联：[specs/](../specs/) · [ADR](adr/) · [验收记录](../acceptance.md)

## 1. 定位与边界

系统面向「用阿里云账单数据回答成本问题」的单一场景：**只读**账单与资源（标签修复默认只改本地快照，显式 `apply_cloud=true` 才写云上标签），输出可追溯的成本结论与优化建议。

- 数据来源：阿里云 BSS OpenAPI（账单）+ 资源 OpenAPI，经 `scripts/sync_bills.py` 落入 SQLite；本地开发可用 `scripts/seed_demo_data.py` 生成可复现数据。
- 事实来源：金额、占比、异常幅度只来自 Skills 的返回值；LLM 只负责规划与措辞，不生产数字。
- 知识来源：`data/raw/knowledge/*.md` → Milvus，用于方法论与最佳实践引用，不作为金额依据。
- 非目标：成本写入、资源生命周期变更、审批流、多租户计费、实时流式账单。

## 2. 技术栈与选型

| 层 | 技术 | 选型理由 |
| --- | --- | --- |
| 语言/运行时 | Python 3.12 + uv | 依赖锁定（`uv.lock`）与快速安装；镜像内 `uv sync --frozen` |
| API 框架 | FastAPI + Uvicorn + Pydantic v2 | 原生 SSE、OpenAPI 自文档、请求/响应模型即契约 |
| 架构 | DDD 六边形（Trigger → Application → Domain ← Infrastructure） | 领域纯函数可单测；存储/云网关可替换（见 §14） |
| 编排引擎 | AgentScope 2.x（`Agent` + `Toolkit/FunctionTool` + `ChatModelBase` + `MiddlewareBase` + `AgentState`），`agent/` 负责装配/规划/执行/记忆/报告 | 框架承载 ReAct 循环、工具协议与事件流；事实钉死、预算与确定性报告内建 |
| 结构化存储 | SQLite + SQLAlchemy 2.x（WAL + busy_timeout） | 单机零运维；轻量迁移由 `ensure_schema` 幂等完成 |
| 向量存储 | Milvus standalone（v2.6.9，pymilvus `<3.1`） | 本地 compose/K8s 均可跑；COSINE 检索 |
| Embedding / LLM | 对话：百炼 qwen-plus 或 DeepSeek 国内版 deepseek-chat（OpenAI 兼容，`LLM_PROVIDER` 切换）；Embedding 仅百炼 text-embedding-v3 | 缺 Key 时确定性 Hash 向量 + 启发式规划，可降级 |
| 前端 | 零构建：HTML + 原生 ES Modules + 手写 SVG（[ADR 0001](../adr/0001-zero-build-frontend.md)） | 无 Node 工具链；FastAPI 同源托管 |
| 部署 | Docker 非 root 镜像 / docker compose / Kubernetes（kustomize） | 单镜像即可跑，Milvus 可分离 |

## 3. 分层结构（DDD 六边形）

依赖规则：`Trigger → Application → Domain ← Infrastructure`。Domain 不依赖任何框架与 IO；Application 只依赖端口（Protocol）；Infrastructure 实现 Domain/Application 定义的端口；`composition/container.py` 作为组合根按调用组装。

```
┌──────────────────────────────────────────────────────────┐
│ 前端看板  frontend/ (HTML + CSS + ES Modules, 免构建)     │
│  总览 / 账单 / 成本中心 / 分账 / 资源标签 / Agent / 知识库 / 系统监控 │
└───────────────▲──────────────────────────────────────────┘
                │ 同源静态资源 + fetch(/api/v1) + SSE
┌───────────────┴──────────────────────────────────────────┐
│ Trigger 层  api/v1/* · skills/* · scripts/*               │
│  health / dashboard / bills / resources / tags /          │
│  knowledge / analysis / skills / jobs / monitoring        │
│  鉴权(X-API-Key) · CORS · 统一错误封装 · SSE                │
└───────────────▲──────────────────────────────────────────┘
                │ 经组合根装配，只调应用服务，
                │ 不直接拼 SQL、不触达 ORM
┌───────────────┴──────────────────────────────────────────┐
│ Application 层  13 个应用服务                              │
│  billing / sync / resource / resource_tag / resource_sync │
│  tag_allocation / tag_recompute / costcenter / dashboard /│
│  analysis / analysis_run / job / knowledge                │
│  依赖端口（Protocol）· 跨边界翻译 DomainError → AppError     │
└───────▲────────────────────────▲─────────────────────────┘
        │ 端口实现                │ 领域服务（纯函数）
┌───────┴────────────────┐  ┌────┴─────────────────────────┐
│ Infrastructure 层       │  │ Domain 层                     │
│  persistence/sqlite    │  │  billing（账单）               │
│  config（YAML 规则）    │  │  resource（资源/标签/窗口/闲置）│
│  gateway/aliyun        │  │  tagging（分账）               │
│  gateway/rag           │  │  costcenter（两级下钻）        │
│  integrations/llm      │  │  analysis（异常检测/建议）     │
│                        │  │  sync（同步端口）· shared(值对象)│
└─────────────────────────┘  └───────────────────────────────┘

Agent 运行时（agent/，由 analysis_run 应用服务驱动，基于 AgentScope 2.x）：
  agentscope.agent.Agent（ReAct 循环 + reply_stream）← Toolkit（9 个只读 Skill 的 FunctionTool）
  + FinOpsMiddleware（护栏） + PolicyChatModel / DashScopeChatModel / DeepSeekChatModel
  planner 规划 → executor 执行 → memory 记忆 → reporter 确定性组装
  Skills 注册表（9 个只读能力）为其工具清单
```

## 4. 代码目录地图

```text
src/finops/
├── main.py              FastAPI 应用装配：路由注册、鉴权/错误中间件、静态托管
├── api/v1/              Trigger：health / dashboard / bills / resources / tags /
│                        knowledge / analysis / skills / jobs / monitoring
├── skills/              Trigger：9 个只读 Skill（薄适配器，业务逻辑下沉）
│   ├── base.py          BaseSkill：name/description/input_schema/run
│   └── registry.py      注册表单例，自动生成 LLM 工具清单与 GET /skills
├── application/         用例编排（13 个 *_service.py），只依赖端口与 Domain
├── domain/              纯领域（无框架、无 IO）
│   ├── billing/         账单实体、端口、聚合服务
│   ├── resource/        资源模型、标签策略评估(tags)、新增窗口(windows)、闲置规则(idle)
│   ├── tagging/         分账归集模型与服务
│   ├── costcenter/      CostCenter → AppCode 两级下钻聚合
│   ├── analysis/        异常检测、建议生成（纯函数）
│   └── shared/          Money / Period / DateRange / 错误基类
├── infrastructure/      适配器
│   ├── persistence/sqlite/  各聚合的仓储实现（端口实现）
│   ├── config/          YAML 规则适配（idle_rules.yaml / tag_policy.yaml）
│   └── gateway/         aliyun（BSS/ECS 客户端）、rag（知识检索网关）
├── composition/container.py  组合根：适配器 → 应用服务（无状态工厂）
├── agent/               scope_runtime / runtime / planner / executor / memory / reporter（AgentScope 2.x）
├── rag/                 chunker / embedder / ingest / retriever / sag2 / pipeline
├── db/                  sqlite（models/session/migrations/repositories）· milvus（client）
├── integrations/        llm（OpenAI 兼容客户端）等外部系统 SDK 封装
├── schemas/             Pydantic 请求/响应契约（与 specs/003 对齐）
└── core/                config（pydantic-settings）/ errors / logging / prompts / security
```

其他顶层目录：`frontend/`（零构建看板）、`scripts/`（seed / sync / build_knowledge_base）、`deploy/k8s/`（kustomize 清单）、`specs/`（SDD 规范）、`prompts/`（版本化提示词）、`tests/`（unit / integration / e2e）。

## 5. 领域模型与数据模型

### 5.1 限界上下文

| 上下文 | 核心对象 | 关键行为 |
| --- | --- | --- |
| billing | 账单行、账期 | 汇总/趋势/Top-N 聚合，Decimal 全程 |
| resource | 资源快照、标签策略、新增窗口、闲置规则 | 标签健康评估、窗口判定、闲置识别 |
| tagging | 分账归集 | 按标签键归集，未打标单列 `__UNALLOCATED__` |
| costcenter | 成本中心两级视图 | CostCenter → AppCode → 产品聚合，当天/当月 |
| analysis | 异常点、建议 | 环比/占比异常检测，基于执行结果给建议 |
| shared | Money / Period / DateRange | 值对象与错误基类，全上下文复用 |

### 5.2 SQLite 表（完整字段见 [specs/002](../specs/002-data-model.md)）

| 表 | 用途 | 关键约束 |
| --- | --- | --- |
| `bills` | 账单明细（按天 × 实例 × 产品） | `UNIQUE(bill_date, product_code, instance_id)` 幂等 upsert |
| `resources` | 资源快照与标签 | `created_at` 只补不丢；`first_seen_at` 首次插入固定 |
| `tag_allocations` | 分账结果 | 可按账期全量重算（幂等） |
| `analysis_runs` | Agent 运行与事件流 | `events` JSON 增量追加，供 SSE 回放 |
| `sync_jobs` | 同步作业审计 | `success / partial / failed` + 错误摘要 |

- 金额统一 `NUMERIC(18,6)`，读写层 `Decimal`；时间 UTC ISO-8601。
- 「新增资源」判定：`COALESCE(created_at, first_seen_at)` 落在命名窗口（today / this_week / this_month / last_month，左闭右开）内。
- 旧库升级：`init_db()` 调 `migrations.ensure_schema`，幂等补列并以 `snapshot_at` 回填。

### 5.3 Milvus

Collection `finops_knowledge`：`id`(chunk sha1) / `vector`(dim=1024) / `text` / `source` / `doc_id` / `doc_title` / `title` / `chunk_index` / `url` / `category` / `product` / `phase` / `tags`(ARRAY) / `updated_at`；向量索引 `HNSW(M=16, efConstruction=200)`，`metric_type=COSINE`，标量字段 `doc_id/category/product/phase/updated_at/tags` 建 INVERTED 索引。可随时由 `data/raw/knowledge/` 与上传文档全量重建（切片幂等）；旧 schema 由 `needs_rebuild()` 检测并自动走 ingest 重建路径。

### 5.4 SAG2（可选检索引擎）

SAG2（`@zleap-ai/sag` CLI，BM25 + JEV 多跳）不替代 Milvus，而是可选补充：默认 `RAG_ENGINE=milvus`（向量 + BM25 + RRF）；`RAG_ENGINE=hybrid` 时加入 SAG2 作为第三路做三路 RRF，SAG2 不可用自动降级双路并在 trace 记录 `sag2.ok/error`；`RAG_ENGINE=sag2` 时仅走 SAG2（`fast` 本地 FTS5 无需 Jev，`deep` 需配置 JEV；元数据由 `loader.document_metadata` 补齐）。CLI 安装需 Node/npm，容器镜像默认未内置 SAG2，使用 `hybrid/sag2` 前需额外安装；详见 [specs/006](../../specs/006-rag-spec.md) §3。

## 6. 关键数据流

### 6.1 一次性分析（Agent 主链路）

```
POST /api/v1/analysis/runs {question}
  → 生成 run_id，落库 status=running，后台 asyncio 任务启动
  → planner: extract_period → LLM 规划（失败则启发式）→ pin_steps 订正事实参数
  → 事件 plan 落库
  → build_agent：agentscope.agent.Agent（Toolkit=9 个 FunctionTool + FinOpsMiddleware + AgentState）
  → reply_stream 驱动 ReAct：模型推理 → tool call → ToolResult → 回合间 reflect 补充（规则版，最多 2 轮）
  → 每步 executor.execute：参数校验 → 20s 超时 → 1 次重试 → 结构化 ToolResult；桥接为 tool 事件落库
  → RunMemory 记录结果、去重键、引用
  → reporter.compose 组装 Markdown（金额全部来自 memory）
  → delta 事件流式输出 → final / done
客户端：GET /analysis/runs/{id}/stream?after=N（断线可回放），或 GET /runs/{id} 全量回放
```

### 6.2 看板取数

```
GET /dashboard/overview?period=YYYY-MM
  → dashboard service 聚合 KPI（总成本/资源数/疑似闲置/未分配成本）
  → 趋势、Top 产品
GET /bills/{summary,trend,top-instances}、GET /tags/allocation、GET /resources/idle
```

### 6.3 标签查询与修复（资源标签页）

```
GET /resources/new?window=today|this_week|this_month|last_month&type=
  → windows 解析命名窗口（左闭右开）→ 仓储查 COALESCE(created_at, first_seen_at)
  → TagPolicy 评估：缺 5 个必打标签（AppCode/AppName/BU/CostCenter/Environment）或非法值
  → 返回逐资源健康状态 + 合规汇总 + 策略键序

POST /resources/sync（与 scripts/sync_bills.py --with-resources 共用 ResourceSyncService）
  → 多地域 ECS DescribeInstances（ALIBABA_CLOUD_REGIONS 优先，否则 DescribeRegions 自动发现）
  → 云上实际标签 upsert_many 落库 → 逐条与标签标准比对 → 汇总 compliant/missing/invalid
  → 登记 resource_sync 作业；失败 → 502 RESOURCE_SYNC_FAILED 且作业记 failed

POST /resources/tags/repair {resource_ids, set?, remove?, apply_cloud?}
  → 非空校验 + 逐项键/值校验（必打标签值不能为空，白名单非空时需命中）
  → apply_cloud=false（默认）：只更新本地 tags 快照
  → apply_cloud=true：先写云上（ECS TagResources/UntagResources），成功才落库；
    云侧失败 → 502 CLOUD_TAG_FAILED，本地不产生变更（见 specs/002 §3）
```

### 6.4 知识入库与检索

```
POST /knowledge/upload → pending → parsing → indexed/failed（失败落库 failure_reason 并回滚文件）
  → chunker（按 ## 切分，300–600 字/片、overlap 50、整表不切、头部拼“文档标题 > 章节标题”）
  → embedder（text-embedding-v3，缺 Key 用确定性 Hash 并标注 degraded=true）
  → Milvus collection finops_knowledge（HNSW/COSINE + 标量字段与索引）
POST /knowledge/search → retriever.search：BM25 + 向量各 Top20 → RRF(k=60) 融合 → Top N（含 doc_id/title/score）
  （可选 SAG2 第三路：RAG_ENGINE=hybrid 三路 RRF，SAG2 不可用自动降级双路；RAG_ENGINE=sag2 仅走 SAG2 CLI）
  → Top1 score < 0.55 或空命中 → hint=coverage_low（SAG2 命中的 Top1 不判低覆盖）
POST /knowledge/ask    → 检索 + 可选 LLM 生成（带 citations/doc_id，不编造引用）
POST /knowledge/rebuild → 异步任务 task_id；GET /knowledge/tasks/{id} 查进度
DELETE /knowledge/{doc_id} → 删除向量切片 + 磁盘文件 + 目录记录
Milvus 不可用 → 503 MILVUS_UNAVAILABLE / Skill 错误码，报告如实披露
```

## 7. Agent 运行时设计

| 组件 | 文件 | 职责 |
| --- | --- | --- |
| planner | `agent/planner.py` | 意图→步骤；LLM 规划失败落启发式；`extract_window` 提取命名窗口；`pin_steps` 用代码钉死账期/窗口/维度 |
| executor | `agent/executor.py` | 单步执行：参数校验、超时（20s）、1 次重试、`ToolResult` 归一化 |
| memory | `agent/memory.py` | 结果记忆、同参去重 `seen()`、引用收集 |
| reporter | `agent/reporter.py` | Markdown 组装；金额/占比只取 memory；失败写入「数据说明」 |
| runtime | `agent/runtime.py` | 驱动 plan → execute → reflect → report，产出事件流 |

行为约束（架构级）：

| 约束 | 实现位置 | 目的 |
| --- | --- | --- |
| 账期、查询区间、标签键、异常维度由代码覆盖 | `planner.pin_steps()` | 防止 LLM 幻觉年份/维度 |
| `recommendations` 不允许首轮规划 | `_EXECUTION_DEPENDENT_SKILLS` | 建议必须基于真实执行结果 |
| `tag_audit` 与 `allocate_cost` 互斥，窗口由 `pin_steps` 钉死 | `planner` 规则 | 标签查询不串入分账 |
| 同参去重 | `RunMemory.seen()` | 防止重复调用浪费预算 |
| 工具预算 8 次、反射 2 轮 | `DEFAULT_BUDGET` / `MAX_REFLECT_ROUNDS` | 成本与延迟上限 |
| 报告金额只取 Skill 输出 | `reporter.compose()` | 可追溯、可审计 |
| 失败不掩盖 | `warnings` + 「数据说明」 | 不编造结果 |

## 8. API 与 Skills 清单

API（前缀 `/api/v1`，完整契约见 [specs/003](../specs/003-api-contract.md)）：

```text
GET  /healthz（根路径，免鉴权）              GET  /health/deps
GET  /dashboard/overview?period=YYYY-MM
GET  /bills/summary|trend|top-instances
GET  /tags/allocation?period=&tag_key=      POST /tags/recompute
GET  /tags/cost-centers?period=&day=
GET  /resources  GET /resources/idle
GET  /resources/new?window=&type=           POST /resources/sync
POST /resources/tags/repair
GET  /monitoring/overview                   POST /monitoring/llm/ping
POST /knowledge/search|ask|reindex
GET  /skills                                GET  /jobs/{job_id}
POST /analysis/runs                         GET  /analysis/runs/{id}
GET  /analysis/runs/{id}/stream?after=N
```

9 个只读 Skill（文档见 [docs/skills/](../skills/README.md)）：

| 分组 | Skill | 说明 |
| --- | --- | --- |
| billing | `query_bill` / `summarize_cost` | 明细查询 / 账期汇总 |
| resource | `list_resources` / `idle_detection` / `tag_audit` | 资源清单 / 闲置识别 / 新增资源标签审计 |
| tag | `allocate_cost` | 按标签键分账 |
| analysis | `detect_anomaly` / `recommendations` | 异常检测 / 优化建议（必须基于执行结果） |
| knowledge | `search_best_practice` | RAG 最佳实践检索（带引用） |

## 9. 前端架构

- 零构建：`frontend/index.html` + `src/{api,components,pages,styles}`，原生 ES Modules，hash 路由（`#/`、`#/bills`、`#/cost-centers`、`#/allocation`、`#/resources`、`#/analysis`、`#/knowledge`、`#/monitoring`）。
- 同源托管：FastAPI 挂载静态文件，`fetch('/api/v1/...')`；`localStorage` 保存 API base 与 `X-API-Key`（右上角「设置」）。
- 流式：Agent 页用 `EventSource` 消费 SSE，支持断线续传（`after=N`）。
- 图表：手写 SVG（折线/柱状/环形），无第三方依赖；页面模块按路由懒加载。

## 10. 测试与质量门禁

```bash
make lint    # ruff check（全绿）；mypy 存在第三方 SDK stubs 历史告警
make test    # pytest：unit + integration（含 API 契约、SSE、降级路径）
```

- 分层：`tests/unit`（领域纯函数、planner、客户端解析）、`tests/integration`（TestClient + 临时 SQLite + seed 数据）、`tests/e2e`（预留）。
- 集成测试惯例：`conftest.seeded_client` 用固定 seed 数据；日期相关断言不得依赖运行日是星期几。
- 云调用测试必须清空 AK/SK 环境变量并 `get_settings.cache_clear()`，防止真实云调用。
- 验收矩阵与实测记录：[specs/008](../specs/008-acceptance.md)、[docs/acceptance.md](../acceptance.md)。

## 11. 可观测性与错误处理

- 错误统一：`{code, message, request_id}`；领域 `DomainError(code)` → 应用层翻译 `AppError(code, http_status)` → API 输出；Skill 边界翻译 `SkillError`。
- 关键错误码：`UNAUTHORIZED`(401)、`VALIDATION_ERROR`(422)、`INVALID_WINDOW` / `INVALID_TAG_VALUE` / `CLOUD_TAG_UNSUPPORTED`(422)、`NOT_FOUND`(404)、`MILVUS_UNAVAILABLE`(503，知识库检索/问答/上传/删除/重建不可用)、`CLOUD_TAG_FAILED`(502)、`RESOURCE_SYNC_FAILED`(502)。知识检索覆盖不足以响应字段 `hint=coverage_low` 表达（非错误码），前端提示「知识库覆盖不足，建议补充文档」。
- 健康检查：`/healthz`（存活，免鉴权）；`/health/deps`（sqlite / milvus / llm，需鉴权）。
- 运行监控：`core/observability.py` 在 LLM 调用（chat/embedding）与 Milvus 检索处埋点，记录次数、成功率、延迟（均值/P95）、Tokens（入/出）与最近 50 条明细（进程内存，重启清零）；LLM 用量按 (kind, provider, model) 与 (key_name, 掩码 Key) 双维度聚合，费用按 `config/llm_pricing.yaml`（元/千 tokens）估算，未定价模型 `cost=null`；`GET /api/v1/monitoring/overview` 输出 LLM（含掩码 Key、`usage` 消费统计）/Milvus 状态与指标，`POST /api/v1/monitoring/llm/ping` 主动发起最小对话验证 Key（耗少量 token）；前端「系统监控」页每 5 秒轮询展示按模型/API Key 消费表，Milvus 用短超时 TCP 探测避免阻塞。
- 审计：同步任务落 `sync_jobs`；分析运行落 `analysis_runs`（事件流可回放）；标签修复可选云上同步，失败不落库。

## 12. 部署拓扑

- 本地开发：uvicorn（宿主机）+ SQLite 文件 + `docker compose` 中的 Milvus。
- Docker 单机：`api` 容器（非 root uid 10001，`/data` 卷）+ `etcd/minio/milvus` 容器。
- Kubernetes（kind/minikube/docker-desktop）：`Deployment(finops-api)` 单副本 + `PVC(finops-data)`（RWO）+ `Service`，Milvus 由 Helm 或 standalone 清单安装。
- ECS 公网：单台 ECS 上 Docker（`finops-net`）运行 `finops-api`、`milvus/minio/etcd` 与 `attu`，Nginx 按子域名 HTTPS 反代：`https://ai.wuluyang.top/`（FinOps 看板与 SSE）、`https://ai.wuluyang.top/milvus/`（Milvus 只读 WebUI）、`https://attu.wuluyang.top/`（Attu v3.0.0 中文管理台）；详见 [docs/deploy/ecs.md](../deploy/ecs.md)。
- 环境变量矩阵、数据初始化与排障见 [docs/deploy/README.md](../deploy/README.md)。

## 13. 关键设计决策

| 决策 | 记录 |
| --- | --- |
| 前端零构建（HTML + ES Modules + 手写 SVG） | [ADR 0001](../adr/0001-zero-build-frontend.md) |
| LLM 只规划不产数：账期/窗口/维度由代码钉死 | [ADR 0002](../adr/0002-llm-fact-pinning.md) |
| SQLite 单写者：单副本 + RWO 卷，扩展前换 PostgreSQL | [docs/deploy/kubernetes.md](../deploy/kubernetes.md) §2 |
| 标签修复默认本地、显式 `apply_cloud` 才写云 | [specs/002 §3](../specs/002-data-model.md) |

## 14. 可扩展点

- 新增 Skill：实现 `BaseSkill` + 注册 + 文档 + 单测，注册表自动进入 LLM 工具清单；Skill 为薄适配器，业务逻辑在 Application/Domain。
- 换存储：SQLite → PostgreSQL 只需新增 `infrastructure/persistence/postgres/*` 适配器并调整容器工厂（应用层只依赖端口）；换向量库替换 `infrastructure/gateway/rag/*` 网关实现。
- 换模型：`integrations/llm/client.py` 保持 OpenAI 兼容协议，改 base_url/model 即可。
- 新增看板页：`frontend/src/pages/*.js` + `main.js` 路由 + `index.html` 导航，三处同步。

## 15. 已知限制

- SQLite 单写者，水平扩展需先换 PostgreSQL；K8s 固定单副本 + Recreate。
- Milvus 不可用时检索返回 `MILVUS_UNAVAILABLE`，Agent 报告如实披露而非编造引用；hybrid 模式下 SAG2 不可用自动降级为双路并在 trace 记录 `sag2.ok=false/error`。
- 真实 ECS 资源同步需 RAM 授予 `ecs:DescribeRegions` 与 `ecs:DescribeInstances`（多地域自动发现，全失败才报错）；标签写云需 `ecs:TagResources` / `ecs:UntagResources` 权限。
- 未验证项（Helm 装 Milvus、kind/minikube、云上托管 K8s）见 [docs/acceptance.md](../acceptance.md) §9。
