# Skills 文档索引

本目录是 Agent 可调用工具（Skills）的**规范文档**，与 `src/finops/skills/` 下的实现一一对应。
运行时可通过 `GET /api/v1/skills` 获取自动生成的工具清单（`BaseSkill.describe()`），两者必须保持一致。

## 文档规范

- 每个 Skill 一个文件：`<skill_name>.md`，固定七节：名称 / 功能说明 / 使用场景 / 输入参数 / 输出结果 / 调用规则 / 注意事项。
- 模板见 [`_template.md`](./_template.md)；新增 Skill 必须同时提交实现、单测与文档。
- 输入/输出字段以 Pydantic 模型为准，文档中的示例值必须是真实可产生的格式（金额两位小数字符串）。

## 现有 Skills（9）

| Skill | 模块 | 文档 | 一句话说明 |
| --- | --- | --- | --- |
| `summarize_cost` | billing | [summarize_cost.md](./summarize_cost.md) | 账期总成本与产品分布 |
| `query_bill` | billing | [query_bill.md](./query_bill.md) | 日期区间账单明细 |
| `list_resources` | resource | [list_resources.md](./list_resources.md) | 资源快照分页查询 |
| `idle_detection` | resource | [idle_detection.md](./idle_detection.md) | 规则驱动的疑似闲置识别 |
| `tag_audit` | resource | [tag_audit.md](./tag_audit.md) | 新增资源窗口查询与标签健康巡检 |
| `allocate_cost` | tag | [allocate_cost.md](./allocate_cost.md) | 按标签键归集成本 |
| `detect_anomaly` | analysis | [detect_anomaly.md](./detect_anomaly.md) | 30 天基线 sigma 异常检测 |
| `recommendations` | analysis | [recommendations.md](./recommendations.md) | findings → 优化动作 |
| `search_best_practice` | knowledge | [search_best_practice.md](./search_best_practice.md) | Milvus 知识库检索 |

## 约定

- 所有 Skill 只读：不写 SQLite、不改云资源、不发起工单。
- 事实参数（账期、标签键、异常维度）由 `planner.pin_steps()` 钉死；`recommendations` 仅能由 `reflect()` 追加。
- 外部依赖不可用时返回结构化错误码（如 `MILVUS_UNAVAILABLE`），由报告层如实披露。
