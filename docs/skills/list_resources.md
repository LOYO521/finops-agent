# resource.list_resources

| 字段 | 值 |
| --- | --- |
| Skill 名称 | `list_resources` |
| 实现文件 | `src/finops/skills/resource/list_resources.py` |
| 所属模块 | resource（资源） |
| 只读 | 是 |
| 需外部服务 | SQLite |

## 1. Skill 名称

`list_resources` —— 分页查询云资源快照，含标签键值对。

## 2. 功能说明

- 做什么：按 `resource_type`、`region_id` 过滤资源快照，分页返回 `resource_id`、类型、地域、状态与标签。
- 边界：不做闲置判定（用 `idle_detection`）、不回源阿里云（同步由 `scripts/sync_bills.py` 完成）。
- 数据口径：资源为最近一次同步的快照，非实时。

## 3. 使用场景

| 场景 | 典型提问 | 是否首选 |
| --- | --- | --- |
| 资源清单 | 「现在有哪些 ECS 实例？」 | 是 |
| 标签核查 | 「哪些资源没打 department 标签？」 | 是 |
| 闲置识别 | 「哪些资源是闲置的？」 | 否（用 `idle_detection`） |

## 4. 输入参数

| 参数 | 类型 | 必填 | 默认 | 约束 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `resource_type` | string? | 否 | `null` | 库内小写 | `ecs`/`rds`/`oss`/`eip` |
| `region_id` | string? | 否 | `null` | - | 如 `cn-hangzhou` |
| `page` | int | 否 | `1` | `>=1` | 页码 |
| `page_size` | int | 否 | `50` | `1..200` | 每页条数 |

## 5. 输出结果

```json
{
  "items": [
    {"resource_id": "i-2zeecs0001", "resource_type": "ecs", "region_id": "cn-hangzhou", "status": "Running", "tags": {"department": "platform", "env": "prod"}}
  ],
  "total": 10,
  "page": 1,
  "page_size": 50
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `total` | int | 过滤后的总条数 |
| `items[].tags` | object | 标签键值对，可为空对象 |

错误码：无业务错误码；数据库异常由执行器转为 `UPSTREAM_ERROR`。

## 6. 调用规则

- 前置依赖：无。
- 可并行：`summarize_cost`、`allocate_cost`。
- 幂等与去重：相同过滤与分页参数在一个 run 内只执行一次。
- 规划约束：`resource_type` 由代码小写归一（`ecs`/`ECS` 等价）。
- 超时与重试：20s 超时，失败重试 1 次。

## 7. 注意事项

- 资源快照可能滞后于真实资源，结论中应标注「以最近同步为准」。
- 报告层仅展示资源总数，不逐条罗列，避免报告过长。
- 新增资源类型需同步 `scripts/sync_bills.py` 与 `resources_repo`。
