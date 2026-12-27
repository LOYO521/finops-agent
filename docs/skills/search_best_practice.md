# knowledge.search_best_practice

| 字段 | 值 |
| --- | --- |
| Skill 名称 | `search_best_practice` |
| 实现文件 | `src/finops/skills/knowledge/search_best_practice.py` |
| 所属模块 | knowledge（RAG 知识库） |
| 只读 | 是 |
| 需外部服务 | Milvus + Embedding（DashScope 或 Hash 兜底） |

## 1. Skill 名称

`search_best_practice` —— 在 FinOps 知识库中混合检索最佳实践切片，返回文本、来源、可追溯元数据与相似度。

## 2. 功能说明

- 做什么：BM25 关键词召回与向量召回各取 Top20，经 RRF（k=60）融合排序后返回 Top-K 切片；支持 `category/product/phase/doc_id/tags` 标量过滤。
- 边界：不生成答案（生成由 `POST /knowledge/ask` 或 Agent 报告阶段完成）；不跨集合检索；不写库。
- 数据口径：知识源为 `data/raw/knowledge/` 与上传目录 `uploads/`；切片按 Markdown 二级标题切分，单片 300–600 字符、重叠 50 字符，连续表格整表不切，头部拼 `文档标题 > 章节标题`；`doc_id = sha1(source)[:16]`。
- 降级：无 Embedding Key 时使用确定性 Hash 向量继续跑通链路，输出 `degraded=true`；Milvus 不可用返回 `MILVUS_UNAVAILABLE`（503），禁止编造引用。
- 覆盖提示：无命中或 Top1 向量相似度 `< 0.55` 时输出 `hint="coverage_low"`，调用方应提示「知识库覆盖不足，建议补充文档」。

## 3. 使用场景

| 场景 | 典型提问 | 是否首选 |
| --- | --- | --- |
| 方法论检索 | 「FinOps 分账最佳实践是什么？」 | 是 |
| 优化依据 | 「闲置资源回收有什么建议？」 | 是 |
| 限定范围检索 | 「只看 aliyun/ecs 优化阶段的最佳实践」 | 是（传 filters） |
| 数字类问题 | 「11 月花了多少钱？」 | 否（用账单类 Skill） |

## 4. 输入参数

| 参数 | 类型 | 必填 | 默认 | 约束 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `query` | string | 是 | - | 非空 | 检索语句，建议包含产品/场景关键词 |
| `top_k` | int | 否 | `5` | `1..20` | 返回切片数 |
| `filters` | object | 否 | - | 见下表 | 标量过滤条件（AND 组合） |

`filters` 字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `category` | string | 文档分类（如 `aliyun` / `upload` / `general`） |
| `product` | string | 产品线（如 `ecs` / `finops` / `oss`） |
| `phase` | string | 生命周期阶段（`inform` / `optimize` / `operate`） |
| `doc_id` | string | 限定单篇文档 |
| `tags` | string[] | 文档标签（Milvus `ARRAY_CONTAINS` 过滤） |

## 5. 输出结果

```json
{
  "hits": [
    {
      "chunk_id": "9f2c1b7e...",
      "doc_id": "a1b2c3d4e5f60718",
      "doc_title": "成本治理手册",
      "text": "成本治理手册 > 标签规范\n标签规范是分账的前提……",
      "source": "aliyun/governance.md",
      "title": "标签规范",
      "score": 0.83,
      "url": "https://help.aliyun.com/zh/...",
      "rrf_score": 0.0325,
      "vector_score": 0.83,
      "bm25_score": 4.12,
      "category": "aliyun",
      "product": "finops",
      "phase": "operate",
      "tags": ["finops"],
      "updated_at": "2026-12-01T00:00:00+00:00"
    }
  ],
  "degraded": true,
  "embedding": {
    "provider": "hash",
    "model": "hash-embedder",
    "dim": 1024,
    "degraded": true
  },
  "hint": "coverage_low"
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `chunk_id` | string | 切片唯一 ID，用于引用回溯与去重 |
| `doc_id` / `doc_title` | string | 文档稳定 ID 与文档标题（每条结果必带） |
| `source` / `title` | string | 来源文件与章节标题 |
| `score` | float | 向量相似度（COSINE；仅 BM25 命中时为 0.0）；Top1 < 0.55 触发 `coverage_low` |
| `rrf_score` | float | RRF 融合分 `Σ 1/(60+rank)` |
| `vector_score` / `bm25_score` | float | 两路原始召回分 |
| `category/product/phase/tags/updated_at` | - | 标量元数据，便于溯源与前端口径展示 |
| `degraded` | bool | 是否处于 Hash 向量降级模式 |
| `embedding` | object \| null | 当前 Embedding 提供方、模型、维度与降级标记 |
| `hint` | string \| null | 覆盖不足提示：`coverage_low` 或 `null` |

错误码：

| 错误码 | 触发条件 | Agent 侧处理 |
| --- | --- | --- |
| `MILVUS_UNAVAILABLE` | Milvus 未启动/连接失败/集合缺少过滤字段 | 报告「数据说明」标注知识库不可用，其余结论照常输出，禁止编造引用 |

## 6. 调用规则

- 前置依赖：知识库已构建（`make index`、`POST /knowledge/reindex` 或 `POST /knowledge/rebuild`）。
- 可并行：全部账单/资源类 Skill。
- 幂等与去重：相同 query + filters 在一个 run 内只执行一次；切片按 `chunk_id` 去重进入引用列表（上限 5 条）。
- 规划约束：`query` 与 `filters` 允许 LLM 生成，但不得包含账期数字、金额等事实性参数。
- 超时与重试：20s 超时，失败重试 1 次。

## 7. 注意事项

- 检索结果不得作为金额依据；金额只能来自账单类 Skill。
- Milvus 不可用属于预期降级路径，禁止伪造引用或省略警告。
- 无 Embedding Key 时链路仍可跑通，但必须在报告/响应中披露降级。
- 知识文件更新后需重新执行 `scripts/build_knowledge_base.py` 或调用 `POST /knowledge/reindex` / `POST /knowledge/rebuild`。
