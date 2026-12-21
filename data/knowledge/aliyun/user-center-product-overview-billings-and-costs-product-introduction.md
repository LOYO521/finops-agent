---
title: "什么是费用与成本"
url: "https://help.aliyun.com/zh/user-center/product-overview/billings-and-costs-product-introduction"
source: "阿里云帮助中心"
fetched_at: "2026-12-14T17:17:10+00:00"
last_modified: "2026-06-11"
---

# 什么是费用与成本

费用与成本是阿里云为您提供的云财务管理控制台，帮您完成充值支付、管理优惠和订单、处理续费或退订、查看账单、获取发票和云成本优化等操作。

## 资金和账户

您可以通过**在线充值**或**对公转账汇款**的方式进行**[充值汇款](https://billing-cost.console.aliyun.com/fortune/fund-management/recharge)**，以购买和使用阿里云产品服务。推荐使用专属账户对公汇款，系统会自动处理到账，使用非专属账户汇款，需要手动**[汇款认领](https://billing-cost.console.aliyun.com/fortune/fund-management/remittance/claim)**。

[**收支明细**](https://billing-cost.console.aliyun.com/fortune/fund-flow/detail)记录了账户的每一笔收入或支出，以及具体的交易类型和对象。

您可以在**首页**或者**[资金账户](https://billing-cost.console.aliyun.com/fortune/billing-account)**页面查看**可用额度**状态，可用额度是您账户余额减去未结清费用。

- 当可用额度大于0时，您可以通过自动销账对未结清的费用进行核销；
- 当可用余额小于0时，账户进入欠费状态，如不及时处理，当前运行的资源会进入欠费停机和释放流程。

您可以通过设置**可用额度预警**，在可用额度低于阈值时及时收到消息提醒；同时阿里云也提供了**延停服务**，可以在欠费后享有一定的停机缓冲期，避免业务受到不可逆转的影响。

## 购买和订单

购买和使用资源前，建议您[了解阿里云计费](https://help.aliyun.com/zh/user-center/product-overview/quickly-understand-the-billing-modes-of-alibaba-cloud-products)，按照使用场景选择合适的购买方案。您也可以通过云产品计费文档了解详细的计费原理，通过[价格计算器](https://www.aliyun.com/price/product?spm=5176.30371578.nav-v2-dropdown-menu-5.d_main_1.6df7154aNkidsa&scm=20140722.M_10513480._.V_1#/commodity/vm)预估选型成本。

阿里云提供**预付费**和**后付费**两种类型，**订单**和**订阅**可以帮助您查看所有购买和交易信息：

- 预付费主要包括包年包月、节省计划、资源包，您需要通过预先支付费用来获取资源在一定周期内的使用权限。
- 后付费主要针对按量付费类资源，您可以先开通服务，系统按照使用时间持续统计用量和费用明细，在月账单产生后进行结算。

您购买云资源的每一次操作都会通过订单记录，覆盖**新购、续费、升降配、退订**的整个生命周期。

**资源续费：**包年包月资源到期后，若未及时续费，资源将停止服务并最终被释放，释放后数据无法找回，请您在收到系统的到期通知消息时，及时通过**[资源续订](https://billing-cost.console.aliyun.com/renew/manual)**页面进行手动或自动续费。

**资源退订：**当您希望退订已购买的资源，或者取消未生效的续费时，您可以登录**[资源退订](https://billing-cost.console.aliyun.com/refund/refund)**页面进行自助退订操作，系统将基于退款规则计算可退金额并退回。退订适用于预付费（包年包月、资源包等）场景，后付费资源无需退订，只需做好数据备份后前往产品控制台释放，就会停止计费。

## 权益和优惠

**优惠券**是阿里云在营销活动中为客户提供的优惠权益，按照发放类型可分为**代金券**、**满减券**和**折扣券**。您可以使用优惠券在支付订单时抵扣，也可以选择在账单出账后自动抵扣。每张优惠券都有其适用产品、消费类型（预付费/按量付费）和使用条件。部分优惠券不支持和其他优惠同时使用，可在**[优惠券](https://billing-cost.console.aliyun.com/coupons/coupon)**页面查看详细信息。

云产品提供**节省计划**/**资源包**的购买模式，搭配按量付费使用，在使用的额度范围内价格会更优惠，超出部分会按照正常的按量付费价格计算。

- 节省计划：像“健身房年卡”，承诺长期使用，单次（每个计费周期）更便宜；
- 资源包：像“手机流量包”，先买一定额度，使用时自动抵扣；

| **对比项** | **资源包** | **节省计划** |
| --- | --- | --- |
| 类比 | 手机流量包 | 健身房年卡 |
| 购买内容 | 具体资源额度（如1TB流量） | 一个“持续使用的承诺” |
| 适合场景 | 用量可预测的资源 | 长期运行的计算类资源（如云服务器） |
| 灵活性 | 限定服务，不能跨用 | 较灵活，部分支持多种实例类型抵扣 |
| 最大优势 | 抵扣逻辑简单，即买即用 | 长期使用更省钱 |

您可以通过[节省计划](https://billing-cost.console.alibabacloud.com/resource/spn/overview)或[资源包](https://billing-cost.console.alibabacloud.com/ri/summary)查看详细使用明细，并根据使用率、覆盖率等信息，判断当前购买的方案是否合适，进行及时调整。

## 分析账单

阿里云提供**月账单、消费明细、用量明细**等数据，满足不同的分析场景。您可以按时间范围、产品类型、计费方式等条件进行分析。

阿里云会根据您的云上消费和资源使用，按月汇总生成账单。预付费资源在支付后就会产生账单数据，后付费资源则会按小时/天/月等计费周期，进行用量统计并记录明细数据，统一出账。

云产品费用是由一个或者多个计费项构成（如ECS的计费项包括实例、镜像、云盘、公网带宽等），每个计费项独立计费，明细账单提供详细的用量、单价、总价和计费公式，可以帮助您更好地理解计费原理和过程，完成对账结算。

| **类型** | **使用场景** | **时效说明** |
| --- | --- | --- |
| **月账单** | 按账期（自然月）查看消费汇总，每个月生成汇总数据，用于对账结算。 | 月中持续出账更新，次月2日12点生成月度汇总数据。 |
| **消费明细** | 查看细粒度的计费项、用量和价格信息，便于进行多维度分析。 | 当月完整的明细账单数据于次月3日12点生成。 |
| **用量明细** | 统计云资源的原始使用量明细，可进行用量分析、容量规划和费用核对。 | 月中持续更新，当月最终用量数据在次月2日12点后提供。 |

您可以在控制台界面导出PDF、CSV格式的账单数据，也可以选择将账单订阅至您的OSS Bucket或者MaxCompute中，满足本地分析需求。

## 开具发票

您可以在**[开具发票](https://billing-cost.console.aliyun.com/invoice/home/main/create-by-detail/aliyun)**页面，对已消费的金额在线开具电子发票。发票抬头（即发票上购买方的名称）默认与您阿里云账号的实名认证主体保持一致。

建议您进入**[发票信息（抬头）](https://billing-cost.console.aliyun.com/invoice/home/info)**页维护好发票抬头、接收邮箱等基础信息，开票时直接选择使用。

当您发现已开具的发票存在信息错误、发票类型选择错误等问题时，可以申请**退票重开**。

当您发现退款后余额无法提现，或者部分消费不能全额开票，可能是因为您的退款资源之前开具过发票，因此产生了“欠票”，从而影响了后续的提现或者开票流程。您需要及时进行**[欠票处理](https://billing-cost.console.aliyun.com/invoice/home/debt)**。

## 持续优化云成本

云成本管理贯穿整个云资源的服务周期，您可以在购买阶段合理评估规格选型，通过优惠券抵扣、节省计划/资源包等优惠计费模式，实现运营降本。也可以在资源运行阶段，通过成本分析工具持续监控，并结合系统建议进行成本优化。

您可以使用**财务单元、标签**等工具，按业务线或项目划分成本中心，完成资源的**分账**，解决公摊资源的费用归属问题。

**成本分析**提供摊销视角的成本数据，将包年包月的消费按月/天等时间维度分摊，并按产品、地域、时间等维度进行自定义分析。

**预算管理**为不同项目或者部门设置消费上限，动态跟踪消费进展，查看预算和实际消费的对比情况。

**异常检测**可以自动识别异常费用并进行告警，减少意外的成本支出。

同时您也可以对产品的高额消费、资源包用量、资金可用额度、预算执行状态等设置告警，系统会通过消息中心或短信、邮箱等方式及时推送通知。

## 企业级财务管理

针对大型组织或企业用户，可以开通[企业多账号](https://help.aliyun.com/zh/account/user-guide/enterprise-account/)，对多账号的云上财务进行管理。

开通后，您可以按照企业组织架构建立云上财务管理模型，为不同角色设置对应的财务权限，通过管理员（MA账号）和组织节点管理员进行分级管理。

管理员账号可以对成员账号进行统一资产管理，如折扣共享、资金划拨分配、优惠券等权益共享的能力，也具备跨账号查询账单和发票的权限，从而提升组织的财务管理效率。

## 控制台功能介绍

费用与成本提供新版和旧版两种控制台，您可根据控制台界面风格判断使用版本。

> **说明**
>
> 为保障服务稳定性，从北京时间2025年09月起，旧版控制台正逐步分批下线。

#### 新版控制台

费用与成本管理控制台首页顶部**总览**区域分三栏展示：账户可用额度（含**充值汇款**、**提现**、**收支明细**等操作入口）、可开票金额（含**去开票**按钮）、总待还款金额（含**去还款**按钮）。中部**费用总览**柱状图按月展示不可开票金额、已开票金额、可开票金额、待还款金额、已还款金额五类费用。底部**费用详情**区域包含订购订单、账单、对账、发票、还款五个Tab页签。左侧导航栏包含首页、企业组织、账户、费用（订购订单/账单/发票）、合同、权益、成本（成本总览/成本分析/预算管理/成本监控/成本优化/成本分摊）等菜单。

#### 旧版控制台（下线中）

旧版企业财务管理控制台首页包含以下主要区域：顶部**可用额度**展示现金余额、信控额度与未结清金额的计算结果；**月账单概览**以表格列出近期账单金额及出账状态；**成本总览**显示本月成本与月末预测（含环比变化）；**成本健康度**卡片展示健康评分、优化建议数及预估节省金额；左侧导航栏提供企业管理、资金管理、账单管理、成本管理、订单管理等功能入口。

| **模块** | **功能** | **功能说明** | **参考文档** |
| --- | --- | --- | --- |
| 首页 | - | 提供费用、成本、账户资产的汇总查询，趋势预览。 | - |
| 企业组织 | - | 提供企业多个账号的组织与管理，关联账号的创建，邀约，统一的权限管理。 | [企业多账号](https://help.aliyun.com/zh/account/user-guide/enterprise-account/) |
| 账户 | 账户共享 | 提供企业管理员对企业多个账户的批量查询，管理，资金划拨等功能。 | [账户共享概述](https://help.aliyun.com/zh/user-center/account-sharing-overview) |
| 资金账户 | 支持资产查询、充值提现及付费关系管理等管理功能。 | [什么是资金账户](https://help.aliyun.com/zh/user-center/fund-account-overview) |  |
| 保证金 | 提供生态伙伴客户的保证金查询和管理。 | [保证金管理](https://help.aliyun.com/zh/user-center/manage-deposits) |  |
| 卡券 | 提供优惠券，代金券，储值卡，提货券的查询。 | [查看并使用优惠券](https://help.aliyun.com/zh/user-center/documentation-about-vouchers) [代金券管理](https://help.aliyun.com/zh/user-center/voucher-management) [储值卡管理](https://help.aliyun.com/zh/user-center/usage-notes-on-stored-value-cards) [提货券管理](https://help.aliyun.com/zh/user-center/gift-voucher-management) |  |
| 节省计划 | 提供节省计划的查询，使用分析，购买推荐。 | [节省计划介绍](https://help.aliyun.com/zh/user-center/what-is-the-saving-plan) |  |
| 资源包 | 提供资源包的查询和管理。 | [资源包介绍与选购](https://help.aliyun.com/zh/user-center/resource-package-instance-management) |  |
| 费用 | 订购订单 | 提供订单记录的查询，以及资源的续订，退订，过户等管理。 | [续订到期资源](https://help.aliyun.com/zh/user-center/renewal-guide-1) [退订规则](https://help.aliyun.com/zh/user-center/cancel-subscription/) [资源过户](https://help.aliyun.com/zh/user-center/resource-transfer) |
| 账单 | 提供账单的查询，下载，对账。 | [账单使用说明](https://help.aliyun.com/zh/user-center/instructions-for-using-the-bill) |  |
| 发票 | 提供发票的申请，下载和发票的管理。 | [开具发票](https://help.aliyun.com/zh/user-center/request-an-invoice) |  |
| 合同 | 提供合同优惠的查询与管理。 | [如何申请合同](https://help.aliyun.com/zh/user-center/how-to-apply-for-a-contract) |  |
| 我的试用 | 提供试用资源的管理。 | [了解免费试用](https://help.aliyun.com/zh/user-center/product-overview/learn-about-free-trials) |  |
| 成本 | 成本总览 | 提供成本的健康度，异常成本，成本趋势的预览查询。 | [成本总览](https://help.aliyun.com/zh/user-center/cost-summary) |
| 成本分析 | 提供基于成本明细依据各种维度的视图分析。 | [成本分析](https://help.aliyun.com/zh/user-center/cost-analysis/) |  |
| 预算管理 | 提供预算的设置，以及结合实际消费预实分析，预警。 | [预算管理](https://help.aliyun.com/zh/user-center/budget-management) |  |
| 成本监控 | 提供基于异常成本的监控，预警功能。 | [异常检测](https://help.aliyun.com/zh/user-center/anomaly-detection) |  |
| 成本优化 | 提供成本健康度的分析以及优化成本的建议方案。 | [成本优化](https://help.aliyun.com/zh/user-center/cost-optimization-1) |  |
| 成本分摊 | 提供各类云产品资源结合业务/项目对资源的使用，将费用成本分摊到各成本单元的功能。 | [财务单元](https://help.aliyun.com/zh/user-center/cost-center-1) [摊销成本](https://help.aliyun.com/zh/user-center/amortized-cost) |  |
| 其他 | SLA赔付 | 提供云产品SLA承诺未达标下的赔付申请和记录查询。 | - |
| 导出记录 | 提供账单，成本等各类明细导出记录的查询和导出文件的下载功能。 | - |  |
