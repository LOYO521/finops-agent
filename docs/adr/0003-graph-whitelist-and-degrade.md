# ADR 0003：图谱查询走白名单模板 + 失败自动降级

- 状态：已采纳
- 日期：2026-12

## 背景

引入 Neo4j 后出现两个风险：

1. **注入**：如果让 LLM 生成 Cypher，用户一句「列出所有节点」就可能扫全库，
   甚至拼出破坏性语句（`DELETE`）。图数据库比关系库更脆弱——一个 `MATCH (n)` 就是全图扫描。
2. **单点故障**：图谱是新加的「第三路召回」，它挂了不能拖垮整个检索。

## 决策

### 1. Cypher 只允许白名单模板

`infrastructure/gateway/graph/neo4j_gateway.py` 里所有查询都写死在 `TEMPLATES` 字典里，
**参数用 `$name` 占位**，绝不拼接字符串。当前 6 个模板：

| key | 用途 |
|---|---|
| `resource_tags` | 资源 → 标签（1 跳） |
| `cost_center_allocation` | 成本中心分账（1 跳 + 边属性） |
| `resource_chain` | 资源 → 产品 → 账期 → 成本中心（多跳 + 标签分账） |
| `tag_resources` | 按标签键值反查资源 |
| `untagged_resources` | 未打标资源 |
| `ontology_counts` | 图谱本体各类型节点计数 |

LLM / 用户的自然语言 **只决定用哪个模板 + 填参数**（`extract_entities` 抽实体），
它不会生成 Cypher。

### 2. 图谱失败自动降级

```python
try:
    graph_hits = await GraphRetriever().search(query, top_k=top_k)
except Exception:              # 图谱路失败不能拖垮主链路
    graph_degraded = True
```

- 图谱异常 ⇒ 退回纯「向量 + BM25」，响应里带 `graph.degraded=true`
- 图谱 hit 为空 ⇒ 沿用向量顺序，不做无谓的 RRF 重排
  （见 `rag/retriever.py`：`ordered = fused if fused else vector_ranked`）

## 后果

✅
- 不可能被自然语言诱导出全图扫描或破坏性 Cypher
- 图谱挂了系统仍然能用（降级有标记，可观测）

⚠️
- 每加一种新问法就要加一条模板 + 实体抽取规则（`extract_entities`），扩展是人工的
- 模板能覆盖的问法有限，泛化问法（「哪些资源浪费钱」）还不进图谱路

## 对照实验

关掉图谱（`NEO4J_URI=""`）跑评测：**10/15 (66.7%)，图谱题 0/5**；
开着图谱：**14/15 (93.3%)，图谱题 5/5**。说明图谱路确实在干活，不是摆设。
