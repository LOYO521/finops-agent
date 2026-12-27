# 002 · 数据模型

> 状态：Draft · 存储：SQLite（结构化） + Milvus（向量）

## 1. SQLite

金额字段统一 `NUMERIC(18,6)`，读写层使用 `Decimal`。时间统一 UTC ISO-8601。

### bills —— 账单明细（按天 × 实例 × 产品）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PK | 自增 |
| bill_date | DATE | 账期日 |
| product_code | TEXT | 产品（如 ecs） |
| product_name | TEXT NULL | 产品中文名（取自云上 ProductName；旧数据由兜底映射回填） |
| instance_id | TEXT NULL | 实例 ID，账户级账单为 NULL |
| cost | NUMERIC | 金额（原价） |
| currency | TEXT | 币种 |
| charge_type | TEXT | 计费方式：`postpaid`（按量付费）/ `prepaid`（包年包月）/ `spot`（抢占式），默认 `postpaid`；同步时读取 BSS `instance_charge_type` 并归一化，旧数据迁移回填 `postpaid` |
| tags | JSON TEXT | 标签快照 `{"env":"prod"}`；同步时解析 BSS `Tag` 字段（`key:<键> value:<值>[;...]`，兼容旧 `k:v`/`k=v` 格式），归集时缺失标签按 `instance_id` 用 `resources.tags` 兜底 |
| synced_at | DATETIME | 同步时间 |
| — | UNIQUE(bill_date, product_code, instance_id) | 幂等键（唯一约束 `uq_bills_key`，勿破坏） |

### resources —— 资源快照

| 字段 | 类型 | 说明 |
|------|------|------|
| resource_id | TEXT PK | 资源 ID |
| resource_type | TEXT | ecs / rds / oss / eip / slb / disk / snapshot … |
| region_id | TEXT | 地域 |
| status | TEXT | Running / Stopped … |
| tags | JSON TEXT | 标签 |
| metrics | JSON TEXT | 利用率与优化规则指标（可选）。规则引擎读取字段：通用 `cpu_avg_pct`、`cpu_low_days`、`cpu_max_pct`、`cpu_max_window_days`、`monthly_cost`（无账单时的影响金额兜底）、`charge_type`、`postpaid_months`、`stable`、`workload_type`、`unmounted_days`、`auto_snapshot_retention_days`、`lifecycle`、`expire_at`；字段也可来自 `tags`（键归一化匹配，如 `expire-at` ≡ `expire_at`）或资源属性 `status/resource_type/region_id/resource_id/age_days`（`age_days` 由 `created_at`/`first_seen_at` 相对扫描日计算） |
| created_at | DATETIME NULL | 云端创建时间（ECS CreationTime；未知为 NULL） |
| first_seen_at | DATETIME NULL | 首次入库时间，同步不覆盖；created_at 缺失时作新增判定回退 |
| snapshot_at | DATETIME | 快照时间 |

「新增资源」判定：`COALESCE(created_at, first_seen_at)` 落在命名窗口（today / this_week / this_month / last_month，左闭右开）内。同步时 `created_at` 只补不丢（已存在则不回退），`first_seen_at` 仅在首次插入时写入。

### tag_allocations —— 分账结果

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PK | |
| period | TEXT | `2026-11` |
| tag_key | TEXT | 归集维度 |
| tag_value | TEXT | 标签值；未打标为 `__UNALLOCATED__` |
| cost | NUMERIC | 归集金额 |
| computed_at | DATETIME | |

### optimization_tasks —— 优化任务（由规则扫描生成，可指派与跟踪）

| 字段 | 类型 | 说明 |
|------|------|------|
| task_id | TEXT PK | UUID |
| rule_code | TEXT | 8 条规则编码之一（大写下划线） |
| resource_id | TEXT | 资源 ID |
| resource_type | TEXT | 资源类型 |
| period | TEXT | 扫描账期 `YYYY-MM` |
| problem | TEXT | 问题描述 |
| recommendation | TEXT | 建议动作 |
| impact_amount | NUMERIC(18,6) | 预估影响金额（Decimal，量化 2 位） |
| currency | TEXT | 币种，默认 CNY |
| risk_level | TEXT | `high` / `mid` / `low` |
| doc_id | TEXT | 知识库引用文档 ID（`sha1(source)[:16]`，可空） |
| owner | TEXT NULL | 责任人（默认取自资源 `owner` 标签） |
| status | TEXT | `pending`（待处理）/ `in_progress`（处理中）/ `done`（已完成）/ `ignored`（已忽略） |
| ignore_reason | TEXT NULL | 忽略理由（`ignored` 时必填） |
| evidence | JSON TEXT | 规则命中证据（阈值、字段值、窗口、指标） |
| created_at / updated_at | DATETIME | UTC 时间戳 |
| — | UNIQUE(rule_code, resource_id) | 幂等键 `uq_optimization_tasks_key`：重复扫描刷新未终态任务，不重开已终态任务 |

### budgets —— 月预算（按成本中心/项目）

| 字段 | 类型 | 说明 |
|------|------|------|
| budget_id | TEXT PK | UUID |
| scope_type | TEXT | `cost_center` / `project` |
| scope_value | TEXT | 成本中心或项目标签值 |
| period | TEXT | 账期 `YYYY-MM` |
| amount | NUMERIC(18,6) | 月预算金额（> 0） |
| currency | TEXT | 币种，默认 CNY |
| owner | TEXT | 责任人（告警内容 @owner） |
| thresholds | JSON TEXT | 阈值数组，默认 `[50, 80, 100]` |
| created_at / updated_at | DATETIME | UTC 时间戳 |
| — | UNIQUE(scope_type, scope_value, period) | 幂等键 `uq_budgets_scope` |

### budget_alerts —— 预算告警记录（同预算×账期×阈值仅通知一次）

| 字段 | 类型 | 说明 |
|------|------|------|
| alert_id | TEXT PK | UUID |
| budget_id | TEXT | 关联预算 |
| period | TEXT | 账期 `YYYY-MM` |
| threshold_pct | INTEGER | 触发阈值（如 50/80/100） |
| level | TEXT | `warning`（50）/ `critical`（80）/ `exceeded`（100） |
| spent | NUMERIC(18,6) | 评估时已发生成本 |
| amount | NUMERIC(18,6) | 月预算金额 |
| usage_pct | NUMERIC(18,6) | 消耗率百分比 |
| message | TEXT | 告警文案（含 @owner） |
| channels | JSON TEXT | 通知通道结果 `[{channel, ok, skipped, detail}]` |
| notified_at | DATETIME NULL | 通知完成时间 |
| created_at | DATETIME | UTC 时间戳 |
| — | UNIQUE(budget_id, period, threshold_pct) | 幂等键 `uq_budget_alerts_key` |

### analysis_runs —— Agent 分析记录（供 SSE 回放）

| 字段 | 类型 | 说明 |
|------|------|------|
| run_id | TEXT PK | UUID |
| question | TEXT | 用户问题 |
| status | TEXT | running / done / failed |
| events | JSON TEXT | 事件流（增量追加） |
| result | JSON TEXT | 最终结构化结论 |
| created_at | DATETIME | |

### sync_jobs —— 同步作业审计

| 字段 | 类型 | 说明 |
|------|------|------|
| job_id | TEXT PK | UUID |
| job_type | TEXT | bill_sync / resource_sync |
| range_start / range_end | DATE | 数据范围 |
| status | TEXT | success / partial / failed |
| detail | TEXT | 错误摘要 |

### knowledge_documents —— 知识文档目录与上传状态

| 字段 | 类型 | 说明 |
|------|------|------|
| doc_id | TEXT PK | `sha1(source)[:16]`，URL 安全且幂等 |
| source | TEXT UNIQUE | 相对知识目录路径（如 `uploads/guide.md`） |
| name | TEXT | 文件名 |
| title | TEXT | 文档标题（front matter / 首个标题 / 文件名） |
| url | TEXT | 出处链接（可空字符串） |
| kind | TEXT | md / txt / pdf / docx |
| size_bytes | INTEGER | 文件大小 |
| category | TEXT | 知识分类（aliyun / upload / general / front matter 覆盖） |
| product | TEXT | 关联产品（ecs / rds / oss / billing / general …） |
| phase | TEXT | FinOps 阶段（inform / optimize / operate / general） |
| tags | JSON TEXT | 标签字符串数组 |
| status | TEXT | `pending / parsing / indexed / failed` |
| failure_reason | TEXT NULL | 失败原因（状态机失败时持久化） |
| chunk_count | INTEGER | 已入库切片数 |
| created_at / updated_at | DATETIME | UTC 时间戳 |
| indexed_at | DATETIME NULL | 入库完成时间 |

### knowledge_tasks —— 知识库重建异步任务

| 字段 | 类型 | 说明 |
|------|------|------|
| task_id | TEXT PK | UUID |
| status | TEXT | `pending / running / done / failed` |
| total_files / processed_files / indexed_files / failed_files | INTEGER | 进度计数 |
| total_chunks | INTEGER | 已生成切片总数 |
| detail | TEXT NULL | 错误或摘要信息 |
| created_at / updated_at | DATETIME | UTC 时间戳 |

## 2. Milvus

Collection：`finops_knowledge`

| 字段 | 类型 | 参数 |
|------|------|------|
| id | VARCHAR(64) | primary, auto_id=false（chunk 哈希） |
| vector | FLOAT_VECTOR | dim = `EMBEDDING_DIM`（默认 1024） |
| text | VARCHAR(4096) | 切片原文（含 `文档标题 > 章节标题` 上下文前缀） |
| source | VARCHAR(512) | 来源文件路径 |
| doc_id | VARCHAR(64) | 文档稳定 ID（`sha1(source)[:16]`），用于删除与引用溯源 |
| doc_title | VARCHAR(256) | 文档标题 |
| title | VARCHAR(256) | 章节标题 |
| chunk_index | INT32 | 文档内序号 |
| url | VARCHAR(1024) | 出处链接（可空字符串） |
| category | VARCHAR(64) | 知识分类（标量过滤） |
| product | VARCHAR(64) | 关联产品（标量过滤） |
| phase | VARCHAR(32) | FinOps 阶段（标量过滤） |
| tags | ARRAY<VARCHAR(128)> | 标签数组，max_capacity=32 |
| updated_at | VARCHAR(40) | 文档更新时间 UTC ISO-8601（标量过滤） |

索引：

- 向量索引：`HNSW`，`metric_type=COSINE`，`M=16`，`efConstruction=200`；搜索参数 `ef`；
- 标量索引（INVERTED）：`doc_id`、`category`、`product`、`phase`、`updated_at`（`tags` 视 Milvus 版本尽力创建）。

Schema 升级：`db/milvus/client.py` 的 `needs_rebuild()` 检测集合缺失任一必需字段（含旧版缺 `url` / 新标量字段）或索引不兼容，`ingest.build_index` / `ingest.index_file` 自动走 ingest 重建路径（drop 后按新 schema 全量重建，不破坏知识目录磁盘文档）；读路径对旧集合缺字段做空值降级。

## 3. 一致性约束

- `bills` 与 `tag_allocations` 均由 `sync_bills.py` 生成，可全量重算（幂等）。
- 标签归集口径：标签键大小写/分隔符不敏感（`CostCenter` ≡ `cost_center`）；账单标签优先，缺失时用同 `instance_id` 的资源快照标签兜底；仍未带上目标标签的成本计入 `__UNALLOCATED__` 并按 `(产品, 实例)` 拆解。
- `resources` 标签修复默认只改本地快照（`tags` 列）；`apply_cloud=true` 时先写云上（ECS TagResources/UntagResources），成功后再落库，云侧失败不产生本地变更。
- 旧库升级：`init_db()` 调 `migrations.ensure_schema`，幂等补加 `resources.created_at` / `first_seen_at` / `account_id` / `resource_group_id`、`bills.product_name` / `charge_type` 列；`first_seen_at` 以 `snapshot_at` 回填，`bills.product_name` 按产品兜底映射目录回填（未知 code 保持 NULL，由读侧回退 code），`bills.charge_type` 以 `postpaid` 回填 NULL/空值；`knowledge_documents` / `knowledge_tasks` 与 `optimization_tasks` / `budgets` / `budget_alerts` 为新表，由 `migrations.ensure_schema` 幂等建表（`create_all` 只补缺失表，不改已有表）。
- 计费结构口径：`bills.charge_type` 归为 `postpaid/prepaid/spot` 三类，总览成本结构按账期账单金额归集，三类合计等于账期总额。
- 优化任务幂等：同一 `(rule_code, resource_id)` 重复扫描只刷新 `pending/in_progress` 任务的金额与证据，`done/ignored` 终态任务不重开；忽略必须填写 `ignore_reason`。
- 预算告警幂等：同一 `(budget_id, period, threshold_pct)` 仅首次触发时发送通知并落库，后续评估更新消耗率但不重复通知。
- Milvus 可随时由知识目录（`KNOWLEDGE_DIR`，默认 `data/raw/knowledge/`；容器内 `/data/knowledge`）全量重建；SQLite 中的 `analysis_runs` 引用切片 ID 但不强依赖（丢失降级为无引用）。
- 知识目录中的 Markdown 可用 front matter 记录 `title` / `url` / `category` / `product` / `phase` / `tags` / `updated_at`；网页上传的文档落盘到 `<KNOWLEDGE_DIR>/uploads/`，状态机与目录记录持久化在 `knowledge_documents`，删除文档时同步删除文件、目录记录与对应 `source`/`doc_id` 的向量切片。
