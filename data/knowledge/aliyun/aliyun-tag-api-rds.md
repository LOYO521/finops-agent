# 云数据库 RDS（rds）标签 API 文档

> 产品 code：`rds` · 中文名：云数据库 RDS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTags

- 作用：该接口用于查询RDS实例的标签信息。
- 说明：### 适用引擎  - RDS MySQL - RDS PostgreSQL - RDS SQL Server - RDS MariaDB  ### 注意事项 * 如果传入指定实例ID，则查询该实例下所有标签，其他过滤条件失效； * 若查询标签时仅传入标签键（TagKey），未传入标签值（TagValue），则返回所有符合标签键条件的结果。若同时传入标签键和标签值，则返回两个条件都符合的结果。
- 请求方式：POST,GET
- 版本：2014-08-15
- 文档：https://api.aliyun.com/document/rds/2014-08-15/DescribeTags

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ClientToken | string | 否 | 用于保证请求的幂等性，防止重复提交请求。由客户端生成该参数值，要保证在不同请求间唯一，最大值不超过64个ASCII字符，且该参数值中不能包含非ASCII字符。 |
| proxyId | string | 否 | 代理模式ID。 |
| RegionId | string | 是 | 地域ID，可以通过接口DescribeRegions查看可用的地域ID。 |
| DBInstanceId | string | 否 | 实例ID。可通过DescribeDBInstances接口查询获取。 > 如果传入该参数，则查询该实例下所有标签，其他过滤条件失效。 |
| Tags | string | 否 | 需要查询的标签，包括TagKey和TagValue。 参数格式：`{“TagKey”:”TagValue”}`。 |
| ResourceType | string | 否 | 资源类型。固定取值。 |

**返回字段**

- `Items`：
- `RequestId`：请求ID。

**错误码**

- `Tag.NoRegionIdExist`：the region Id can not be blank.
- `Tag.NoTagInfoExist`：all the tags and tagN parameters is null.
- `Tag.TagKeyCanNotBeAll`：tag key can not be  all.
- `Tag.TagKeyDuplex`：tag key must be sole in one operation.
- `Tag.NoDBInstanceIdExist`：the dbinstance Id can not be blank.
- `Tag.TooManyDBInstanceIds`：the dbinstance Ids is more than 30.
- `Tag.TooManyTagsForOneInstance`：total 10 tags can be added to one resource.
- `Tag.Allow5TagInfos`：only 5 tags allowed in one operation.
- `Tag.TagKeyIsBlank`：tag key can not be blank.
- `Tag.TagKeyStartWith.aliyun`：tag key and value can not be started with aliyun.

## ListTagResources

- 作用：该接口用于查询一个或多个RDS实例已经绑定的标签列表。
- 说明：### 适用引擎  - RDS MySQL - RDS PostgreSQL - RDS SQL Server - RDS MariaDB
- 请求方式：POST,GET
- 版本：2014-08-15
- 文档：https://api.aliyun.com/document/rds/2014-08-15/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，可以通过接口DescribeRegions查看可用的地域ID。 |
| ResourceType | string | 是 | 资源类型定义。取值：  - **INSTANCE**：普通RDS实例。 - **CUSTOM**：RDS Custom实例。 - **CUSTOMDEPLOYMENTSET**：RDS Custom部署集。 - **CUSTOMDISK**：RDS Custom云盘。 - **CUSTOMSNAPSHOT**：RDS Custom快照。 |
| NextToken | string | 否 | 用来返回更多结果。第一次查询不需要提供这个参数，如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的token继续查询。 |
| ResourceId | array | 否 | 实例ID列表。可以同时查询多个实例的标签，数量范围：**1**~**50**。 >**ResourceId**参数和**Tag.Key**参数至少传入一个。 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `NextToken`：如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的token继续查询。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `BothEmpty.TagsAndResources`：The specified Tags and ResourcesIds are not allow to both empty.
- `NumberExceed.Tags`：The number of Tags parameter is exceed, Valid : 20
- `NumberExceed.ResourceIds`：The number of ResourceIds parameter is exceed , Valid : 50
- `InvalidParameter.ResourceType`：The parameter ResourceType is invalid.
- `Abs.InvalidAccount.NotFound`：account  is not found.
- `Order.ComboInstanceNotAllowOperate`：A package instance is not allowed to operate independently.
- `Price.PricingPlanResultNotFound`：Pricing plan price result not found.
- `Order.NoRealNameAuthentication`：You have not passed the real-name authentication and do not meet the purchase conditions. Please log in to the user center for real-name authentication.
- `InsufficientAvailableQuota`：Your account quota limit is less than 0, please recharge before trying to purchase.
- `CommodityServiceCalling.Exception`：Failed to call commodity service.

## TagResources

- 作用：该接口用于为指定的RDS实例创建并绑定标签。
- 说明：### 适用引擎  - RDS MySQL - RDS PostgreSQL - RDS SQL Server - RDS MariaDB  ### 相关功能文档 ><notice>使用该接口前，请仔细阅读功能文档，确保完全了解使用接口的前提条件及使用后造成的影响后，再进行操作。></notice>  - [RDS MySQL创建标签](~~96149~~) - [RDS PostgreSQL创建标签](~~96777~~) - [RDS SQL Server创建标签](~~95726~~) - [RDS MariaDB创建标签](~~97152~~)
- 请求方式：POST,GET
- 版本：2014-08-15
- 文档：https://api.aliyun.com/document/rds/2014-08-15/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。通过[DescribeRegions](~~610399~~)接口获取。 |
| ResourceType | string | 是 | 资源类型定义。取值：  - **INSTANCE**：普通RDS实例。 - **CUSTOM**：RDS Custom实例。 - **CUSTOMDEPLOYMENTSET**：RDS Custom部署集。 - **CUSTOMDISK**：RDS Custom云盘。 - **CUSTOMSNAPSHOT**：RDS Custom快照。 |
| ResourceId | array | 是 | 实例ID。 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NumberExceed.Tags`：The maximum number of Tags is exceeded. The maximum value is 20.
- `MissingParameter`：The parameter - ResourceIds.N should not be null
- `InvalidTagKey.Malformed`：The Tag.N.Key parameter is blank
- `InvalidTagValue.Malformed`：The Tag.N.Value parameter is blank
- `Duplicate.TagKey`：The Tag.N.Key contain duplicate key.
- `OperationDenied.QuotaExceed`：The maximum number of Tags is exceeded.
- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded. The maximum value is 50.
- `Request.NotFound`：The requested resource is not available.
- `InvalidParameter.ResourceType`：The parameter ResourceType is invalid.
- `Order.ComboInstanceNotAllowOperate`：A package instance is not allowed to operate independently.

## UntagResources

- 作用：该接口用于为指定的RDS实例解绑标签。
- 说明：### 适用引擎  - RDS MySQL - RDS PostgreSQL - RDS SQL Server - RDS MariaDB  ### 注意事项 * 每次解绑的标签数量不能超过20个。 * 标签从一个实例解绑后，如果没有绑定到其它实例，则该标签自动被删除。
- 请求方式：POST,GET
- 版本：2014-08-15
- 文档：https://api.aliyun.com/document/rds/2014-08-15/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，可以通过接口DescribeRegions查看可用的地域ID。 |
| ResourceType | string | 是 | 资源类型定义。取值：  - **INSTANCE**：普通RDS实例。 - **CUSTOM**：RDS Custom实例。 - **CUSTOMDEPLOYMENTSET**：RDS Custom部署集。 - **CUSTOMDISK**：RDS Custom云盘。 - **CUSTOMSNAPSHOT**：RDS Custom快照。 |
| All | boolean | 否 | 是否删除实例的全部标签。取值： * **true** * **false**  默认值：**false**。 >未传入**TagKey.N**时该参数有效。 |
| ResourceId | array | 是 | 实例ID列表。可以同时对N个实例解绑标签，N的取值范围：**1**~**50**。 |
| TagKey | array | 否 | 标签键列表。可以同时删除N个标签键，N的取值范围：**1**~**20**。不允许传入空字符串。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NumberExceed.Tags`：The number of parameter Tags is exceed, Valid : 20
- `NumberExceed.ResourceIds`：The number of ResourceIds parameter is exceed , Valid : 50
- `InvalidTagValue.Malformed`：The Tag.N.Value parameter is blank
- `MissingParameter`：The parameter - ResourceIds.N should not be null
- `InvalidTagKey.Malformed`：The Tag.N.Key parameter is blank
- `InvalidResourceId.NotFound`：ResourceId does not refer to an existing DB instance.
- `Order.ComboInstanceNotAllowOperate`：A package instance is not allowed to operate independently.
- `Price.PricingPlanResultNotFound`：Pricing plan price result not found.
- `Order.NoRealNameAuthentication`：You have not passed the real-name authentication and do not meet the purchase conditions. Please log in to the user center for real-name authentication.
- `InsufficientAvailableQuota`：Your account quota limit is less than 0, please recharge before trying to purchase.
