# tag.allocate_cost

| 字段 | 值 |
| --- | --- |
| Skill 名称 | `allocate_cost` |
| 实现文件 | `src/finops/skills/tag/allocate_cost.py` |
| 所属模块 | tag（标签分账） |
| 只读 | 是 |
| 需外部服务 | SQLite |

## 1. Skill 名称

`allocate_cost` —— 按指定标签键归集账期成本，未打标金额进入 `__UNALLOCATED__` 桶。

## 2. 功能说明

- 做什么：遍历账期账单，按 `tags[tag_key]` 分桶求和，输出各业务单元金额与占比、未分配金额与总额。
- 边界：不修改账单标签；不做多标签交叉分析；`mapping` 只做展示名替换，不影响分桶。
- 数据口径：
  - 标签键归一化匹配（仅保留字母数字并转小写，`CostCenter`/`cost_center`/`costcenter` 等价），精确键优先；
  - 账单标签缺失时按实例用资源快照标签兜底（账单标签优先，账户级账单不兜底）；
  - 分桶键缺失或为空串时归入 `__UNALLOCATED__`，展示为「未分配」；未分配按「产品 × 实例」拆解（API 返回 `unallocated_items`），Skill 输出保持汇总口径。

## 3. 使用场景

| 场景 | 典型提问 | 是否首选 |
| --- | --- | --- |
| 部门分账 | 「按 department 看各部门花了多少？」 | 是 |
| 环境分账 | 「prod 和 staging 各占多少成本？」 | 是（`tag_key=env`） |
| 分账覆盖率 | 「有多少钱没打标签？」 | 是（读 `unallocated_cost`） |

## 4. 输入参数

| 参数 | 类型 | 必填 | 默认 | 约束 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `period` | string | 是 | - | `YYYY-MM` | 账期 |
| `tag_key` | string | 是 | - | 非空 | 如 `department`、`env`、`CostCenter`（大小写与分隔符不敏感） |
| `mapping` | object? | 否 | `null` | 值→展示名 | 如 `{"data": "数据平台部"}` |

`tag_key` 由 `planner.pin_steps()` 从问题中解析（默认 `department`），LLM 不得改写。

## 5. 输出结果

```json
{
  "period": "2026-11",
  "tag_key": "department",
  "items": [
    {"tag_value": "data", "business_unit": "data", "cost": "6520.31", "share": "47.08"},
    {"tag_value": "__UNALLOCATED__", "business_unit": "未分配", "cost": "748.54", "share": "5.40"}
  ],
  "unallocated_cost": "748.54",
  "total": "13850.36"
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `items[].tag_value` | string | 原始标签值，未分配为 `__UNALLOCATED__` |
| `items[].business_unit` | string | 展示名（经 `mapping` 替换） |
| `unallocated_cost` | string | 未分配金额，报告层用于提示补齐标签 |

错误码：

| 错误码 | 触发条件 | Agent 侧处理 |
| --- | --- | --- |
| `INVALID_PERIOD` | 账期非法 | 提示 `YYYY-MM` |
| `BILL_NOT_SYNCED` | 账期无账单 | 标注并提示 `make sync` |

## 6. 调用规则

- 前置依赖：无。
- 可并行：`summarize_cost`、`idle_detection`、`detect_anomaly`。
- 幂等与去重：相同 `period`+`tag_key` 在一个 run 内只执行一次。
- 规划约束：`tag_key` 由代码覆盖，避免 LLM 编造不存在的标签键。
- 超时与重试：20s 超时，失败重试 1 次。

## 7. 注意事项

- 分账结果按金额降序，报告层最多展示 8 行。
- 标签键动态发现（过滤 `acs:` 系统标签）由 `/tags/allocation` 返回 `available_keys`，本 Skill 输出保持 `items`/`unallocated_cost`/`total` 契约。
- `__UNALLOCATED__` 是枚举常量（`domain/enums.py`），改名需同步 API 与前端。
- 标签治理建议（补标签、开标签策略）应由 `recommendations` 生成，本 Skill 不输出建议。
