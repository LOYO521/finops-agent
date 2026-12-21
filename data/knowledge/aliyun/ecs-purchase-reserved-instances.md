---
title: "购买预留实例券"
url: "https://help.aliyun.com/zh/ecs/purchase-reserved-instances"
source: "阿里云帮助中心"
fetched_at: "2026-12-14T17:17:09+00:00"
last_modified: "2026-09-21"
---

# 购买预留实例券

本文介绍如何在ECS管理控制台购买预留实例券。

## 准备工作

购买预留实例券前，请确保您已了解预留实例券的抵扣规则，以便购买符合要求的预留实例券。更多信息，请参见[预留实例券的抵扣规则](https://help.aliyun.com/zh/ecs/match-between-reserved-instances-and-pay-as-you-go-instances#concept-af1-zxq-dgb)。

## 操作步骤

1. 访问[ECS控制台-预留实例券](https://ecs.console.aliyun.com/reservedInstance/region)。
2. 在页面左侧顶部，选择目标资源所在的资源组和地域。
3. 进入预留实例券购买页面。
  - 如果您在当前地域尚未购买过预留实例券，在预留实例券首页单击**立即购买**。
  - 如果您在当前地域已购买过预留实例券，直接在预留实例券列表上方单击**购买预留实例券**。
4. 根据实际需求和页面提示，购买预留实例券。
  请注意以下参数（其他参数说明，参见界面提示）。
  | **参数** | **说明** |
  | --- | --- |
  | **资源预留** | - **有预留**：可用区级预留实例券。 - 需指定地域和可用区。 - 可抵扣单可用区内符合匹配要求的按量实例、可为所匹配的按量实例资源进行资源保留。 - **无预留**：地域级预留实例券。 - 只需指定地域。 - 可抵扣该地域下所有可用区内符合抵扣要求的按量实例，且在同规格族内可跨不同规格抵扣，但所匹配的按量实例资源库存紧张时可能需要等待。 > **说明** > > 购买后仍然可以随时转换可用区级预留实例券和地域级预留实例券。具体操作，请参见[修改预留实例券的可用区](https://help.aliyun.com/zh/ecs/split-merge-or-modify-reserved-instances#6d95c5c88fdmi)。 |
  | **实例规格** | 选择抵扣的实例规格，支持的实例规格以实际界面显示为准。 每张券仅支持选择一种规格。关于实例规格的更多信息，请参见[实例规格族](https://help.aliyun.com/zh/ecs/user-guide/overview-of-instance-families)。 > **说明** > > 有预留和无预留的预留实例券均要求您选择的实例资源库存充足，否则会下单失败。您可以通过API接口[DescribeAvailableResource](https://help.aliyun.com/zh/ecs/api-describeavailableresource)查看指定地域或可用区内的资源库存情况。 |
  | **操作系统平台** | - 按量付费实例的镜像匹配操作系统平台时，预留实例券才能抵扣，所以您需要选择操作系统平台。 - 预留实例券支持的操作系统平台有**Linux平台**和**Windows平台**。 > **重要** > > 预留实例券一旦购买后，不同操作系统平台的预留实例券不可互相转换，请根据需要谨慎选择。 |
  | **付费类型** | 预留实例券支持**全预付**、**部分预付**和**0预付**三种付费类型。更多信息，请参见[付费类型](https://help.aliyun.com/zh/ecs/reserved-instances#b96d9fcbfbasf)。 |
  | **购买数量** | **购买数量**有以下作用： - 计算预留实例券的计算力。 - 指定可用区级预留实例券预留资源的数量。 例如预留实例券的实例规格为ecs.g6.xlarge，购买数量为2，即可预留2台ecs.g6.xlarge实例。 |
  | **券有效期** | 购买预留实例券时需要指定有效期。 > **说明** > > 预留实例券失效后，不能再继续抵扣按量付费实例账单，但按量付费实例不受影响，不会中断您的业务。 |
  | **生效时间** | - **立即生效**：在预留实例券下单成功后立刻支持抵扣。 - **指定时间生效**：在预留实例券下单成功后，抵扣不立即生效，而是在预约的时间生效。 关于预留实例券的生效时间与计费开始时间的关系，请参见[计费规则](https://help.aliyun.com/zh/ecs/reserved-instances#f65eb47db6b7i)。 |
5. 使用预留实例券。
  购买成功后，您无需手动使用预留实例券抵扣按量付费实例，预留实例券在有效期内将自动匹配满足条件的按量付费实例。更多匹配规则和抵扣示例，请参见[预留实例券的抵扣规则](https://help.aliyun.com/zh/ecs/match-between-reserved-instances-and-pay-as-you-go-instances)。

## 相关文档

- 后续您可以根据需要拆分、合并、修改和查看预留实例券。具体操作，请参见[拆分、合并或修改预留实例券](https://help.aliyun.com/zh/ecs/split-merge-or-modify-reserved-instances)和[查看预留实例券](https://help.aliyun.com/zh/ecs/view-reserved-instances)。
- 您也可以通过API接口[PurchaseReservedInstancesOffering](https://help.aliyun.com/zh/ecs/api-purchasereservedinstancesoffering#doc-api-Ecs-PurchaseReservedInstancesOffering)购买预留实例券来抵扣对应规格的按量付费实例账单。
- 通过调用API，您还可以完成以下预留实例券的相关操作：
  - [ModifyReservedInstances](https://help.aliyun.com/zh/ecs/developer-reference/api-ecs-2014-05-26-modifyreservedinstances)：修改预留实例券配置来对预留实例券进行拆分、合并或范围变更操作。
  - [DescribeReservedInstances](https://help.aliyun.com/zh/ecs/developer-reference/api-ecs-2014-05-26-describereservedinstances)：查询您已经购买的预留实例券详细信息列表。
  - [RenewReservedInstances](https://help.aliyun.com/zh/ecs/developer-reference/api-ecs-2014-05-26-renewreservedinstances)：续费预留实例券。
  - [ModifyReservedInstanceAutoRenewAttribute](https://help.aliyun.com/zh/ecs/developer-reference/api-ecs-2014-05-26-modifyreservedinstanceautorenewattribute)：修改预留实例券为自动续费或者手动续费。
  - [DescribeReservedInstanceAutoRenewAttribute](https://help.aliyun.com/zh/ecs/developer-reference/api-ecs-2014-05-26-describereservedinstanceautorenewattribute)：查询预留实例券自动续费时长和自动续费状态。
