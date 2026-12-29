#!/bin/bash
# 在 ECS 上跑 L2 Agent 成功率评测（容器内执行）
# 用法（在 ECS 上）：bash eval/run_agent_eval.sh [--id A01,A02] [--compare results/xxx.json]
#
# 说明：
# - /app 是镜像副本不是挂载，所以先把 eval 文件 docker cp 进容器
# - 容器里没有 curl，agent_eval.py 用 urllib 打得通 http://127.0.0.1:8000
# - 评测结果落在容器 /app/eval/results/，脚本最后会再拷回宿主机 /opt/finops/eval/results/
set -e
cd "$(dirname "$0")/.."

mkdir -p eval/results
docker exec finops-api mkdir -p /app/eval/cases /app/eval/results
docker cp eval/agent_eval.py        finops-api:/app/eval/agent_eval.py
docker cp eval/cases/agent_cases.json finops-api:/app/eval/cases/agent_cases.json
# 把历史结果也拷进容器，--compare 才找得到
for f in eval/results/*.json; do
  [ -e "$f" ] && docker cp "$f" finops-api:/app/eval/results/ 2>/dev/null || true
done

# 容器内执行：--ssh '' 表示不走 ssh，直接打本地 8000
docker exec finops-api python /app/eval/agent_eval.py \
  --ssh '' --base-url http://127.0.0.1:8000 --out /app/eval/results/agent_eval_latest.json "$@"

# 把结果拷回宿主机
docker cp finops-api:/app/eval/results/. eval/results/ 2>/dev/null || true
echo "结果已同步到宿主机 /opt/finops/eval/results/"
