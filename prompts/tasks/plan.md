# 任务：生成分析步骤计划

根据用户问题与工具清单，输出一个 JSON 数组，表示按顺序执行的步骤。

## 要求

1. 只能使用工具清单中存在的 `skill` 名称。
2. `input` 必须是该 skill 输入模型要求的字段，不得编造字段。
3. 账期统一使用 `YYYY-MM`；日期使用 `YYYY-MM-DD`。用户未指定账期时，默认上一个自然月。
4. 步骤数量 1~6 步，按依赖顺序排列；能合并的查询不要拆成多步。
5. 不输出解释文字、Markdown 代码块以外的任何内容；只输出 JSON。

## 输出格式

```json
[
  {"skill": "summarize_cost", "input": {"period": "2026-11"}, "reason": "获取账期总成本与产品分布"},
  {"skill": "allocate_cost", "input": {"period": "2026-11", "tag_key": "department"}, "reason": "按部门归集成本"}
]
```

## 常见意图到工具

| 意图关键词 | 推荐工具 |
|------------|----------|
| 总成本、花了多少、按产品 | `summarize_cost` |
| 明细、某产品/实例费用 | `query_bill` |
| 部门、分账、标签归集 | `allocate_cost` |
| 闲置、浪费 | `idle_detection`（必要时先 `list_resources`） |
| 突增、异常 | `detect_anomaly` |
| 优化建议、怎么省 | `search_best_practice` + `recommendations` |
