# ADR 0002：LLM 只做规划与措辞，事实参数由代码钉死

- 状态：已采纳
- 日期：2026-12-12
- 相关：`src/finops/agent/planner.py`、`src/finops/agent/reporter.py`、`specs/004-agent-design.md`

## 背景

接入真实 LLM（DashScope qwen-plus）后，验收中观察到三类偏差：

1. 问题写「2026-11」，规划结果却是 `period=2024-11`；
2. 首轮规划直接生成 `recommendations`，并自带虚构的 `findings` 与 `evidence_ref`；
3. 传入 `resource_type="ECS"`，而库内为小写，导致闲置识别返回 0 条。

这些偏差不会报错，却会产出**看似合理但错误**的报告，是本系统最危险的失败模式。

## 决策

1. `planner.pin_steps()`：对每一步的已知事实参数强制覆盖
   - 所有含 `period` 的入参 → 问题解析出的账期；
   - `query_bill` 的 `start`/`end` → 账期首末日；
   - `allocate_cost.tag_key` → 问题解析（默认 `department`）；
   - `detect_anomaly.dimension` → 白名单 `{product, instance, tag}`，非法值回落 `product`。
2. `_EXECUTION_DEPENDENT_SKILLS = {"recommendations"}`：从 LLM 规划结果中剔除，只能由 `reflect()` 基于 `RunMemory` 中真实结果追加。
3. `reporter.compose()`：报告中的金额/占比只从 Skill 输出读取，不调用 LLM 生成数字。
4. Skill 内部做输入归一（如 `resource_type.strip().lower()`），不依赖 LLM 输出规范。

## 备选方案

| 方案 | 未采纳原因 |
| --- | --- |
| 提示词约束 + few-shot | 无法保证；复测仍出现年份幻觉 |
| 规划后校验并重试 LLM | 增加延迟与成本，且不保证收敛 |
| 完全放弃 LLM，纯启发式规划 | 复杂问题覆盖不足；LLM 在步骤选择上仍有价值 |

## 影响

- 收益：账期、维度、标签键等事实不再受模型波动影响；建议必须可追溯；新增单测覆盖三条回归。
- 代价：LLM 不能自由探索非白名单维度；新增事实类参数需同步扩展 `pin_steps` 与单测。
- 约束：任何新增 Skill 若含事实参数，必须同时补充 `pin_steps` 规则和「LLM 编造也不生效」的测试。
