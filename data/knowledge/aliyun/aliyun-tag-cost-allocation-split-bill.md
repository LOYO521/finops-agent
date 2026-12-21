---
title: "阿里云标签分账：分账明细支持资源粒度拆分的云产品清单"
url: "https://help.aliyun.com/zh/user-center/splitting-bill"
source: "阿里云帮助中心 - 费用与成本 - 分账明细"
fetched_at: "2026-12-22T06:00:00+00:00"
---

# 阿里云标签分账支持度：哪些产品能按资源粒度分账

## 一、核心结论（先看这个）

阿里云**没有一份「哪些产品支持标签分账」的静态清单**。分账支持度按**分账方式**分三类，
官方文档把产品分成了**实例型 / 分拆型 / 集群型**三种：

| 类型 | 分账维度 | 有没有官方产品清单 | 举例 |
|---|---|---|---|
| **实例型** | 实例级别（一个实例一条账单） | ❌ 未列举（概念说明） | ECS、SLB、EIP、RDS… |
| **分拆型** | 出账粒度 > 资源粒度，需自动拆分 | ✅ **有**（见第二节 32 个） | OSS（region→bucket）、CDN（→域名）、短信 |
| **集群型** | 集群内多资源合并计费 | ❌ 未列举（概念说明） | 容器服务 ACK、E-MapReduce |

**判断某个产品是否支持标签分账的三种方法**（按可靠性排序）：

1. **实例型**（最常见）：资源自身带实例 ID，账单行有 `instanceID` —— 只要该产品有标签 API（TagResources）
   且你在「费用标签」里启用了该标签，**标签就会出现在账单明细里**。→ 无需白名单。
2. **分拆型**：必须在上表 32 个产品里，阿里云才会把 region 级账单自动拆到 bucket/域名级。
3. **调用 API 自查**：`tag:ListSupportResourceTypes` 返回 `TAG_BILL_SUPPORT` 能力位
   （官方口径）。但该 API 需要 **AliyunTagReadOnlyAccess** 权限，普通 AK 会返回
   `NoPermission.Operator`。

## 二、分拆型云产品完整清单（官方「分账明细」文档原表，共 32 个）

> 来源：<https://help.aliyun.com/zh/user-center/splitting-bill>
> 「在分账明细中支持按资源粒度拆分的云产品」

| 商品 code | 商品名称 | 分拆项（资源粒度） | 说明 |
|---|---|---|---|
| `oss_deepcoldarchive_public_cn` | 对象存储 OSS 深度冷归档存储容量 | bucket | 对象存储 OSS 深度冷归档存储容量的费用分摊到各个bucket。两个计费项EarlyDeletionDeepCA、ChargedDatasizeDeepCA可以通过分拆项将费用分摊到各个bucket。 |
| `oss` | 对象存储OSS | bucket | 对象存储OSS的费用分摊到各个bucket。 |
| `cbwp` | 共享带宽（后付费） | 弹性公网IP | 共享带宽的费用分摊到各个弹性公网IP。 |
| `snapshot` | 快照 | 云服务器ECS的资源实例ID | 快照的费用分摊到各个云服务器ECS资源实例。 |
| `cdn` | 内容分发网络CDN | 域名 | 内容分发网络CDN的费用分摊到各个域名。 |
| `dcdn` | 全站加速 | 域名 | 全站加速的费用分摊到各个域名。 |
| `live` | 视频直播 | 域名 | 视频直播的费用分摊到各个域名。 |
| `vod` | 视频点播 | 域名 | 视频点播的费用分摊到各个域名。 |
| `dysms_system` | 系统短信 | 短信模板 | 系统短信的费用分摊到短信模板。 |
| `dysms_operation` | 推广短信 | 短信模板 | 推广短信的费用分摊到短信模板。 |
| `newdysms_digital` | 数字短信 | 短信模板 | 数据短信的费用分摊到短信模板。 |
| `dysms_intl` | 国际短信 | 短信模板 | 国际短信的费用分摊到短信模板。 |
| `dysms_card_public_cn` | 卡片短信 | 短信模板 | 卡片短信的费用分摊到短信模板。 |
| `dyvms_obmccagent_public_cn` | 行业云联络中心 | 语音号码 | 行业云联络中心的费用分摊到语音号码。 |
| `dyvms_voiceIvr_public_cn` | 语音IVR | 语音号码 | 语音IVR的费用分摊到语音号码。 |
| `dyvms_voiceCaptcha_public_cn` | 语音验证码 | 语音号码 | 语音验证码的费用分摊到语音号码。 |
| `dyvms_voiceDoubleCall_public_cn` | 语音双呼 | 语音号码 | 语音双呼的费用分摊到语音号码。 |
| `dyvms_voiceNotify_public_cn` | 语音通知 | 语音号码 | 语音通知的费用分摊到语音号码。 |
| `dyvms_voiceSip_public_cn` | 语音SIP | 语音号码 | 语音SIP的费用分摊到语音号码。 |
| `dyvms_voiceNumber_public_cn` | 语音号码 | 语音号码 | 语音号码的费用分摊到语音号码。 |
| `dyvms_voiceSmartcall_public_cn` | 智能语音机器人 | 语音号码 | 智能语音机器人的费用分摊到语音号码。 |
| `dyvms_voiceData_public_cn` | 数据语音 | 语音号码 | 数据语音的费用分摊到语音号码。 |
| `dypls_smartlogistics_public_cn` | 电商智能隐私通讯 | 隐私号号池 | 电商智能隐私通讯的费用分摊到隐私号池。 |
| `dypls_ecommerce_public_cn` | 电商AXN分机号 | 隐私号号池 | 电商AXN分机号的费用分摊到隐私号号池。 |
| `dypls_addedService_public_cn` | 隐私号增值服务 | 隐私号号池 | 隐私号增值服务的费用分摊到隐私号号池。 |
| `dypls_privateSMS_public_cn` | 隐私号短信 | 隐私号号池 | 隐私号短信的费用分摊到隐私号号池。 |
| `dypls_privateCall_public_cn` | 隐私号通话 | 隐私号号池 | 隐私号通话的费用分摊到隐私号号池。 |
| `dypls_privateNumber_public_cn` | 隐私号号码 | 隐私号号池 | 隐私号号码的费用分摊到隐私号号池。 |
| `dypns_verify` | 号码认证 | 认证方案 | 号码认证的费用分摊到认证方案。 |
| `dypns_omniVerify_public_cn` | 融合认证 | 认证方案 | 融合认证的费用分摊到认证方案。 |
| `dypns_bioassay_public_cn` | 活体认证 | 认证方案 | 活体认证的费用分摊到认证方案。 |
| `dypns_smsverifyPro_public_cn` | 短信认证 | 认证方案 | 短信认证的费用分摊到认证方案。 |

## 三、实例型 / 集群型：为什么没有清单

- 官方「使用标签实现实例型云服务分账」文档（<https://help.aliyun.com/zh/resource-management/tag/use-cases/use-tags-to-allocate-costs-for-instance-based-services>）
  只以 **ECS / SLB / EIP** 为示例讲解操作步骤（绑定标签 → 启用费用标签 → 建财务单元自动分配规则），
  未给产品白名单。
- 「使用标签实现集群型云服务分账」同理，示例为容器服务 ACK。
- 结论：**实例型默认就能分账**（只要产品有标签 API + 启用费用标签），不依赖官方清单。

## 四、标签分账的完整前置条件（缺一不可）

1. 资源**绑定标签**（`TagResources`）
2. 在「费用与成本 > 费用标签」里**启用**该标签键（不启用 → 账单页看不到任何标签）
3. （可选）财务单元**自动分配规则**（按标签把资源自动归入成本中心）
4. 等 **T+1**（OSS 为 T+2）才能看到分账账单

## 五、用 API 自查的实操（本次踩坑记录）

- `bssopenapi:DescribeSplitItemBill` 可正常调用（**不需要** tag 权限），但它只返回**已配置分账**的数据：
  本账号 2026-10/11/12 三个月 `TotalCount=0` → 说明未做任何分账配置，不代表产品不支持。
  返回字段里含 `splitItemID / splitCommodityCode / splitAccountID / tag`。
- `tag:ListSupportResourceTypes` 返回 `NoPermission.Operator` → 需要额外 RAM 授权；
  `aliyun` CLI 与 SDK 结果一致（权限问题，不是签名/参数问题）。
- **CLI 内置 OpenAPI 元数据**（`aliyun-cli` v3.7.1 的 `canonical/*.json`）离线可读，
  能拿到「哪些产品有标签 API」（107 个），但**不含** `TAG_BILL_SUPPORT` 这类运行时能力值。
