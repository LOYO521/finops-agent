# FinOps Agent

阿里云 FinOps 智能成本分析系统 —— 账单 / 资源 / 标签分账 / RAG 知识库 / 知识图谱 / Agent 编排 / 评测。

> 在线地址：<https://ai.wuluyang.top>

## 这是什么

一个围绕「云成本治理」场景的 AI Agent 系统。它把散落在账单报表、资源清单、标签体系里的成本数据，
组织成可查询、可归因、可解释的图谱与知识库，并通过 **9 个只读 Skill** 让 Agent 自主编排回答。

设计上把「**金额必须可追溯**」作为第一约束（见 ADR 0002）：LLM 负责理解意图与组织表达，
**所有数字都来自确定性查询/图谱检索，不让模型自己编**。

## 功能总览

| 模块 | 能力 |
|---|---|
| 账单分析 | 月度汇总、趋势、Top 实例、按产品聚合、异常检测 |
| 资源治理 | 资源清单、闲置识别、新购资源、标签合规审计、标签修复 |
| 标签分账 | 按成本中心分摊、标签重算、分摊明细下钻 |
| RAG 知识库 | 28 篇文档入库（阿里云官方文档 + FinOps 手册），混合检索 |
| 知识图谱 | 6 类节点 + 4 段归属链（成本中心→应用→标签→资源→账单），Neo4j |
| 评测体系 | 15 题评测集（10 文档 + 5 图谱），命中率环回可复现 |
| Agent 编排 | AgentScope ReAct，9 个 Skill 注册，分析任务异步运行 + SSE 流式 |

## 架构

DDD 六边形架构，依赖方向严格向内：`api → application → domain ← infrastructure`。

```
src/finops/
├── api/v1/            # FastAPI 路由层（bills/resources/tags/knowledge/graph/analysis/...）
├── application/       # 应用服务：编排用例，不碰 SQL
├── domain/            # 领域模型 + 端口（ports，纯 Python，无外部依赖）
│   ├── billing/       #   账单模型、金额运算（Decimal）、账期
│   ├── resource/      #   资源、闲置判定、标签策略
│   ├── costcenter/    #   成本中心分摊规则
│   ├── tagging/       #   标签分账模型
│   └── graph/         #   图谱端口（Cypher 走白名单模板）
├── infrastructure/    # 适配器：SQLite repo / 阿里云客户端 / Neo4j gateway
├── rag/               # 检索链路：loader → chunker → embedder → retriever → graph_retriever
├── skills/            # 9 个只读 Skill（billing / resource / tag / analysis / knowledge）
├── agent/             # AgentScope ReAct runtime / planner / executor / reporter
├── db/                # SQLite（SQLAlchemy）+ Milvus 客户端
└── schemas/           # Pydantic 出入参
```

**关键约束**

- **金额用 Decimal**，不用 float；所有聚合走确定性 SQL/图谱。
- **图谱查询白名单**：Cypher 只允许 `TEMPLATES` 里的预置模板，不允许拼接用户输入。
- **前端零构建**：原生 ES Modules + 手写 SVG，无 Node 运行时、无打包步骤，可独立降级。
- **端口抽象**：Neo4j 不可用时图谱路自动降级（`graph.degraded=true`），不影响主链路。

## 技术栈

| 层 | 选型 |
|---|---|
| 语言 | Python 3.11+（uv 管理依赖） |
| Web | FastAPI + uvicorn |
| Agent | AgentScope 2.x（Agent / Toolkit / FunctionTool / Middleware / AgentState，ReAct） |
| LLM | 阿里云百炼 DashScope `qwen-plus`，或 DeepSeek `deepseek-chat` |
| 向量库 | Milvus（`text-embedding-v3`，1024 维，COSINE） |
| 图数据库 | Neo4j 5.26 Community（heap 256m / pagecache 256m） |
| 关系库 | SQLite + SQLAlchemy 2.0 |
| 前端 | 原生 ES Modules + 手写 SVG（零构建） |
| 部署 | Docker Compose（etcd / minio / milvus / api / neo4j） |
| 质量 | ruff + pytest + mypy，评测集可重复执行 |

## 检索链路（RAG）

**三路召回 + RRF 融合**

```
query
  ├─→ 向量检索（Milvus, COSINE, text-embedding-v3 1024d）
  ├─→ BM25（关键词精确匹配，补向量对型号/ID 的短板）
  └─→ 图谱检索（GraphRetriever：实体识别 → 白名单 Cypher → 归属链事实句）
        └─→ RRF 融合 → top-k
```

图谱路的意图正则覆盖三类问法：**资源归属链**、**未打标资源**（`UNTAGGED_RE`）、
**标签键值匹配**（`TAG_KV_RE`，支持 `=` / `是` / `为`）。

## 评测体系

`eval/run_eval.py` —— 15 题评测集，`top_k=5` 判定命中。

| 组 | 题数 | 说明 |
|---|---|---|
| D1-D10 文档题 | 10 | 命中 expected_sources 任一即算命中 |
| G1-G5 图谱题 | 5 | 需图谱 hit 进入 top-k，或命中 expect_fact |

**A/B 对照（同一评测集，仅切换 `NEO4J_URI`）**

| 配置 | 总分 | 文档题 | 图谱题 |
|---|---|---|---|
| 纯向量+BM25（`NEO4J_URI=""`） | **10/15 (66.7%)** | 10/10 | 0/5 |
| 加图谱路（三路 RRF） | **14/15 (93.3%)** | 9/10 | 5/5 |

> 剩余 1 题（D9「ECS 成本优化有哪些常见做法」）是真实 bad case：预期文档 `ecs-cost-optimization-faqs.md`
> 未被召回，已记录待优化（候选方案：contextual chunk）。

## 快速开始

```bash
# 1. 配置环境变量
cp .env.example .env
# 编辑 .env：填入阿里云 AK/SK、DashScope Key、API_KEY、Neo4j 密码

# 2. 启动依赖（etcd/minio/milvus/neo4j）
docker compose up -d etcd minio milvus neo4j

# 3. 构建并启动 API
docker compose build api
docker compose up -d --no-deps --force-recreate api

# 4. 初始化数据
docker compose exec api python scripts/seed_demo_data.py     # 演示数据
docker compose exec api python scripts/build_knowledge_base.py  # 知识库入库
docker compose exec api python scripts/build_graph.py         # 图谱导入
```

访问 `http://127.0.0.1:8010/` 看板，`/docs` 看 API 文档。

**运行评测**

```bash
docker compose exec api python eval/run_eval.py
```

## 项目结构（顶层）

```
├── src/finops/      # 主代码（见上）
├── frontend/        # 零构建看板（index.html + src/{pages,components,styles}）
├── scripts/         # 数据初始化：seed_demo_data / build_knowledge_base / build_graph
├── eval/            # 评测集与执行脚本
├── prompts/         # system / rag / tasks 提示词模板
├── config/          # YAML 策略（闲置规则、标签策略）
└── docker-compose.yml
```

## 已知限制

- **D9 bad case** 未解决（成本优化类综合性问法召回不足）。
- 图谱实体识别依赖正则，覆盖面有限；泛化问法（「哪些资源浪费钱」）尚未接入图谱路。
- 知识库文档以阿里云 ECS/FinOps 为主，跨云（AWS/Azure）未覆盖。
- 评测集仅 15 题，样本量小，指标只用于回归对照不做绝对结论。

## 部署

Docker Compose 单机部署，服务绑定 `127.0.0.1`，外层由 Nginx 反代 + HTTPS。
完整部署步骤（含踩坑记录）见项目文档。
