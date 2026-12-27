# 007 · 前端规范

> 状态：Implemented（v0.1，零构建方案）· 实现：`frontend/` · 数据契约：`003-api-contract.md`
> 选型变更记录：[ADR 0001](../docs/adr/0001-zero-build-frontend.md)

## 1. 技术选型（实际）

| 项 | 选择 | 说明 |
| --- | --- | --- |
| 构建 | 无（零构建） | 原生 ES Modules，浏览器直接加载；FastAPI `StaticFiles` 同源托管 |
| 语言 | JavaScript（ES2022） | 不使用 TypeScript，契约由 JSDoc 注释 + 接口实测保证 |
| 路由 | hash 路由 | `#/`、`#/bills`、`#/cost-centers`、`#/allocation`、`#/resources`、`#/analysis`、`#/knowledge`、`#/insights`、`#/monitoring` |
| 图表 | 手写 SVG | `components/chart.js`：折线（含面积）、横向柱状、环形 |
| 状态 | 模块内状态 + `components/state.js` | 不引入状态库 |
| 样式 | 原生 CSS + CSS 变量 | `styles/global.css`，深色主题 |

原 Vite + React + ECharts 方案未采用，理由与回退条件见 ADR 0001；接口契约与页面职责保持不变。

## 2. 页面与数据来源

| 路由 | 页面 | 数据来源 |
| --- | --- | --- |
| `#/` | Overview 总览 | `GET /dashboard/overview?period=&granularity=&dimension=&tag_key=&n=`、`GET /resources/idle`：KPI 卡（本月总成本、环比、预算消耗率、预估月末、未分配成本占比，另附资源/闲置/未分配成本）；趋势图支持 日/周/月 粒度切换 + 预算线（`budget_line` 虚线参考线，无量时自动缩放）；TopN 支持 成本中心/产品/标签/地域 四维度切换；成本结构（按量付费/包年包月/抢占式环形+图例）；页头标注「数据截止 YYYY-MM-DD（账单 T+1）」 |
| `#/bills` | Bills 账单 | `/bills/summary`、`/bills/trend`、`/bills/top-instances`（含产品分类聚合、产品明细与分类列、Top 实例分类列） |
| `#/cost-centers` | Cost Centers 成本中心五级下钻 | `/tags/cost-centers`：左树（成本中心 → 项目 → 应用 → 环境 → 实例，`tree`）+ 面包屑 + 右侧表格；每个节点展示本月成本、环比、同比、预算达成率、资源数、利用率、当日成本；长实例 ID 用 `.cell-ellipsis` 截断并加 `title` 避免撑爆表格挤出右侧成本列；保留未分配成本治理面板与去资源标签页入口；表单字段用 `div.field`（兼容 Chrome110） |
| `#/allocation` | Allocation 分账 | `/tags/allocation`、`POST /tags/recompute` + `/jobs/{id}`（标签键下拉按 `available_keys` 动态发现；未分配成本按产品/实例拆解并引导去资源标签页治理）；左侧成本中心树 CRUD（`/cost-centers`）+ 右侧规则构造器（`/allocation-rules`，条件 AND/OR：账号/资源组/地域/标签，明示优先级 手动分配 > 关联资源分配 > 自动分配）；未打标批量治理（`/tags/untagged` 勾选 + `POST /tags/batch-bind`，`apply_cloud` 默认不勾选）；分账执行与多维结果/导出（`POST /allocation/execute`、`GET /allocation/result` 按成本中心/项目/环境/部门）；共享资源分摊（`POST /allocation/shared-split` 均摊/按用量/自定义比例） |
| `#/resources` | Resources 资源标签 | 标签总览覆盖率进度条（`GET /tags/coverage`，<90% 标红）+ 必打键（`/tags/keys`）；`/resources/new?window=...`、`POST /resources/tags/repair`（窗口 chips、标签健康状况、勾选批量修复、可选同步云上）；待补标资源筛选（产品/账号）、分页、CSV 导出（`GET /tags/untagged`，资源组兜底 `source=resource_group` 展示）；批量打标（`POST /tags/batch-bind`，仅显式勾选 apply_cloud 才写云）；异步同步云上存量标签（`POST /tags/sync` + 作业轮询） |
| `#/analysis` | Analysis Agent 分析 + 运营面板 | 聊天气泡 + `POST /analysis/runs` + SSE `/analysis/runs/{id}/stream`，断线用 `/runs/{id}` 回放；引用角标 `[引用:doc_id]` 可点击跳转知识库对应文档；快捷问题（成本归因/优化建议/预算查询/标签治理/知识问答）；优化规则与任务面板（`GET /optimization/rules`、`POST /optimization/scan`、`GET/PATCH /optimization/tasks`：指派 owner、待处理/处理中/已完成/已忽略状态流转、忽略需填理由）；预算与告警面板（`/budgets` CRUD、`POST /budgets/evaluate`、`/budgets/alerts`）；日异常面板（`GET /analysis/anomalies/daily`，展示日期/产品/实例/环比/σ/触发原因） |
| `#/knowledge` | Knowledge 知识库 | `/knowledge/list`（文档 Table：category 筛选、单条/批量删除、上传状态与 chunk 数）、`POST /knowledge/upload`、`DELETE /knowledge/{doc_id}`、`/knowledge/search`（混合检索，category 下拉 + Top K 3/5/10、score 进度条、查看原文弹窗）、`/knowledge/ask`（引用溯源开关 + `[引用:doc_id]` 跳原文）、`/knowledge/rebuild` + `/knowledge/tasks/{id}`（异步重建进度）、`/skills`；命中与引用展示「查看原文/查看出处」链接；快捷词含闲置资源治理、标签规范与分账、预算与成本异常、规格降配、付费方式转换、共享资源分摊、无标签资源治理 |
| `#/insights` | Insights 技术透视 | `/insights/overview`（阶段链路、技术栈、AgentScope 组件落点、Skills 触发规则、RAG/OpenAPI/提示词说明）、`POST /insights/rag-trace`（召回→重排→上下文/提示词→可选生成）、`POST /insights/plan-preview`（Skills 触发模拟）、`GET /insights/runs`（最近运行的技术使用剖析） |
| `#/monitoring` | Monitoring 系统监控 | `/monitoring/overview`（5 秒轮询）、`POST /monitoring/llm/ping`（连通性测试） |

复用组件：`kpiCard`、`lineChart`（支持 `label` 与 `budgetLine` 虚线参考线、图例）/ `barList` / `donut`、`dataTable`、`renderMarkdown`、`panel`、`el`/`svgEl`。

## 3. 交互与状态约定

- **loading / error / empty** 三态必须显式处理；错误读取统一结构 `{code, message, request_id}` 并展示 `message`。
- **金额展示**：后端返回字符串，前端只做格式化（千分位 + 两位小数），禁止在前端二次计算或改变精度。
- **SSE**：先 `POST /analysis/runs` 拿 `run_id`，再用 `fetch` + `ReadableStream` 解析 `event:`/`data:` 帧（`EventSource` 无法携带 `X-API-Key`）；断线后以 `run_id` 调 `GET /analysis/runs/{run_id}` 回放（上限 500 条事件）。
- **API Key**：存浏览器 `localStorage`（`finops.key`），请求头 `X-API-Key`；仅限内网/演示，生产由网关统一鉴权。
- **API Base**：`localStorage.finops.base`，默认 `/api/v1`，可在「设置」中改为跨域地址（需后端 CORS 允许）。
- **XSS**：Markdown 渲染前先 `escapeHtml`；表格/链接只允许白名单标签。
- 图表数据为空时渲染占位而不是报错。
- **表单兼容**：Chrome 110 的 `<label>` 点击转发会误触内部控件，所有表单字段使用 `div.field`（不把 `<select>`/`<button>`/`<input>` 包在 `<label>` 内）；表格统一包 `.table-wrap`。
- **长 ID 截断**：实例 ID/资源 ID 等长文本列使用 `.cell-ellipsis` 并附 `title` 全文提示，避免撑宽表格导致右侧成本列被挤出视口。
- **产品名称**：优先展示后端返回的云上 `product_name`，本地映射兼容演示 code（ecs/bailian/…）与真实账单 code（agentteams/sfm/lingma/sls/xtrace/…）。

## 4. 目录约定

```text
frontend/
├── index.html              # 单页外壳 + 导航 + 设置弹层
└── src/
    ├── main.js             # 路由、健康检查、设置表单
    ├── api/client.js       # 请求封装、SSE 解析、作业轮询、格式化
    ├── components/         # dom / state / table / kpi / chart / markdown
    ├── pages/              # overview / bills / costcenters / allocation / resources / analysis / knowledge / insights / monitoring
    └── styles/global.css   # 全局样式（深色主题 + 布局）
```

## 5. 验收挂钩

对应 `008-acceptance.md` AC-07 组与 AC-09 组；实测记录（Playwright、0 console error、截图）见 `docs/acceptance.md`。
