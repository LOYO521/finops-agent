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

## 基线（2026-12-30 三轮连跑）

**中位数 94.4%（17/18），区间 94.4%–100%，平均工具调用 ~2.0。**

| 轮次 | 通过 | 成功率 | 平均工具调用 | 失败 |
|---|---|---|---|---|
| run1 | 18/18 | 100.0% | 2.17 | — |
| run2 | 17/18 | 94.4% | 1.94 | A04 |
| run3 | 17/18 | 94.4% | 2.00 | A03 |

> 结果文件：`eval/results/agent_eval_stab_run{1,2,3}.json`
> **基线用中位数 94.4%，不要用 100%**——那是运气好的一轮。CI 阈值建议 `--fail-under 0.90`。

### 第一轮（2026-12-29）→ 修复后：77.8% → 94.4%

首跑 77.8%（14/18），4 条失败 = 4 类根因，已全部修好：

| 用例 | 失败点 | 根因 | 修法 |
|---|---|---|---|
| A08 新增资源标签 | `report_ok` | `_summary_lines` 没 `tag_audit` 分支 | 补摘要行（新增数/合规数/缺失/非法） |
| A04 账单明细 | `report_ok` | `_summary_lines` 没 `query_bill` 分支 | 补摘要行（行数 + 合计金额） |
| A17/A18 非 FinOps 输入 | `report_ok` | planner 0 步 → 误导性提示「请先同步账单」 | 兜底分流：无 results → 说「不在 FinOps 范围」 |
| A04 规划选错 skill | `plan_ok` | `_BILL_DETAIL_WORDS` 没有「账单」二字 | 关键词补 `账单`/`清单` |

## 已知缺陷（`expect_fail`，**已全部修复 2026-12-30**）

这 3 条曾登记为已知缺陷（`summarize()` 会把它们单列成 `known_fail`，不污染 `new_fail`
的新回归信号）。**2026-12-30 全部修好，`expect_fail` 标记已摘除**：

| 用例 | 症状 | 根因 | 修法 |
|---|---|---|---|
| A03 上个月成本是多少 | `tool_calls=0`（plan 有步骤但一个工具没调） | AgentScope 的 LLM 对话层跳过 tool-calling，直接出结论 | `AnalysisSession.run_planned_steps()` + `runtime` 尾部兜底：`used_llm && calls==0 && initial_steps` → 按 initial_steps 补跑 |
| A04 帮我看看账单明细 | planner 选 `summarize_cost` 而非 `query_bill` | LLM planner 选 skill 有概率偏差 | `planner._enforce_intent_keywords()`：命中 `_BILL_DETAIL_WORDS` 而无 `query_bill` → 代码层补步 |
| A10 看看有没有浪费的资源 | 8 次预算烧光触发 `no_warning` | LLM 每轮给的 `cpu_threshold_pct`/`days` 略有不同，绕过去重键 | 阈值提为常量 `_IDLE_CPU_THRESHOLD_PCT`/`_IDLE_DAYS`，`pin_steps()` 强制覆盖 |

> 根因同一族：**LLM 层的两个非确定性来源**——规划层（LLM 选 skill）与执行层
> （AgentScope ReAct 调不调工具）。修法统一是「代码层确定性护栏」，不依赖模型听话。
> 决策记录见 `docs/adr/0007-llm-fallback-guards.md`。
>
> **遗留**：A17/A18（「你好」「今天天气怎么样」）LLM planner 会返回 6 步全量计划并真实执行，
> 用例判 pass 但语义上不该给问候语跑成本分析。后续可加「意图命中为空时计划应为空」的规则。

## 修复记录（2026-12-30）

| 阶段 | 成功率 | 平均工具调用 | 说明 |
|---|---|---|---|
| 首跑（12-29） | 77.8% (14/18) | 1.89 | 基线，4 条失败 |
| reporter/关键词修复 | 94.4% (17/18) | 2.00 | 修 A04/A08/A17/A18 |
| + tool-calling 兜底 | 100.0% (18/18) | 2.67 | `run_planned_steps()` 救回 A03 |
| + planner 意图补步 & 阈值钉死 | **100.0% (18/18)** | 2.78 | 修 A04 选错 / A10 重复调用 |

结果文件：`agent_eval_after_backfill1/2.json`、`agent_eval_fixed_planner.json`、
`agent_eval_v2_run{1,2}.json`。

修复后的三轮复测：**100% / 100% / 94.4%**。第三轮唯一失败 A13 是
**milvus 在 19:58:19 重启**（`RestartCount=24`）撞出的 `MILVUS_UNAVAILABLE` 假失败，
单独重跑 A13 通过（6 步全 ok）。**修好的 3 条已知缺陷（A03/A04/A10）在后续所有轮次均为 pass。**

### 验证通过的功能（regression 就绪）

- `tests/unit/test_agent_runtime.py` **25 条全绿**（新增 4 条兜底测试：
  `test_session_run_planned_steps_*` ×3 + `test_runtime_backfills_when_llm_skips_tool_calling`）。
- 兜底触发可观测：`docker logs finops-api | grep "未调用任何工具"`（本次跑触发 3 次）。
- 18 条 L2 用例 100% 通过，`--fail-under 0.90` 可接 CI。

## 陷阱（踩过的）

1. **容器内 `/app` 是镜像副本，不是挂载**——改了 `src/` 必须重建镜像才生效；`eval/` 同理，`docker cp` 或重建后才有。
2. **`curl` 不在容器里**——用 `docker exec finops-api python -c "import urllib.request..."` 或宿主机 `curl http://127.0.0.1:8010`。
3. **宿主机端口是 8010**（不是 8000）：`API_HOST_PORT` 映射 `127.0.0.1:8010:8000`。
4. **`API_KEY` 从 `/opt/finops/.env` 读**，不要硬编码。
5. 账单数据在 `data/sqlite/finops.db`（宿主机路径，也是容器 `/data/sqlite` 卷的落点）；`bills` 表列名是 `bill_date`（不是 period）。
6. LLM 规划走百炼 `qwen-plus`，**每次跑会消耗 DashScope 额度**；18 条用例一轮约 4~5 分钟、几十次调用。
7. Milvus 若不可用，`search_best_practice` 会进 `warnings`（`MILVUS_UNAVAILABLE`），这是**真实失败**不是误报——评测会如实抓出来。
   ⚠️ **milvus 会自己反复重启**（`docker inspect milvus | grep RestartCount` 截至 2026-12-30 已 24 次，
   本机 1.7GB 内存只剩 ~470MB）。重启窗口（约 20~60s）内跑评测会撞出 `MILVUS_UNAVAILABLE`
   的**假失败**（如 A13）。判定前先 `docker ps | grep milvus` 确认它 Up 超过 2 分钟，
   或 `docker logs milvus | tail` 看有没有 `channel not available` 的 catch-up 日志。
8. **容器里写结果会 PermissionError**：`run_agent_eval.sh` 每次 `docker cp` 把宿主机 root 文件拷进容器，而容器进程是 `finops`(uid 10001) → 写不了 `agent_eval_latest.json`。脚本已在 cp 后 `docker exec -u root finops-api chown -R finops:finops /app/eval/results`。
9. **别叠跑评测**：3 个 run 同时跑会把 DashScope 拖到超时、外层 ssh 被 kill（`Killed by signal 1`）。后台跑必须 `setsid ... </dev/null`，否则 `&` 会让 ssh 挂着。跑前先 `pgrep -f agent_eval.py` 确认没残留进程。
10. **ECS 宿主机 python3 是 3.6**，`py_compile` 刷 `future feature annotations` 报错——语法检查要在容器内做：`docker exec finops-api python -c "import py_compile; py_compile.compile(...)"`。
11. **单条用例 ~14s，18 条 ~4-5 分钟**。ssh 单次调用超时别设太短（600s 才稳），或放后台轮询。

## 文件清单

```
eval/
├── run_eval.py            # L1 RAG 检索评测（原有，本次未改）
├── run_eval_remote.sh     # L1 远端跑法
├── agent_eval.py          # L2 Agent 成功率回归
├── cases/agent_cases.json # L2 用例集（18 条）
├── validate_cases.py      # 用例 schema 校验（新增，CI 门禁）
├── SPEC.md                # 「Agent 回归评测规范 v1」方法论（新增）
└── results/               # 评测结果落盘（gitignore）
tests/unit/test_validate_cases.py  # 校验器自测（14 条）
```

## 规范与方法论

方法论层（与具体项目无关、可迁移）单独放在 **`eval/SPEC.md`** ——「Agent 回归评测规范 v1」，
六条规范 + 用例 schema 校验 + kit 骨架。本文件是**本项目的落地口径**，SPEC 是**可复用的标准**。

| 规范 | 落地 |
|---|---|
| 1 用例机检 | `validate_cases.py` + CI 步骤 `Validate eval cases (schema)` |
| 2 逐条 AND 判分 | `agent_eval.py` 的 `CHECKS`（6 项） |
| 3 expect_fail 分层 | `summarize()` 的 `known_fail` / `new_fail` |
| 4 回归门禁 | `--fail-under` / `--compare` / `--replay` |
| 5 连跑 3 次取中位 | 见上方「基线」 |
| 6 环境健康前置检查 | 见「陷阱 7」（milvus RestartCount） |

### 新增用例的流程（强制）

```bash
# 1. 写用例进 eval/cases/agent_cases.json
# 2. 过 schema（必须 --strict）
python3 eval/validate_cases.py --strict
# 3. 单跑新用例验证
python3 eval/agent_eval.py --id A19
# 4. 跑全集 + 对比基线
python3 eval/agent_eval.py --compare eval/results/<baseline>.json --fail-under 0.90
```

### 怎么改 schema

改 `validate_cases.py` 的规则后，**必须同步改 `tests/unit/test_validate_cases.py`**，
否则校验器自己坏了没人知道（`uv run pytest tests -q` 会跑它）。
