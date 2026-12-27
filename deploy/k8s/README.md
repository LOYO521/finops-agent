# Kubernetes 部署（本地验证）

目标：在单机 K8s 集群中运行「finops-api + Milvus standalone」，数据落 PVC，前端由 API 同源托管。

本机实测环境：Docker Desktop 内置 Kubernetes（`context=docker-desktop`，v1.34.1，hostpath StorageClass），未使用 kind/minikube；与 kind 的差异在对应步骤标注。详细设计说明见 [`docs/deploy/kubernetes.md`](../../docs/deploy/kubernetes.md)。

## 1. 前置条件

| 工具 | 用途 | 校验命令 |
| --- | --- | --- |
| Docker | 构建镜像、K8s 节点运行时 | `docker version` |
| kubectl | 集群操作 | `kubectl version --client` |
| kind（可选） | 宿主机独立本地集群 | `kind version` |
| helm（可选） | 生产向 Milvus 安装 | `helm version` |

## 2. 构建镜像

```bash
docker build -t finops-agent:0.1.2 .
```

- Docker Desktop K8s：与 Docker 共享镜像存储，构建完即可直接引用，无需 load。
- kind：节点无法直接访问宿主机镜像，需 `kind load docker-image finops-agent:0.1.2 --name finops`。
- minikube：`minikube image load finops-agent:0.1.2`。

## 3. 创建命名空间与 Secret

```bash
kubectl create namespace finops --dry-run=client -o yaml | kubectl apply -f -
kubectl -n finops create secret generic finops-secret \
  --from-literal=API_KEY=change-me \
  --from-literal=DASHSCOPE_API_KEY=$DASHSCOPE_API_KEY \
  --from-literal=DEEPSEEK_API_KEY=$DEEPSEEK_API_KEY \
  --from-literal=ALIBABA_CLOUD_ACCESS_KEY_ID= \
  --from-literal=ALIBABA_CLOUD_ACCESS_KEY_SECRET= \
  --dry-run=client -o yaml | kubectl apply -f -
```

`DASHSCOPE_API_KEY` / `DEEPSEEK_API_KEY` 留空时 Agent 走启发式规划（提供商由 ConfigMap 中 `LLM_PROVIDER` 选择，默认 `dashscope` 百炼）；AK/SK 留空时使用演示数据。真实值不入库。

## 4. 部署应用 + Milvus

```bash
# 应用本体（kustomize；不含 Secret 与本地 Milvus）
kubectl apply -k deploy/k8s

# 本地验证：无需 Helm 的 Milvus standalone（etcd + minio + milvus，emptyDir）
kubectl apply -f deploy/k8s/50-milvus-standalone.yaml

kubectl -n finops rollout status deploy/finops-api --timeout=180s
kubectl -n finops rollout status deploy/milvus --timeout=300s
```

生产环境用 Helm chart 替代 standalone（Milvus 冷启动较慢，应用侧 pymilvus 连接超时为 10s）：

```bash
helm repo add milvus https://zilliztech.github.io/milvus-helm/
helm repo update
helm -n finops upgrade --install milvus milvus/milvus -f deploy/k8s/50-milvus-values.yaml
```

## 5. 初始化数据与知识库

```bash
# A. 演示数据
kubectl -n finops exec deploy/finops-api -- python scripts/seed_demo_data.py

# B. 或导入本机真实账单库（覆盖卷中的 finops.db；先清 WAL/SHM 避免脏页）
kubectl -n finops exec deploy/finops-api -- sh -c "rm -f /data/sqlite/finops.db-shm /data/sqlite/finops.db-wal"
kubectl cp data/sqlite/real.db finops/<pod>:/data/sqlite/finops.db
kubectl -n finops rollout restart deploy/finops-api

# 向量索引（需 Milvus Pod 就绪；未就绪时脚本以退出码 1 提示，不影响账单类接口）
kubectl -n finops exec deploy/finops-api -- python scripts/build_knowledge_base.py
```

## 6. 访问验证

```bash
kubectl -n finops port-forward svc/finops-api 8012:80
# 另开终端
curl http://127.0.0.1:8012/healthz
curl -H "X-API-Key: change-me" "http://127.0.0.1:8012/api/v1/health/deps"
curl -H "X-API-Key: change-me" "http://127.0.0.1:8012/api/v1/dashboard/overview?period=2026-11"
```

> Service 端口是 80（`80 → http(8000)`），port-forward 必须写 `8012:80`；写 `:8000` 会报 `does not have a service port 8000`。

浏览器打开 <http://127.0.0.1:8012/>，在右上角「设置」填入 API Key 后其余页面可正常取数。

## 7. 已验证事实（docker-desktop 单节点）

| 项 | 结果 |
| --- | --- |
| Pod | finops-api + etcd + minio + milvus 全部 Running |
| 依赖健康 | `/api/v1/health/deps` 返回 `{sqlite: ok, milvus: ok, llm: configured}` |
| 真实账单 | 导入 real.db 后 `dashboard/overview?period=2026-11` 总成本 18.23 元 |
| RAG | 建索引成功，检索命中 2 条（score 0.52–0.64）并被 Agent 报告引用 |
| Agent | 一次分析 6/6 工具成功，报告含 2 条 citations |
| 数据持久 | Docker Desktop 重启后 PVC 数据保留（finops.db ≈ 90KB） |

完整证据与未验证边界见 [`docs/acceptance.md`](../../docs/acceptance.md) 与 [`docs/deploy/kubernetes.md`](../../docs/deploy/kubernetes.md)。

## 8. 常用运维

```bash
kubectl -n finops get pods,svc,pvc
kubectl -n finops logs deploy/finops-api --tail=100
kubectl -n finops describe pod -l app=finops-api     # 排查 PVC / 探针失败
kubectl -n finops rollout restart deploy/finops-api  # 换库或改配置后重启
kind delete cluster --name finops                    # 清理（kind 场景）
```

## 9. 已知约束

- `replicas` 固定 1：SQLite 位于 RWO PVC，多副本会写坏文件；如需水平扩展，先换 PostgreSQL 并抽出事件总线。
- `50-milvus-standalone.yaml` 的数据为 emptyDir：Milvus Pod 重建即丢向量，需重跑 `build_knowledge_base.py`；生产请用 Helm values + 持久卷。
- 无内网镜像仓库时，`imagePullPolicy: IfNotPresent` 依赖本地镜像（Docker Desktop 共享存储 / `kind load`）；改 tag 后必须重新构建并同步。
- Helm 安装 Milvus、kind/minikube 集群与云上托管 K8s 未在本机验证。
