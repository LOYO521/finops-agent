---
title: "什么是存储容量单位包SCU"
url: "https://help.aliyun.com/zh/scu/overview"
source: "阿里云帮助中心"
fetched_at: "2026-12-14T17:17:10+00:00"
last_modified: "2026-08-27"
---

# 什么是存储容量单位包SCU

存储容量单位包SCU（Storage Capacity Unit）是一种预付费存储售卖形态，可同时用来抵扣多款云存储产品的按量付费账单。相比于单一产品的存储包，存储容量单位包可以与多种云产品搭配使用，兼具性价比与资源使用的灵活性。

## 适用场景

SCU能提高创建云盘的灵活性并且节约存储成本，适用场景示例如下：

- DevOps或者微服务等，不同运行环境如开发环境、测试环境和生产环境之间需要频繁联动和调整。
- 容器云原生或者手游等，多个项目同时孵化，并需要根据项目生命周期频繁地交付和释放应用。

根据购买的时间节点，SCU有以下两种常见的使用模式：

- 模式一：您已经购买了多块按量付费云盘，根据历史账单显示，月平均使用云盘容量在一个均值附近。此时，您可以购买SCU，降低最终月均付费账单。
- 模式二：已规划季度或者财年的费用预算，需要集中采购或者提前预支。您可以综合历史数据和预算，规划好存储容量后购买SCU，再按需创建按量付费云盘，提高流程灵活性。![SCU使用流程](https://help-static-aliyun-doc.aliyuncs.com/assets/img/zh-CN/0663359951/p68931.png)

## 计费方式

SCU支持预付费计费方式，按容量和有效期计费。更多计费信息，请参见[存储容量单位包SCU](https://help.aliyun.com/zh/ecs/storage-capacity-units-1#concept-2150938)。

## 抵扣产品

SCU支持抵扣的产品如下表所示。

| **支持抵扣的产品** | **抵扣规则** |
| --- | --- |
| 云盘 | [块存储云盘EBS](https://help.aliyun.com/zh/scu/offset-rules-for-ebs#concept-2144155) |
| OSS | [对象存储OSS](https://help.aliyun.com/zh/scu/offset-rules-for-oss#concept-2144198) |
| NAS | [文件存储NAS](https://help.aliyun.com/zh/scu/offset-rules-for-nas#concept-2148609) |
| 快照 | [快照服务](https://help.aliyun.com/zh/scu/offset-rules-for-the-snapshot-service#concept-2148644) |
| 云备份 | [云备份](https://help.aliyun.com/zh/scu/cloud-backup#concept-2148675) |
| PDS | [网盘与相册服务PDS](https://help.aliyun.com/zh/scu/drive-and-photo-service#concept-2205632) |

## 抵扣规则

购买SCU后，在过期之前，SCU可以自动匹配地域内符合条件的按量付费存储产品并抵扣按量付费账单。如果实际使用容量超出了SCU容量，超出部分将采用按量付费。更多信息，请参见[存储容量单位包SCU抵扣规则](https://help.aliyun.com/zh/scu/offset-rules/)。

## 使用限制

- SCU不支持续费和升级。
- SCU仅支持抵扣按量付费账单，不支持抵扣抢占式实例中云盘的按量付费账单。
- SCU支持设置生效时间，但生效时间不能超过创建时间六个月。
- 根据您账号下持有的块存储的容量不同，具备不同的SCU容量限制。关于您在一个阿里云地域中能购买的SCU容量限制，请参见[使用限制](https://help.aliyun.com/zh/ecs/user-guide/limitations#concept-gvb-h1w-tdb)。

## 生命周期

- 购买时，如果您选择了立即生效：
  SCU的生效日期按购买时间的整点计算，从生效日期开始抵扣按量付费存储产品的计费账单，直至SCU的过期时间，过期时间为到期日的次日零点。
  假设您在2019-08-20 09:10:00购买了一个10 TiB的SCU，有效期为一年。则该容量包的生效日期为2019-08-20 09:00:00，过期时间为2020-08-21 24:00:00。![SCU生效失效示例图](https://help-static-aliyun-doc.aliyuncs.com/assets/img/zh-CN/0663359951/p60644.png)
- 购买时，如果您设置了生效日期：
  SCU按指定的生效日期开始激活使用，从生效日期开始抵扣按量付费云盘计费账单，直至SCU的过期时间，过期日期为到期日的次日零点。
  假设您在2019-08-20 09:15:00购买了一个10 TiB的SCU，有效期为一年，并指定了生效日期为2019-11-19 01:00:00。则该容量包的生效日期为2019-11-19 01:00:00，过期时间为2020-11-20 24:00:00。![SCU生效失效示例图-指定了生效日期](https://help-static-aliyun-doc.aliyuncs.com/assets/img/zh-CN/0663359951/p67971.png)

## 相关文档

- [购买存储容量单位包SCU](https://help.aliyun.com/zh/scu/purchase-an-scu)
- [存储容量单位包SCU抵扣规则](https://help.aliyun.com/zh/scu/offset-rules/)
- [存储容量单位包SCU](https://help.aliyun.com/zh/ecs/storage-capacity-units-1)
