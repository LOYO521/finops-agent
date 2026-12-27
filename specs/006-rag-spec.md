# 006 · RAG 规范

> 状态：Implemented（v0.3 混合检索 + 可选 SAG2）· 实现：`src/finops/rag/` · 存储：Milvus（见 `006` §3 / `002-data-model.md` §2）

## 1. 知识来源

知识目录由 `KNOWLEDGE_DIR` 指定（默认 `data/raw/knowledge/`；容器内 `/data/knowledge`，挂载持久化卷），支持以下格式：

| 格式 | 解析方式 | 元数据 / 出处 |
|------|----------|---------------|
| `.md` / `.markdown` | 纯文本，支持 YAML 风格 front matter | front matter `title` / `url` / `category` / `product` / `phase` / `tags` / `updated_at`，否则标题取首个标题 |
| `.txt` | 纯文本 | 文件名作标题，元数据按目录/关键词推断 |
| `.pdf` | PyMuPDF 提取文本（扫描件无文本时报错，提示先 OCR） | PDF metadata `title`，否则文件名 |
| `.docx` | python-docx 段落 + 表格（标题样式转 Markdown 标题） | 首个标题 / 文档属性 `title` |

文档元数据（用于标量过滤与引用溯源）：

- `doc_id = sha1(source)[:16]`（稳定、URL 安全，同一来源重复上传幂等）；
- `category`：`aliyun` / `upload` / `general`（front matter 可覆盖，如 `finops` / `billing`）；
- `product`：front matter 优先，否则按文件名/标题/内容关键词推断（`ecs` / `rds` / `oss` / `slb` / `eip` / `billing` / `general` 等）；
- `phase`：`inform` / `optimize` / `operate` / `general`（front matter 优先，否则按关键词推断）；
- `tags`：front matter 的逗号/行内列表/多行 `- item` 解析为字符串数组；
- `updated_at`：front matter 优先，否则文件 mtime，统一 UTC ISO-8601。

阿里云帮助文档（27 篇默认清单见 `rag/aliyun_docs.py`）由 `scripts/import_aliyun_docs.py` 抓取并转成带 front matter（`title` / `url` / `source` / `fetched_at` / `last_modified`）的 Markdown，落在 `<KNOWLEDGE_DIR>/aliyun/`：

```bash
uv run python scripts/import_aliyun_docs.py            # 抓取（增量覆盖）+ 增量入库
uv run python scripts/import_aliyun_docs.py --fetch-only  # 仅抓取落盘
uv run python scripts/import_aliyun_docs.py --url https://help.aliyun.com/zh/ecs/savings-plans
```

其他建议内容：FinOps 框架（原则、阶段）、计费模型（ECS/RDS/OSS/EIP）、治理实践（标签规范、预算告警、SOP）、优化手段（包年包月 vs 按量、节省计划、闲置释放）。

## 2. 摄取管道（`ingest.py`）

```
load(loader.parse_document + 元数据) → chunk(按 H2 切片) → embed(批量) → upsert(Milvus)
```

- 全量：`build_index(reset=True)` 遍历知识目录（跳过隐藏文件与不支持后缀，单个坏文件跳过不中断）；支持可选进度回调（供异步重建任务上报进度）；
- 增量：`index_file(path)` 仅解析该文件，先 embed 再按 `source` 删除旧切片后 upsert（同名覆盖上传/重新抓取即增量更新）；
- 删除：`remove_document(source)` / `delete_by_doc_id(doc_id)` 按 `source` / `doc_id` 删除并 flush；
- Schema 兼容：集合不存在、缺少任一必需标量字段（含 `url` / `doc_id` / `category` / `product` / `phase` / `tags` / `updated_at`）或标量索引不匹配时，`needs_rebuild()` 返回真，`build_index` / `index_file` 自动走 ingest 重建路径（drop 后按新 schema 全量重建，不破坏知识目录磁盘数据）。

### 切片策略（`chunker.py`）

- 按 Markdown **二级标题（`##`）** 切分为章节，更多级标题（`###`）归属当前二级章节；
- 每个切片正文 300–600 字符（目标上限 `MAX_CHARS=600`），相邻窗口重叠 `OVERLAP=50` 字符；过短章节（< 300）与其上下文合并或保留（不补无意义内容）；
- **连续表格行（以 `|` 开头）整表不切**：表格块作为原子单元，即使超过字符上限也保持完整；
- 每个切片头部拼接上下文前缀 `文档标题 > 章节标题`（文档无标题时退化为章节标题），计入切片文本长度；
- chunk_id = `sha1(source + chunk_index + text[:64])`，保证幂等；
- 保留 `title`（章节标题）、`doc_title`（文档标题）、`source`（相对路径）、`url`（出处链接）与文档级元数据 `doc_id/category/product/phase/tags/updated_at`。

### Embedding

- 主路径：`text-embedding-v3`（维度 `EMBEDDING_DIM=1024`），批量 10 条/请求，失败重试 2 次，超限指数退避；
- 降级：未配置 `DASHSCOPE_API_KEY` 时切换确定性 `HashEmbedder`（同维度、无网络），保证上传/检索/重建链路可跑通，并在检索响应与 trace 中标注 `degraded=true` / `embedding.provider=hash`；
- 任何路径都不得伪造向量或引用。

## 3. 检索（`retriever.py` / `sag2.py`）

混合检索：**BM25 + 向量召回各 Top20 → RRF 融合（k=60）→ 返回 Top N**；可选引入 SAG2（BM25 + JEV 多跳）作为第三路或独立引擎。

检索引擎由 `RAG_ENGINE` 切换：

| `RAG_ENGINE` | 行为 | 依赖 | 失败行为 |
|------|------|------|------|
| `milvus`（默认） | Milvus 向量 + 纯 Python BM25 双路 RRF | Milvus + Embedding | 503 `MILVUS_UNAVAILABLE` |
| `hybrid` | 双路 + SAG2 CLI 第三路，三路 RRF（`method=hybrid_bm25_vector_sag2`） | Milvus + Embedding + SAG2 CLI | SAG2 不可用自动降级双路，trace 记录 `sag2.ok=false/error` |
| `sag2` | 仅 SAG2 CLI（`method=sag2_fast|sag2_deep`），不依赖 Milvus/Embedding | SAG2 CLI | 503 `MILVUS_UNAVAILABLE`（提示确认 CLI 与索引） |

SAG2 配置：`SAG2_MODE=fast|deep`（fast 为本地 FTS5，无需 Jev 凭据；deep 需先 `sag config` 配置 JEV）、`SAG2_COMMAND`（默认 `sag`）、`SAG2_TIMEOUT`（默认 30s）、`SAG2_DATA_DIR`（透传 `SAG_DATA_DIR`）。CLI 安装：`npm install -g --registry=https://registry.npmjs.org @zleap-ai/sag@1.0.3`；首次检索前自动执行 `sag check` / `sag add <knowledge_dir> --types md,txt,pdf,docx`，必要时 `sag config --enable`。

SAG2 返回的证据条目按文件路径与 heading/content 匹配已有切片元数据（未命中则用 `loader.document_metadata` 自 document_text/文件解析补齐 `doc_id/category/product/phase/tags/updated_at`）；同样支持 `category/product/phase/doc_id` 精确过滤与 `tags` 全包含；`sag2_score=1/rank`，独立引擎下 `score=sag2_score`。

| 参数 | 默认 | 说明 |
|------|------|------|
| top_k | 5 | 返回切片数（1..20） |
| recall_top_k | 20 | 向量/BM25/SAG2 各自召回上限（`RECALL_TOP_K`） |
| rrf_k | 60 | RRF 融合常数（`RRF_K`） |
| metric | COSINE | 向量相似度（HNSW 索引） |
| coverage_low_threshold | 0.55 | Top1 分数低于该值时提示覆盖不足（`COVERAGE_LOW_THRESHOLD`） |

- 标量过滤：`filters` 支持 `category` / `product` / `phase`（可选 `doc_id` / `tags`），向量检索、BM25 语料查询与 SAG2 结果过滤都施加同样条件；
- 向量召回：`embed(query)` → Milvus HNSW 检索 `Top20`（COSINE，`ef` 搜索参数）；
- 关键词召回：对过滤后的切片语料做纯 Python BM25（中英文混合分词：ASCII 词 + CJK 二元组）取 `Top20`；
- SAG2 召回（可选）：调用 CLI 取 `Top20` 证据，转换为统一 hit 结构后参与 RRF；
- RRF 融合：`rrf_score = Σ 1/(rrf_k + rank_i)`（rank 从 1 开始，向量、BM25 与可选 SAG2 各自贡献），按 `rrf_score` 降序输出 Top `top_k` 并去重；同分时向量名次优先、再按 BM25 名次、SAG2 名次、chunk_id 稳定排序；
- 每条结果必带 `doc_id` 与 `title`（以及 `source` / `url` / `chunk_index` / `text` / `category` / `product` / `phase` / `tags` / `updated_at`）；同时返回 `score`（向量 COSINE 相似度，仅 BM25 命中时为 0.0；sag2 模式下为 `1/rank`）与 `rrf_score` / `vector_score` / `bm25_score` / `sag2_score`；
- 覆盖不足提示：无命中或 Top1 的 `score < 0.55` 时，响应携带 `hint="coverage_low"`；sag2 模式有命中即不判低覆盖，hybrid 中由 SAG2 命中的 Top1（`sag2_score > 0`）也不判低覆盖；
- 降级：未配置 LLM Key 时走 HashEmbedder，响应带 `degraded=true` 与 `embedding` 元数据（`provider/model/dim/degraded`）；`degraded` 在 sag2 模式下恒为 false（不依赖 Embedding）；
- 不可用：Milvus 不可用时如实返回 503 `MILVUS_UNAVAILABLE`，不返回任何编造引用；sag2 模式下 SAG2 CLI 不可用同样返回 503（错误码保持 `MILVUS_UNAVAILABLE` 兼容既有契约，文案提示 SAG2）；
- `retriever.trace()` 返回召回/融合明细（`embedding` / `recall` / `rerank` / `engine` / `sag2`），供 `POST /api/v1/insights/rag-trace` 展示；`rerank.method="rrf"`、`k=60`，保留 `selected` 与 `dropped` 及 `drop_reason`。

## 4. 回答生成（`pipeline.py`）

1. 混合检索 Top-K（可透传过滤条件）；
2. 以 `prompts/rag/answer_grounded.md` 组装上下文（带 `[1][2]` 编号与来源链接）；
3. LLM 仅允许基于上下文回答，无依据时输出「知识库中未找到相关内容」，不编造引用；无命中或 Milvus 失败不生成答案；
4. 返回 `{answer, citations, hint, degraded}`，`citations` 与编号一一对应且含 `doc_id` / `url`；Agent 报告引用行末附 `[查看出处](url)`，前端渲染为可点击链接并支持 `[引用:doc_id]` 溯源。

## 5. 文档状态机与异步重建

- 上传状态机：`pending → parsing → indexed` 或 `pending → parsing → failed`；
  - 上传先落库状态 `pending`，开始解析置 `parsing`，入库成功置 `indexed` 并记录 `chunk_count` / `indexed_at`；解析或向量库失败置 `failed` 并持久化 `failure_reason`；
  - 解析/入库失败时回滚磁盘文件，保持磁盘与向量库一致；
- 文档目录（SQLite `knowledge_documents`）记录 `doc_id/source/name/title/url/kind/size_bytes/category/product/phase/tags/status/chunk_count/created_at/updated_at/indexed_at/failure_reason`；
- 全量重建：`POST /api/v1/knowledge/rebuild` 创建异步任务（SQLite `knowledge_tasks`，`pending → running → done/failed`）返回 `task_id`；进度字段 `total_files/processed_files/indexed_files/failed_files/total_chunks/detail`，可通过 `GET /api/v1/knowledge/tasks/{task_id}` 查询；重建同步刷新文档目录；
- 传统同步入口 `make index` / `POST /knowledge/reindex` 保留；重建期间检索接口如实返回 503 的 `MILVUS_UNAVAILABLE`；
- 网页上传：支持 `.md/.markdown/.txt/.pdf/.docx`（≤ `KNOWLEDGE_UPLOAD_MAX_MB`，默认 20MB，`/knowledge/upload` 与旧 `/knowledge/documents` 均可用）；同名覆盖并增量入库；
- 增量更新：文档按 `source` 替换切片；删除按 `doc_id`（或旧接口按 `source`）同时删除文件、向量与目录记录；
- 质量抽检：每次重建后抽样 10 个查询，人工核对 Top-3 相关性，记录到 `docs/adr/`。

## 6. 评估

| 指标 | 目标 | 方法 |
|------|------|------|
| 命中率 Hit@5 | ≥ 85% | 30 条预置问答对（`tests/fixtures/rag_eval.yaml`） |
| 引用完整率 | 100% | 答案中每个事实句都有 citation |
| 引用出处 | 阿里云文档命中可点击跳转原文 | `tests/unit/test_rag_pipeline.py` / `tests/integration/test_knowledge_documents.py` |
| 检索延迟 P95 | < 1.5s | `tests/integration` 基准 |
| 混合检索正确性 | RRF 融合排序与标量过滤单测通过 | `tests/unit/test_retriever_trace.py` |
| SAG2 集成 | 三路 RRF、hybrid 降级、sag2 独立引擎与 CLI 适配单测通过 | `tests/unit/test_sag2.py` |

## 7. 验收挂钩

对应 `008-acceptance.md` 中 AC-04 组。
