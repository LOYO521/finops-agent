# resource.tag_audit

| 字段 | 值 |
| --- | --- |
| Skill 名称 | `tag_audit` |
| 实现文件 | `src/finops/skills/resource/tag_audit.py` |
| 所属模块 | resource（资源） |
| 只读 | 是 |
| 需外部服务 | SQLite + `config/tag_policy.yaml` |

## 1. Skill 名称

`tag_audit` —— 查询今天/本周/本月/上月新增资源及其标签健康状况（缺失必填键、非法值），只读。

## 2. 功能说明

- 做什么：按命名窗口（`today` / `this_week` / `this_month` / `last_month`）查询新增资源，逐条按 `config/tag_policy.yaml` 评估标签健康度。
- 新增判定：`COALESCE(created_at, first_seen_at)` 落在窗口 `[start, end)` 内——优先用云端创建时间，缺失时回退首次入库时间。
- 边界：只读巡检，不修改标签、不写云上；修复走 `POST /api/v1/resources/tags/repair`。

## 3. 使用场景

| 场景 | 典型提问 | 是否首选 |
| --- | --- | --- |
| 新增资源巡检 | 「本周新增了哪些资源？标签齐不齐？」 | 是 |
| 窗口对比 | 「上个月新购的机器有哪些缺 Environment 标签？」 | 是 |
| 成本总览 | 「11 月总成本？」 | 否（用 `summarize_cost`） |
| 按标签归集 | 「按部门看上月分账」 | 否（用 `allocate_cost`） |

## 4. 输入参数

| 参数 | 类型 | 必填 | 默认 | 约束 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `window` | string | 否 | `this_week` | `today` / `this_week` / `this_month` / `last_month` | 命名窗口，左闭右开 |
| `resource_type` | string? | 否 | `null` | 大小写不敏感 | `ecs` / `rds` / `oss` / `slb` 等 |

## 5. 输出结果

```json
{
  "window": "today",
  "start": "2026-12-13",
  "end": "2026-12-14",
  "total": 1,
  "compliant": 0,
  "missing_count": 1,
  "invalid_count": 0,
  "required_keys": ["AppCode", "AppName", "BU", "CostCenter", "Environment"],
  "items": [
    {
      "resource_id": "i-2zeecs0001",
      "resource_type": "ecs",
      "region_id": "cn-hangzhou",
      "status": "Running",
      "tags": {"AppCode": "FDE", "CostCenter": "3126"},
      "created_at": "2026-12-13T09:30:00",
      "missing": ["AppName", "BU", "Environment"],
      "invalid": {},
      "compliant": false
    }
  ]
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `start` / `end` | date | 窗口边界（`end` 不含） |
| `compliant` / `missing_count` / `invalid_count` | int | 合规 / 缺必填 / 值非法的资源数，三者之和 = `total` |
| `required_keys` | string[] | 策略中的必填键顺序（来自 YAML） |
| `items[].missing` | string[] | 缺失的必填键 |
| `items[].invalid` | object | 键 → 非法当前值（白名单外） |

错误码：未知 `window` 由输入模型 `Literal` 拦截（422 `VALIDATION_ERROR`）。

## 6. 调用规则

- 前置依赖：资源已由同步任务或 `scripts/seed_demo_data.py` 落库。
- 可并行：`summarize_cost`、`idle_detection`、`detect_anomaly`。
- 规划约束：`window` 由 `planner.pin_steps()` 按问题中**先出现**的窗口关键词钉死（默认 `this_week`），LLM 不得虚构；与 `allocate_cost` 意图互斥（「新增资源」优先走本 skill）。
- 超时与重试：20s 超时，失败重试 1 次。

## 7. 注意事项

- 窗口左闭右开：`last_month` 为上一自然月整月，跨年正确（1 月查的是去年 12 月）。
- `status=missing` 优先于 `invalid`：同时存在缺失与非法值时按缺失计数，但 `missing` / `invalid` 明细都会完整返回。
- 修复标签必须走 `POST /resources/tags/repair`，必打标签的值不能为空，白名单非空时需命中白名单（否则 422 `INVALID_TAG_VALUE`）。
- 云上实际标签与当前标签标准的逐条比对（含落库）走 `POST /resources/sync` 或 `scripts/sync_bills.py --with-resources`。
