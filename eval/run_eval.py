#!/usr/bin/env python3
"""D13 评测集：检索命中率评测（向量+BM25+RRF vs 加图谱路）"""

import json
import subprocess
import sys

API = "/root/.hermes/scripts/ecs_api.sh"

# expected_sources: 命中其中任一 source 即算「命中」
# kind: doc = 文档检索题；graph = 图谱专属题（依赖 resources/costs/allocations 事实）
EVAL_SET = [
    # ---- 文档题（10）----
    {
        "id": "D1", "kind": "doc",
        "question": "ECS 的计费方式有哪几种？",
        "expected_sources": ["aliyun/ecs-overview-of-billing-methods.md", "aliyun/ecs-billing-overview.md"],
    },
    {
        "id": "D2", "kind": "doc",
        "question": "什么是节省计划，它是怎么抵扣的？",
        "expected_sources": ["aliyun/ecs-savings-plans.md", "aliyun/ecs-savings-plan-credit-rules.md", "aliyun/user-center-use-savings-plans-to-reduce-costs.md"],
    },
    {
        "id": "D3", "kind": "doc",
        "question": "预留实例券是什么，购买后如何抵扣？",
        "expected_sources": ["aliyun/ecs-reserved-instances.md", "aliyun/ecs-purchase-reserved-instances.md"],
    },
    {
        "id": "D4", "kind": "doc",
        "question": "抢占式实例有什么特点，适合什么场景？",
        "expected_sources": ["aliyun/ecs-user-guide-what-is-a-spot-instance.md", "aliyun/ecs-user-guide-create-a-spot-instance.md"],
    },
    {
        "id": "D5", "kind": "doc",
        "question": "存储容量单位包 SCU 是什么？",
        "expected_sources": ["aliyun/scu-overview.md"],
    },
    {
        "id": "D6", "kind": "doc",
        "question": "包年包月实例怎么转成按量付费？",
        "expected_sources": ["aliyun/ecs-change-the-billing-method-of-an-instance-from-subscription-to-pay-as-you-go-1.md", "aliyun/ecs-change-from-subscription-to-pay-as-you-go-with-savings-plans.md"],
    },
    {
        "id": "D7", "kind": "doc",
        "question": "怎么在阿里云上做预算管理？",
        "expected_sources": ["aliyun/user-center-how-to-manage-a-budget.md"],
    },
    {
        "id": "D8", "kind": "doc",
        "question": "共享流量包是什么产品？",
        "expected_sources": ["aliyun/dtp-product-overview-what-is-a-data-transfer-plan.md", "aliyun/dtp-product-overview-product-billing.md"],
    },
    {
        "id": "D9", "kind": "doc",
        "question": "ECS 成本优化有哪些常见做法？",
        "expected_sources": ["aliyun/ecs-cost-optimization-faqs.md", "aliyun/well-architected-solution-144.md"],
    },
    {
        "id": "D10", "kind": "doc",
        "question": "FinOps 的三大原则或者实践方法是什么？",
        "expected_sources": ["finops-basics.md"],
    },
    # ---- 图谱题（5）----
    {
        "id": "G1", "kind": "graph",
        "question": "资源 i-2vcerzwurqu57v0dunic 花了多少钱，分到哪个成本中心？",
        "expected_sources": [],
        "expect_graph": True,
        "expect_fact": "99",
    },
    {
        "id": "G2", "kind": "graph",
        "question": "成本中心 3126 的账单分到了哪些资源？",
        "expected_sources": [],
        "expect_graph": True,
    },
    {
        "id": "G3", "kind": "graph",
        "question": "哪些资源还没有打标签？",
        "expected_sources": [],
        "expect_graph": True,
    },
    {
        "id": "G4", "kind": "graph",
        "question": "2026-12 账期各产品的成本分别是多少？",
        "expected_sources": [],
        "expect_graph": True,
    },
    {
        "id": "G5", "kind": "graph",
        "question": "AppCode 是 FDE 的标签是哪几个资源的？",
        "expected_sources": [],
        "expect_graph": True,
    },
]


def search(query: str, top_k: int = 5) -> dict:
    body = json.dumps({"query": query, "top_k": top_k})
    p = subprocess.run([API, "/api/v1/knowledge/search"], input=body,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=90)
    if p.returncode != 0 or not p.stdout.strip():
        return {"error": p.stderr[:200] or "empty response"}
    try:
        return json.loads(p.stdout)
    except Exception as e:
        return {"error": f"parse: {e}: {p.stdout[:200]}"}


def evaluate(top_k: int = 5, graph_only: bool = False):
    rows = []
    hit = 0
    graph_hit = 0
    for item in EVAL_SET:
        res = search(item["question"], top_k)
        if "error" in res:
            rows.append({"id": item["id"], "hit": None, "err": res["error"]})
            continue
        hits = res.get("hits", [])
        sources = [h.get("source", "") for h in hits]
        if item.get("expect_graph"):
            # 图谱题：看是否有 graph=true 的 hit 进入 top_k
            ok = any(h.get("graph") for h in hits)
            if not ok and item.get("expect_fact"):
                ok = any(item["expect_fact"] in (h.get("text") or "") for h in hits)
        else:
            ok = any(s in item["expected_sources"] for s in sources)
        hit += 1 if ok else 0
        if any(h.get("graph") for h in hits):
            graph_hit += 1
        rows.append({
            "id": item["id"], "kind": item["kind"], "hit": ok,
            "top1": sources[0] if sources else "",
            "has_graph": any(h.get("graph") for h in hits),
            "top3_sources": sources[:3],
        })
    return {
        "top_k": top_k,
        "total": len(EVAL_SET),
        "hits": hit,
        "hit_rate": round(hit / len(EVAL_SET), 3),
        "graph_queries_with_graph_hit": graph_hit,
        "rows": rows,
    }


if __name__ == "__main__":
    tk = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    out = evaluate(tk)
    print(json.dumps(out, ensure_ascii=False, indent=2))
