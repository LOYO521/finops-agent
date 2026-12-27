# 004 · Agent 设计

> 状态：Implemented · 实现：`src/finops/agent/`（AgentScope 2.x）· 工具来源：`src/finops/skills/registry.py`
> 说明：编排基于 **AgentScope 2.x**（`agentscope.agent.Agent` + `Toolkit/FunctionTool` + `ChatModelBase` + `MiddlewareBase` + `AgentState`），保留 `plan → act → observe → reflect → final` 流程与事件契约；组件落点见 `GET /api/v1/insights/overview` 的 `agentscope_mapping`。

## 1. 设计目标

- **数字必须可追溯**：Agent 不生成金额，所有数字来自 skills 的工具返回，提示词中强制引用。
- **可测试**：planner/executor 纯逻辑，LLM 客户端可替换为 fake。
- **可中断**：每个事件写入 `analysis_runs.events`，支持 SSE 回放与断线重连。

## 2. 组件

| 组件 | 职责 |
|------|------|
| `scope_runtime.py` | AgentScope 装配：`PolicyChatModel(ChatModelBase)` 与 DashScope/DeepSeek 模型、`AnalysisSession`（预算/去重/事实钉死/reflect 状态机）、`FinOpsMiddleware`、9 个 `FunctionTool` 注册进 `Toolkit`、`build_agent` |
| `runtime.py` | 消费 `Agent.reply_stream` 事件流并桥接 `tool` 事件；真实模型异常回退策略模型；调用 `reporter.compose` 输出 delta/citations/final/done |
| `planner.py` | 任务分解（意图：成本归因/优化建议/预算查询/标签治理/知识问答）；首轮用 `prompts/system/agent_system.md` + 工具清单生成步骤；`reflect` 规则补充；`pin_steps` 事实钉死：账期/时间窗口/标签键/异常维度与模式（`baseline|daily`）及阈值（`threshold_sigma`/`mom_threshold_pct`/`sigma_threshold`）由代码覆盖，LLM 篡改数值无效 |
| `executor.py` | 调用 skill、超时控制、失败重试（≤1 次）、结构化错误 |
| `memory.py` | 会话状态（步骤、已调用工具、中间结果），防止重复调用；预算与引用上限 |
| `reporter.py` | 确定性报告拼装（不调用 LLM） |
| `schemas.py` | `AgentState / PlanStep / ToolCall / ToolResult / AgentEvent` |

## 3. 工具清单（由 skills 注册表生成，节选）

| skill | 何时使用 | 只读 |
|-------|----------|------|
| `query_bill` | 需要账单明细或按产品/实例的费用 | ✓ |
| `summarize_cost` | 需要账期汇总、趋势 | ✓ |
| `list_resources` | 需要资源清单/标签 | ✓ |
| `idle_detection` | 需要识别疑似闲置资源 | ✓ |
| `tag_audit` | 需要审计标签覆盖率/未分配成本窗口 | ✓ |
| `allocate_cost` | 需要按标签归集/分账 | ✓ |
| `search_best_practice` | 需要 FinOps 方法或优化建议依据 | ✓ |
| `detect_anomaly` | 需要定位成本突增/异常（支持 `mode=baseline` 与 `mode=daily`：日环比 >30% 或 >3σ，定位产品/实例） | ✓ |
| `recommendations` | 需要综合给出优化动作（仅 reflect 追加） | ✓ |

> 全部 skill 在运行时由 `scope_runtime._make_function_tool` 包装为 AgentScope `FunctionTool`（`permission=ALLOW`、`is_read_only`、顺序执行）并注册进 `Toolkit`。
>
> 触发规则同源暴露：`planner.trigger_catalog()` / `planner.reflect_candidates()` 供 `GET /api/v1/insights/overview` 与 `POST /api/v1/insights/plan-preview` 使用，前端「技术透视」页展示关键词、LLM 规划与 reflect 追加时机。

## 4. 状态机

```
idle ──start──▶ planning ──plan_ready──▶ acting ──tool_done──▶ observing
                    ▲                                            │
                    │                                            ▼
                 reflecting ◀──need_more_steps───────────────────┤
                    │                                            │
                    └──final──▶ done（输出结论 + 引用）          └──max_rounds──▶ failed
```

## 5. 编排流程（典型问题：「11 月哪些部门成本超支？」）

1. **plan**：拆解为 查询账单 → 标签归集 → 检索超支治理实践 → 汇总建议
2. **act**：依次调用 `summarize_cost(period)` → `allocate_cost(period, tag_key)` → `search_best_practice(query)`
3. **observe**：校验每步输出（金额一致性：分账合计 ≈ 账期总额，允许 ±0.01 舍入）
4. **reflect**：若未覆盖问题，追加步骤（如 `detect_anomaly`）
5. **final**：结构化输出
   ```json
   {
     "answer_markdown": "...",
     "evidence": [{"skill":"summarize_cost","params":{...}}],
     "citations": [{"source":"...","title":"..."}]
   }
   ```

## 6. 约束（由 `FinOpsMiddleware` 注入系统提示，工具层与 reporter 硬实现；`prompts/system/guardrails.md` 为预留提示词）

- 只允许调用注册表中的只读 skills；写操作（重启/删除资源）一律拒绝。
- 金额格式统一两位小数 + 千分位；不确定时明确说「数据未同步」而非猜测。
- 回答中每个关键结论必须挂 1 个 evidence 或 citation。
- 单次分析工具调用上限 8 次，超出则输出已有结论并标注「分析未完全覆盖」。
- 反思最多 2 轮；单步 20s 超时；失败重试 1 次；`RunMemory.seen()` 同参去重；结论引用知识库片段挂 `[引用:doc_id]`；缺数/失败写入 `warnings` 与报告「数据说明」。

## 7. 验收挂钩

对应 `008-acceptance.md` 中 AC-05 组：
- AC-05.1 数字与 SQLite 直查结果完全一致；
- AC-05.2 断流后 30s 内可从 `analysis_runs` 回放完整事件；
- AC-05.3 无证据结论占比为 0。
