# resource.idle_detection

| 字段 | 值 |
| --- | --- |
| Skill 名称 | `idle_detection` |
| 实现文件 | `src/finops/skills/resource/idle_detection.py` |
| 所属模块 | resource（资源） |
| 只读 | 是 |
| 需外部服务 | SQLite + `config/idle_rules.yaml` |

## 1. Skill 名称

`idle_detection` —— 按 YAML 规则识别疑似闲置资源，每条结果附原因与证据。

## 2. 功能说明

- 做什么：加载 `config/idle_rules.yaml`，对资源 `metrics` 逐条比对阈值，命中即产出「资源 + 原因 + 证据」。
- 边界：只做「疑似」判定，不执行停机/释放；不做费用估算（报告层不折算节省金额）。
- 数据口径：规则形如 `{id, resource_type, field, op, value, reason}`；`op` 支持 `>= > <= < == !=`。

## 3. 使用场景

| 场景 | 典型提问 | 是否首选 |
| --- | --- | --- |
| 低负载识别 | 「哪些 ECS 长期 CPU 很低？」 | 是 |
| 停机资源 | 「有没有停机很久还在计费的机器？」 | 是 |
| 成本总览 | 「11 月总成本？」 | 否（用 `summarize_cost`） |

## 4. 输入参数

| 参数 | 类型 | 必填 | 默认 | 约束 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `resource_type` | string? | 否 | `null` | 大小写不敏感 | `ecs`/`rds` 等 |
| `cpu_threshold_pct` | float | 否 | `5.0` | `0..100` | 覆盖规则 `ecs_low_cpu` 的阈值 |
| `days` | int | 否 | `7` | `1..90` | 覆盖规则 `ecs_stopped` 的天数 |

## 5. 输出结果

```json
{
  "items": [
    {
      "resource_id": "i-2zeecs0002",
      "resource_type": "ecs",
      "reason": "近 7 天 CPU 均值低于 5%",
      "evidence": {"rule_id": "ecs_low_cpu", "field": "cpu_avg_pct", "value": 3.1, "threshold": 5.0}
    }
  ],
  "rules_applied": 3
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `items[].reason` | string | 规则内的中文原因，可直接展示 |
| `items[].evidence` | object | 规则 ID、字段、实际值、阈值 |
| `rules_applied` | int | 本次加载的规则条数，便于判断配置是否生效 |

错误码：无业务错误码；配置文件缺失时等价于 0 条规则，`rules_applied=0`。

## 6. 调用规则

- 前置依赖：无（资源已由 `scripts/seed_demo_data.py` 或同步任务落库）。
- 可并行：`summarize_cost`、`allocate_cost`、`detect_anomaly`。
- 幂等与去重：相同参数在一个 run 内只执行一次。
- 规划约束：`resource_type` 由代码 `strip().lower()` 归一；阈值由问题上下文决定，LLM 不得虚构。
- 超时与重试：20s 超时，失败重试 1 次。

## 7. 注意事项

- 闲置是「疑似」结论，报告措辞必须保留「疑似」，不得直接建议删除生产资源。
- 同一资源可命中多条规则，报告层按资源去重展示。
- 修改 `idle_rules.yaml` 后无需重启（每次调用重新读取），但需保证 YAML 中 `field` 与资源 `metrics` 键一致。
