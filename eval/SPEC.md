# Agent 回归评测规范 v1（agent-eval-kit）

> 本文件是**方法论层**的规范，与具体项目无关。`finops-agent` 是它的第一个实现。
> 目的：让「Agent 产品回归评测」有一套可复用、可评审、可迁移的口径。
> 作者：小技 ｜ 2026-12-30

## 0. 定位：这是产品回归，不是模型 benchmark

| | 模型 benchmark（lm-eval / MMLU） | 本规范（agent-eval-kit） |
|---|---|---|
| 评什么 | 模型本身的能力 | **我这条链路有没有退步** |
| 基线 | 别人的分数 | **自己的历史结果** |
| 换模型 | 重跑，分数可比 | 重跑，看回归即可 |
| 判分 | 答案匹配 | **确定性断言 + 逐条 AND** |

⚠️ **不要拿它去跟 MMLU 比高低**，也不要指望它评开放问题——开放问题留给 L3（LLM-as-judge，按季度人工跑）。

## 1. 六条规范（可标准化部分）

### 规范 1 · 用例 schema 必须机检

新用例进 CI 前必须先过 `eval/validate_cases.py`。

```json
{
  "id": "A04",
  "category": "billing",
  "question": "帮我看看账单明细",
  "expected_skills": ["query_bill"],
  "forbidden_skills": ["summarize_cost"],
  "must_contain": ["1234.56"],
  "min_md_len": 80,
  "expect_fail": false,
  "fail_note": "",
  "note": "修法记录"
}
```

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | ✅ | 唯一，形如 `A01` |
| `category` | ✅ | billing / tagging / resource / analysis / knowledge / multi / guard |
| `question` | ✅ | 用户原话；guard 类允许短句 |
| `expected_skills` | ✅ | 必须被调用的 skill；**guard 类可为空** |
| `forbidden_skills` | | 不该出现的 skill（抓答非所问）；与 expected 不相交 |
| `must_contain` | | 报告里必须出现的字样（**抓编造数字**） |
| `min_md_len` | | 报告长度下限 |
| `expect_fail` / `fail_note` | | 已知缺陷标记，`expect_fail=true` 时 **fail_note 必填** |
| `expect_nonempty_toolcalls` | | 默认 true；guard 类可设 false（允许零调用） |

**校验规则**（`validate_cases.py` 实现，14 条自测）：
- `expected_skills` 非空 **除非 category=guard**；guard 空 expected 时必须给 `forbidden_skills` 或 `expect_nonempty_toolcalls=false`
- `expected_skills` ∩ `forbidden_skills` 必须为空
- `expect_fail=true` 必须配 `fail_note`
- `--strict` 额外查：id 格式、category 在允许集合、question 长度（guard 豁免）
- ⚠️ 校验器自身也要有单测——否则「schema 校验」是假门禁

### 规范 2 · 判分：逐条 AND，不给加权分

一次 run 必须**六项全过**才算 pass，任何一项挂就记 fail 并在 `fail_reason` 标出是哪一项。

| # | 维度 | 判定 |
|---|---|---|
| 1 | `run_ok` | `status == done`，无超时/异常 |
| 2 | `plan_ok` | 覆盖 `expected_skills`；`forbidden_skills` 一个都没有 |
| 3 | `tools_ok` | 所有 tool 事件 `status == ok` |
| 4 | `no_warning` | `warnings == []`（预算耗尽 / skill 报错都会进这里） |
| 5 | `report_ok` | 长度 ≥ min_md_len + 含必需章节 + `must_contain` 全部命中 |
| 6 | `not_idle` | `tool_calls >= 1`（除非用例明确 `expect_nonempty_toolcalls=false`） |

**为什么不给加权分**：加权分会让「报告写得好但数字是编的」拿 80 分，而那恰恰是最该拦的。`must_contain` 数字断言就是拦它的（对应 ADR 0002「金额只能取自 Skill 输出」）。

### 规范 3 · 已知缺陷分层，不做屏蔽

```
known_fail  # 已登记 expect_fail 的失败 —— 不计入回归告警
new_fail    # 未登记的失败 —— 真回归信号，CI 只卡这个
```

- 新失败 → 判断是环境抖动还是代码回归 → 是缺陷就打 `expect_fail` + `fail_note` → 修好后**必须摘掉** `expect_fail`
- **绝不复用「删用例」或「标 skip」**来消失败
- 原则：**修好不摘标 = 谎报**。当前状态：`expect_fail` 已清空（0 条）

### 规范 4 · 回归门禁

```bash
python3 eval/agent_eval.py --fail-under 0.90     # 成功率低于阈值 -> 退出码 1
python3 eval/agent_eval.py --compare <旧结果>.json  # 只报「新失败 / 已修复」
python3 eval/agent_eval.py --replay <结果>.json     # 不调 LLM，只重判
```

- `--fail-under` 锚在**中位数基线**，不是最好那一轮（见规范 5）
- `--replay` 负责把「判分器 bug」和「模型输出漂移」分开——排查时先用它

### 规范 5 · 稳定性：连跑 3 次取中位数

单轮结果不是基线。**同一套代码跑 3 次，取中位数当基线**，记录区间。

```
基线：中位数 94.4%（17/18），区间 94.4%–100%，平均工具调用 ~2.0
```

原因：LLM 输出有随机性，单轮 100% 可能是运气。`--fail-under 0.90` 留了噪声余量。

### 规范 6 · 环境健康前置检查

评测前先确认依赖健康，否则会撞出假失败：

```bash
docker ps | grep milvus                    # 必须 Up 超过 2 分钟
docker inspect milvus | grep RestartCount  # 重启次数暴涨 = 不稳
```

实测：milvus `RestartCount=24`、1.7GB 内存只剩 ~470MB 时，重启窗口内跑评测必撞 `MILVUS_UNAVAILABLE`，造成 A13 假失败（单独重跑通过）。

## 2. 阈值必须锚在代码里（最普适的一条经验）

**LLM 的自由参数会破坏评测的可复现性。**

实例（A10）：`idle_detection` 的 `cpu_threshold_pct` / `days` 由 LLM 每轮自由填，5.0 和 6.0 会让去重键变化 → 同一轮重复调用 → 8 次预算烧光 → `no_warning` 挂。

**修法**：把关键参数提为模块常量，并在 `pin_steps()` 里强制覆盖：

```python
_IDLE_CPU_THRESHOLD_PCT = 5.0
_IDLE_DAYS = 7

def pin_steps(steps):
    for s in steps:
        if s.get("skill") == "idle_detection":
            s["args"]["cpu_threshold_pct"] = _IDLE_CPU_THRESHOLD_PCT
            s["args"]["days"] = _IDLE_DAYS
```

> 推论：任何影响**去重键 / 预算消耗 / 判分口径**的 LLM 参数，都应该在代码层固定，而不是靠 prompt 约束模型听话。

## 3. 目录结构（kit 骨架）

```
eval/
├── cases/agent_cases.json      # 用例集（机检）
├── validate_cases.py           # schema 校验器
├── agent_eval.py               # 判分 + 跑数 + 对比
├── run_agent_eval.sh           # 一键跑（部署环境相关）
├── README.md                   # 项目侧口径 + 基线 + 踩坑
└── results/                    # 结果落盘（gitignore）
tests/unit/test_validate_cases.py  # 校验器自测
```

**迁移到别的项目**要换的只有：`cases/agent_cases.json`（题目）、`agent_eval.py` 里取数的适配层（`run_via_api` / `run_via_ssh`）、`CHECKS` 的判定细节。规范 1–6 不动。

## 4. 什么时候用这套 / 什么时候别用

| 场景 | 用吗 |
|---|---|
| 改 prompt / 换模型 / 改 skill 逻辑后的回归 | ✅ 正是为此设计 |
| 评「模型本身强不强」 | ❌ 用 lm-eval |
| 评开放问题的回答质量 | ❌ 用 LLM-as-judge（RAGAS/DeepEval），按季度 |
| 评检索召回 | ➖ 另起 L1（`run_eval.py`） |
| 只有 5 条用例就想上 CI | ⚠️ 先扩到 ≥15 条、覆盖 ≥5 类，否则噪声吃掉信号 |

## 5. 已知弱点（诚实记录）

| 弱点 | 状态 |
|---|---|
| 语义判分缺失 | A17/A18（「你好」「天气」）LLM planner 给 6 步全量计划并**真执行**，判分器判 pass 但语义不该跑成本分析。已列 ADR 0007 遗留 |
| 用例只有 18 条 | 采样噪声；`--replay` 能降判分噪声，降不了 LLM 随机性 |
| 无 L3 | 报告可读性、引用可追溯性未自动化断言 |
| 依赖真实 LLM | 每轮消耗 DashScope 额度，不能高频跑（4~5 分钟/轮） |

## 6. 演进路线

```
短期  → 本规范 + schema 校验进 CI（validate_cases.py 已有）
中期  → 抽成 agent-eval-kit 模板，脱掉 finops 特有断言
长期  → 开源 + 工程博客，用例集私有、框架公开
```
