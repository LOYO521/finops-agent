---
title: "包年包月转按量付费"
url: "https://help.aliyun.com/zh/ecs/change-the-billing-method-of-an-instance-from-subscription-to-pay-as-you-go-1"
source: "阿里云帮助中心"
fetched_at: "2026-12-14T17:17:08+00:00"
last_modified: "2026-05-20"
---

# 包年包月转按量付费

将包年包月实例转为按量付费，可退还部分费用，并实现按需启停。为避免欠费导致实例服务中断，请确保转换后账户余额充足。

## 转换影响

- **计费方式变更：**实例规格、系统盘、随实例购买的包年包月数据盘以及绑定的固定公网IP，计费方式都将从包年包月变更为按量付费。
- **费用与退款：**系统将依据[包年包月转按量付费退款规则](https://help.aliyun.com/zh/user-center/description-of-refund-rules-for-transfer-to-pay-as-you-go)计算订单剩余价值，并将相应的实付金额退还至原支付渠道。未生效的续费或升配订单将进行全额退款。
  > **重要**
  >
  > 由于备案、故障或机房迁移等原因赠送的包年包月使用时长自动作废，可退金额为0。已生效订单支付时使用的代金券和优惠券不予退回。
- **优惠失效**：原包年包月实例若享有活动折扣，转换后该折扣即失效。未来若从按量付费重新转回包年包月，届时可能无法再次享受相同的折扣。

## 适用范围

- 不支持转换为按量付费的实例包括：已过期的实例、使用阿里云公共镜像Red Hat Enterprise Linux、SUSE Linux Enterprise Server的实例，以及使用云市场镜像的实例。
- 当月可用退款额度不足时，无法执行该转换操作。
  > 转换退款会消耗退款额度，额度以转换页面显示为准，当月额度已超可等待次月1日退款消耗额度自动清零后转换。

## 操作步骤

> 转换前可以通过[ECS控制台-自定义购买](https://ecs-buy.aliyun.com)页面按照当前实例配置预估实例转换后的按量付费价格。

## 控制台

1. 访问[ECS控制台-实例](https://ecs.console.aliyun.com/server/region)，在页面左侧顶部，选择目标资源所在的资源组和地域。
2. 找到目标ECS实例，单击实例ID并进入实例详情页，在**全部操作**中，选择**包年包月转按量付费**。
3. 仔细阅读弹出的转换须知，确认无误后勾选同意选项，单击**确认转换**。
4. 操作成功后，返回实例列表页面进行验证。目标实例的**付费方式**将显示为**按量付费**。

> 如需转换多个实例，可使用[在实例列表页执行批量操作](https://help.aliyun.com/zh/ecs/user-guide/batch-operation-of-ecs-instances-through-the-ecs-console)功能，单次最多支持转换20台实例。

## API

可以通过API接口[ModifyInstanceChargeType](https://help.aliyun.com/zh/ecs/api-modifyinstancechargetype#doc-api-Ecs-ModifyInstanceChargeType)将包年包月ECS实例转换为按量付费ECS实例。

## 常见问题

#### 开启了“默认启用节省停机模式”的实例，转换为按量付费实例后为什么没有进入节省停机状态？

若实例转换前处于已停机状态且开启了默认启用节省停机模式，切换实例的计费状态后，实例不会自动进入节省停机模式。要启用节省停机模式，需要先手动启动该实例，然后再将其停止。

#### 如何将单独修改随包年包月实例一起购买的数据盘的计费方式？

对于随实例购买的包年包月数据盘，支持单独[转换云盘计费方式](https://help.aliyun.com/zh/ecs/switch-the-billing-method-of-a-disk)为按量付费。

#### 如何将或弹性公网IP或固定公网IP转换为按使用流量计费/按固定带宽计费？

固定公网IP及弹性公网IP的带宽计费模式（按固定带宽计费或按使用流量计费）不随ECS实例的计费方式转换而变更。若期望转换计费模式，可参见[转换固定公网IP的带宽计费方式](https://help.aliyun.com/zh/ecs/change-the-billing-method-for-network-usage-1)及[弹性公网IP按固定带宽计费与按使用流量计费转换方法](https://help.aliyun.com/zh/eip/switch-billing-methods#title-kmy-wm6-wbl)。

#### 如何转换弹性公网IP的计费方式？

弹性公网IP是独立于ECS产品购买的产品，其计费方式不随绑定ECS实例的计费方式转换而变更，可参考[包年包月EIP变配](https://help.aliyun.com/zh/eip/modify-the-configuration-of-a-subscription-eip)，将包年包月的弹性公网IP转换为按量付费计费方式。
