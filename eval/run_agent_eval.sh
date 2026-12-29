#!/bin/bash
# 在 ECS 上跑 L2 Agent 成功率评测（容器内执行）
# 用法（在 ECS 上）：bash eval/run_agent_eval.sh [--id A01,A02] [--compare eval/results/xxx.json]
#
# 说明：
# - /app 是镜像副本不是挂载，所以先把 eval 文件 docker cp 进容器
# - 容器里没有 curl，agent_eval.py 用 urllib 打得通 http://127.0.0.1:8000
# - 容器进程以 finops(uid 10001) 跑，docker cp 进去的文件是 root 所有 →
#   每次先清空容器内 results/ 再拷，避免 PermissionError
# - 评测结果落在容器 /app/eval/results/，脚本最后再拷回宿主机 /opt/finops/eval/results/
set -e
cd "$(dirname "$0")/.."

mkdir -p eval/results
docker exec finops-api mkdir -p /app/eval/cases /app/eval/results
docker cp eval/agent_eval.py        finops-api:/app/eval/agent_eval.py
docker cp eval/cases/agent_cases.json finops-api:/app/eval/cases/agent_cases.json

# 只读的历史结果拷进容器（供 --compare 用），之后清掉防止覆盖权限问题
docker exec finops-api sh -c 'rm -rf /app/eval/results/*'
for f in eval/results/*.json; do
  [ -e "$f" ] && docker cp "$f" finops-api:/app/eval/results/ 2>/dev/null || true
done
# 拷进来的文件属 root，容器进程(finops)要能覆盖它们 ← 必须 chown，chmod 不够
docker exec -u root finops-api chown -R finops:finops /app/eval/results

# 容器内执行：--ssh '' 表示不走 ssh，直接打本地 8000
docker exec finops-api python /app/eval/agent_eval.py \
  --ssh '' --base-url http://127.0.0.1:8000 --out /app/eval/results/agent_eval_latest.json "$@"

# 把结果拷回宿主机（容器里新产出的文件属 finops，docker cp 回宿主机是 root，无碍）
docker cp finops-api:/app/eval/results/. eval/results/ 2>/dev/null || true
echo "结果已同步到宿主机 /opt/finops/eval/results/"
