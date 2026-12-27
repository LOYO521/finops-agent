# analysis.detect_anomaly

| 字段 | 值 |
| --- | --- |
| Skill 名称 | `detect_anomaly` |
| 实现文件 | `src/finops/skills/analysis/detect_anomaly.py` |
| 所属模块 | analysis（成本分析） |
| 只读 | 是 |
| 需外部服务 | SQLite |

## 1. Skill 名称

`detect_anomaly` —— 检测账期成本异常：`baseline` 模式以近 30 天为基线按维度检测 sigma 偏离；`daily` 模式逐日检测日环比骤增与滚动基线 3σ 上穿。

## 2. 功能说明

- 做什么：把账单按维度（`product`/`instance`/`tag`）聚合成「日成本序列」，取账期前 30 天为基线，比较账期日均与基线的偏移（sigma 与百分比）。
- 边界：不做归因到具体操作事件；无基线的 key（新资源）不参与判定；不修改数据。
- 数据口径：基线窗口为 `period_start - 30d` 到 `period_end`；`sigma = (实际日均 - 基线日均) / 基线标准差`；基线方差为 0 时按 999 处理。

## 3. 使用场景

| 场景 | 典型提问 | 是否首选 |
| --- | --- | --- |
| 异常排查 | 「11 月有没有费用突增？」 | 是 |
| 单实例波动 | 「i-2zeecs0001 这个月花费异常吗？」 | 是（`dimension=instance`） |
| 标签级异常 | 「哪个部门的成本偏离最大？」 | 是（`dimension=tag`） |

## 4. 输入参数

| 参数 | 类型 | 必填 | 默认 | 约束 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `period` | string | 是 | - | `YYYY-MM` | 待检测账期 |
| `mode` | string | 否 | `baseline` | `baseline`/`daily` | 检测模式 |
| `dimension` | string | 否 | `product` | baseline：`product`/`instance`/`tag`；daily：`product`/`instance` | 聚合维度 |
| `threshold_sigma` | float | 否 | `2.0` | `>0` | baseline 模式触发阈值（绝对值） |
| `mom_threshold_pct` | number | 否 | `30` | `>0` | daily 模式日环比阈值（%） |
| `sigma_threshold` | number | 否 | `3` | `>0` | daily 模式滚动基线 sigma 阈值 |

`mode`/`dimension`/阈值由 `planner.pin_steps()` 按问题关键词钉死：命中日成本/单日/逐日等词走 `daily` 并固定 30%/3σ，否则走 `baseline` 固定 `dimension∈{product,instance,tag}` 与 2σ。

## 5. 输出结果

```json
{
  "period": "2026-11",
  "dimension": "product",
  "mode": "baseline",
  "anomalies": [
    {"key": "ecs", "expected": "412.35", "actual": "516.67", "delta_pct": "25.30", "sigma": "3.12"}
  ]
}
```

`mode="daily"` 输出额外包含 `mom_threshold_pct`、`sigma_threshold`，每条异常包含 `date,key,product_code,product_name,instance_id,expected,actual,baseline_avg,prev_day_cost,delta_pct,sigma,triggers:[mom|sigma],reason`。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `expected` | string | 基线均值/日均成本（元） |
| `actual` | string | 实际成本（元） |
| `delta_pct` | string | 相对基线变化百分比（daily 可空） |
| `sigma` | string | 标准差倍数，baseline 按绝对值降序 / daily 按日期升序 |

错误码：

| 错误码 | 触发条件 | Agent 侧处理 |
| --- | --- | --- |
| `INVALID_PERIOD` | 账期非法 | 提示 `YYYY-MM` |
| `INVALID_DIMENSION` | 维度不在枚举 | 代码层已回落为 `product` |
| `BILL_NOT_SYNCED` | 基线+账期均无账单 | 标注数据不足 |

## 6. 调用规则

- 前置依赖：建议先有 `summarize_cost` 提供总量上下文。
- 可并行：`allocate_cost`、`idle_detection`。
- 幂等与去重：相同 `period`+`dimension` 在一个 run 内只执行一次。
- 规划约束：`dimension` 与 `period` 由代码覆盖。
- 超时与重试：20s 超时，失败重试 1 次。

## 7. 注意事项

- 历史账单不足 30 天时基线按实际天数计算，sigma 解释力下降，报告需注明。
- `sigma=999` 表示基线无波动但实际偏离，非真实标准差，展示时应避免过度解读。
- 异常不等于浪费，仅为复核入口；下结论须结合 `search_best_practice` 与人工确认。
