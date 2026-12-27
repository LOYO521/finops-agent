# 009 · 标签治理与分账规则规范

> 状态：Implemented · 上游：`001-requirements.md`、`002-data-model.md`、`003-api-contract.md`、`005-skills-spec.md`、`007-frontend-spec.md`
> 单一事实源：`config/tag_policy.yaml`（标签策略）与 SQLite 表 `cost_centers` / `allocation_rules` / `shared_splits`（分账规则）。

## 1. 标签策略契约（`config/tag_policy.yaml`）

### 1.1 必打标签

5 个必打键（不得随意改名，保持既有依赖兼容）：

| 键 | 说明 | 取值约束 |
| --- | --- | --- |
| `AppCode` | 应用编码 | 非空、英文枚举风格（禁中文、禁空白） |
| `AppName` | 应用名称 | 非空、英文枚举风格（禁中文、禁空白） |
| `BU` | 业务单元 | 非空、英文枚举风格（禁中文、禁空白） |
| `CostCenter` | 成本中心 | 与非空英文枚举对齐 `domain/costcenter` 两级下钻 |
| `Environment` | 环境 | 白名单 `prod / staging / test / dev` |

四原则：互斥（同一维度不重复打标）、集体详尽（覆盖全部资源）、有限值（白名单枚举）、考虑未来变化（预留扩展）。

### 1.2 YAML 结构

```yaml
coverage_threshold: 90          # 覆盖率告警阈值（百分比，<90 标红）
required:
  AppCode:
    description: 应用编码
  AppName:
    description: 应用名称
  BU:
    description: 业务单元
  CostCenter:
    description: 成本中心
  Environment:
    description: 运行环境
    allowed_values: [prod, staging, test, dev]
resource_group_fallback_products: [slb]   # 不支持标签的产品，降级使用资源组兜底
```

- `TagPolicy.parse` 同时兼容 `required` 为映射或列表、以及旧格式 `{}`；
- `validate_tag_assignment(policy, key, value)`：策略内键值必须非空、不得含中文或空白、`allowed_values` 非空时必须命中白名单，否则 `INVALID_TAG_VALUE`(422)；策略外自定义键仅要求非空。
- `evaluate_tag_health(record, policy)`：空值/缺失 → `missing`；值含中文/空白或不在白名单 → `invalid`。

### 1.3 覆盖率与待补标

- 覆盖率口径：某必打键「已打标资源数（存在且非空）/ 总资源数」，对资源快照全量计算；
- 覆盖率 `< coverage_threshold`（默认 90）标记 `below_threshold=true` / `status="red"`，UI 进度条标红；
- `GET /tags/untagged`：列出缺失任意必打键（或指定 `key`）的资源，支持按产品（`product` / `type`）与账号（`account` / `account_id`）筛选、分页、CSV 导出；
- **资源组兜底**：产品属于 `resource_group_fallback_products`（默认 `slb`）且缺少必打标签时，结果 `source="resource_group"`，以 `resource_group_id` 作为兜底归属值；其余资源 `source="tag"`。

## 2. 写云打标（只读原则）

- 本地修复 `POST /resources/tags/repair` 与批量绑定 `POST /tags/batch-bind` **默认不写云**；
- 仅当请求体显式 `apply_cloud=true` 时才调用云侧 `TagResources` / `UntagResources`；
- 网关调用（`infrastructure/gateway/aliyun/client.py`）具备：
  - 指数退避重试：最多 3 次尝试，退避间隔 `0.2s × 2^(attempt-1)`；
  - 限流：写接口 QPS ≤ 5（线程安全令牌/最小间隔 0.2s）；
- 受 RAM 权限约束（需 `ecs:DescribeRegions`、`ecs:DescribeInstances`、打标权限）：
  - 无凭证/未装配写入器 → `CLOUD_TAG_UNSUPPORTED`(422) 或 `CLOUD_TAG_FAILED`(502)；
  - 云侧失败如实返回 502 `CLOUD_TAG_FAILED`，并在 `sync_jobs` 记录 `status=failed` 的 `tag_bind` 任务，**禁止伪造成功、失败时本地不落库**。

## 3. 成本中心树

- 表 `cost_centers`：`id`（主键，业务可读编码如 `cc-platform`）、`name`、`parent_id`（可空）、`level`（1–4）、`project`、`department`、`description`、`enabled`、`created_at`、`updated_at`；
- 沿用 `domain/costcenter` 两级下钻语义（`CostCenter → AppCode`），规则匹配扩展支持 ≤ 4 层；
- 校验：`level > 4` → `INVALID_RANGE`(422)；父节点不存在、自引用、成环 → `INVALID_ORDER`(422)；删除存在子节点的成本中心 → `INVALID_ORDER`(422)；不存在 → `NOT_FOUND`(404)。

## 4. 分账规则与优先级（`domain/tagging`）

### 4.1 规则模型

表 `allocation_rules`：

| 字段 | 说明 |
| --- | --- |
| `rule_id` | 规则 ID（UUID/业务 ID） |
| `name` | 规则名称 |
| `cost_center_id` | 目标成本中心（`cost_centers.id`） |
| `allocation_type` | `manual`（手动分配）/ `associated`（关联资源分配）/ `auto`（自动分配） |
| `match_mode` | `and` / `or` |
| `conditions`（JSON） | `{account_ids[], resource_group_ids[], region_ids[], tags:{K:V}}`，均可选，至少一项非空 |
| `priority` | 同类型内的显式优先级（整数 ≥ 0，越大越优先） |
| `enabled` | 是否启用 |
| `created_at` / `updated_at` | UTC ISO-8601 |

条件字段：
- `account_ids`：账号 ID（资源快照 `account_id`）
- `resource_group_ids`：资源组 ID（资源快照 `resource_group_id`）
- `region_ids`：地域（资源/账单地域）
- `tags`：标签键值（大小写/分隔符归一化匹配，账单标签优先、资源快照兜底）

### 4.2 优先级

**手动分配（manual） > 关联资源分配（associated） > 自动分配（auto）**，类型优先级不可被 `priority` 越过；同类型内按 `priority` 降序、`rule_id` 升序稳定排序。UI 必须显式展示该优先级顺序。

- AND：所有已配置条件组（账号/资源组/地域/标签）都匹配；
- OR：任一已配置条件组匹配即可；
- 规则未配置任何条件 → 非法（422）。
- 执行顺序：`AllocationRuleEvaluator.select(context)` 选择最高优先级命中规则，将账单归入该 `cost_center_id`；未命中任何规则时回退既有 `tag_key` 标签分桶，仍缺失进入 `__UNALLOCATED__`。
- 非法枚举/非法标签值 → `INVALID_TAG_VALUE`(422)；负 `priority` → `INVALID_RANGE`(422)。

### 4.3 执行与多维结果

- `POST /allocation/execute`：`{period}`，按规则优先级计算并写入 `allocation_results`（每期先删后插幂等）；账期无账单 → 409 `BILL_NOT_SYNCED`；
- `GET /allocation/result`：`period?`、`dimension=cost_center|project|environment|department`（别名 `group_by`），返回 `{period,dimension,total,items:[{key,label,cost,share}],executed}`；各分项金额之和 = 总额（±0.01）。

## 5. 共享资源分摊

- 共享产品：CEN / SLS / WAF / 公网带宽（`cen` / `sls` / `waf` / `eip` / `cbwp` / `natgw` 等）；
- 三种模式（`POST /allocation/shared-split`）：
  1. `equal`：均摊，分币余数按目标顺序确定性补给，总额守恒；
  2. `usage`：按各目标 `usage` 用量比例分摊（用量须非负且总和 > 0，否则 `INVALID_RANGE` 422）；
  3. `custom`：按 `ratios` 自定义比例（支持百分比总和 100 或小数总和 1，负数/总和不符 → `INVALID_RANGE` 422），`ratios` 存 JSON；
- 表 `shared_splits`：`id`、`period`、`resource_id`、`product_code`、`cost`、`method`、`ratios`（JSON）、`items`（JSON）、`created_at`；
- 金额（如 `cost` 与各 `items[].cost`）使用 `Decimal` 计算并序列化为两位小数字符串，分项之和 = 总成本。

## 6. 接口清单（均挂 `/api/v1`，需 `X-API-Key`）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/tags/keys` | 必打键与策略（含 `allowed_values`、`coverage_threshold`、`resource_group_fallback_products`） |
| GET | `/tags/coverage` | 各必打键覆盖率（`<90%` 标红 `below_threshold`/`status=red`） |
| GET | `/tags/untagged` | 待补标清单（产品/账号筛选、分页、`format=csv` 导出；资源组兜底 `source=resource_group`） |
| POST | `/tags/batch-bind` | 批量打标；仅 `apply_cloud=true` 写云；失败记失败作业，禁止伪造成功 |
| POST | `/tags/sync` | 202 异步从阿里云同步存量标签（作业 `tag_sync`） |
| CRUD | `/cost-centers` | 成本中心树（≤4 级） |
| CRUD | `/allocation-rules` | 分账规则（优先级、AND/OR 条件） |
| POST | `/allocation/execute` | 执行规则分账并落库 |
| GET | `/allocation/result` | 按成本中心/项目/环境/部门查看分账结果 |
| POST | `/allocation/shared-split` | 共享资源分摊（均摊/按用量/自定义比例，`ratios` 存 JSON） |

## 7. 错误码

沿用既有集合：非法取值 `INVALID_TAG_VALUE`(422)；范围类（成本中心层级超限、负优先级、比例非法）`INVALID_RANGE`(422)；顺序/父子关系类（父节点不存在、成环、删除有子节点）`INVALID_ORDER`(422)；账期非法 `INVALID_PERIOD`(422)、日期非法 `INVALID_DATE`(422)；账期无账单 `BILL_NOT_SYNCED`(409)；不存在 `NOT_FOUND`(404)；云侧能力/失败 `CLOUD_TAG_UNSUPPORTED`(422) / `CLOUD_TAG_FAILED`(502)。

## 8. Skill 扩展

- `resource.tag_audit`：在既有窗口巡检输出上新增 `coverage`（各必打键 `key/tagged/valid/invalid/missing/total/coverage/threshold/below_threshold/status`）、`coverage_threshold`、`below_threshold_keys`、`alert`、`untagged_ids` 与 `source` 兜底信息；
- `tag.allocate_cost`：无启用分账规则时保持既有契约；存在启用规则时按 `manual > associated > auto` 优先级命中成本中心归集，未命中回退 `tag_key` 分桶，合计金额不变。
