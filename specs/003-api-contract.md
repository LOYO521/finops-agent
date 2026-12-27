# 003 · API 契约

> 状态：Implemented（v0.1）· Base URL：`/api/v1` · 鉴权：`X-API-Key` 请求头
> 实现：`src/finops/api/v1/` · 前端：`frontend/src/api/client.js` · 实测记录：`docs/acceptance.md`

## 0. 通用

- 成功：HTTP 200（异步受理为 202），响应体为业务 JSON。
- 失败：统一结构
  ```json
  { "code": "BILL_NOT_SYNCED", "message": "该账期尚未同步账单", "request_id": "..." }
  ```
- 鉴权：除 `GET /healthz` 外全部接口需 `X-API-Key`；缺失或错误返回 401 `UNAUTHORIZED`。
- 金额：一律为两位小数字符串（如 `"13850.36"`），百分比为字符串（如 `"55.96"`），前端只格式化不计算。
- 账期缺省：`period` 省略时取**上一个自然月**（`previous_month()`）。

## 1. 健康检查

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/healthz` | liveness，返回 `{"status":"ok"}`（根路径，无需鉴权） |
| GET | `/api/v1/health/deps` | 依赖健康：`sqlite` / `milvus` 状态 |
| GET | `/api/v1/monitoring/overview` | 运行监控：LLM（provider/model/掩码 Key/embedding）与 Milvus（地址/集合/可用性/行数）状态 + 调用指标（次数/成功率/均值与 P95 延迟/Tokens 入出）+ 按模型与按 API Key 的消费统计（`usage:{currency,estimated,total_cost,complete,unpriced_models,by_model[],by_key[]}`，费用按 `config/llm_pricing.yaml` 估算，Key 仅掩码，未定价模型 `cost=null`）+ 最近 50 条明细；指标为进程内存，重启清零 |
| POST | `/api/v1/monitoring/llm/ping` | 主动发起最小对话请求验证 LLM Key 与网络，返回 `{ok,latency_ms,reply|error}`（消耗少量 token） |

## 2. 账单

| 方法 | 路径 | 参数 | 返回 |
| --- | --- | --- | --- |
| GET | `/api/v1/bills/summary` | `period=YYYY-MM?` | `{period,total,by_product:[{product_code,product_name,product_category,cost}],currency}` |
| GET | `/api/v1/bills/trend` | `start,end`（YYYY-MM-DD，必填） | `{start,end,series:[{date,cost}]}`，缺失日期补 0 |
| GET | `/api/v1/bills/top-instances` | `period?,n=10(1..100),order=desc\|asc` | `{period,items:[{instance_id,product_code,product_name,product_category,cost}]}` |

`product_category` 为阿里云帮助中心「官方文档 → 全部产品文档」一级分类（如 `计算`、`存储`、`人工智能与机器学习`），未收录产品归「其他」。

## 3. 资源

| 方法 | 路径 | 参数 | 返回 |
| --- | --- | --- | --- |
| GET | `/api/v1/resources` | `type?,region?,page=1,page_size=50` | `{items:[{resource_id,resource_type,region_id,status,tags}],total,page,page_size}` |
| GET | `/api/v1/resources/idle` | `type?,cpu_threshold=5,days=7` | `{items:[{resource_id,resource_type,reason,evidence}],rules_applied}` |
| GET | `/api/v1/resources/new` | `window=today\|this_week\|this_month\|last_month（默认 this_week）,type?` | `{window,start,end,total,compliant,missing,invalid,policy:[{key,allowed_values}],items:[{resource_id,resource_type,region_id,status,tags,created_at,first_seen_at,tag_health:{status,missing,invalid}}]}` |
| POST | `/api/v1/resources/sync` | 无 | `{job_id,total,compliant,missing,invalid,policy:[{key,allowed_values}],items:[{resource_id,resource_type,region_id,status,tags,tag_health:{status,missing,invalid}}]}` |
| POST | `/api/v1/resources/tags/repair` | body `{resource_ids[1..100],set?,remove?,apply_cloud=false}` | `{updated,failed,results:[{resource_id,status,tags,tag_health?}]}` |

`resources/new`：窗口左闭右开；新增判定 `COALESCE(created_at, first_seen_at) ∈ [start, end)`；`tag_health.status` 取 `ok / missing / invalid`（缺失优先于非法值），`missing` 为缺失必填键，`invalid` 为键 → 非法当前值；`policy` 来自 `config/tag_policy.yaml`（当前 5 个必打标签：AppCode / AppName / BU / CostCenter / Environment；`Environment` 白名单 `prod/staging/test/dev`，取值禁中文与空白）。未知窗口值由 Query `pattern` 拦截为 422 `VALIDATION_ERROR`。

`resources/sync`：多地域拉取云上 ECS 实例（`ALIBABA_CLOUD_REGIONS` 优先，否则 ECS `DescribeRegions` 自动发现；全部地域失败才报错），将云上实际标签写入本地快照并逐条与标签标准比对（统计 `compliant/missing/invalid` 并返回 `items`）；登记一条 `resource_sync` 作业，失败返回 502 `RESOURCE_SYNC_FAILED` 且作业记 `failed`。

`resources/tags/repair`：`set` 与 `remove` 至少一项（否则 422 `VALIDATION_ERROR`）；策略内必打标签的值不能为空、不得含中文与空白、非空 white-list 键需命中白名单，否则 422 `INVALID_TAG_VALUE`；默认只改本地快照，`apply_cloud=true` 时按 `(resource_type, region_id)` 分组调阿里云 ECS TagResources/UntagResources，云侧失败整体回滚返回 502 `CLOUD_TAG_FAILED`；未找到的资源以 `status=not_found` 计入 `failed`。

## 4. 标签分账与治理

| 方法 | 路径 | 参数 | 返回 |
| --- | --- | --- | --- |
| GET | `/api/v1/tags/allocation` | `period?,tag_key=department` | `{period,tag_key,items:[{tag_value,business_unit,cost,share}],unallocated_cost,total,available_keys:[{tag_key,covered_cost,coverage,value_count}],unallocated_items:[{product_code,product_name,product_category,instance_id,cost,share,in_snapshot}]}` |
| GET | `/api/v1/tags/cost-centers` | `period?,day?,cost_center_key=cost_center,project_key=project,app_code_key=app_code,env_key=env` | 旧字段保持：`{period,date,cost_center_key,app_code_key,total_day,total_month,unallocated_day,unallocated_month,unallocated_items:[...],cost_centers:[...]}`；新增 `project_key,env_key,tree:[CostCenterNode]` |
| POST | `/api/v1/tags/recompute` | body `{period?,tag_key?}` | 202 `{job_id}` |
| GET | `/api/v1/tags/keys` | - | `{required_keys,keys:[{key,description,allowed_values}],coverage_threshold,resource_group_fallback_products}` |
| GET | `/api/v1/tags/coverage` | `type?,product?,account?` | `{total,compliant,missing,invalid,threshold,total_resources,keys:[{key,tagged,valid,invalid,missing,total,coverage,threshold,below_threshold,status}],below_threshold_keys,alert}` |
| GET | `/api/v1/tags/untagged` | `product?/type?,account?/account_id?,key?,page=1,page_size=50,format=csv?` | `{items:[{resource_id,resource_type,region_id,status,account_id,resource_group_id,tags,missing,invalid,source,fallback_value}],total,page,page_size,threshold}`；`format=csv` 返回 `text/csv` 附件 |
| POST | `/api/v1/tags/batch-bind` | body `{resource_ids[1..100],set?,remove?,apply_cloud=false}` | `{updated,failed,apply_cloud,job_id?,results:[{resource_id,status,tags,tag_health?}]}`；仅 `apply_cloud=true` 调云 TagResources，云失败 502 `CLOUD_TAG_FAILED` 并记录 `tag_bind` 失败作业 |
| POST | `/api/v1/tags/sync` | body `{region_id?}` 可空 | 202 `{job_id}`；作业类型 `tag_sync`，异步从阿里云同步存量 ECS 标签 |
| GET | `/api/v1/cost-centers` | - | `{items:[...],total,tree:[...]}`（树节点含 `children`） |
| POST | `/api/v1/cost-centers` | body `{id,name,parent_id?,project?,department?,description?,enabled=true}` | 201 成本中心对象；层级 >4 → 422 `INVALID_RANGE`；父节点缺失/成环 → 422 `INVALID_ORDER` |
| GET/PUT/DELETE | `/api/v1/cost-centers/{id}` | PUT body 同创建（id 不可改） | 更新返回成本中心；删除有子节点 → 422 `INVALID_ORDER`；不存在 404 `NOT_FOUND` |
| GET | `/api/v1/allocation-rules` | `enabled?,cost_center_id?` | `{items:[...],total}`，按优先级排序 |
| POST | `/api/v1/allocation-rules` | body `{name,cost_center_id,allocation_type,match_mode,conditions,priority=0,enabled=true}` | 201 规则对象；非法枚举/标签值 422 `INVALID_TAG_VALUE`；负 priority 422 `INVALID_RANGE` |
| GET/PUT/DELETE | `/api/v1/allocation-rules/{rule_id}` | PUT 同创建 | 对象 / `{rule_id,deleted:true}`；不存在 404 `NOT_FOUND` |
| POST | `/api/v1/allocation/execute` | body `{period?}` | `{period,total,allocated,unallocated,items:[{cost_center_id,cost,share,rule_id?,allocation_type?,matched}],executed}` |
| GET | `/api/v1/allocation/result` | `period?,dimension=cost_center\|project\|environment\|department`（别名 `group_by`） | `{period,dimension,total,items:[{key,label,cost,share}],executed}` |
| POST | `/api/v1/allocation/shared-split` | body `{period?,resource_id?,product_code?,cost,method:equal\|usage\|custom,targets:[{cost_center_id,name?,usage?,ratio?}],ratios?}` | `{period,resource_id,product_code,cost,method,ratios,items:[{cost_center_id,name,cost,share,ratio,usage?}],total}`，`ratios` 存 JSON |

`business_unit` 为「未分配」时对应 `tag_value="__UNALLOCATED__"`。
`cost-centers` 默认 `period=当月`；`day` 缺省取今天，若今天不在 `period` 内则取该账期最后一天（便于回溯历史账期）。显式传入的 `day` 必须落在 `period` 内，否则返回 422 `INVALID_DATE`；缺失 CostCenter/AppCode 标签的账单进入 `__UNALLOCATED__` 桶，不丢金额。

**五级下钻 `tree`（成本中心 → 项目 → 应用 → 环境 → 实例）**：

```json
{
  "tree": [{
    "level": "cost_center|project|app|env|instance",
    "key": "3126",
    "name": "3126",
    "instance_id": null,
    "product_code": null,
    "product_name": null,
    "charge_type": null,
    "month_cost": "0.00",
    "day_cost": "0.00",
    "prev_month_cost": "0.00",
    "last_year_cost": "0.00",
    "mom_pct": "12.3",
    "yoy_pct": null,
    "budget_amount": "1000.00",
    "budget_usage_pct": "78.2",
    "resource_count": 3,
    "utilization_pct": "21.5",
    "children": []
  }]
}
```

- 路径标签键依次为 `cost_center_key`（默认 `cost_center`）→ `project_key`（默认 `project`）→ `app_code_key`（默认 `app_code`）→ `env_key`（默认 `env`）→ `instance_id`（缺实例归入 `(account)`；同时携带 `product_code/product_name/charge_type`）。
- 每个节点指标：`month_cost` 本月成本、`day_cost` 当日成本、`prev_month_cost` 上月成本、`last_year_cost` 去年同月成本、`mom_pct` 环比 `(本月-上月)/上月×100`、`yoy_pct` 同比 `(本月-去年同月)/去年同月×100`（分母缺失或为 0 时为 `null`）、`budget_amount`/`budget_usage_pct`（成本中心节点匹配 `scope_type=cost_center`，项目节点匹配 `scope_type=project`；无预算时为 `null`）、`resource_count`（子树 instance 节点中命中资源快照的资源数，去重）、`utilization_pct`（子树命中资源 `metrics.cpu_avg_pct` 算术平均，无指标时为 `null`）。
- 子节点按 `month_cost` 降序；未命中标签的账单归入 `__UNALLOCATED__` 分支；旧字段 `cost_centers/unallocated_*` 保持原口径以兼容既有前端与测试。

- **标签键匹配**：大小写、下划线/连字符/冒号与空白不敏感（`cost_center` 可命中 `CostCenter`，`app_code` 可命中 `AppCode`）。
- **资源标签兜底**：账单自身标签优先；账单 `tags` 缺失目标键时，按 `instance_id == resources.resource_id` 用资源快照 `tags` 补齐（账户级账单无实例不兜底）。
- **`available_keys`**：当期账单（含兜底标签）中出现的标签键动态发现（过滤 `acs:` 系统标签，大小写/分隔符归一化合并），按 `covered_cost` 降序；`coverage` 为携带该标签的账单成本占账期总额的百分比。
- **未分配拆解**：`unallocated_items` / `unallocated_*_items` 按 `(产品, 实例)` 拆解未分配成本；`in_snapshot=true` 表示该实例存在于资源快照，可到资源标签页补齐标签（本地快照修复立即生效，无需重新同步账单）。
- **标签覆盖率**：`/tags/coverage` 覆盖率 = 已打标资源数 / 总资源数，低于 `coverage_threshold`（默认 90%）时 `below_threshold=true` 且 `status="red"`；`/tags/untagged` 按产品/账号筛选、分页；不支持标签的产品（`resource_group_fallback_products`，默认 `slb`）降级使用资源组兜底并返回 `source="resource_group"`。
- **分账规则优先级**：手动分配(`manual`) > 关联资源分配(`associated`) > 自动分配(`auto`)，同类型按 `priority` 降序；条件支持 `and`/`or`（账号/资源组/地域/标签）。共享资源分摊支持 `equal`/`usage`/`custom`，`ratios` 存 JSON。详见 `009-tag-governance.md`。

## 5. 知识库（RAG）

| 方法 | 路径 | 参数 | 返回 |
| --- | --- | --- | --- |
| POST | `/api/v1/knowledge/search` | body `{query,top_k=5,filters?}` | `{hits:[{chunk_id,doc_id,doc_title,text,source,title,score,rrf_score,vector_score,bm25_score,category,product,phase,tags,updated_at,url}],degraded,embedding:{provider,model,dim,degraded},hint}` |
| POST | `/api/v1/knowledge/ask` | body `{question,top_k,filters?}` | `{answer,citations:[{chunk_id,doc_id,source,title,url}],degraded,hint}` |
| POST | `/api/v1/knowledge/upload` | multipart `file`（可选 form `category/product/phase/tags`） | 201 `{doc_id,source,name,title,url,kind,size_bytes,chunks,chunk_count,category,product,phase,tags,status}` |
| GET | `/api/v1/knowledge/list` | query `category?` | `{items:[{doc_id,source,name,title,url,kind,size_bytes,category,product,phase,tags,status,chunk_count,failure_reason,created_at,updated_at,indexed_at}],total}` |
| DELETE | `/api/v1/knowledge/{doc_id}` | path `doc_id` | `{doc_id,source,removed:true}` |
| POST | `/api/v1/knowledge/rebuild` | body `{}` | 202 `{task_id,status}` |
| GET | `/api/v1/knowledge/tasks/{task_id}` | path `task_id` | `{task_id,status,total_files,processed_files,indexed_files,failed_files,total_chunks,detail,created_at,updated_at}` |
| POST | `/api/v1/knowledge/reindex` | body `{}` | 202 `{job_id}` |
| GET | `/api/v1/knowledge/documents` | - | `{items:[{source,name,title,url,kind,size_bytes,updated_at}],total}` |
| POST | `/api/v1/knowledge/documents` | multipart `file`（`.md/.markdown/.txt/.pdf/.docx`，≤ `KNOWLEDGE_UPLOAD_MAX_MB`） | 201 `{source,name,title,url,kind,size_bytes,chunks}` |
| DELETE | `/api/v1/knowledge/documents` | query `source`（相对知识目录的路径，如 `uploads/guide.md`） | `{source,removed:true}` |

- 混合检索：BM25 + 向量各取 Top20，RRF(k=60) 融合返回 Top N；`filters` 支持 `category/product/phase`（可选 `doc_id/tags`），标量过滤同时作用于向量与 BM25 召回。
- 每条命中必带 `doc_id` 与 `title`；`score` 为向量 COSINE 相似度（仅 BM25 命中为 0.0），`rrf_score / vector_score / bm25_score` 分别记录融合分与单路分数。
- 降级与覆盖：未配置 `DASHSCOPE_API_KEY` 时走 Hash 向量并返回 `degraded=true`（`embedding.provider=hash`）；无命中或 Top1 `score < 0.55` 时返回 `hint="coverage_low"`（其余为 `null`/空）；Milvus 不可用返回 503 `MILVUS_UNAVAILABLE`，不编造引用。
- 上传状态机：`pending → parsing → indexed` 或 `failed`，失败原因持久化在文档记录 `failure_reason`；解析失败返回 422 并回滚文件，Milvus 不可用返回 503 并回滚文件。
- 上传：写入 `<KNOWLEDGE_DIR>/uploads/`（同名覆盖并备份旧文件）后解析并增量入库（仅替换该 `source` 的切片）；`/knowledge/upload` 额外返回 `doc_id`、状态与文档元数据。
- 列表：`GET /knowledge/list` 来自文档目录（SQLite），支持 `category` 过滤，返回 chunk 数、入库时间、状态与 `failure_reason`。
- 删除：`DELETE /knowledge/{doc_id}` 先删除向量切片再删除磁盘文件与目录记录；文档不存在返回 404 `NOT_FOUND`，向量库失败返回 503 且保留文件。旧 `DELETE /knowledge/documents?source=` 兼容保留（路径越界或类型不支持 422，文档不存在 404）。
- 重建：`POST /knowledge/rebuild` 异步创建任务返回 202 `{task_id,status}`；`GET /knowledge/tasks/{task_id}` 查询 `status(pending/running/done/failed)` 与进度；任务不存在返回 404 `NOT_FOUND`。重建同步刷新文档目录（磁盘为准）。
- `url` 为出处链接（Markdown front matter `url`，无则 `null`/空字符串）；`search` / `ask` 命中与 `citations` 均携带 `url` 与 `doc_id`，Agent 报告引用行末附带 `[查看出处](url)`。
- Milvus 不可用：503 `MILVUS_UNAVAILABLE`；`ask` 不生成无依据答案。

## 6. Agent 分析（SSE）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/analysis/runs` | body `{question,period?}`，202 `{run_id,status}` |
| GET | `/api/v1/analysis/runs/{run_id}/stream?after=N` | SSE 增量流，`after` 为已消费事件序号 |
| GET | `/api/v1/analysis/runs/{run_id}` | 全量回放：`{run_id,question,status,result,events,created_at}` |

SSE 事件（`data` 为 JSON）：

```text
event: plan       data: {"planner":"llm|heuristic","period":"2026-11","steps":[{skill,input,reason}]}
event: tool       data: {"skill","input","status":"ok|error","error_code","error","elapsed_ms"}
event: delta      data: {"text":"..."}            # 报告分片，顺序拼接
event: citations  data: {"items":[{chunk_id,source,title,url}]}
event: final      data: {answer_markdown,evidence,citations,tool_calls,status,warnings}
event: done       data: {"run_id","status","tool_calls","warnings"}
event: error      data: {"code"?,"message"}
```

`result.evidence[i] = {skill,params,status,elapsed_ms}`，`params` 即实际执行入参（已由 `pin_steps` 订正）。

### 6.1 日成本异常

| 方法 | 路径 | 参数 | 返回 |
| --- | --- | --- | --- |
| GET | `/api/v1/analysis/anomalies/daily` | `period?,dimension=product\|instance（默认 product）,mom_threshold_pct=30,sigma_threshold=3` | `{period,dimension,mom_threshold_pct,sigma_threshold,anomalies:[{date,key,product_code,product_name,instance_id,expected,actual,baseline_avg,prev_day_cost,delta_pct,sigma,triggers:[mom\|sigma],reason}]}` |

- 触发条件（满足其一）：日成本较前一自然日环比 `> mom_threshold_pct`（需前一日成本 > 0）；或相对之前最多 30 天滚动基线的偏离 `> sigma_threshold`（正向上穿；基线标准差为 0 且实际高于均值时记 `999.00`）。
- 每条异常定位到贡献最大的 `product_code`（含云上 `product_name`）与 `instance_id`；`period` 内无账单时返回 409 `BILL_NOT_SYNCED`，非法维度返回 422 `INVALID_DIMENSION`，非法账期返回 422 `INVALID_PERIOD`。
- Skill `detect_anomaly` 传 `mode="daily"` 时走同一算法。

## 7. 看板聚合

### 7.1 总览

| 方法 | 路径 | 参数 | 返回 |
| --- | --- | --- | --- |
| GET | `/api/v1/dashboard/overview` | `period?,granularity=day\|week\|month（默认 day）,dimension=cost_center\|product\|tag\|region（默认 product）,tag_key=department,n=5(1..20)` | 见下 |

```json
{
  "period": "2026-12",
  "synced": true,
  "data_cutoff": "2026-12-14",
  "granularity": "day",
  "dimension": "product",
  "kpis": [{"key": "total_cost", "label": "本月总成本", "value": "128.91", "unit": "CNY", "delta_pct": "12.3"}],
  "trend": [{"date": "2026-12-01", "label": "12-01", "cost": "4.20"}],
  "budget_line": "40.00",
  "top_products": [{"product_code", "product_name", "product_category", "cost", "share"}],
  "top_items": [{"key": "ecs", "label": "云服务器 ECS", "cost": "99.00", "share": "76.8"}],
  "cost_structure": [{"charge_type": "postpaid", "label": "按量付费", "cost": "0.00", "share": "0.0"}]
}
```

- `kpis` 必含：`total_cost`（本月总成本）、`mom_pct`（环比，上月为 0 时 value 为 `null`）、`budget_usage`（预算消耗率 = 本月总成本/当期成本中心预算合计×100，无预算为 `null`）、`forecast_month_end`（预估月末 = 本月累计/已出账天数×当月天数）、`unallocated_ratio`（未分配成本占比）；另保留 `resources`、`idle_resources`、`unallocated_cost`。
- `trend` 覆盖账期全月并按 `granularity` 聚合（缺失桶补 0）：`day` 桶 `date=当日,label=MM-DD`；`week` 桶 `date=周一,label=MM-DD~MM-DD`；`month` 桶 `date=当月1日,label=YYYY-MM`；每点含 `date,label,cost`。
- `budget_line` 为当前粒度的单桶预算金额（预算合计/当月天数×桶天数，两位小数字符串；无预算时 `null`），用于趋势图预算参考线。
- `top_items` 按所选 `dimension` 聚合前 `n` 项（成本中心标签值 / 产品 / 指定 `tag_key` 标签值 / 地域），`share` 为占账期总额百分比；`top_products` 始终按产品成本返回（兼容旧字段）。
- `cost_structure` 固定输出 `postpaid`（按量付费）/`prepaid`（包年包月）/`spot`（抢占式）三类，金额合计等于账期总额。
- `data_cutoff` 为账期内最新账单日期（`YYYY-MM-DD`，账单 T+1，无数据时 `null`），前端须标注「数据截止 YYYY-MM-DD（T+1）」。
- 未知 `granularity` / `dimension` / `period` 返回 422 `VALIDATION_ERROR` / `INVALID_PERIOD`；账期未同步时返回 200 且 `synced=false`（保持既有行为）。

### 7.2 优化规则与任务

| 方法 | 路径 | 参数 / Body | 返回 |
| --- | --- | --- | --- |
| GET | `/api/v1/optimization/rules` | - | `{items:[{code,title,problem,resource_types,conditions:[{field,op,value}],window_days,saving_ratio,action,risk_level,doc_id}],total}` |
| POST | `/api/v1/optimization/scan` | body `{period?}`（默认当月） | `{period,rules_applied,scanned_resources,matched_findings,tasks_created,tasks_updated,duration_ms,batches,findings:[{rule_code,title,resource_id,resource_type,problem,action,impact_amount,currency,risk_level,doc_id,owner,evidence}],tasks:[OptimizationTask]}` |
| GET | `/api/v1/optimization/tasks` | `status?,owner?,rule_code?,period?,limit=100(1..500)` | `{items:[OptimizationTask],total}` |
| GET | `/api/v1/optimization/tasks/{task_id}` | - | `OptimizationTask`；不存在 404 `NOT_FOUND` |
| PATCH | `/api/v1/optimization/tasks/{task_id}` | body `{status?,owner?,ignore_reason?}` | `OptimizationTask` |

`OptimizationTask = {task_id,rule_code,resource_id,resource_type,period,problem,recommendation,impact_amount,currency,risk_level,doc_id,owner,status,status_label,ignore_reason,evidence,created_at,updated_at}`；状态流转：`pending → in_progress / done / ignored`，`in_progress → pending / done / ignored`，`done/ignored` 为终态（非法流转或未知状态 → 422 `VALIDATION_ERROR`）；置为 `ignored` 必须提供非空 `ignore_reason`（否则 422 `VALIDATION_ERROR`）；`owner` 可随时指派。扫描重复执行按 `(rule_code, resource_id)` 幂等：未终态任务刷新金额与证据，终态任务不重开。扫描超时（>5 分钟）返回 500 `INTERNAL_ERROR`。

### 7.3 预算与告警

| 方法 | 路径 | 参数 / Body | 返回 |
| --- | --- | --- | --- |
| GET | `/api/v1/budgets` | `period?`（默认当月） | `{period,items:[Budget],total}` |
| POST | `/api/v1/budgets` | body `{scope_type:cost_center\|project,scope_value,period?,amount>0,currency?="CNY",owner?="",thresholds?=[50,80,100]}` | 201 `Budget`（同 `scope_type+scope_value+period` 幂等更新） |
| PUT | `/api/v1/budgets/{budget_id}` | body `{amount?,owner?,thresholds?}` | `Budget`；不存在 404 `NOT_FOUND` |
| DELETE | `/api/v1/budgets/{budget_id}` | - | `{budget_id,deleted:true}`；不存在 404 `NOT_FOUND` |
| POST | `/api/v1/budgets/evaluate` | body `{period?}` | `{period,total_budgets,triggered,alerts:[BudgetAlert]}` |
| GET | `/api/v1/budgets/alerts` | `period?` | `{period,items:[BudgetAlert],total}` |

- `Budget = {budget_id,scope_type,scope_value,period,amount,currency,owner,thresholds,created_at,updated_at}`；`amount ≤ 0` 或阈值非法（非升序、超出 1..100）→ 422 `INVALID_RANGE`；非法 `scope_type` / 账期格式 → 422 `VALIDATION_ERROR` / `INVALID_PERIOD`。
- `BudgetAlert = {alert_id,budget_id,scope_type,scope_value,period,threshold_pct,level,level_label,spent,amount,usage_pct,message,channels:[{channel,ok,skipped,detail}],owner,notified_at,created_at}`；`level` 取达到的最高阈值：≥100 `exceeded`、≥80 `critical`、≥50 `warning`，未达最低阈值无告警。
- `evaluate` 按 `scope_type` 对应标签值（成本中心/项目，账单标签优先、资源快照标签兜底）汇总账期成本；同一 `(budget_id, period, threshold_pct)` 首次触发时发通知（钉钉/邮件/Webhook，内容含 `@owner`）并落库，后续评估不重复通知；通知失败或未配置仅记录 `channels`，不影响主流程。账期未同步 → 409 `BILL_NOT_SYNCED`。

## 8. 元信息与作业

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/v1/skills` | 返回 9 个 Skill 的 `{name,description,input_schema,output_schema}` |
| GET | `/api/v1/jobs/{job_id}` | 作业状态 `{job_id,kind,status,detail,created_at,updated_at}` |

## 9. 技术透视（Insights）

用于学习/透视项目内 Agent 编排、LLM、RAG（召回 → 重排 → 检索增强生成）、Skills 触发与 OpenAPI 的真实使用位置；元数据来自代码常量与当前配置，不落库。

| 方法 | 路径 | 参数 | 返回 |
| --- | --- | --- | --- |
| GET | `/api/v1/insights/overview` | - | `{project,llm,stages[],tech_stack[],agentscope_mapping[],rag,triggers[],planner,openapi,runtime,prompts[]}` |
| POST | `/api/v1/insights/rag-trace` | body `{query(1..512),top_k=5(1..10),generate=false}` | `{query,top_k,embedding,recall,rerank,prompt,generation}` |
| POST | `/api/v1/insights/plan-preview` | body `{question(2..2000)}` | `{question,extracted,heuristic_steps[],reflect_candidates[],llm,notes[]}` |
| GET | `/api/v1/insights/runs` | `limit=10(1..50)` | `{items:[{run_id,question,status,created_at,planner,period,planned_skills[],executed[],reflect_added[],tool_calls,citations_count,rag_used,llm_used,warnings[],tech_tags[],answer_excerpt}]}` |

- `overview`：`project.agentscope_used=true`（编排基于 AgentScope 2.x 的 `Agent` / `Toolkit` / `FunctionTool` / `ChatModelBase` / `MiddlewareBase` / `AgentState`，`agentscope_mapping` 列出各组件在项目中的落点）；`stages[i] = {order,key,title,tech[],module,trigger,detail,rag_used,rerank_used,llm_used,skills_used}`；`tech_stack[i] = {key,name,status:used|conditional|not_used,status_label,module,summary,points[]}`（`llm` 项按运行时配置动态返回：已配置 `DASHSCOPE_API_KEY` / `DEEPSEEK_API_KEY` → `status=used`、`status_label=已生效（{KEY} 已配置）`，未配置 → `status=conditional`、`status_label=条件使用（未配置 {KEY}）`；`embedding` 项按 `DASHSCOPE_API_KEY` 是否配置返回「已使用（DashScope 真实向量）」或「已使用（HashEmbedder 降级）」）；`triggers[i] = {skill,description,kind:keyword|default|reflect|llm_only,kind_label,keywords[],when,input_defaults,notes}`（关键词与 `planner.py` 同源常量）；`prompts[i] = {name,purpose,used,module}`。
- `rag-trace`：召回阶段 `embed(query)` → Milvus 混合检索（向量 HNSW/COSINE Top20 + BM25 Top20，RRF k=60 融合；`recall = {method:"hybrid_bm25_vector",index:"HNSW",metric:"COSINE",nprobe/ef,limit:20,total,hits:[{recall_rank,chunk_id,doc_id,score,source,title,url,chunk_index,excerpt,text_length}]}`）；`rerank = {method:"rrf",rule,k:60,top_k,selected[],dropped:[{...,drop_reason}]}`；命中非空时返回由 `prompts/rag/answer_grounded.md` 组装的 `prompt = {name,system,user}`；`generate=true` 时调用 `pipeline.generate`，`generation = {mode:grounded|no_key|llm_error|no_hits|not_requested,answer,citations[],llm_configured,provider,model}`，未配置 LLM Key 或 LLM 失败时仍返回检索引用。
- `plan-preview`：只读确定性预览（不调用 LLM），复用 `extract_period / extract_tag_key / extract_window / heuristic_plan / pin_steps` 与 `reflect` 触发条件；`extracted = {period,tag_key,window}`，`reflect_candidates[i] = {skill,matched,keywords[],condition,requires[]}`，`llm = {configured,provider,model,will_try,note}`。
- `runs`：解析 `analysis_runs.events` 得出真实技术使用——`planner=llm` 标记「LLM 规划」；`search_best_practice` 成功执行标记 `rag_used=true`；`reflect_added` 为未出现在 `plan` 事件但实际执行的技能（由 reflect 追加）；`citations_count` 来自 `citations` 事件 / `final.citations`。
- `rag-trace` 在 Milvus 不可用时返回 503 `MILVUS_UNAVAILABLE`。

## 10. 错误码表

| code | HTTP | 含义 |
| --- | --- | --- |
| `UNAUTHORIZED` | 401 | API Key 缺失或错误 |
| `RUN_NOT_FOUND` / `JOB_NOT_FOUND` / `NOT_FOUND` | 404 | 资源不存在（分析运行、作业、知识文档/重建任务） |
| `BILL_NOT_SYNCED` | 409 | 账期数据未同步 |
| `VALIDATION_ERROR` | 422 | 参数校验失败（含未知 window、set/remove 均为空、知识文档路径/类型非法、优化任务状态非法/忽略缺理由） |
| `INVALID_WINDOW` | 422 | 应用层收到未知窗口名（防御性兜底） |
| `INVALID_TAG_VALUE` | 422 | 必打标签值为空/含中文或空白/不在策略白名单内，或规则枚举、分摊模式非法 |
| `INVALID_RANGE` | 422 | 数值范围非法（成本中心层级 >4、负优先级、共享分摊比例/用量非法、预算金额 ≤0 或阈值非法） |
| `INVALID_ORDER` | 422 | 顺序/层级关系非法（父节点缺失、成环、删除有子节点的成本中心） |
| `INVALID_PERIOD` | 422 | 账期格式不是 `YYYY-MM` |
| `INVALID_DIMENSION` | 422 | 异常检测维度不是 `product` / `tag` / `instance` |
| `INVALID_DATE` | 422 | 日期不在账期内 |
| `CLOUD_TAG_UNSUPPORTED` | 422 | 未装配云侧标签写入适配器 |
| `MILVUS_UNAVAILABLE` | 503 | 向量库不可用 |
| `UPSTREAM_ERROR` | 502 | 阿里云/LLM 上游失败 |
| `CLOUD_TAG_FAILED` | 502 | 云侧标签写入失败（含未配置写权限） |
| `RESOURCE_SYNC_FAILED` | 502 | 云上 ECS 资源同步失败（凭证缺失/RAM 拒绝/上游错误） |
| `INTERNAL_ERROR` | 500 | 未捕获异常（响应含 `request_id`） |
