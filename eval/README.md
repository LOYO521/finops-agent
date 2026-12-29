# finops-agent 评测体系（evals）

> 目标：给 Agent 分析链路一个**可回归的成功率指标**——每次改代码/改 prompt/换模型后跑一遍，看成功率是涨了还是跌了。
> 作者：小技 ｜ 建立于 2026-12-29

## 为什么需要

目前 `tests/unit/` 只有 4 个纯逻辑单元测试（money / period / rrf / entity_extraction），**没有任何东西能证明「Agent 分析跑得对不对」**。
上一版 `eval/run_eval.py` 只评 RAG 检索命中率（文档题 10 + 图谱题 5），不覆盖 Agent 主链路。

## 三层结构

| 层 | 文件 | 评什么 | 成本 | 频率 |
|---|---|---|---|---|
| L1 检索层 | `run_eval.py`（已有） | RAG 召回命中率（doc / graph） | 低 | 改 RAG 时 |
| L2 Agent 层 | `agent_eval.py`（新增，**核心**） | **Agent 分析成功率** | 中（走 LLM 规划） | 每次改动后 / 每日 |
| L3 报告层 | `agent_eval.py --full` | 金额可追溯性、降级真实性 | 低 | 随 L2 一起 |

> 本文档重点讲 **L2 Agent 成功率回归**。

## L2：Agent 成功率怎么定义

一次 `/api/v1/analysis/runs` 调用算「成功」，需要**同时**满足 6 个条件（逐条打点，便于定位失败原因）：

| # | 维度 | 判定 |
|---|---|---|
| 1 | **跑完** | `status == done`，且拿到 `final` 事件（不超时/不报错） |
| 2 | **plan 正确** | 选中的 skill 集合覆盖 `expected_skills`；`forbidden_skills` 一个都没出现 |
| 3 | **工具零失败** | 所有 `tool` 事件 `status == ok`（`error_code` 为空） |
| 4 | **无警告** | `warnings == []`（预算耗尽、skill 报错都会进这里） |
| 5 | **报告有效** | `answer_markdown` 长度 ≥ 阈值，且含「结论摘要」+ 至少一个结论数字 |
| 6 | **无空转** | `tool_calls >= 1`（问「你好」这类应命中兜底 skill，不能 0 调用） |

**口径**：6 项全过 = pass。任何一项挂 = fail，并在 `fail_reason` 里标出是哪一项。
**成功率 = pass 用例数 / 总用例数**。

### 为什么第 6 条这么定

现状探针发现：问「你好」「今天天气怎么样」→ `planner=llm` 返回 0 个 skill → 报告输出「本次分析未取得可用数据，请先同步账单与资源」。
这是**假失败**：用户问了非 FinOps 问题，agent 什么都没干就交差。这种要算 fail（该走兜底 `summarize_cost` 或明确拒答，而不是误导性提示去 sync）。

### 断言里的 expected_skills 从哪来

按 `planner.heuristic_plan()` 的意图规则 + 真实 LLM 跑的观察结果交叉定：

| 意图 | 必含 skill |
|---|---|
| 总成本/构成 | `summarize_cost` |
| 账单明细 | `query_bill` |
| 分账/部门/未分配 | `allocate_cost` |
| 闲置 | `idle_detection` |
| 异常突增 | `detect_anomaly`（常带 `summarize_cost`） |
| 建议/降本 | `search_best_practice`（+ 前置数据 skill） |
| 新增资源标签 | `tag_audit` |

`forbidden_skills` 用来抓「答非所问」：比如问「总成本」不该去调 `idle_detection`。

## 怎么跑

### 1. 先起本地代理（可选，SSH 隧道方式见下）

```bash
# 方式 A：在 ECS 宿主机上直接跑（容器内也能跑）
bash eval/run_agent_eval.sh

# 方式 B：从本地通过 SSH 跑（推荐，不占容器）
python3 scripts/run_evals_local.py        # 走 sshpass -> 127.0.0.1:8010
```

### 2. 跑完看什么

输出两份：`eval/results/agent_eval_<ts>.json`（全量明细）+ 控制台汇总：

```
用例 18 | 通过 14 | 成功率 77.8% | 平均工具调用 3.4 | 平均耗时 12.3s
失败用例：
  A07 [plan]  期望 [idle_detection] 实际 [summarize_cost]
  A11 [tool]  search_best_practice ok=false MILVUS_UNAVAILABLE
  A16 [empty] tool_calls=0，报告无数据
```

### 3. 回归对比

```bash
python3 eval/agent_eval.py --compare eval/results/agent_eval_<旧>.json
```
> 对比输出：成功率变化、新失败、已修复。CI 里 `--fail-under 0.8` 低于阈值退非 0。

## 基线（2026-12-29 首跑）

**成功率 77.8%（14/18 通过），平均工具调用 ~2.0。**

失败 4 条 = 3 类根因（都在 `reporter.py::_summary_lines`）：
| 用例 | 失败点 | 根因 |
|---|---|---|
| A04 帮我看看账单明细 | `report_ok` | `_summary_lines` 没处理 `query_bill` → 有数据也输出「未取得可用数据」 |
| A08 最近新增的资源标签都打好了吗 | `report_ok` | `_summary_lines` 没处理 `tag_audit` → 同上 |
| A17 你好 / A18 今天天气怎么样 | `report_ok` | 非 FinOps 问题 planner 0 步 → 误导性提示「请先同步账单」 |

> A04 有时会命中 `query_bill` 有时 `summarize_cost`（LLM 规划不稳）。

### 待修清单
1. `_summary_lines` 给 `query_bill` / `tag_audit` 补一句摘要（3 个失败用例一次修掉）
2. planner 对非 FinOps 输入走兜底或明确拒答

## 陷阱（踩过的）

1. **容器内 `/app` 是镜像副本，不是挂载**——改了 `src/` 必须重建镜像才生效；`eval/` 同理，`docker cp` 或重建后才有。
2. **`curl` 不在容器里**——用 `docker exec finops-api python -c "import urllib.request..."` 或宿主机 `curl http://127.0.0.1:8010`。
3. **宿主机端口是 8010**（不是 8000）：`API_HOST_PORT` 映射 `127.0.0.1:8010:8000`。
4. **`API_KEY` 从 `/opt/finops/.env` 读**，不要硬编码。
5. 账单数据在 `data/sqlite/finops.db`（宿主机路径，也是容器 `/data/sqlite` 卷的落点）；`bills` 表列名是 `bill_date`（不是 period）。
6. LLM 规划走百炼 `qwen-plus`，**每次跑会消耗 DashScope 额度**；18 条用例一轮约 1~2 分钟、几十次调用。
7. Milvus 若不可用，`search_best_practice` 会进 `warnings`（`MILVUS_UNAVAILABLE`），这是**真实失败**不是误报——评测会如实抓出来。

## 文件清单

```
eval/
├── run_eval.py            # L1 RAG 检索评测（原有，本次未改）
├── run_eval_remote.sh     # L1 远端跑法
├── agent_eval.py          # L2 Agent 成功率回归（新增）
├── cases/agent_cases.json # L2 用例集（新增，18 条）
└── results/               # 评测结果落盘（gitignore）
```
