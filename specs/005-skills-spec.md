# 005 · Skills 规范

> 状态：Draft · 实现：`src/finops/skills/` · 协议：`skills/base.py`

## 1. Skill 协议

每个 Skill 必须：

1. 继承 `BaseSkill`，声明 `name / description / input_model / output_model`；
2. `run(input_model) -> output_model` 为**纯异步**函数，不直接抛裸异常（统一 `SkillError`）；
3. 只读原则：不调用任何阿里云写接口，不修改其他领域数据；
4. 金额一律 `Decimal` 计算，序列化时转字符串（保留 2 位小数）；
5. 在 `registry.py` 注册后，自动出现在 Agent 工具清单与 API 文档。

```python
# 契约示例（见 skills/base.py）
class BaseSkill(ABC):
    name: str
    description: str
    input_model: type[BaseModel]
    output_model: type[BaseModel]

    @abstractmethod
    async def run(self, payload: BaseModel) -> BaseModel: ...
```

## 2. Skill 清单

### billing.query_bill

| 项 | 内容 |
|----|------|
| 输入 | `{start: date, end: date, product_code?: str, instance_id?: str}` |
| 输出 | `{items: [{bill_date, product_code, product_name, product_category, instance_id, cost, currency}], total_cost}` |
| 数据源 | `db.sqlite.repositories.bills_repo`（离线优先），未同步时提示先跑 `make sync` |
| 错误 | `BILL_NOT_SYNCED` |

### billing.summarize_cost

| 项 | 内容 |
|----|------|
| 输入 | `{period: "YYYY-MM"}` |
| 输出 | `{period, total, by_product: [{product_code, product_name, product_category, cost, share}], currency}` |
| 约束 | `share` 之和 = 100%（误差 < 0.01），`total` 与明细求和一致 |

### resource.list_resources

| 项 | 内容 |
|----|------|
| 输入 | `{resource_type?: str, region_id?: str, page=1, page_size=50}` |
| 输出 | 分页资源列表（含 tags 展平） |

### resource.idle_detection

| 项 | 内容 |
|----|------|
| 输入 | `{resource_type?: str, cpu_threshold_pct=5, days=7}` |
| 输出 | `{items: [{resource_id, reason, evidence}]}` |
| 规则 | ECS 停机 > 7 天 / CPU 均值 < 阈值 / 未绑定 EIP 等，规则可配置 |

### resource.tag_audit

| 项 | 内容 |
|----|------|
| 输入 | `{window: today\|this_week\|this_month\|last_month（默认 this_week）, resource_type?: str}` |
| 输出 | `{window,start,end,total,compliant,missing_count,invalid_count,required_keys,coverage:[{key,tagged,valid,invalid,missing,total,coverage,threshold,below_threshold,status}],coverage_threshold,below_threshold_keys,alert,untagged_ids,items:[{resource_id,resource_type,region_id,status,tags,created_at,missing,invalid,compliant,source}]}` |
| 数据源 | `application/resource_tag_service.py`；策略来自 `config/tag_policy.yaml` |
| 约束 | 只读；新增判定 `COALESCE(created_at, first_seen_at)` 落在窗口内；缺失与非法值一起上报；各必打键覆盖率 = 已打标资源数/总资源数，<90%（`coverage_threshold`）标红 `below_threshold=true` 并 `alert=true` |

### tag.allocate_cost

| 项 | 内容 |
|----|------|
| 输入 | `{period, tag_key, mapping?: {tag_value: business_unit}}` |
| 输出 | `{items: [{tag_value, business_unit, cost, share}], unallocated_cost}` |
| 约束 | 未打标金额进入 `__UNALLOCATED__` 桶，合计与账期总额一致；标签键大小写/分隔符不敏感（`cost_center` 命中 `CostCenter`）；账单缺失标签时用同实例资源快照标签兜底；存在启用分账规则时按优先级 `manual（手动分配） > associated（关联资源分配） > auto（自动分配）` 归集到成本中心，未命中规则回退 `tag_key` 分桶 |

### knowledge.search_best_practice

| 项 | 内容 |
|----|------|
| 输入 | `{query, top_k=5(1..20), filters?: {category?: str, product?: str, phase?: str}}` |
| 输出 | `{hits: [{chunk_id, doc_id, doc_title, text, source, title, score, rrf_score, vector_score, bm25_score, category, product, phase, tags, updated_at, url}], degraded, embedding, hint}` |
| 检索 | BM25 + 向量各 Top20，RRF(k=60) 融合；每条命中必带 `doc_id` 与标题；支持 `category/product/phase` 标量过滤 |
| 降级 | 无 LLM Key 时走 Hash 向量并返回 `degraded=true`；Top1 `score < 0.55` 或无命中返回 `hint="coverage_low"`；Milvus 不可用时抛 `MILVUS_UNAVAILABLE`(503)，不编造引用 |
| 依赖 | `rag/retriever.py` → Milvus；`application/knowledge_service.py` |

### analysis.detect_anomaly

| 项 | 内容 |
|----|------|
| 输入 | `{period, mode: baseline\|daily = baseline, dimension: product\|tag\|instance（daily 仅 product\|instance）, threshold_sigma=2, mom_threshold_pct=30, sigma_threshold=3}` |
| 输出（baseline） | `{period,dimension,mode:"baseline",anomalies: [{key, expected, actual, delta_pct, sigma}]}` |
| 输出（daily） | `{period,dimension,mode:"daily",mom_threshold_pct,sigma_threshold,anomalies: [{date,key,product_code,product_name,instance_id,expected,actual,baseline_avg,prev_day_cost,delta_pct,sigma,triggers:[mom\|sigma],reason}]}` |
| 算法（baseline） | 近 30 天基线（均值/标准差），排除账期内新建资源；|sigma| ≥ 阈值报告 |
| 算法（daily） | 逐日检测：① 日成本较前一自然日环比 `> mom_threshold_pct`（前一日成本 > 0）；② 实际较该日前最多 30 天滚动基线均值偏离 `> sigma_threshold`（正向，总体标准差；标准差为 0 且实际高于均值记 999）。每条异常定位贡献最大的 `product_code`（含云上 `product_name`）与 `instance_id`；账期内无账单抛 `BILL_NOT_SYNCED` |

### analysis.recommendations

| 项 | 内容 |
|----|------|
| 输入 | `{findings: [{kind,summary,evidence_ref,impact_hint?,impact_amount?,risk_level?,doc_id?}], period}` |
| 输出 | `{actions: [{title, impact, effort, evidence_ref, risk_level?, doc_id?, impact_amount?}]}` |
| 约束 | 每条建议必须引用至少一个 finding 或知识切片 ID；`kind` 可为通用类（idle/anomaly/tag_coverage/knowledge）或 8 条优化规则编码（见 §2.1），金额字段一律两位小数字符串 |

### 2.1 优化规则引擎（`config/idle_rules.yaml` 的 `optimization_rules`）

由 `domain/analysis/optimization.py` 评估、`application/optimization_service.py` 扫描并生成优化任务（复用 `analysis_runs` 不满足跟踪需求，故落 `optimization_tasks` 新表）；HTTP 入口见 003 §7.2。规则条件字段取自 `resources.metrics`、`resources.tags`（键归一化匹配）或资源属性（`status/resource_type/region_id/resource_id/age_days`）；`op` 支持 `>= > <= < == != in`；`value="@as_of"` 表示扫描日。风险等级：`high` / `mid` / `low`；`doc_id` 为知识库文档稳定 ID（`sha1(source)[:16]`）。

| 规则编码 | 问题 | 阈值条件（默认） | 判定窗口 | 建议动作 | 风险 | 节省/影响系数 |
|----------|------|------------------|----------|----------|------|----------------|
| `IDLE_INSTANCE` | 闲置实例 | `cpu_avg_pct < 5` 且 `cpu_low_days >= 14` | 14 天 | 停机/降配/释放 | mid | 80% |
| `RIGHTSIZING` | 规格降配 | `cpu_max_pct < 30` 且 `cpu_max_window_days >= 30` | 30 天 | 降低一档规格 | low | 40% |
| `UNMOUNTED_DISK` | 未挂载云盘 | `unmounted_days > 7` 且 `status == Available` | 7 天 | 快照后释放 | mid | 100% |
| `IDLE_EIP` | 闲置弹性 IP | `bound == false` | 即时 | 释放 | low | 100% |
| `PRICING_CONVERT` | 付费方式转换 | `charge_type == postpaid` 且 `postpaid_months >= 3` 且 `stable == true` | 3 个月 | 转为包年包月/节省计划（省 20–40%） | low | 30% |
| `SPOT_REPLACE` | 抢占式替换 | `workload_type == batch` | 即时 | 替换为抢占式实例（省 70–80%） | high | 75% |
| `SNAPSHOT_REDUNDANT` | 快照冗余 | `auto_snapshot_retention_days > 90` | 90 天 | 调整自动快照保留策略 | low | 60% |
| `TEMP_EXPIRED` | 临时资源到期 | `lifecycle == temp` 且 `expire_at < @as_of` | 到期日 | 通知 owner 清理 | mid | 100% |

- 影响金额：`Decimal` 计算 = 该资源账期账单成本（按 `instance_id == resource_id` 汇总；无账单时回退 `metrics.monthly_cost`，仍无则为 `0.00`）× 系数，量化 2 位（`ROUND_HALF_UP`）；风险等级与 `doc_id` 随建议/任务输出。
- 扫描约束：单次 `asyncio.timeout(300)`；资源数 >1000 自动分批（`batch_size=200`）并用 `asyncio.Semaphore(10)` 限并发；阈值判定窗口依据 `domain/resource/windows`，日期不依赖运行日星期几。
- 任务状态机：`pending`（待处理）→ `in_progress`（处理中）/ `done`（已完成）/ `ignored`（已忽略，需理由）；`in_progress` → `pending` / `done` / `ignored`；`done/ignored` 终态；`owner` 可指派（默认取资源 `owner` 标签）。

## 3. 注册与描述生成

`registry.py` 汇总所有 skill，提供：

- `get(name) -> BaseSkill`
- `all_skills() -> list[BaseSkill]`
- `describe_for_llm() -> list[dict]`（name/description/JSON Schema，供 planner 使用）

## 4. 测试要求

每个 skill 至少覆盖：正常路径、空数据、上游异常、金额合计一致性（见 `tests/unit/`）。
