# ADR 0001：前端采用零构建（HTML + CSS + ES Modules）

- 状态：已采纳
- 日期：2026-12-12
- 相关：`frontend/`、`specs/007-frontend-spec.md`、`src/finops/main.py`

## 背景

spec 007 最初规划 Vite + React + TypeScript + ECharts。实际约束：

1. 项目定位是可本地部署的演示/工程样板，不希望引入 Node 工具链与额外构建步骤；
2. 前端只消费 9 组只读接口 + 一条 SSE 流，交互复杂度低；
3. Docker 多阶段构建需要 Nginx 或静态资源合并，增加部署面；
4. 演示机可能离线，`npm install` 不可用。

## 决策

前端改为「免构建」：原生 ES Modules + 手写组件 + 手写 SVG 图表，由 FastAPI `StaticFiles` 同源托管。

- 目录：`frontend/index.html` + `src/{api,components,pages,styles}`；
- 路由：hash 路由（`#/`、`#/bills`…），零依赖；
- 图表：`components/chart.js` 输出 SVG（折线/柱状/环形），不引入 ECharts；
- Markdown：`components/markdown.js` 先转义再渲染，避免 XSS；
- SSE：`fetch` + `ReadableStream` 解析（需要携带 `X-API-Key`，EventSource 不支持自定义头）。

## 备选方案

| 方案 | 未采纳原因 |
| --- | --- |
| Vite + React + ECharts | 需 Node 运行时与构建产物挂载，演示环境成本高 |
| 服务端模板（Jinja2） | 交互（SSE 增量渲染、筛选联动）需要大量手写 JS，收益低 |
| EventSource + Cookie 鉴权 | 需要额外会话机制，与当前 API Key 模型冲突 |

## 影响

- 收益：`docker build` 单镜像交付；无 Node 依赖；离线可用；首屏请求数少。
- 代价：缺少组件化与类型检查，复杂交互扩展成本高；图表能力有限。
- 触发重新评估的条件：需要多页表单、复杂图表、国际化或前端团队协作时，按 spec 007 原方案迁移，接口契约不变。
