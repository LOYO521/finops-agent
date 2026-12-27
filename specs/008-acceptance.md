# 008 · 验收标准

> 状态：v0.1.2 · 本机实测记录见 [`docs/acceptance.md`](../docs/acceptance.md) · 上游：`001-requirements.md`、`003-api-contract.md`、`005-skills-spec.md`、`006-rag-spec.md`
> 每条验收项必须在 `tests/` 中有对应测试或明确的手工验证步骤。

## 0. 当前实现状态（v0.1.2）

本文件是**目标标准**，实际执行结果记录在 [`docs/acceptance.md`](../docs/acceptance.md)。主要差距：

| 条目 | 状态 | 说明 |
| --- | --- | --- |
| AC-04.1 Hit@5 ≥ 85% | 部分 | 真实 Milvus 检索已端到端验证（命中 score 0.52–0.72），但无 30 条评测集，未计算 Hit@5 |
| AC-04.2 / AC-05.3 引用与证据覆盖 | 部分实现 | 报告结构与 `evidence/citations` 已落地（实测 2 条 citations），逐句引用率未做全量人工抽检 |
| AC-04.4 Milvus 不可用降级 | 已验证 | 单测覆盖 503 `MILVUS_UNAVAILABLE`；真实 Milvus 可用路径亦已验证 |
| AC-05.4 工具预算 ≤ 8 | 已实现 | `DEFAULT_BUDGET=8`，超限写入 warnings 与「分析未完全覆盖」 |
| AC-07 看板三态与 SSE | 已实现（手工） | Playwright 实测五页面、0 console error；脚本未入库 |
| AC-08.1 lint/test 全绿 | 本地通过 | 无 CI 配置；ruff 0 error，`pytest` 55 passed，覆盖率 84% |
| AC-08.3 index 幂等 | 已验证 | 真实 Milvus（宿主机与 K8s 内）建索引成功，重复执行不翻倍 |
| Docker / compose 验收 | 已验证 | 4 容器 healthy；真实库下看板/分账/RAG/Agent 全链路通过（`API_HOST_PORT=18000`） |
| K8s 验收 | 已验证（docker-desktop） | Pod 全 Running，真实库与 RAG/Agent 均通过；Helm/kind/多节点/云上未验证 |
| 真实数据同步 | 已验证（账单） | aliyun CLI 凭证同步 5 个账期，金额与 CLI 明细严格一致；ECS 资源因 RAM 403 未获取 |

## AC-01 账单（FR-01）

| ID | 验收项 | 方法 |
|----|--------|------|
| AC-01.1 | `bills/summary` 的 `total` 与 SQLite 直查 `SUM(cost)` 完全一致（Decimal，误差 0） | `tests/integration/test_bills.py` |
| AC-01.2 | `bills/trend` 对缺失日期补 0，序列长度 = 区间天数 | 同上 |
| AC-01.3 | `top-instances` 按金额排序，支持 `n` 与排序方向 | 同上 |
| AC-01.4 | 账期无数据时返回 409 `BILL_NOT_SYNCED`，不返回空数组冒充成功 | 同上 |

## AC-02 资源（FR-02）

| ID | 验收项 | 方法 |
|----|--------|------|
| AC-02.1 | 资源列表分页返回 `items/total/page/page_size`，tags 展平为键值对 | `tests/integration/test_resources.py` |
| AC-02.2 | 闲置识别结果每条含 `reason` 与非空 `evidence` | `tests/unit/test_idle_rules.py` |

## AC-03 标签分账（FR-03）

| ID | 验收项 | 方法 |
|----|--------|------|
| AC-03.1 | 已分配金额 + `__UNALLOCATED__` = 账期总额（允许 ±0.01 舍入） | `tests/unit/test_tag_allocation.py` |
| AC-03.2 | 各分项 `share` 之和 = 100%（误差 < 0.01） | 同上 |
| AC-03.3 | 映射表缺省时回退标签原始值，不丢金额 | 同上 |
| AC-03.4 | BSS 账单 Tag（`key:K value:V;...`）正确解析；标签键大小写/分隔符不敏感；账单缺失标签时用同实例资源快照标签兜底 | `tests/unit/test_aliyun_client.py`、`tests/unit/test_tagging_domain.py`、`tests/unit/test_context_services_fakes.py` |
| AC-03.5 | 未分配成本按产品/实例拆解返回（含是否在资源快照）；分账接口动态返回 `available_keys` | `tests/unit/test_tagging_domain.py`、`tests/integration/test_api_allocation.py`、`tests/integration/test_api_costcenter.py` |
| AC-03.6 | 标签覆盖率：`tag_audit` / `/tags/coverage` 输出各必打键覆盖率（已打标资源数/总资源数），<90% 标红（`below_threshold=true`）并可一键列出待补标；未打标清单支持产品/账号筛选、分页、导出；不支持标签产品降级资源组兜底 `source=resource_group` | `tests/unit/test_tag_governance.py`、`tests/integration/test_api_tag_governance.py` |
| AC-03.7 | 分账规则：成本中心树 ≤4 级；条件 AND/OR（账号/资源组/地域/标签）；优先级 手动分配 > 关联资源分配 > 自动分配；`allocate_cost` 与 `/allocation/result` 遵守优先级 | `tests/unit/test_tag_governance.py`、`tests/unit/test_tag_allocation.py`、`tests/integration/test_api_tag_governance.py` |
| AC-03.8 | 共享资源分摊（CEN/SLS/WAF/公网带宽）均摊/按用量/自定义三模式金额守恒，`ratios` 存 JSON | `tests/unit/test_tag_governance.py`、`tests/integration/test_api_tag_governance.py` |
| AC-03.9 | 写云打标门禁：`apply_cloud=false`（默认）绝不调云；网关重试≤3（指数退避）+限流 QPS≤5；无权限/失败如实记 `CLOUD_TAG_FAILED`(502) 失败作业，禁伪造成功；非法标签值 `INVALID_TAG_VALUE`(422) | `tests/unit/test_resource_tag_service.py`、`tests/unit/test_aliyun_client.py`、`tests/integration/test_api_tag_governance.py` |

## AC-04 知识库 RAG（FR-04）

| ID | 验收项 | 方法 |
|----|--------|------|
| AC-04.1 | Hit@5 ≥ 85%（30 条预置问答对） | `tests/fixtures/rag_eval.yaml` + integration 基准 |
| AC-04.2 | 回答中每个事实句带编号引用，引用完整率 100% | 人工抽检 + 断言 |
| AC-04.3 | 无命中时固定输出「知识库中未找到相关内容」，不编造 | `tests/unit/test_rag_pipeline.py` |
| AC-04.4 | Milvus 不可用时检索接口返回 503 `MILVUS_UNAVAILABLE`，不编造引用 | `tests/integration/test_knowledge.py`、`tests/unit/test_knowledge_service_fakes.py` |
| AC-04.5 | 网页上传 PDF / Word(.docx) / Markdown / TXT 解析并增量入库，同名覆盖与失败回滚；删除同步移除文件与向量 | `tests/unit/test_document_loader.py`、`tests/unit/test_rag_ingest.py`、`tests/integration/test_knowledge_documents.py` |
| AC-04.6 | 阿里云帮助文档可抓取导入，检索/问答/分析报告均标明引用出处链接（`url`） | `tests/unit/test_aliyun_docs.py`、`tests/unit/test_rag_pipeline.py`、`scripts/import_aliyun_docs.py` |
| AC-04.7 | chunker 按 H2 切分，每片 300–600 字、overlap 50 字，连续表格整表不切，切片头部拼 `文档标题 > 章节标题` 前缀 | `tests/unit/test_chunker.py` |
| AC-04.8 | Milvus schema 含 `doc_id/category/product/phase/tags(ARRAY)/updated_at` 标量字段、HNSW(M=16,efConstruction=200) 与标量索引；旧 collection 不兼容时走 ingest 重建路径不丢文档 | `tests/unit/test_rag_ingest.py`、`tests/unit/test_milvus_client.py` |
| AC-04.9 | 混合检索 BM25 + 向量各 Top20、RRF(k=60) 融合返回 Top N；支持 `category/product/phase` 标量过滤；每条命中带 `doc_id` + 标题 | `tests/unit/test_retriever_trace.py` |
| AC-04.10 | 降级与可追溯：无 LLM Key 走 Hash 向量并标注 `degraded`；Top1 `score < 0.55` 返回 `hint=coverage_low`；Milvus 不可用 503 且引用为空 | `tests/unit/test_embedder.py`、`tests/unit/test_retriever_trace.py`、`tests/integration/test_knowledge_api_v2.py` |
| AC-04.11 | 新知识库接口：`POST /knowledge/upload` 状态机 `pending→parsing→indexed/failed` 失败落库原因；`GET /knowledge/list` 含 chunk 数/入库时间/状态/category；`DELETE /knowledge/{doc_id}`；`POST /knowledge/rebuild` 返回 `task_id`、`GET /knowledge/tasks/{id}` 查进度；`search_best_practice` Skill 同步升级 | `tests/integration/test_knowledge_api_v2.py`、`tests/unit/test_knowledge_service_fakes.py`、`tests/unit/test_skills_knowledge.py` |

## AC-05 Agent 分析（FR-05）

| ID | 验收项 | 方法 |
|----|--------|------|
| AC-05.1 | 回答中的金额与 SQLite 直查结果完全一致 | 人工对照 + 集成测试 |
| AC-05.2 | 断流后 30s 内可通过 `analysis_runs` 回放完整事件流 | `tests/integration/test_analysis.py` |
| AC-05.3 | 无证据结论占比为 0（每个结论挂 evidence 或 citation） | 输出结构校验 |
| AC-05.4 | 单次分析工具调用 ≤ 8 次，超限输出「分析未完全覆盖」 | `tests/unit/test_agent_runtime.py` |

## AC-06 API（FR-06）

| ID | 验收项 | 方法 |
|----|--------|------|
| AC-06.1 | 所有错误响应符合 `{code, message, request_id}` 结构 | `tests/integration/test_errors.py` |
| AC-06.2 | 缺失/错误 API Key 返回 401 `UNAUTHORIZED` | 同上 |
| AC-06.3 | 参数校验失败返回 422 `VALIDATION_ERROR` | 同上 |

## AC-07 看板（FR-07）

| ID | 验收项 | 方法 |
|----|--------|------|
| AC-07.1 | 总览 KPI、趋势、Top 产品与接口返回一致 | 手工 + 截图 |
| AC-07.2 | 五个页面均具备 loading / error / empty 三态 | 手工 |
| AC-07.3 | 分析页 SSE 逐事件渲染 plan / tool / delta / done | 手工 |

## AC-08 工程（NFR）

| ID | 验收项 | 方法 |
|----|--------|------|
| AC-08.1 | `make lint` 与 `make test` 全绿 | 本地执行（暂无 CI）；ruff 0 error，pytest 55 passed |
| AC-08.2 | 仓库不含真实 AK/SK、API Key（仅 `.env.example` 占位） | 提交前检查 |
| AC-08.3 | `make index` 可重复执行且幂等（chunk 数不翻倍） | 手工验证 |
| AC-08.4 | `make seed` 后无外部依赖即可跑通总览页 | 手工验证 |

## AC-09 成本分析模块（FR-08）

| ID | 验收项 | 方法 |
|----|--------|------|
| AC-09.1 | 总览指标：`kpis` 含本月总成本（含环比 `delta_pct`）、环比、预算消耗率（无预算为 `null`）、预估月末、未分配成本占比，保留资源/闲置/未分配成本；趋势覆盖账期全月且支持 `granularity=day/week/month`、缺失桶补 0、每点含 `date,label,cost`；`budget_line` 按粒度折算（无预算为 `null`）；`top_items` 支持 `cost_center/product/tag/region` 四维度且 `share` 合计一致；`cost_structure` 固定三类合计等于月总额；`data_cutoff` 为账期内最新账单日 | `tests/unit/test_dashboard_service.py`、`tests/integration/test_api_misc.py` |
| AC-09.2 | 五级下钻：`/tags/cost-centers` 返回 `tree` 路径 成本中心→项目→应用→环境→实例，每节点含本月/当日/上月/去年同月成本、环比、同比、预算达成率、资源数、利用率；子节点按本月成本降序；旧两级字段与未分配拆解保持兼容；长实例 ID 前端截断加 `title` | `tests/unit/test_costcenter_tree.py`、`tests/integration/test_api_costcenter.py`、手工截图 |
| AC-09.3 | 8 条优化规则：每条用 fixture 造边界数据（临界值不命中、超阈值命中），金额用 Decimal 断言，输出问题+影响金额+建议动作+风险等级（high/mid/low）+知识库 `doc_id`；`config/idle_rules.yaml` 阈值可读；扫描单次 ≤5 分钟；>1000 资源分批（`batch_size=200`）+ 并发上限（`Semaphore(10)`）；任务状态机 `pending/in_progress/done/ignored`、忽略必须理由、非法流转 422、重复扫描不重开终态任务 | `tests/unit/test_optimization_rules.py`、`tests/unit/test_optimization_service_fakes.py`、`tests/integration/test_api_optimization.py` |
| AC-09.4 | 预算与告警：按成本中心/项目设月预算（同范围幂等），金额 ≤0/阈值非法返回 422；`evaluate` 按标签汇总（资源快照兜底），50/80/100 三级各触发一次且同阈值不重复通知；通知钉钉/邮件/Webhook 并含 `@owner`，未配置/失败标记 `skipped`/失败不阻断；账期未同步返回 409 `BILL_NOT_SYNCED` | `tests/unit/test_budget_domain.py`、`tests/unit/test_budget_service_fakes.py`、`tests/integration/test_api_budgets.py` |
| AC-09.5 | 日异常：日成本环比 >30% 或相对 30 天滚动基线 >3σ 触发，定位到贡献最大的产品与实例；返回 `triggers/reason/delta_pct/sigma`；边界不触发；账期未同步 409、非法维度 422；`detect_anomaly` Skill `mode="daily"` 与既有 `baseline` 模式兼容 | `tests/unit/test_daily_anomaly.py`、`tests/integration/test_api_analysis.py`、`tests/unit/test_skills_analysis.py` |
| AC-09.6 | Agent（ADR0002）：无 Key 时 `PolicyChatModel` 跑通同一条 ReAct 链路；`pin_steps` 钉死账期/窗口/标签键/异常维度/日异常模式与阈值（LLM 篡改数值被覆盖）；报告金额仅来自 Skill 输出并挂 evidence，缺数写入 warnings+「数据说明」；引用知识库挂 `[引用:doc_id]`；工具 ≤8/反思 ≤2/单步 20s/重试 1/同参去重 | `tests/unit/test_agent_planner.py`、`tests/unit/test_agent_runtime.py`、`tests/unit/test_skills_analysis.py` |
| AC-09.7 | 迁移与数据：`bills.charge_type` 旧库幂等补列并回填 `postpaid`（保留 `uq_bills_key`）；`optimization_tasks/budgets/budget_alerts` 幂等建表；阿里云账单同步读取计费方式并归一化为 `postpaid/prepaid/spot` | `tests/unit/test_migrations.py`、`tests/unit/test_aliyun_client.py` |
| AC-09.8 | 前端：总览 KPI/趋势粒度+预算线/TopN 切换/成本结构与数据截止时间；成本中心左树右表+面包屑；分析页聊天气泡+SSE+引用角标可点+快捷问题+优化任务/预算/日异常面板；表单用 `div.field`、表格包 `.table-wrap`、产品名兼容真实 code | 手工 + 截图（`docs/acceptance.md`） |
| AC-09.9 | 门禁：`uv run ruff check src tests scripts` 全绿；`uv run pytest` 全绿；`uv run mypy src` 不新增类型错误；外部云/LLM/通知均打桩，不打真实网络 | 本地执行 |

## 验收与测试映射

| 测试目录 | 覆盖 |
|----------|------|
| `tests/unit/` | chunker、分账、闲置规则、Agent 运行时、优化规则引擎、预算/异常领域、成本中心五级树、迁移 |
| `tests/integration/` | API 契约、账单一致性、SSE 回放、总览/五级下钻/优化任务/预算告警/日异常 |
| `tests/e2e/` | 浏览器端五页面流程（后续接入 Playwright） |
