#!/usr/bin/env python3
"""从 SQLite 生成知识图谱并灌入 Neo4j。

用法（在阿里云 ECS 上，宿主 /opt/finops 目录内）:
    cd /opt/finops && python3 scripts/build_graph.py

生成内容（本体）:
    节点: Resource（真实云资源，来自 resources 表）
          BillingItem（账单计费项，来自 bills.instance_id）
          Product / TagKey / TagValue / CostCenter / Period
    关系: (:Resource)-[:INSTANCE_OF]->(:Product)
          (:BillingItem)-[:INSTANCE_OF]->(:Product)
          (:Resource)-[:BILLED_AS]->(:BillingItem)   # 仅当账单 instance_id 等于某资源 id
          (:Resource)-[:TAGGED_AS]->(:TagValue)-[:BELONGS_TO]->(:TagKey)
          (:TagValue)-[:ALLOCATED_TO {period, cost}]->(:CostCenter)
          (:Product)-[:BILLED_IN {period, cost}]->(:Period)
          (:Resource)-[:BILLED_IN {period, cost}]->(:Period)

注意：Cypher 里跨语句不共享变量，所以「两个标签节点的关系」必须写成
单条语句同时 MERGE 两端（合并的 MERGE (a)-[:REL]->(b)），否则会创建匿名空节点。
"""
import json
import os
import sqlite3
import subprocess

DB = os.environ.get("SQLITE_PATH", "/opt/finops/data/sqlite/finops.db")
PW = os.environ["NEO4J_PASSWORD"]  # 不写默认值：避免密码进 git（在 .env 里配）


def q(v):
    """Cypher 字符串转义"""
    return "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"


def main():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    out = []

    def A(line):
        out.append(line)

    A("// 自动生成 by build_graph.py")
    A("MATCH (n) DETACH DELETE n;")

    # ---------- Product / Period 节点 ----------
    for r in c.execute("select distinct product_code, product_name from bills"):
        code = r["product_code"] or "unknown"
        name = r["product_name"] or code
        A(f"MERGE (p:Product {{code:{q(code)}}}) SET p.name={q(name)};")

    for r in c.execute("select distinct substr(bill_date,1,7) as period from bills"):
        A(f"MERGE (:Period {{code:{q(r['period'])}}});")

    # ---------- Resource 节点 + INSTANCE_OF ----------
    res_rows = list(c.execute(
        "select resource_id, resource_type, status, tags, region_id from resources"))
    for r in res_rows:
        rid = r["resource_id"]
        rtype = r["resource_type"]
        A(f"MERGE (r:Resource {{id:{q(rid)}}}) "
          f"SET r.type={q(rtype)}, r.status={q(r['status'])}, r.region={q(r['region_id'])};")
        # 单条语句里 MERGE 两端 + 关系：跨语句变量不继承，必须一条语句搞定
        A(f"MERGE (p:Product {{code:{q(rtype)}}});")
        A(f"MATCH (r:Resource {{id:{q(rid)}}}), (p:Product {{code:{q(rtype)}}}) "
          f"MERGE (r)-[:INSTANCE_OF]->(p);")

    # ---------- TagKey / TagValue + TAGGED_AS / BELONGS_TO ----------
    tag_pairs = []
    for r in res_rows:
        try:
            tags = json.loads(r["tags"] or "{}")
        except Exception:
            tags = {}
        for k, v in tags.items():
            tag_pairs.append((r["resource_id"], k, v))
    for r in c.execute("select instance_id, tags from bills"):
        try:
            tags = json.loads(r["tags"] or "{}")
        except Exception:
            tags = {}
        for k, v in tags.items():
            if r["instance_id"]:
                tag_pairs.append((r["instance_id"], k, v))

    seen = set()
    for rid, k, v in tag_pairs:
        key = (rid, k, v)
        if key in seen:
            continue
        seen.add(key)
        # 一条语句一条链：TagValue -[:BELONGS_TO]-> TagKey
        A(f"MERGE (tk:TagKey {{key:{q(k)}}}) "
          f"MERGE (tv:TagValue {{key:{q(k)}, value:{q(v)}}}) "
          f"MERGE (tv)-[:BELONGS_TO]->(tk);")
        # 一条语句一条链：Resource -[:TAGGED_AS]-> TagValue
        A(f"MATCH (r:Resource {{id:{q(rid)}}}) "
          f"MATCH (tv:TagValue {{key:{q(k)}, value:{q(v)}}}) "
          f"MERGE (r)-[:TAGGED_AS]->(tv);")

    # ---------- BillingItem 节点（bills 里的计费项，非真实云资源） ----------
    # 本体修正：此前把 bills.instance_id 全建成 Resource，导致 25/26 节点是
    # 「ws-xxx;qwen-plus;input_token;0」这类计费项，把「未打标资源比例」算成 96%，
    # 与云上实际（1 个 ECS，0 个未打标）矛盾。现在拆成两个标签：
    #   Resource    = resources 表里的真实资源（有 status / region / tags）
    #   BillingItem = 账单计费项（只有 cost / product，不打标是分账粒度问题不是治理问题）
    resource_ids = {r["resource_id"] for r in res_rows}
    for r in c.execute(
        "select distinct instance_id, product_code from bills where instance_id is not null"
    ):
        rid = r["instance_id"]
        if not rid:
            continue
        if rid in resource_ids:
            # 账单项就是某个真实资源 → 建边而不是建新节点
            A(f"MATCH (res:Resource {{id:{q(rid)}}}), (bi:BillingItem {{id:{q(rid)}}}) "
              f"MERGE (res)-[:BILLED_AS]->(bi);")
            continue
        product_code = r["product_code"] or 'unknown'
        A(f"MERGE (bi:BillingItem {{id:{q(rid)}}}) "
          f"SET bi.product={q(product_code)};")
        A(f"MATCH (bi:BillingItem {{id:{q(rid)}}}), "
          f"(p:Product {{code:{q(product_code)}}}) "
          f"MERGE (bi)-[:INSTANCE_OF]->(p);")

    # Resource 专属的 BillingItem（账单项 id 与资源 id 相同）也要有一条，
    # 并且同样挂上 INSTANCE_OF，否则按 product 统计时会计漏
    for rid in resource_ids:
        A(f"MERGE (:BillingItem {{id:{q(rid)}}});")
        A(f"MATCH (res:Resource {{id:{q(rid)}}}), (bi:BillingItem {{id:{q(rid)}}}) "
          f"MERGE (res)-[:BILLED_AS]->(bi);")
        A(f"MATCH (bi:BillingItem {{id:{q(rid)}}}), (p:Product {{code:'ecs'}}) "
          f"MERGE (bi)-[:INSTANCE_OF]->(p);")

    # ---------- CostCenter + ALLOCATED_TO ----------
    for r in c.execute("select period, tag_key, tag_value, cost from tag_allocations"):
        tv = r["tag_value"]
        if tv == "__UNALLOCATED__":
            continue
        ccid = r["tag_key"] + ":" + tv
        # 一条语句：TagValue -[:ALLOCATED_TO]-> CostCenter
        A(
            f"MERGE (cc:CostCenter {{id:{q(ccid)}}}) "
            f"SET cc.name={q(tv)}, cc.tag_key={q(r['tag_key'])};"
        )
        A(f"MATCH (tv:TagValue {{key:{q(r['tag_key'])}, value:{q(tv)}}}), "
          f"(cc:CostCenter {{id:{q(ccid)}}}) "
          f"MERGE (tv)-[a:ALLOCATED_TO {{period:{q(r['period'])}}}]->(cc) "
          f"SET a.cost={r['cost']};")

    # ---------- Product -[:BILLED_IN {period}]-> Period ----------
    for r in c.execute(
        "select substr(bill_date,1,7) as period, product_code, sum(cost) as cost "
        "from bills group by 1,2"
    ):
        A(f"MATCH (p:Product {{code:{q(r['product_code'])}}}), "
          f"(per:Period {{code:{q(r['period'])}}}) "
          f"MERGE (p)-[b:BILLED_IN {{period:{q(r['period'])}}}]->(per) "
          f"SET b.cost={r['cost']};")

    # ---------- Resource -[:BILLED_IN {period}]-> Period ----------
    for r in c.execute(
        "select substr(bill_date,1,7) as period, instance_id, sum(cost) as cost "
        "from bills where instance_id is not null group by 1,2"
    ):
        rid = r["instance_id"]
        label = "Resource" if rid in resource_ids else "BillingItem"
        A(f"MATCH (r:{label} {{id:{q(rid)}}}), "
          f"(per:Period {{code:{q(r['period'])}}}) "
          f"MERGE (r)-[b:BILLED_IN {{period:{q(r['period'])}}}]->(per) "
          f"SET b.cost={r['cost']};")

    cql = "\n".join(out)
    target = "/tmp/build_graph.cql"
    with open(target, "w", encoding="utf-8") as f:
        f.write(cql)
    print(f"生成了 {len(out)} 条 Cypher 语句 -> {target} ({len(cql)} 字节)")

    r = subprocess.run(
        ["docker", "exec", "-i", "neo4j", "cypher-shell", "-u", "neo4j", "-p", PW],
        input=cql.encode("utf-8"),
        capture_output=True, timeout=300,
    )
    print("cypher-shell rc=", r.returncode)
    err = r.stderr.decode()[-800:]
    if err.strip():
        print("stderr:", err)
    print("ok")


if __name__ == "__main__":
    main()
