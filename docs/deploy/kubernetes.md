# 本地 Kubernetes 部署

详细命令见 [`deploy/k8s/README.md`](../../deploy/k8s/README.md)；本文说明清单结构、设计取舍与**已验证事实**。

## 1. 清单结构

| 文件 | 资源 | 要点 |
| --- | --- | --- |
| `00-namespace.yaml` | Namespace `finops` | 统一命名空间 |
| `10-configmap.yaml` | ConfigMap `finops-config` | SQLite 路径、Milvus 地址、模型名 |
| `11-secret.example.yaml` | Secret 模板 | API Key、DashScope Key、阿里云 AK/SK；实际文件不入库 |
| `20-pvc.yaml` | PVC `finops-data` (2Gi, RWO) | 承载 SQLite 与运行记录 |
| `30-deployment.yaml` | Deployment `finops-api`（`finops-agent:0.1.2`） | 单副本、Recreate、非 root uid 10001、探针 `/healthz` |
| `40-service.yaml` | Service `finops-api` | ClusterIP，`80 → http(8000)` |
| `50-milvus-values.yaml` | Helm values | 生产向：Milvus standalone + etcd + minio |
| `50-milvus-standalone.yaml` | 本地验证用 Milvus | etcd + minio + milvus 三个 Deployment/Service，emptyDir |
| `kustomization.yaml` | Kustomize | `kubectl apply -k deploy/k8s`（不含 Secret 与本地 Milvus） |

## 2. 关键设计

- **单副本 + Recreate**：SQLite 位于 RWO 卷，避免两个 Pod 同时写同一文件；水平扩展前应先换 PostgreSQL。
- **镜像来源**：Docker Desktop Kubernetes 与 Docker 共享镜像存储，`docker build -t finops-agent:0.1.2 .` 后 Pod 可直接使用；kind 需 `kind load docker-image finops-agent:0.1.2 --name finops`。
- **配置注入**：全部走 `envFrom`（ConfigMap + Secret），容器内不落 `.env`，环境变量名与 Docker 部署完全一致。
- **Milvus 分离**：生产用 Helm chart（`50-milvus-values.yaml`）；本机无 helm 时用 `50-milvus-standalone.yaml` 快速验证，数据为 emptyDir，重启后需重新建索引。
- **数据初始化**：`scripts/` 已烘焙进镜像，可 `seed_demo_data.py` 导入演示数据，或 `kubectl cp` 导入真实账单库后重启。

## 3. 部署流程（本机实际执行）

```bash
# 1) 镜像（Docker Desktop 与 K8s 共享镜像存储）
docker build -t finops-agent:0.1.2 .

# 2) 命名空间与 Secret（真实值不入库）
kubectl create namespace finops --dry-run=client -o yaml | kubectl apply -f -
kubectl -n finops create secret generic finops-secret \
  --from-literal=API_KEY=change-me \
  --from-literal=DASHSCOPE_API_KEY=$DASHSCOPE_API_KEY \
  --from-literal=DEEPSEEK_API_KEY=$DEEPSEEK_API_KEY \
  --dry-run=client -o yaml | kubectl apply -f -

# 3) 应用 + 本地 Milvus
kubectl apply -k deploy/k8s
kubectl apply -f deploy/k8s/50-milvus-standalone.yaml

# 4) 等待就绪并建索引
kubectl -n finops rollout status deploy/finops-api --timeout=180s
kubectl -n finops rollout status deploy/milvus --timeout=300s
kubectl -n finops exec deploy/finops-api -- python scripts/build_knowledge_base.py

# 5) 访问
kubectl -n finops port-forward svc/finops-api 8012:80
```

导入真实账单库（可选）：

```bash
kubectl -n finops exec deploy/finops-api -- sh -c "rm -f /data/sqlite/finops.db-shm /data/sqlite/finops.db-wal"
kubectl cp data/sqlite/real.db finops/<pod>:/data/sqlite/finops.db
kubectl -n finops rollout restart deploy/finops-api
```

## 4. 已验证事实（docker-desktop 单节点）

| 项 | 证据 |
| --- | --- |
| 集群 | context `docker-desktop`，节点 Ready（v1.34.1），默认 StorageClass `hostpath` |
| Pod | `finops-api`、`etcd`、`minio`、`milvus` 全部 1/1 Running；Docker Desktop 重启后自动恢复 |
| 探针 | readiness/liveness `/healthz` 通过，`rollout status` 成功 |
| 依赖 | `/api/v1/health/deps` 返回 `sqlite ok / milvus ok / llm configured` |
| 数据 | 导入 `real.db` 后 `GET /dashboard/overview?period=2026-11` 返回 **18.23 元**（synced=true） |
| RAG | `POST /knowledge/search` 返回 2 条命中（score 0.62–0.72） |
| Agent | `POST /analysis/runs` 完成，6/6 工具成功、2 条引用，报告金额与接口一致 |
| 持久化 | PVC 中 `finops.db` 90KB；Pod 重建后数据保留 |

## 5. 验证边界（如实说明）

- **Helm 未执行**：本机未安装 helm，`50-milvus-values.yaml` 仅静态校验；K8s 实测使用 `50-milvus-standalone.yaml`（emptyDir，非生产方案）。
- **未验证 kind/minikube**：kind/helm 均未安装；kind 场景的 `kind load` 步骤写在 README 中但未执行。
- **未验证多节点/云上**：副本数固定 1，未覆盖多节点调度、Ingress/TLS、对象存储版 Milvus。
- **镜像卸载风险**：Milvus 数据在 emptyDir，Pod 重建后需重新执行 `build_knowledge_base.py`。
- **常见阻塞**：PVC Pending（无 StorageClass）、镜像未加载（`ErrImageNeverPull`）、Secret 缺失（`CreateContainerConfigError`）。排查：`kubectl -n finops get pods,pvc` → `describe pod` → `logs`。
