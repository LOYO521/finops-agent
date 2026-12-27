# finops-agent

阿里云 FinOps 智能成本分析系统 —— 账单查询、云资源盘点、标签分账、成本异常诊断、RAG 最佳实践检索、Agent 编排分析与可视化看板。

- **只读**：只查账单与资源，不改动云上任何资源。
- **可追溯**：报告中的每个金额都来自一次真实的 Skill 调用（`evidence` 可回放）。
- **可降级**：无 LLM Key 走启发式规划；Milvus 不可用时如实标注，不编造引用。

## 技术栈

| 层 | 技术 |
| --- | --- |
| 架构 | DDD 六边形：Trigger → Application → Domain ← Infrastructure，`composition/container.py` 无状态工厂组装 |
| API | FastAPI + Uvicorn + Pydantic v2 |
| Agent | AgentScope 2.x（Agent / Toolkit / FunctionTool / ChatModelBase / Middleware / AgentState）驱动 ReAct 编排，SSE 输出与落库回放 |
| LLM | 百炼 DashScope（qwen-plus）或 DeepSeek 国内版（deepseek-chat），OpenAI 兼容，`LLM_PROVIDER` 切换 |
| Skills | 9 个只读能力（billing / resource / tag / analysis / knowledge），注册表自动生成 LLM 工具清单 |
| RAG | 多格式知识（Markdown/TXT/PDF/Word）切片 → Embedding（百炼 text-embedding-v3，缺 Key 用确定性 Hash）→ Milvus COSINE 检索（向量 + BM25 + RRF 混合检索）；可选接入 SAG2（`@zleap-ai/sag`，BM25 + JEV 多跳）作为第三路或独立引擎；网页上传增量入库，命中带引用出处链接 |
| 结构化存储 | SQLite（SQLAlchemy 2.x，WAL + busy_timeout） |
| 向量存储 | Milvus standalone（compose 实测 v2.6.9；pymilvus <3.1）；可视化：Milvus WebUI 只读面板 + Attu v3.0.0 中文管理台 |
| 前端 | 零构建：HTML + CSS + 原生 ES Modules + 手写 SVG 图表（见 [ADR 0005](docs/adr/0005-zero-build-frontend.md)） |
| 部署 | Docker（非 root 单镜像）/ docker compose / Kubernetes（kustomize + Milvus standalone，生产可换 Helm）/ ECS 公网 Nginx + HTTPS |

## 工程分层（DDD 六边形）

依赖方向 `Trigger → Application → Domain ← Infrastructure`：Domain 不依赖任何框架与 IO；Application 只依赖端口（Protocol）；Infrastructure 提供适配器；`composition/container.py` 按调用组装（无状态工厂，测试可换库）。

| 层 | 位置 | 职责 |
| --- | --- | --- |
| Trigger | `api/v1/`、`skills/`、`scripts/` | HTTP / Skill / CLI 入口：鉴权、参数校验、统一错误封装、SSE |
| Application | `application/` | 用例编排（13 个应用服务），跨边界翻译 `DomainError → AppError` |
| Domain | `domain/` | 纯领域：5 个限界上下文 + `shared` 值对象（Money/Period/DateRange/Share）与端口定义 |
| Infrastructure | `infrastructure/` | 适配器：SQLite 仓储、YAML 规则、阿里云网关、RAG 网关 |
| Composition | `composition/container.py` | 组合根：适配器 → 应用服务的无状态工厂 |

- 领域上下文：`billing`（账单）、`resource`（资源/闲置检测）、`tagging`（分账）、`costcenter`（两级下钻）、`analysis`（异常检测/建议）、`shared`（Money/Period/错误）
- 应用服务：`billing / sync / resource / resource_tag / resource_sync / tag_allocation / tag_recompute / costcenter / dashboard / analysis / analysis_run / job / knowledge`
- 错误流：领域抛 `DomainError(code,message)` → 应用层翻译 `AppError(code,message,http_status)` → API 统一输出 `{code,message,request_id}`；Skill 边界翻译 `SkillError`（错误码与文案保持对外兼容）
- Agent 编排引擎位于 `agent/`（scope_runtime/runtime/planner/executor/memory/reporter），基于 AgentScope 2.x，由 `analysis_run` 应用服务驱动并落库回放

## 快速开始（本地）

```bash
cp .env.example .env          # 可选：填 AK/SK 与 DASHSCOPE_API_KEY
make install                  # uv sync --all-extras
make seed                     # 生成 90 天可复现演示账单 + 资源
make up                       # 仅启动 Milvus 依赖（RAG 需要；不启动可跳过）
make index                    # 构建知识库（需 Milvus）
make dev                      # http://127.0.0.1:8000
```

打开 <http://127.0.0.1:8000/>，右上角「设置」填入 `API_KEY`（默认 `change-me`）后即可取数。
接口文档：<http://127.0.0.1:8000/docs>。

### 检索引擎选择（Milvus vs SAG2）

项目默认已满足**混合检索**：Milvus 向量召回 + 纯 Python BM25 关键词召回，各取 Top20 后按 RRF(k=60) 融合。SAG2 是 BM25 + JEV 多跳检索（不使用向量库），不替代 Milvus，而是可选补充：

| `RAG_ENGINE` | 行为 | 适用场景 |
| --- | --- | --- |
| `milvus`（默认） | 向量 + BM25 双路 RRF | 常规部署，依赖 Milvus；云端 ECS/容器推荐 |
| `hybrid` | 双路 + SAG2 第三路 RRF | 希望增加多跳/关键词扩展召回；SAG2 不可用时自动降级双路 |
| `sag2` | 仅 SAG2 CLI（`fast` 本地 FTS5 / `deep` 需 JEV） | 无 Milvus/Embedding 的轻量场景 |

```bash
# 可选：安装 SAG2 CLI（需 Node/npm；官方源才包含 1.0.3+）
npm install -g --registry=https://registry.npmjs.org @zleap-ai/sag@1.0.3
# .env 中按需设置：RAG_ENGINE=hybrid（或 sag2）、SAG2_MODE=fast（默认，无需 Jev）
```

去重说明：`sag add <KNOWLEDGE_DIR>` 会生成 `.sagignore`；`deep` 模式需先按 SAG2 提示配置 JEV 模型。容器镜像默认未内置 Node/SAG2，使用 `hybrid/sag2` 前需自行安装。

## 接入真实阿里云数据

用只读 RAM 子账号的 AK/SK（或本机 aliyun CLI 的 default profile）同步真实账单与资源：

```bash
# .env 中配置 ALIBABA_CLOUD_ACCESS_KEY_ID / ALIBABA_CLOUD_ACCESS_KEY_SECRET
make sync                                          # 上一自然月账单 + 云上 ECS 资源（自动发现地域）
uv run python scripts/sync_bills.py --period 2026-11 --with-resources
```

- 账单走 BSS `DescribeInstanceBill`（按 日期+产品+实例 聚合，Tag 解析进分账）；金额全程 Decimal，与 CLI 结果做过交叉核对。
- 资源走 ECS `DescribeRegions` 自动发现地域 + 并发 `DescribeInstances`（可用 `ALIBABA_CLOUD_REGIONS=cn-hangzhou,cn-chengdu` 限定范围）；拉取云上实际标签后按 `config/tag_policy.yaml` 的 5 个必打标签（AppCode / AppName / BU / CostCenter / Environment）逐条比对，结果落库并在资源页/接口展示。
- 也可在资源标签页点击「同步云上资源」或调用 `POST /api/v1/resources/sync` 完成同样的同步与比对；若 RAM 未授权会记录失败任务并如实报错，不会伪造资源。
- 同步结果写入 `SQLITE_PATH` 指向的库；本机真实库为 `data/sqlite/real.db`，`make seed` 的演示库为 `data/sqlite/finops.db`。

## 容器化

```bash
docker compose up -d --build                       # api + etcd + minio + milvus
docker compose exec api python scripts/seed_demo_data.py
docker compose exec api python scripts/build_knowledge_base.py
```

宿主机 8000 被占用时：`API_HOST_PORT=18000 docker compose up -d`（PowerShell：`$env:API_HOST_PORT=18000`）。导入真实库的方法与注意事项见 [`docs/deploy/docker.md`](docs/deploy/docker.md)。

Kubernetes（docker-desktop / kind / minikube）：见 [`deploy/k8s/README.md`](deploy/k8s/README.md) 与 [`docs/deploy/kubernetes.md`](docs/deploy/kubernetes.md)。

ECS 公网部署（Nginx + HTTPS）：见 [`docs/deploy/ecs.md`](docs/deploy/ecs.md)。已上线入口：

- FinOps 看板：<https://ai.wuluyang.top/>
- Milvus 内置只读 WebUI：<https://ai.wuluyang.top/milvus/>
- Attu 中文可视化管理台（v3.0.0，首次访问需创建管理员）：<https://attu.wuluyang.top/>

## 看板页面

| 路由 | 内容 |
| --- | --- |
| `#/` | 总览：4 个 KPI、成本趋势、Top 产品、疑似闲置 |
| `#/bills` | 账单：账期汇总、趋势、Top 实例 |
| `#/cost-centers` | 成本中心：CostCenter → AppCode → 产品，当天/当月消费 |
| `#/allocation` | 分账：按标签键归集、未分配成本、环形图、触发重算 |
| `#/resources` | 资源标签：5 个必打标签（AppCode / AppName / BU / CostCenter / Environment）比对、今天/本周/本月/上月新增资源、同步云上资源、批量修复 |
| `#/analysis` | Agent：发起分析、SSE 实时事件、Markdown 报告、证据与引用 |
| `#/knowledge` | 知识库：文档管理（上传 PDF/Word/Markdown/TXT、删除、出处链接）、语义检索、带出处引用问答、Skills 清单、重建索引 |
| `#/monitoring` | 系统监控：LLM / Milvus 调用指标、按模型与按 API Key 的 Token 消费与估算费用（Key 仅掩码）、连通性测试 |
| `#/insights` | 技术透视：Agent 阶段链路、AgentScope 组件落点、RAG 召回→重排→检索增强生成实验台、Skills 触发规则与规划预览、最近运行剖析、OpenAPI 与提示词清单 |

## 主要接口（前缀 `/api/v1`）

```text
GET  /dashboard/overview?period=YYYY-MM
GET  /bills/summary|trend|top-instances
GET  /tags/allocation?period=&tag_key=      POST /tags/recompute
GET  /tags/cost-centers?period=&day=         （CostCenter → AppCode → 产品，当天/当月）
GET  /resources/idle
GET  /resources/new?window=today|this_week|this_month|last_month&type=
POST /resources/sync                           （多地域同步 ECS，按 5 个必打标签比对云上实际标签）
POST /resources/tags/repair                    （批量 set/remove，可选同步云上）
GET  /monitoring/overview                      （LLM/Milvus 指标 + 按模型/API Key 的消费与费用估算）
POST /monitoring/llm/ping                      （LLM 连通性测试）
GET  /insights/overview                        （技术栈/阶段链路/触发规则/提示词/OpenAPI 元数据）
POST /insights/rag-trace                       （RAG 召回 → 重排 → 生成全链路追踪）
POST /insights/plan-preview                    （问题解析 + 启发式计划 + reflect 命中预览，不调 LLM）
GET  /insights/runs?limit=10                   （最近 Agent 运行的技术使用剖析）
POST /knowledge/search|ask|reindex
GET  /knowledge/documents               POST /knowledge/documents（multipart 上传并增量入库）
DELETE /knowledge/documents?source=     （删除文件与对应向量切片）
GET  /skills                                GET  /jobs/{job_id}
POST /analysis/runs                         GET  /analysis/runs/{id}
GET  /analysis/runs/{id}/stream?after=N     GET  /healthz（根路径）
```

除 `/healthz` 外均需 `X-API-Key`；错误统一返回 `{code,message,request_id}`。

## 目录速览

```text
specs/       SDD 规范（需求/数据模型/API 契约/Agent 设计/Skills/RAG/前端/验收）
prompts/     版本化提示词（system / tasks / rag）+ 加载器
src/finops/
  api/v1/        Trigger：HTTP 路由（health/dashboard/bills/resources/tags/knowledge/analysis/skills/jobs/monitoring/insights）
  skills/        Trigger：9 个只读 Skill（薄适配器，输入输出即 JSON Schema 契约）
  application/   用例编排（13 个应用服务）
  domain/        纯领域（billing/resource/tagging/costcenter/analysis/shared + enums + 端口）
  infrastructure/ 适配器（SQLite 仓储 / YAML 规则 / 阿里云网关 / RAG 网关）
  composition/   组合根 container（无状态工厂）
  agent/         Agent 编排引擎（planner/executor/memory/reporter）
  rag/           RAG 管道（chunk/embed/ingest/retriever/sag2/pipeline）
  db/            SQLite 模型/会话/仓储与 Milvus 客户端
  core/ schemas/ 配置/日志/提示词/安全 + Pydantic 契约
frontend/    零构建看板（index.html + src/{api,components,pages,styles}）
scripts/     seed_demo_data / sync_bills / build_knowledge_base
deploy/k8s/  Namespace/ConfigMap/Secret/PVC/Deployment/Service + Milvus Helm values
deploy/ecs/  ECS 公网 Nginx 站点模板（ai/attu/job/en/portal）+ career-ops 镜像模板
docs/        skills 文档、架构、部署、验收记录、ADR、代码地图
tests/       unit / integration / e2e
```

## 文档入口

- 产品说明（定位/功能全景/使用流程/边界）：[`docs/product.md`](docs/product.md)
- 技术架构（分层/数据模型/Agent/前端/测试）：[`docs/architecture/overview.md`](docs/architecture/overview.md)
- 部署总览（形态选择/环境变量/数据初始化/排障）：[`docs/deploy/README.md`](docs/deploy/README.md)
- 部署细则：[`docs/deploy/docker.md`](docs/deploy/docker.md)、[`docs/deploy/kubernetes.md`](docs/deploy/kubernetes.md)、[`docs/deploy/ecs.md`](docs/deploy/ecs.md)
- Skills 规范与 9 份文档：[`docs/skills/`](docs/skills/README.md)
- 验收记录（含未验证项）：[`docs/acceptance.md`](docs/acceptance.md)
- 关键决策：[ADR 0005 零构建前端](docs/adr/0005-zero-build-frontend.md)、[ADR 0006 LLM 事实钉死](docs/adr/0006-llm-fact-pinning.md)、[ADR 清单](docs/adr/README.md)

## SDD 工作流

> 先改规范，再改代码。

1. 在 `specs/` 中新增或修改对应规范（需求、契约、验收矩阵）；
2. 评审冻结后实现对应 Skill / Service / API，并与 spec 编号互相引用；
3. 测试逐条覆盖 `specs/008-acceptance.md`；本仓库实际执行结果记录在 `docs/acceptance.md`；
4. 关键决策沉淀到 `docs/adr/`。

## 配置

全部通过环境变量 / `.env` 注入，见 [`.env.example`](.env.example)：阿里云只读 AK/SK（`ALIBABA_CLOUD_REGIONS` 可选，留空自动发现地域）、LLM（`LLM_PROVIDER` = `dashscope` 百炼 / `deepseek` DeepSeek 国内版，对应 `DASHSCOPE_API_KEY` 或 `DEEPSEEK_API_KEY`）、`SQLITE_PATH`、`MILVUS_HOST/PORT/COLLECTION`、`KNOWLEDGE_DIR` / `KNOWLEDGE_UPLOAD_MAX_MB`（知识目录与上传上限，容器内默认 `/data/knowledge`）、`API_KEY`。

- 阿里云帮助文档导入：`uv run python scripts/import_aliyun_docs.py`（抓取 27 篇默认文档到 `<KNOWLEDGE_DIR>/aliyun/` 并增量入库，支持 `--fetch-only` / `--url` / `--list`）。

- 标签标准：`config/tag_policy.yaml`（5 个必打标签：AppCode / AppName / BU / CostCenter / Environment，只要求存在且非空）。
- LLM 费用估算单价：`config/llm_pricing.yaml`（元 / 千 tokens；未列入的模型只统计 Tokens 并标注「未定价」）。

## 质量门禁

```bash
make lint     # ruff check（全绿）；mypy 仍有历史遗留告警（第三方 SDK 缺 stubs 等）
make test     # pytest（当前 264 passed）
```

## 已知边界

- SQLite 单写者：K8s 单副本 + RWO 卷；水平扩展需先换 PostgreSQL。
- 向量检索依赖 Milvus；不可用时接口返回 `MILVUS_UNAVAILABLE`，Agent 报告会明确披露。
- 本机验证状态：Docker/compose 全栈、Milvus、RAG 端到端、K8s（docker-desktop）均已实测通过；未验证项为 Helm 装 Milvus、kind/minikube/云上集群，详见 [`docs/acceptance.md`](docs/acceptance.md)。
- 真实账单依赖 `ALIBABA_CLOUD_ACCESS_KEY_*`（或本机 aliyun CLI 凭证）；未配置时使用 `make seed` 的演示数据。资源同步需 RAM 授予 `ecs:DescribeRegions` 与 `ecs:DescribeInstances`（多地域自动发现）。
- 系统监控的 LLM 用量与费用为进程内存统计（服务重启清零），费用按 `config/llm_pricing.yaml` 估算，实际扣费以云厂商账单为准；API Key 仅展示掩码（前 7 后 4），不输出明文。
