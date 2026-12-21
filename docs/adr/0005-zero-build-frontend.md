# ADR 0005：前端零构建（原生 ES Modules + 手写 SVG）

- 状态：已采纳
- 日期：2026-12

## 背景

看板要展示账单趋势、成本中心分账、资源归属链（图谱）。常规做法是
React/Vue + ECharts + 打包。但这台机器是 **2 核 2G 的 ECS**，跑着
Milvus、Neo4j、MinIO、etcd 等 7 个容器，内存常年在边缘。

再引入 Node 构建链（npm install / vite build）意味着：

- 多一个运行时、多几百 MB 依赖
- 每次改前端要 build、要管理等
- 构建产物与 API 的版本容易错配

## 决策

**零构建**：`frontend/` 直接是静态文件，FastAPI 用 `StaticFiles` 挂载在 `/`。

- 原生 **ES Modules**（`<script type="module">`，浏览器原生加载）
- 手写 **SVG** 画图（不需要 ECharts）
- 组件化用最朴素的 `components/{chart,dom,kpi,table,markdown,state}.js`
- 页面按路由分文件：`pages/{overview,bills,resources,tag,graph,knowledge,...}.js`

**缓存**：`NoCacheStaticFiles` 给静态资源打 `Cache-Control: no-cache`，
浏览器每次走 ETag 校验——否则发版后浏览器会用旧 JS，界面显示成「数据为空」，
和后端新策略对不上（踩过这个坑）。

## 后果

✅
- 零运行时依赖：没有 Node、没有 npm、没有打包步骤
- 发版就是改文件；和 API 同源，不存在跨域
- 省下几百 MB 内存和几十秒构建

⚠️
- 没有组件框架，复杂交互要手写（状态管理、事件绑定靠 `components/state.js`）
- 图表能力靠自己维护 SVG 布局（简单柱状/折线够用，复杂图表不行）
- 没有 TypeScript；JS 出错靠浏览器 console

## 什么时候应该反过来

如果页面交互复杂到需要表单校验、复杂状态机、多个弹窗自由组合，
或者图表复杂到需要 zoom/brush/tooltip，那就该换构建链。
**现在没到这一步。**
