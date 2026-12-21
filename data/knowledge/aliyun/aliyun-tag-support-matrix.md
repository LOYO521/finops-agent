---
title: "阿里云标签支持度总表（107 个产品，数据源 aliyun CLI 内置 OpenAPI 元数据）"
url: "https://help.aliyun.com/zh/resource-management/tag/product-overview/types-of-resources-that-support-tag-api-operations"
source: "aliyun-cli v3.7.1 内嵌 OpenAPI 元数据"
fetched_at: "2026-12-22T06:00:00+00:00"
---

# 阿里云标签支持度（数据源：aliyun CLI 内嵌 OpenAPI 元数据）

> 生成日期：2026-12-22 · 数据源：`aliyun-cli` v3.7.1 二进制内嵌的 `canonical/<product>/<version>/<Api>.json`
> **不需要 AK、不需要调 API、不受账号权限限制** —— 元数据是离线打包在 CLI 里的

## 怎么来的（方法论）

```bash
curl -sL https://aliyuncli.alicdn.com/aliyun-cli-linux-latest-amd64.tgz -o aliyun-cli.tgz
tar xzf aliyun-cli.tgz          # 86MB 的单一 Go 二进制
python3 - <<'PY'
import re, collections
data = open('aliyun','rb').read()
pat = re.compile(rb'canonical/([a-z0-9-]+)/([0-9-]+)/([A-Za-z0-9]+)\.json')
hits = pat.findall(data)          # 32289 个 API 元数据文件条目，364 个产品
prods = collections.defaultdict(set)
for p, v, api in hits:
    prods[p.decode()].add(api.decode())
...
PY
```

CLI 的元数据是编译进二进制的（`metadatas/products.json` + 每个 API 的 `canonical/*.json`），
所以**离线就能拿到全量 366 个产品的 API 清单**。

**判定规则**（区分两种标签 API）：
- **标准标签 API** = `TagResources` / `UntagResources` / `UnTagResources` / `ListTagResources`
  （阿里云标签中心化的三件套，对应文档说的「标签 API 支持」）
- **旧式标签 API** = `DescribeTags` / `DescribeTagKeys` / `DescribeTagValues` / `ListTagKeys` / `ListTagValues`
  （产品自己的标签查询接口，不是中心化那套）

## 结论速览

| 指标 | 数量 |
|---|---|
| 有标签相关 API 的产品 | **107** |
| 其中标准三件套齐全（Tag/Untag/List） | **94** |
| 只有标准 API 的部分接口 | 13 |
| CLI 元数据里全部产品 | 364 |

## 完整表（107 个产品）

| # | 产品 Code | 云服务 | 标准标签 API | 旧式标签 API |
|---|---|---|---|---|
| 1 | `adb` | AnalyticDB MySQL | ListTagResources,TagResources,UntagResources | — |
| 2 | `agentloop` | AgentLoop | ListTagResources,TagResources,UntagResources | — |
| 3 | `alb` | 应用型负载均衡 ALB | ListTagResources,TagResources,UnTagResources | ListTagKeys,ListTagValues |
| 4 | `alidns` | 云解析 DNS | ListTagResources,TagResources,UntagResources | DescribeTags |
| 5 | `alikafka` | 消息队列 Kafka | ListTagResources,TagResources,UntagResources | — |
| 6 | `apig` | 云原生 API 网关 | ListTagResources,TagResources,UntagResources | — |
| 7 | `appstream-center` | App Stream | ListTagResources,TagResources,UntagResources | — |
| 8 | `baas` | 区块链服务 BaaS | ListTagResources,TagResources,UntagResources | — |
| 9 | `cas` | SSL 证书 | ListTagResources,TagResources,UntagResources | ListTagKeys |
| 10 | `cassandra` | 云数据库 Cassandra | ListTagResources,TagResources,UnTagResources | — |
| 11 | `cbn` | 云企业网 CEN | ListTagResources,TagResources,UntagResources | — |
| 12 | `cddc` | ApsaraDB for MyBase | ListTagResources,TagResources,UntagResources | — |
| 13 | `cdn` | CDN | ListTagResources,TagResources,UntagResources | — |
| 14 | `clickhouse` | 云数据库 ClickHouse | ListTagResources,TagResources,UntagResources | — |
| 15 | `cloudapi` | API 网关 | ListTagResources,TagResources,UntagResources | — |
| 16 | `cloudphone` | 弹性云手机 | ListTagResources,TagResources,UntagResources | ListTagKeys,ListTagValues |
| 17 | `cloudsso` | 云 SSO | ListTagResources,TagResources,UntagResources | — |
| 18 | `cms` | Cloud Monitor | ListTagResources,TagResources,UntagResources | — |
| 19 | `composer` | 逻辑编排 | ListTagResources,TagResources,UntagResources | — |
| 20 | `computenest` | 计算巢 | ListTagResources,TagResources,UnTagResources | ListTagKeys,ListTagValues |
| 21 | `computenestsupplier` | 计算巢供应商 | ListTagResources,TagResources,UnTagResources | ListTagKeys,ListTagValues |
| 22 | `config` | 配置审计 | ListTagResources,TagResources,UntagResources | — |
| 23 | `cr` | 容器镜像服务 | ListTagResources,TagResources,UntagResources | — |
| 24 | `cs` | 容器服务 Kubernetes | ListTagResources,TagResources,UntagResources | — |
| 25 | `ddosbgp` | DDoS 原生防护 | ListTagResources,TagResources,UntagResources | ListTagKeys |
| 26 | `dds` | 云数据库 MongoDB | ListTagResources,TagResources,UntagResources | DescribeTags |
| 27 | `drds` | 分布式关系型数据库 DRDS | ListTagResources,TagResources,UntagResources | — |
| 28 | `dts` | 数据传输服务 DTS | ListTagResources,TagResources,UntagResources | DescribeTagKeys,DescribeTagValues |
| 29 | `dysmsapi` | 短信服务 | ListTagResources,TagResources,UntagResources | — |
| 30 | `eais` | 弹性加速计算实例 EAIS | ListTagResources,TagResources,UntagResources | — |
| 31 | `ebs` | 块存储 EBS | ListTagResources,TagResources,UntagResources | — |
| 32 | `ecd` | 无影云桌面 | ListTagResources,TagResources,UntagResources | — |
| 33 | `eci` | 弹性容器实例 ECI | ListTagResources,TagResources,UntagResources | — |
| 34 | `ecs` | 云服务器 ECS | ListTagResources,TagResources,UntagResources | — |
| 35 | `edas` | 企业级分布式应用服务 EDAS | ListTagResources,TagResources,UntagResources | — |
| 36 | `eds-aic` | 无影云电脑企业版 | ListTagResources,TagResources,UntagResources | — |
| 37 | `eflo-cnp` | E-Link 云网聚合 | ListTagResources,TagResources,UntagResources | — |
| 38 | `eflo-controller` | E-Link | ListTagResources,TagResources,UntagResources | — |
| 39 | `ehpc` | 弹性高性能计算 EHPC | ListTagResources,TagResources,UnTagResources | — |
| 40 | `ehpcinstant` | EHPC  instant | ListTagResources,TagResources,UnTagResources | — |
| 41 | `eipanycast` | 任播弹性公网 IP | ListTagResources,TagResources,UntagResources | — |
| 42 | `elasticsearch` | Elasticsearch | ListTagResources,TagResources,UntagResources | — |
| 43 | `emr` | E-MapReduce | ListTagResources,TagResources,UntagResources | — |
| 44 | `ens` | 边缘节点服务 ENS | ListTagResources,TagResources,UntagResources | — |
| 45 | `epg` | ELP | ListTagResources,TagResources,UntagResources | — |
| 46 | `esa` | 边缘安全加速 ESA | ListTagResources,TagResources,UntagResources | — |
| 47 | `ess` | 弹性伸缩 ESS | ListTagResources,TagResources,UntagResources | ListTagKeys,ListTagValues |
| 48 | `expressconnectrouter` | 高速通道 ECR | ListTagResources,TagResources,UntagResources | — |
| 49 | `fc` | 函数计算 FC | ListTagResources,TagResources,UntagResources | — |
| 50 | `foasconsole` | 实时计算 Flink 控制台 | ListTagResources,TagResources,UntagResources | — |
| 51 | `ga` | 全球加速 GA | ListTagResources,TagResources,UntagResources | — |
| 52 | `gpdb` | AnalyticDB PostgreSQL | ListTagResources,TagResources,UntagResources | DescribeTags |
| 53 | `gwlb` | 网关型负载均衡 | ListTagResources,TagResources,UntagResources | — |
| 54 | `hbase` | 云数据库 HBase | ListTagResources,TagResources,UnTagResources | — |
| 55 | `hitsdb` | Lindorm | ListTagResources,TagResources,UntagResources | — |
| 56 | `ims` | 身份管理服务 IMS | ListTagResources,TagResources,UntagResources | — |
| 57 | `kms` | 密钥管理服务 KMS | ListTagResources,TagResources,UntagResources | — |
| 58 | `maxcompute` | MaxCompute | ListTagResources,TagResources,UntagResources | — |
| 59 | `mse` | 微服务引擎 MSE | ListTagResources,TagResources,UntagResources | — |
| 60 | `nas` | 文件存储 NAS | ListTagResources,TagResources,UntagResources | — |
| 61 | `nlb` | 网络型负载均衡 NLB | ListTagResources,TagResources,UntagResources | — |
| 62 | `ons` | 消息队列 RocketMQ | ListTagResources,TagResources,UntagResources | — |
| 63 | `onsmqtt` | 消息队列 MQTT | ListTagResources,TagResources,UntagResources | — |
| 64 | `oos` | 运维编排 OOS | ListTagResources,TagResources,UntagResources | ListTagKeys,ListTagValues |
| 65 | `opensearch` | Open Search | ListTagResources,TagResources,UntagResources | — |
| 66 | `outboundbot` | 智能外呼机器人 | ListTagResources,TagResources,UntagResources | — |
| 67 | `paistudio` | PAI Studio | ListTagResources,TagResources,UntagResources | — |
| 68 | `polardb` | 云数据库 PolarDB | ListTagResources,TagResources,UntagResources | — |
| 69 | `polardbx` | PolarDB-X | ListTagResources,TagResources,UntagResources | DescribeTags |
| 70 | `privatelink` | 私网连接 | ListTagResources,TagResources,UntagResources | — |
| 71 | `pvtz` | 云解析 PrivateZone | ListTagResources,TagResources,UntagResources | DescribeTags |
| 72 | `r-kvstore` | 云数据库 Tair（兼容 Redis） | ListTagResources,TagResources,UntagResources | DescribeTags |
| 73 | `ram` | 访问控制 RAM | ListTagResources,TagResources,UntagResources | — |
| 74 | `rds` | 云数据库 RDS | ListTagResources,TagResources,UntagResources | DescribeTags |
| 75 | `resourcedirectorymaster` | 资源目录 | ListTagResources,TagResources,UntagResources | ListTagKeys,ListTagValues |
| 76 | `resourcemanager` | 资源管理 | ListTagResources,TagResources,UntagResources | ListTagKeys,ListTagValues |
| 77 | `resourcesharing` | 资源共享 | ListTagResources,TagResources,UntagResources | — |
| 78 | `rocketmq` | 消息队列 RocketMQ | ListTagResources,TagResources,UntagResources | — |
| 79 | `ros` | 资源编排 ROS | ListTagResources,TagResources,UntagResources | ListTagKeys,ListTagValues |
| 80 | `sae` | SAE | ListTagResources,TagResources,UntagResources | — |
| 81 | `searchengine` | 智能开放搜索 | ListTagResources,TagResources,UntagResources | — |
| 82 | `servicemesh` | 服务网格 ASM | ListTagResources,TagResources,UntagResources | — |
| 83 | `sgw` | 云存储网关 | ListTagResources,TagResources,UntagResources | — |
| 84 | `slb` | 负载均衡 SLB | ListTagResources,TagResources,UntagResources | DescribeTags |
| 85 | `sls` | 日志服务 SLS | ListTagResources,TagResources,UntagResources | — |
| 86 | `smc` | 服务器迁移中心 SMC | ListTagResources,TagResources,UntagResources | — |
| 87 | `swas-open` | 轻量应用服务器 | ListTagResources,TagResources,UntagResources | — |
| 88 | `tablestore` | 表格存储 Tablestore | ListTagResources,TagResources,UntagResources | — |
| 89 | `tag` | 标签服务 Tag | ListTagResources,TagResources,UntagResources | ListTagKeys,ListTagValues |
| 90 | `vpc` | 专有网络 VPC | ListTagResources,TagResources,UnTagResources | DescribeTagKeys,DescribeTags |
| 91 | `vpcipam` | VPC IPAM | ListTagResources,TagResources,UntagResources | — |
| 92 | `vpcpeer` | VPC 对等连接 | ListTagResources,TagResources,UnTagResources | — |
| 93 | `waf-openapi` | Web 应用防火墙 | ListTagResources,TagResources,UntagResources | ListTagKeys,ListTagValues |
| 94 | `yundun-bastionhost` | 堡垒机 | ListTagResources,TagResources,UntagResources | ListTagKeys |
| 95 | `arms` | 应用实时监控服务 ARMS | TagResources,UntagResources | — |
| 96 | `bssopenapi` | 费用与成本 | TagResources,UntagResources | — |
| 97 | `hologram` | Hologres | TagResources,UntagResources | DescribeTags |
| 98 | `milvus` | 向量检索 Milvus | TagResources,UnTagResources | — |
| 99 | `pai-dlc` | PAI-DLC | TagResources,UntagResources | — |
| 100 | `selectdb` | 云数据库 SelectDB | TagResources,UntagResources | — |
| 101 | `starrocks` | 云数据库 StarRocks | TagResources,UnTagResources | — |
| 102 | `bpstudio` | 云架构设计工具 BPStudio | ListTagResources | — |
| 103 | `dlfnext` | 数据湖构建 DLF | UntagResources | — |
| 104 | `dbfs` | 数据库文件存储 DBFS | — | ListTagKeys,ListTagValues |
| 105 | `ddoscoo` | DDoS 高防 | — | DescribeTagKeys |
| 106 | `oceanbasepro` | 云数据库 OceanBase | — | DescribeTagValues |
| 107 | `resourcecenter` | 资源中心 | — | ListTagKeys,ListTagValues |

## 你关心的几个（重点对照）

| 产品 | Code | 支持标签 | 标签分账（官方文档举例口径） |
|---|---|---|---|
| **云服务器 ECS** | `ecs` | ✅ 3 个标准 API | ✅ 实例型（文档举例） |
| **云数据库 Tair（兼容 Redis）** | `r-kvstore` | ✅ 3 个标准 API + `DescribeTags` | ⚠️ 文档未明确举例 |
| 专有网络 VPC（含 EIP） | `vpc` | ✅ 3 标准 + `DescribeTags`/`DescribeTagKeys` | ✅ 实例型（文档举例 EIP） |
| 负载均衡 SLB | `slb` | ✅ 3 标准 + `DescribeTags` | ✅ 实例型（文档举例） |
| 应用型/网络型负载均衡 ALB/NLB | `alb`/`nlb` | ✅ 3 标准 | ✅（ALB 文档举例） |
| 对象存储 OSS | `oss` | ⚠️ **CLI 元数据里没有**（REST 风格，不是 RPC） | ✅ 分拆型（bucket） |
| 云数据库 RDS | `rds` | ✅ 3 标准 + `DescribeTags` | ⚠️ |
| 云数据库 MongoDB | `dds` | ✅ 3 标准 + `DescribeTags` | ⚠️ |
| 日志服务 SLS | `sls` | ✅ 3 标准 | ⚠️ |
| CDN | `cdn` | ✅ 3 标准 | ✅ 分拆型（域名） |
| 容器服务 Kubernetes | `cs` | ✅ 3 标准 | ✅ 集群型（文档举例） |
| E-MapReduce | `emr` | ✅ 3 标准 | ✅ 集群型（文档举例） |
| 短信服务 | `dysmsapi` | ✅ 3 标准 | ✅ 分拆型（短信模板） |
| 弹性容器实例 ECI | `eci` | ✅ 3 标准 | ✅（文档有专篇「基于标签查询 ECI 分账账单」） |

## 两个数据源的差异（重要）

| 数据源 | 结论 | 说明 |
|---|---|---|
| aliyun CLI 元数据（本文） | **107 个产品有标签 API** | 从 API 清单推导，不看权限 |
| 官方文档《支持标签 API 的资源类型》 | **68 个产品** | 只列了「中心化标签 API」支持的资源类型 |
| 官方 API `ListSupportResourceTypes` | 未知（AK 权限不够） | 唯一能给 `TAG_BILL_SUPPORT` 的权威来源 |

差异原因：
1. CLI 元数据包含**产品自己的**标签 API（如 `r-kvstore.DescribeTags`），文档只统计中心化三件套
2. 文档那页只列「支持标签 API」的资源类型，用的是大写 product code（ECS/VPC/...），
   跟 CLI 的小写 code 命名体系不一样
3. **OSS 是反例**：文档说它支持标签（bucket 级），但 CLI 元数据里没有
   `canonical/oss/...`（OSS 走 REST 风格 `PutBucketTags`/`GetBucketTagging`，不走 RPC）

## 分账：还是没有离线数据源

`TAG_BILL_SUPPORT` 是 `ListSupportResourceTypes` 运行时返回的能力位，
**CLI 元数据里没有**（它只有 schema，没有值）。要拿到只有三条路：
1. 给 AK 加 `AliyunTagReadOnlyAccess` → 调 `ListSupportResourceTypes --ShowItems true`
2. 控制台：**标签 → 标签支持的资源类型**
3. 费用与成本 → 分账明细（能按标签筛出来的就支持）

> 之前那份《阿里云标签分账支持度表.md》里把 14 个产品标了 ✅ 分账
> （来自官方文档《使用标签分账》的举例），其余标 ⚠️。那份依然有效，可对照着看。

## 环境备注

- CLI 已装在腾讯云本机 `/tmp/aliyun`（104MB）和 ECS `/tmp/aliyun-cli`
- 元数据是 CLI 内嵌的，**任何机器上跑都不用联网**（离线也 OK）
- CLI 支持 `--cli-output json` 导出完整的 API schema：
  `aliyun tag ListSupportResourceTypes --help --cli-output json`
