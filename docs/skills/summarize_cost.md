# billing.summarize_cost

| 字段 | 值 |
| --- | --- |
| Skill 名称 | `summarize_cost` |
| 实现文件 | `src/finops/skills/billing/summarize_cost.py` |
| 所属模块 | billing（账单） |
| 只读 | 是 |
| 需外部服务 | SQLite |

## 1. Skill 名称

`summarize_cost` —— 汇总账期总成本与按云产品的金额分布。

## 2. 功能说明

- 做什么：按 `period` 计算账单总成本（`pretax_amount` 之和），并按 `product_code` 分组输出金额与占比。
- 边界：不做标签归集（用 `allocate_cost`）、不做异常判定（用 `detect_anomaly`）、不写库。
- 数据口径：账期为自然月 `YYYY-MM`；金额为两位小数字符串；占比保留两位小数（`share_of`）。

## 3. 使用场景

| 场景 | 典型提问 | 是否首选 |
| --- | --- | --- |
| 账期总览 | 「2026-11 一共花了多少钱？」 | 是 |
| 成本构成 | 「11 月成本主要花在哪些产品上？」 | 是 |
| 环比分析 | 「这个月比上月贵了多少？」 | 先调用两次本 Skill 对比 |

## 4. 输入参数

| 参数 | 类型 | 必填 | 默认 | 约束 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `period` | string | 是 | - | `^\d{4}-(0[1-9]\|1[0-2])$` | 账期，如 `2026-11` |

`period` 由 `planner.pin_steps()` 以问题解析结果强制覆盖，LLM 不得改写年份。

## 5. 输出结果

```json
{
  "period": "2026-11",
  "total": "13850.36",
  "by_product": [
    {"product_code": "ecs", "product_name": "云服务器 ECS", "product_category": "计算", "cost": "7749.97", "share": "55.96"},
    {"product_code": "rds", "product_name": "云数据库 RDS", "product_category": "数据库", "cost": "3958.20", "share": "28.58"}
  ],
  "currency": "CNY"
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `total` | string | 账期总成本（元，两位小数） |
| `by_product[].cost` | string | 产品维度金额 |
| `by_product[].product_name` | string | 产品中文展示名（优先云上 ProductName，其次兜底映射） |
| `by_product[].product_category` | string | 产品所属阿里云官方一级分类，未收录归「其他」 |
| `by_product[].share` | string | 占比百分数，如 `55.96` 表示 55.96% |

错误码：

| 错误码 | 触发条件 | Agent 侧处理 |
| --- | --- | --- |
| `INVALID_PERIOD` | 账期格式非法 | 提示用户给出 `YYYY-MM` |
| `BILL_NOT_SYNCED` | 该账期无账单 | 报告中标注并提示 `make sync` |

## 6. 调用规则

- 前置依赖：无。
- 可并行：`allocate_cost`、`detect_anomaly`、`idle_detection`、`list_resources`。
- 幂等与去重：相同 `period` 在一个 run 内只执行一次。
- 规划约束：`period` 由代码钉死，与 `RunMemory.period` 一致。
- 超时与重试：20s 超时，失败重试 1 次。

## 7. 注意事项

- 报告中的「总成本」只允许取自本 Skill 的 `total`，禁止 LLM 自行累加。
- 账期无数据时返回 `BILL_NOT_SYNCED`，不得以 0 元作为结论。
- 新增产品维度需先在 `bills_repo.sum_by_product` 中支持。
