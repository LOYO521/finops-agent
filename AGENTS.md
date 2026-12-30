# AGENTS.md · finops-agent 项目上下文

本文件面向参与本仓库开发的所有 AI 助手与开发者，固化项目结构、技术栈、架构约束与编码规范。开始任何改动前请先读完本文件；细节文档见文末索引。

- **项目定位**：阿里云 FinOps 智能成本分析系统 —— 账单查询、云资源盘点、标签分账、成本异常诊断、RAG 最佳实践检索、Agent 编排分析与可视化看板。
- **三条原则**：**只读**（默认不改云上资源，仅显式 `apply_cloud` 才写云）、**可追溯**（报告中的每个金额都来自一次真实 Skill 调用，`evidence` 可回放）、**可降级**（无 LLM Key 走启发式规划；Milvus 不可用时如实披露，不编造引用）。
- **本机约定**：中文交流；直接改源码部署验证，不反复追问细节；**绝不输出 `.env` 中 KEY/SECRET 明文**；本目录是 git 仓库，`main` 分支：`origin` 同时推 GitHub（`github.com/LOYO521/finops-agent`）与 Gitee（`gitee.com:topyy/finops-agent`）——**每次提交 `git push origin main` 即双推**（见 §5.1），提交前确认不包含 `.env` / 数据库文件。

---

## 1. 技术栈

| 层 | 技术 |
| --- | --- |
| 语言/包管理 | Python `>=3.11`（本机 3.12）+ `uv`（`uv.lock` 锁定） |
| 架构 | DDD 六边形：`Trigger → Application → Domain ← Infrastructure`，`composition/container.py` 无状态工厂组装 |
| API | FastAPI + Uvicorn + Pydantic v2 + pydantic-settings |
| Agent | AgentScope 2.x（`Agent` / `Toolkit` / `FunctionTool` / `ChatModelBase` / `Middleware` / `AgentState`）驱动 `agent/`（scope_runtime / runtime / planner / executor / memory / reporter），SSE 输出与落库回放 |
| LLM | 百炼 DashScope（默认 `qwen-plus`）或 DeepSeek 国内版（`deepseek-chat`，OpenAI 兼容），`LLM_PROVIDER=dashscope|deepseek` 切换 |
| Embedding/RAG | 百炼 `text-embedding-v3`（1024 维，缺 Key 降级为确定性 Hash 向量）→ Milvus COSINE 检索（向量 + 纯 Python BM25 + RRF 混合检索）；可选 SAG2（`@zleap-ai/sag` CLI）作第三路或独立引擎，`RAG_ENGINE=milvus|hybrid|sag2` 切换 |
| Skill | 9 个只读能力（billing / resource / tag / analysis / knowledge），`skills/registry.py` 自动生成 LLM 工具清单 |
| 结构化存储 | SQLite（SQLAlchemy 2.x，WAL + `busy_timeout=5000` + `foreign_keys=ON`） |
| 向量存储 | Milvus standalone v2.6.9；**`pymilvus>=2.4,<3.1`**（3.1 起移除 ORM API，升级前需先迁移 `MilvusClient`） |
| 阿里云 SDK | `alibabacloud-bssopenapi20171214`（账单）、`alibabacloud-ecs20140526`（资源/标签）、`alibabacloud-tea-openapi` |
| 前端 | **零构建**：`frontend/index.html` + 原生 ES Modules + CSS + 手写 SVG 图表（ADR 0005） |
| 部署 | Dockerfile（非 root uid 10001，python:3.12-slim + uv）/ docker compose / K8s kustomize |
| 质量门禁 | pytest（asyncio_mode=auto，cov）、ruff（line-length 100）、mypy（strict_optional） |

---

## 2. 目录结构

```text
g:\finops-agent\
├── src\finops\
│   ├── main.py                # create_app()：NoCacheStaticFiles、lifespan(init_db/recover_stale_runs)、CORS、/healthz、挂载前端
│   ├── api\v1\                # Trigger：HTTP 路由（health/bills/resources/tags/knowledge/analysis/dashboard/skills/jobs/monitoring）
│   │   └── __init__.py        # api_router 统一挂载 /api/v1 并在模块元组中逐个注册（自动加 require_api_key）
│   ├── skills\                # Trigger：9 个只读 Skill（薄适配器，输入输出即 JSON Schema 契约）
│   │   ├── base.py            # BaseSkill（ClassVar name/description/input_model/output_model + run() + describe()）、SkillError
│   │   ├── registry.py        # 注册表 → 自动生成 LLM 工具描述
│   │   ├── billing\           # query_bill / summarize_cost
│   │   ├── resource\          # list_resources / idle_detection / tag_audit
│   │   ├── tag\               # allocate_cost
│   │   ├── analysis\          # detect_anomaly / recommendations
│   │   └── knowledge\         # search_best_practice
│   ├── application\           # 用例编排（13 个应用服务，common.py 放公共错误翻译）
│   ├── domain\                # 纯领域：无框架无 IO
│   │   ├── billing\           # model.py / ports.py / services.py
│   │   ├── resource\          # model.py / ports.py / idle.py / tags.py / windows.py
│   │   ├── tagging\           # 分账 model / ports / services
│   │   ├── costcenter\        # 两级下钻 model / services
│   │   ├── analysis\          # 异常检测/建议 model / services
│   │   ├── sync\              # 同步端口 ports.py
│   │   ├── shared\            # money.py / period.py / errors.py（DomainError）
│   │   └── enums.py
│   ├── infrastructure\        # 适配器
│   │   ├── persistence\sqlite\ # 端口实现：billing / resource / run / job / tag_allocation repository + scope.py
│   │   ├── gateway\aliyun\client.py   # 阿里云 BSS/ECS 网关（DescribeInstanceBill / DescribeInstances / TagResources）
│   │   ├── gateway\rag\knowledge_gateway.py
│   │   └── config\            # YAML 规则适配：yaml_idle_rules.py / yaml_tag_policy.py
│   ├── composition\container.py # 组合根：13 个应用服务的无状态工厂（不缓存实例）
│   ├── agent\                 # scope_runtime / runtime / planner / executor / memory / reporter / schemas（AgentScope 2.x）
│   ├── rag\                   # chunker / embedder / ingest / retriever / sag2 / pipeline
│   ├── db\sqlite\             # models.py、session.py、migrations.py、repositories\{bills,resources,jobs,runs}_repo.py（底层 SQL）
│   ├── db\milvus\client.py    # Milvus 连接与 collection 管理
│   ├── integrations\llm\client.py  # LLM/Embedding HTTP 客户端（OpenAI 兼容）
│   ├── integrations\aliyun\   # 仅 __init__.py 预留目录；实际云网关在 infrastructure/gateway/aliyun
│   ├── core\                  # config / errors / logging / observability / llm_pricing / prompts / security
│   └── schemas\               # Pydantic 对外契约（bills/resources/tags/costcenter/dashboard/analysis/knowledge/skills/common）
├── frontend\
│   ├── index.html             # 侧边栏导航（data-route）+ 顶栏设置 + #view 容器
│   └── src\
│       ├── main.js            # hash 路由 ROUTES、navigate()、健康轮询、localStorage 设置
│       ├── api\client.js      # api()/fetchHealth/fetchMonitoring/pingLlm/streamRun(SSE over fetch)/pollJob + 格式化函数
│       ├── components\        # dom.js(el) / kpi.js / table.js / chart.js(SVG) / markdown.js / state.js
│       ├── pages\             # overview / bills / costcenters / resources / allocation / analysis / knowledge / insights / monitoring
│       └── styles\global.css
├── config\                    # idle_rules.yaml、tag_policy.yaml（5 必打标签）、llm_pricing.yaml（元/千 tokens）
├── prompts\                   # system\（agent_system/guardrails）、tasks\（plan/reflect/final_report）、rag\（answer_grounded/query_rewrite）
├── scripts\                   # seed_demo_data.py / sync_bills.py / build_knowledge_base.py
├── specs\                     # SDD 规范 000-overview ~ 008-acceptance
├── docs\                      # product.md、architecture/overview.md、deploy\*、skills\*、acceptance.md、adr\*、code-map\*
├── deploy\k8s\                # 00-namespace ~ 50-milvus-values + kustomization.yaml
├── deploy\ecs\                # 公网 ECS 的 Nginx 站点模板（ai/attu/job/en/portal）+ career-ops 镜像模板
├── tests\                     # conftest.py、factories.py、unit\、integration\、e2e\
├── data\                      # sqlite\{finops.db 演示, real.db 真实}、raw\knowledge\、milvus\、exports\
├── docker-compose.yml         # etcd + minio + milvus(v2.6.9) + api
├── Dockerfile / Makefile / pyproject.toml / .env.example / .env（本机，勿泄露）
```

---

## 3. 架构硬约束

### 3.1 依赖方向与分层职责

- `Trigger(api/v1, skills, scripts) → Application(application/) → Domain(domain/) ← Infrastructure(infrastructure/)`。
- **Domain** 不导入 FastAPI / SQLAlchemy / Pydantic / milvus 等框架与 IO；只含实体、值对象、领域服务与端口 `Protocol`（`ports.py`）。
- **Application** 只依赖 Domain 端口（Protocol），不直接 import ORM 模型或 SQLAlchemy；负责把 `DomainError(code, message)` 翻译成 `AppError(code, message, http_status)`。
- **Infrastructure** 实现端口：`infrastructure/persistence/sqlite/*_repository.py` 是端口适配器；真正写 SQL 的在 `db/sqlite/repositories/*_repo.py`；`infrastructure/gateway/` 封装外部服务。
- **Trigger** 薄适配器：鉴权、参数校验、统一错误封装、SSE；不写业务规则。Skill 边界翻译为 `SkillError(code, message)`。
- **API 路由**：新增路由文件后必须在 `api/v1/__init__.py` 的模块元组里注册（统一挂 `/api/v1` 并自动加 `X-API-Key` 依赖）；除 `/healthz` 外全部要鉴权。
- **组合根**：`composition/container.py` 的工厂函数**不缓存实例**；新增应用服务在这里加工厂函数并加入 `__all__`。
- **配置**：`core/config.py` 的 `get_settings()` 带 `@lru_cache`；测试改环境变量后必须 `get_settings.cache_clear()` + `db_session.reset_state()`。

### 3.2 错误流与错误码

- 统一错误响应 `{code, message, request_id}`；`request_id` 由中间件/处理器注入。
- 错误码：`UNAUTHORIZED`(401)、`VALIDATION_ERROR` / `INVALID_WINDOW` / `INVALID_TAG_VALUE` / `INVALID_RANGE` / `INVALID_ORDER` / `CLOUD_TAG_UNSUPPORTED`(422)、`NOT_FOUND`(404)、`BILL_NOT_SYNCED`(409，账单未同步，helper `application/common.py:not_synced_409`)、`MILVUS_UNAVAILABLE`(503)、`CLOUD_TAG_FAILED` / `RESOURCE_SYNC_FAILED`(502)、`INTERNAL_ERROR`(500)；校验失败由 `RequestValidationError` 处理器统一转 422 `VALIDATION_ERROR`。
- 错误文案保持中文、对外兼容，修改错误码前先查 `docs/architecture/overview.md` §11 与验收测试。

### 3.3 Agent 行为约束（ADR 0006：LLM 事实钉死）

- 编排由 AgentScope 2.x 驱动：`agentscope.agent.Agent` ReAct 循环 + `Toolkit/FunctionTool`（9 个只读 Skill）+ `FinOpsMiddleware` + `AgentState`；无 Key 时以 `PolicyChatModel(ChatModelBase)` 确定性策略驱动同一条链路。
- LLM **只做规划，不产出数据**：账期、时间窗口、标签键、异常维度由 `planner.pin_steps()` 用代码钉死。
- 预算：工具最多 8 次、反射最多 2 轮、单步 20s 超时、失败重试 1 次；`RunMemory.seen()` 对同参调用去重。
- 报告中的金额**只能**取自 Skill 输出；失败/缺数写入 `warnings` 与报告「数据说明」，禁止编造。
- 无 LLM Key 时走启发式规划 + Hash 向量；Milvus 不可用时如实披露。

### 3.4 可观测性与安全

- `core/observability.py` 为**进程内存**埋点（重启清零）：LLM 按 `(kind, provider, model)` 与 `(key_name, key_masked)` 聚合，Milvus 记录检索次数/耗时；费用按 `config/llm_pricing.yaml`（元/千 tokens）估算，未定价模型 `cost=null`。
- API Key 仅经 `mask_secret` 展示掩码（前 7 后 4）；云 AK/SK、LLM Key 只从环境变量注入，**不入库、不入日志、不打印**。

---

## 4. 编码规范

### 4.1 Python 通用

- 文件头统一 `from __future__ import annotations`；完整类型注解；docstring、注释、用户可见文案用中文。
- ruff：`line-length = 100`，`target-version = py311`，规则 `E, F, I, UP, B`，忽略 `B008`（FastAPI `Depends`/`Query` 默认值惯用法）；`src=["src"]`。
- 导入分组：标准库 / 第三方 / 项目内（`finops.*`），由 ruff isort 规则约束。
- 金额与时间：
  - **禁止 float 表示金额**：全程 `Decimal` + `Money` 值对象；DB 列 `NUMERIC(18,6)`；限额/精度比较用 `Decimal`。
  - 账期 `period` 为 `YYYY-MM`，用 `Period` / `DateRange` 值对象；`previous_month()` 默认上一自然月。
  - 时间戳用 UTC ISO-8601；日期计算不依赖「运行当天是星期几」。
- 配置：pydantic-settings 从 `.env` 读取（`.env.example` 为模板）；新增配置项同步 `.env.example`、`docker-compose.yml`（如需）。`LLM_PROVIDER` 仅允许 `dashscope|deepseek`。

### 4.2 数据库与迁移

- ORM 用 SQLAlchemy 2.x 风格：`Mapped[...]` + `mapped_column`；模型集中在 `db/sqlite/models.py`（表：`bills` / `resources` / `tag_allocations` / `analysis_runs` / `sync_jobs`）。
- `init_db()` = `Base.metadata.create_all(engine)` + `migrations.ensure_schema(engine)`。**`create_all` 不会给已有表补列**：新增列必须在 `ensure_schema` 写幂等 `ALTER TABLE`（先查 `PRAGMA table_info`）并回填存量数据（参照 `resources` 的 `created_at` / `first_seen_at`）。
- 账单幂等写入依赖唯一约束 `uq_bills_key (bill_date, product_code, instance_id)` + upsert；不要破坏该约束。
- SQL 只写在 `db/sqlite/repositories/` 与 `infrastructure/persistence/sqlite/`（必要时 `scope.py` 处理库路径/会话）；业务规则留在 Domain/Application。

### 4.3 前端（零构建）

- **禁止引入 npm / 打包器 / 外部 CDN**；只用原生 ES Modules、CSS、手写 SVG。
- 新页面模块约定：导出 `meta = { title, subtitle }` 与 `render(view)`（可返回 cleanup 函数，用于清理定时器/订阅）；统一用 `el()` 构建 DOM、复用 `components/`、`api/client.js` 的 `api()` 与格式化函数（`fmtMoney/fmtPct/fmtInt/isoDate/daysAgo/periodDefault/currentPeriod/shortDate`）。
- 新增页面需**三处同步**：新建 `pages/x.js`、在 `main.js` 中 import 并加入 `ROUTES`、在 `index.html` 侧边导航加 `<a href="#/x" data-route="/x">`。
- 静态资源由 `NoCacheStaticFiles` 以 `Cache-Control: no-cache` 提供，避免旧 JS 缓存；前端连接设置存 `localStorage`：`finops.base`（默认 `/api/v1`）、`finops.key`。
- **Chrome 110 兼容**：`<label>` 会向内部交互组件转发点击，表单字段请用 `div.field`（`global.css` 已有 `.toolbar .field` 样式），不要把 `<select>`/`<button>` 包在 `<label>` 里。
- 布局：双栏用 `.grid.two`（`minmax(0,1.6fr) minmax(0,1fr)`，≤720px 变 1fr）；表格必须包在 `.table-wrap`（`overflow-x:auto`）内；**注意 min-width 与长文本列（如实例 ID）会撑爆表格导致右侧成本列被挤出视口**——长 ID 需截断/换行/省略并加 `title`。
- 产品名称展示：演示 seed 的产品 code（ecs/bailian/rds/oss/eip/slb）与真实账单 code（agentteams/sfm/sls/xtrace/lingma 等）不同，映射需兼容两者并优先使用云上返回的产品中文名，不要硬编码只覆盖演示 code。

### 4.4 测试规范

- 运行：`uv run pytest`（`asyncio_mode=auto`，addopts 默认带覆盖率）。
- 夹具（`tests/conftest.py`）：`app_env`（临时 `SQLITE_PATH`、`API_KEY=test-key`、清空 DASHSCOPE/DEEPSEEK key、重设 Milvus 地址并清缓存）、`client`（`TestClient` 自带 `X-API-Key`）、`seeded_client`（`tests.factories.seed_demo(days=60)`）。
- **不要删除 `_neutralize_pymilvus_dotenv()`**：pymilvus 导入时会 `load_dotenv()` 把真实 `.env` 注入 `os.environ`，破坏测试隔离。
- 云调用相关单测：清空 AK/SK 并对 `get_settings.cache_clear()`；外部调用用 fake/桩，不在单测打真实网络。
- 日期相关断言不依赖运行日星期几；新增 API/Skill/应用服务必须补对应单测/集成测试（`tests/unit`、`tests/integration` 分层放置），对照 `specs/008-acceptance.md`。
- 质量门禁：`uv run ruff check src tests scripts` 必须全绿；`uv run mypy src` 目前有第三方 SDK 缺 stubs 等历史告警，不作为阻断项但不要新增类型错误。

### 4.5 效果评测（L2 Agent 成功率回归）

单元测试只证明「代码没写错」，证明不了「效果好不好」。`eval/` 目录补了这一层，
**改动 Agent 链路（planner / scope_runtime / runtime / reporter / prompt）后必须跑**：

```bash
bash eval/run_agent_eval.sh                                  # 18 条用例，约 4-5 分钟
bash eval/run_agent_eval.sh --compare eval/results/xxx.json  # 与旧结果对比
bash eval/run_agent_eval.sh --fail-under 0.90                # CI 阈值，低于退非 0
```

- **判分口径**：一次 run 需 6 项全过才 pass —
  `run_ok` / `plan_ok` / `tools_ok` / `no_warning` / `report_ok` / `not_idle`。
- **基线**：中位数 94.4%（17/18），区间 94.4%–100%。**别用 100% 当基线**，那是运气好的一轮。
- **已知缺陷**：用例里 `expect_fail: true` + `fail_note` 登记，`summarize()` 会单列成
  `known_fail`，不污染 `new_fail` 的新回归信号。修好了就把标记摘掉。
- **会烧 DashScope 额度**：18 条一轮几十次 `qwen-plus` 调用。
- **别叠跑**：跑前 `pgrep -f agent_eval.py` 确认没有残留进程，否则 3 倍请求会把服务拖到超时。
- 详细指标定义、踩坑记录见 `eval/README.md`；决策背景见 `docs/adr/0007-llm-fallback-guards.md`。

---

## 5. 常用命令

```bash
uv sync --all-extras                              # 安装依赖（含 dev）
uv run python scripts/seed_demo_data.py           # 演示数据（写入 SQLITE_PATH，默认 finops.db）
uv run python scripts/sync_bills.py --with-resources   # 同步真实阿里云账单 + ECS 资源（写 real.db）
uv run python scripts/build_knowledge_base.py     # 重建 RAG 知识库（需 Milvus）
uv run uvicorn finops.main:app --host 0.0.0.0 --port 8010
uv run pytest                                     # 全量测试
uv run pytest tests/unit/test_xxx.py -q           # 单文件
uv run ruff check src tests scripts && uv run ruff format --check src tests
uv run mypy src
```

Makefile 目标（Git Bash/Linux 下可用）：`make install / dev / test / lint / fmt / index / sync / seed / up / stack / down / clean`（Windows PowerShell 无 make 时直接用上面的 `uv run` 命令）。

### 5.1 提交与推送（GitHub + Gitee 双推）

仓库托管在两处，**每次提交同时推到两边**：

| remote | 地址 | 用途 |
| --- | --- | --- |
| `origin`（fetch） | `git@github.com:LOYO521/finops-agent.git` | 主仓库（私有） |
| `origin`（push #1） | `git@gitee.com:topyy/finops-agent.git` | 码云镜像 |
| `origin`（push #2） | `git@github.com:LOYO521/finops-agent.git` | GitHub |

`origin` 配了两个 `pushurl`，所以 **`git push origin main` 一次就会同时推 GitHub 和 Gitee**（输出两遍 `Everything up-to-date` / 两个 `main -> main` 属正常）。另有独立 remote `gitee` 可单独只推码云。

```bash
git add -A
git commit -m 'fix: ...'
git push origin main          # 双推（GitHub + Gitee），不用再分别推
```

- **只推 Gitee**：`git push gitee main`
- **只推 GitHub**：`git push git@github.com:LOYO521/finops-agent.git main`
- **不要** 用 `git remote set-url --add --push origin ...` 重新配，会覆盖原有 pushurl（必须把两个都补齐，否则某一侧不再推）。
- **Gitee 必须用个人公钥**（账号级、可读写）：gitee.com/profile/sshkeys。仓库级「部署公钥」只读，push 会报 `DeployKey does not support push code`。ECS 上用的是独立密钥 + `~/.ssh/config` 的 `Host gitee.com` 段。


---

## 6. 本机开发与验证环境

- **OS/Shell**：Windows 22H2 + PowerShell 7。多行命令易只执行首行 → 用单行分号；`python -c` 嵌套引号易出错 → 写临时脚本（放 `scripts/_xxx.py`，用完删除）；UTF-8 输出加 `$env:PYTHONUTF8='1'` 或 `python -X utf8`。
- **端口**：
  - `8000` 被本机 Kuboard 占用，**不要用**。
  - 源码运行 `uvicorn` 使用 **`8010`**（改源码即时生效，路由/静态文件均直接读取工作区）。
  - Docker compose 全栈使用 **`18000`**（`$env:API_HOST_PORT='18000'; docker compose up -d --build api`）；容器镜像有构建缓存，**改代码后必须重建 api 容器才生效**。
  - K8s（docker-desktop）记录使用 `8012`。
- **本机 `.env`**：`SQLITE_PATH=data/sqlite/real.db`（真实账单库）；演示库为 `data/sqlite/finops.db`；`LLM_PROVIDER=dashscope`、`LLM_MODEL=qwen-plus`、`DEEPSEEK_MODEL=deepseek-v4-pro`、`API_HOST_PORT=18000`。KEY/SECRET 读取时一律打码，不输出明文。
- **RAG 引擎**：默认 `RAG_ENGINE=milvus`（向量 + BM25 + RRF，混合检索已内置）。`hybrid` 追加 SAG2 第三路三路 RRF（不可用自动降级双路）；`sag2` 仅走 SAG2 CLI（`SAG2_MODE=fast` 本地 FTS5 无需 Jev，`deep` 需先 `sag config` 配置 JEV）。SAG2 需 Node/npm，容器镜像默认未内置，ECS/容器保持 `milvus` 即可。
- **重建 18000 容器后恢复内存监控数据**（可观测性在进程内存中，重启清零）：
  1. `POST /api/v1/monitoring/llm/ping`（X-API-Key 取 `.env` 的 `API_KEY`）
  2. `POST /api/v1/knowledge/search`，body `{"query":"标签规范","top_k":2}`
- **浏览器验证**：使用 Chrome 110 便携版 `D:\Google Chrome便携增强版\Chrome_110.0.5481.100_64bit_Portable\App\chrome.exe`；Playwright 用 `D:\soft\tools\pythontools\py312\python.exe`。前端连接设置存 localStorage，验证不同端口时需把 `finops.base` 设为 `http://127.0.0.1:<port>/api/v1`，并填入 API Key。
- **ECS 公网部署**：阿里云 cn-chengdu 单台 ECS（公网 `8.137.15.247`）以 Docker 网络 `finops-net` 运行 `finops-api`(127.0.0.1:8010) / `career-ops-web`(3010) / `attu`(3011) / `milvus`(19530,9091)。公网 HTTPS 入口：`https://ai.wuluyang.top/`（FinOps 看板，含 `/milvus/` 只读 WebUI）、`https://attu.wuluyang.top/`（Attu v3.0.0 中文 Milvus 管理台，首次访问需创建管理员）、`https://job.wuluyang.top/`（career-ops）。远程执行用 `aliyun ecs RunCommand` 云助手（`scripts/_ecs_exec.py`，脚本用完删除）；Nginx 模板在 `deploy/ecs/nginx/`，证书为 Let's Encrypt 多 SAN（`attu.wuluyang.top` 已加入），细节见 `docs/deploy/ecs.md`。
- **真实数据参考**：`real.db` 中 2026-11 账单合计 18.23 元（agentteams 17.58 占 96.4%、sfm 0.65 等）、2026-12 合计 128.91 元（ecs 99、lingma 29.9 等）；账号 `DeductedByResourcePackage` 全为 0。真实账单产品 code 与中文名示例：agentteams=智能体构建和治理平台 AgentCore、sfm=大模型服务平台百炼、lingma=Qoder CN、sls=日志服务、xtrace=应用实时监控服务、oss=对象存储、ecs=云服务器 ECS、cms/prometheus=云监控、fc=函数计算、mns=云消息队列 MQ、domain=域名与网站、cdt=云数据传输。

---

## 7. 常见扩展任务清单

| 任务 | 需要改动的位置 |
| --- | --- |
| 新增 Skill | `skills/<域>/<name>.py`（继承 `BaseSkill`，定义 input/output Pydantic 模型）→ `skills/registry.py` 注册 → `docs/skills/<name>.md`（参考 `_template.md`）→ `specs/` 与测试 |
| 新增 HTTP 接口 | `schemas/<域>.py` 契约 → `api/v1/<域>.py` 路由 → `api/v1/__init__.py` 元组注册 → 应用服务/组合根 → 集成测试 |
| 新增看板页面 | `frontend/src/pages/<name>.js`（`meta` + `render`）→ `main.js` import/`ROUTES` → `index.html` 导航 → `global.css`（如需） |
| 新增应用服务 | `application/<name>_service.py` → `composition/container.py` 工厂 + `__all__` → 测试 |
| 数据库加列/改表 | `db/sqlite/models.py` → `db/sqlite/migrations.py`（幂等 ALTER + 存量回填）→ `db/sqlite/repositories/*` → 端口 Protocol → 仓储适配器 → 应用服务 → schemas → 前端/技能 |
| 账单同步新字段 | `infrastructure/gateway/aliyun/client.py`（读 BSS 字段）→ `domain/billing/model.py` + `ports.py` → 仓储与 `bills_repo.py` → 服务 → schemas → 前端页面 |
| 新增配置项 | `.env.example` → `core/config.py` →（容器内使用）`docker-compose.yml` / `deploy/k8s/10-configmap.yaml` |

---

## 8. 已知坑清单

1. `create_all` 不给已有表补列 → 新列必须写 `migrations.ensure_schema` 幂等 ALTER 并回填。
2. pymilvus 导入自动 `load_dotenv()` 污染 pytest 环境 → `tests/conftest.py` 已中和，勿删。
3. `get_settings()` 有 `lru_cache`，测试/脚本改环境变量后必须 `cache_clear()`；换 SQLite 库还要 `db_session.reset_state()`。
4. `pymilvus` 锁 `<3.1`，勿随意升级；升级需迁移 `MilvusClient`。
5. 前端 Chrome 110 的 `<label>` 点击转发 bug → 表单字段用 `div.field`，勿用 `<label>` 包交互控件。
6. 前端 `localStorage.finops.base` 可能残留旧地址 → 验证时显式设置；静态文件已 no-cache。
7. 监控页指标为进程内存统计，重启容器清零；重建 18000 后按 §6 恢复。
8. 8000 端口被本机 Kuboard 占用；SQLite 单写者，K8s 单副本 + RWO，水平扩展需先换 PostgreSQL。
9. 金额严禁 float；`Decimal` + `Money`，DB `NUMERIC(18,6)`。
10. 产品名称映射不能只覆盖演示 seed 的旧 code（ecs/bailian…），真实账单是新 code（agentteams/sfm/lingma…），且应优先使用云上 `ProductName`。
11. 阿里云资源同步受 RAM 权限约束（需 `ecs:DescribeRegions`、`ecs:DescribeInstances`），无权限应如实记录失败任务，禁止伪造资源。
12. 宿主机 `.env` 与 `docker compose` 的 `SQLITE_PATH` 容器内固定为 `/data/sqlite/finops.db`（卷 `finops_data`），与宿主机库文件不自动同步；导入真实库的方法见 `docs/deploy/docker.md`。
13. Attu v3 的登录/首次创建管理员页是服务端英文模板，需靠 Nginx `sub_filter` 汉化（主界面内置中文）；无默认管理员密码，忘记时可删除 ECS 的 `attu-data` 卷并重建容器重置（会清空连接/偏好）。
14. SAG2 是 BM25 + JEV 多跳检索，不使用向量库，不能替代 Milvus；桌面/本机启用 `hybrid/sag2` 需先 `npm install -g --registry=https://registry.npmjs.org @zleap-ai/sag@1.0.3`（npmmirror 最高 0.4.0），`sag add` 会在知识目录生成 `.sagignore`；`sag2` 模式下 CLI 不可用返回 503 `MILVUS_UNAVAILABLE`（文案提示 SAG2），`hybrid` 模式下自动降级双路并在 trace 记录 `sag2.ok/error`。
15. Gitee 推送必须用**个人公钥**（gitee.com/profile/sshkeys）；仓库级「部署公钥」只读，push 报 `DeployKey does not support push code`。
16. `git remote set-url --add --push origin <url>` 会**覆盖**原有 pushurl —— 给 origin 加第二个 pushurl 时必须把 GitHub 那个再补回来，否则只剩一边。

---

## 9. 文档索引

- 需求与契约：`specs/000-overview.md` ~ `specs/008-acceptance.md`（SDD：先改规范再改代码）
- 架构全景：`docs/architecture/overview.md`（分层、数据模型、Agent、前端、错误码、部署）
- 产品说明：`docs/product.md`
- 关键决策：`docs/adr/README.md`（0001 DDD 六边形、0002 金额可追溯、0003 图谱白名单与降级、0004 三路 RRF、0005 零构建前端、0006 LLM 事实钉死）
- 部署：`docs/deploy/README.md`、`docker.md`、`kubernetes.md`、`ecs.md`、`deploy/k8s/README.md`、`deploy/ecs/nginx/*.conf`
- Skills：`docs/skills/README.md` + 9 份文档；模板 `_template.md`
- 验收记录：`docs/acceptance.md`（含真实同步数据与未验证项边界）
- 提示词：`prompts/system/agent_system.md`、`guardrails.md`、`tasks/{plan,reflect,final_report}.md`、`rag/{answer_grounded,query_rewrite}.md`（由 `core/prompts.py` 加载）
- 规则配置：`config/tag_policy.yaml`（AppCode / AppName / BU / CostCenter / Environment 5 必打标签）、`config/idle_rules.yaml`、`config/llm_pricing.yaml`
