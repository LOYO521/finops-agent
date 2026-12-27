# billing.query_bill

| 字段 | 值 |
| --- | --- |
| Skill 名称 | `query_bill` |
| 实现文件 | `src/finops/skills/billing/query_bill.py` |
| 所属模块 | billing（账单） |
| 只读 | 是 |
| 需外部服务 | SQLite |

## 1. Skill 名称

`query_bill` —— 查询日期区间内的账单明细，可按产品与实例过滤。

## 2. 功能说明

- 做什么：按 `start`/`end` 闭区间取账单行，可选 `product_code`、`instance_id` 过滤，返回明细与合计。
- 边界：不做聚合分组、不做标签归集、不写库。
- 数据口径：日期为自然日；金额两位小数字符串；币种取首行 `currency`，缺省 `CNY`。

## 3. 使用场景

| 场景 | 典型提问 | 是否首选 |
| --- | --- | --- |
| 明细核对 | 「11 月 3 日 ecs 花了多少？」 | 是 |
| 单实例成本 | 「i-2zeecs0002 本月账单明细」 | 是 |
| 总览类问题 | 「11 月总成本是多少？」 | 否（用 `summarize_cost`） |

## 4. 输入参数

| 参数 | 类型 | 必填 | 默认 | 约束 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `start` | date | 是 | - | `YYYY-MM-DD` | 起始日（含） |
| `end` | date | 是 | - | `>= start` | 结束日（含） |
| `product_code` | string? | 否 | `null` | 小写产品码 | 如 `ecs`、`rds`、`oss` |
| `instance_id` | string? | 否 | `null` | - | 精确匹配 |

区间由 `planner.pin_steps()` 从账期推导为整月首末日并强制覆盖。

## 5. 输出结果

```json
{
  "items": [
    {"bill_date": "2026-11-01", "product_code": "ecs", "product_name": "云服务器 ECS", "product_category": "计算", "instance_id": "i-2zeecs0001", "cost": "186.40", "currency": "CNY"}
  ],
  "total_cost": "353.81",
  "currency": "CNY"
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `items[].cost` | string | 单条账单金额（元） |
| `items[].product_name` | string | 产品中文展示名（优先云上 ProductName，其次兜底映射） |
| `items[].product_category` | string | 产品所属阿里云官方一级分类，未收录归「其他」 |
| `total_cost` | string | 过滤后合计 |

错误码：

| 错误码 | 触发条件 | Agent 侧处理 |
| --- | --- | --- |
| `BILL_NOT_SYNCED` | 区间内无账单 | 标注数据缺口，不编造明细 |

## 6. 调用规则

- 前置依赖：无。
- 可并行：`list_resources`、`search_best_practice`。
- 幂等与去重：相同区间与过滤条件在一个 run 内只执行一次。
- 规划约束：`start`/`end` 由代码按账期覆盖，LLM 不得自行改写。
- 超时与重试：20s 超时，失败重试 1 次。

## 7. 注意事项

- 明细可能很长，报告层最多展示 `MAX_TABLE_ROWS` 行，避免刷屏。
- `instance_id` 过滤为空结果时同样抛 `BILL_NOT_SYNCED`，需在回答中说明是过滤条件导致。
- 金额不得在报告层二次求和，合计以 `total_cost` 为准。
