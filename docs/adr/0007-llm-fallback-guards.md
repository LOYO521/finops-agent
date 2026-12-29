# ADR 0007：L2 评测驱动的 LLM 层不确定性兜底

- 状态：已采纳
- 日期：2026-12-30
- 相关：`src/finops/agent/runtime.py`、`src/finops/agent/scope_runtime.py`、`src/finops/agent/planner.py`、`eval/agent_eval.py`、`eval/cases/agent_cases.json`

## 背景

2026-12-29 建立 L2 Agent 成功率评测（18 条用例、6 项判分，见 `eval/README.md`）后，
三轮连跑（100% / 94.4% / 94.4%）暴露了 **LLM 层两类非确定性**，它们不报错、
但会让报告空转或答非所问：

1. **执行层跳过 tool-calling**：`plan` 事件有 6 个步骤，但 AgentScope 的 LLM
   对话层一个工具都没调（`tool_calls=0`），直接输出结论 → 报告只有兜底文案。
   复现：A03「上个月成本是多少」在 run3 稳定复现。
2. **规划层漏选/误选 skill**：
   - A04「帮我看看账单明细」被 LLM 判成 `summarize_cost`（而非 `query_bill`），
     连跑 3 次 2 对 1 错；
   - A10「看看有没有浪费的资源」被 LLM 反复调同类 skill（`idle_detection`×3、
     `list_resources`×3），8 次工具预算被烧光触发 `no_warning`。

## 决策

### 1. 执行层兜底：plan 非空 ⇒ 至少执行一个工具（确定性）

`AnalysisSession.run_planned_steps()` + `runtime.run_analysis()` 尾部：

```python
if used_llm and memory.calls == 0 and session.initial_steps:
    await session.run_planned_steps()   # 按 initial_steps 顺序调 run_skill()
```

- 复用 `run_skill()`，因此**预算、去重、事实钉死三道护栏照旧生效**；
- 只在 `used_llm=True` 且 `calls == 0` 时触发，不改变正常路径；
- 触发时打 `WARNING` 日志，可观测（`grep "未调用任何工具"`）。

### 2. 规划层兜底：关键词意图强制补步（与 ADR 0006 同源）

`planner._enforce_intent_keywords()`：在 `pin_steps()` 末尾执行。

- 问题命中 `_BILL_DETAIL_WORDS`（含「账单」「清单」「明细」等）而计划里没有
  `query_bill` 时，**代码层补一步**，并置于计划首位（`_dedup` 按 skill 去重，
  补步不会被截断掉）。
- 理由与 ADR 0006 一致：问题里的意图词属于**用户事实**，不能全交给模型判断。

### 3. 剩余不确定性：阈值也纳入钉死

`idle_detection` 的 `cpu_threshold_pct` / `days` 原先由 LLM 自由填写，
每轮略有不同就绕过了 `RunMemory` 的「skill+完整 payload」去重键 → 同类 skill 反复调用。
现将二者提为模块常量 `_IDLE_CPU_THRESHOLD_PCT = 5.0` / `_IDLE_DAYS = 7`，
在 `pin_steps()` 中强制覆盖（heuristic / trigger_catalog 同步引用同一常量）。

## 备选方案

| 方案 | 未采纳原因 |
| --- | --- |
| system prompt 加「必须先调工具」硬约束 | 依赖模型听话，不可复现；本次要的是确定性护栏 |
| 把去重键从「skill+payload」改成「skill」 | 会误伤 `list_resources` 分页等合法重复调用 |
| 只在 planner 层加校验重试 LLM | 增加延迟与成本，且同样不收敛 |
| 放宽 `no_warning` 判分 | 会掩盖真实问题，违背评测「严格口径」原则 |

## 影响

- **收益**：A03（tool_calls=0）、A04（选错 skill）、A10（重复调用）三条已知缺陷
  全部转 pass；18 条用例成功率 94.4% → 100%，平均工具调用 2.0 → 2.78。
- **代价**：兜底逻辑会在 LLM 失灵时多跑一轮工具（最多 6 次，受预算约束）；
  每个新增 Skill 若含事实参数，必须同步 `pin_steps`，否则可能重新绕过去重。
- **可观测**：`docker logs finops-api | grep "未调用任何工具"` 可看兜底触发次数。
- **测试**：`tests/unit/test_agent_runtime.py` 新增 4 条
  （`test_session_run_planned_steps_*` ×3 + `test_runtime_backfills_when_llm_skips_tool_calling`）。
- **遗留**：A17/A18（「你好」「今天天气怎么样」）LLM planner 会返回 6 步全量计划并真实执行，
  用例虽判 pass，但语义上不该给问候语跑成本分析。后续可加「意图命中为空时计划应为空」的规则。
