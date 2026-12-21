# 块存储 EBS（ebs）标签 API 文档

> 产品 code：`ebs` · 中文名：块存储 EBS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询一个或多个EBS资源已经绑定的标签信息，或查询指定的非默认资源组内的资源ID及标签信息。
- 说明：## 接口说明  请求中至少指定以下任一参数，以确定查询对象。  - `ResourceId.N` - `Tag.N`（`Tag.N.Key`与`Tag.N.Value`）   同时指定`Tag.N`和`ResourceId.N`参数时，返回结果中仅包含同时满足这两个条件的EBS资源。
- 请求方式：GET,POST
- 版本：2021-07-30
- 文档：https://api.aliyun.com/document/ebs/2021-07-30/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 否 | 资源ID，最多包含50个子项。  **ResourceId.N与Tag.N至少指定一个**，二者都不指定时请求会因缺少查询条件而失败，返回参数缺失错误（MissingParameter.ResourceIdsOrTags）。同时指定Tag.N和ResourceId.N时，返回结果中仅包含同时满足这两个条件的EBS资源。 |
| Tag | array | 否 | 标签列表，最多包含20个子项。  **Tag.N与ResourceId.N至少指定一个**，二者都不指定时请求会因缺少查询条件而失败，返回参数缺失错误（MissingParameter.ResourceIdsOrTags）。同时指定Tag.N和ResourceId.N时，返回结果中仅包含同时满足这两个条件的EBS资源。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| RegionId | string | 是 | 资源所属的地域ID。您可以调用[DescribeRegions](~~25609~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型定义。取值范围：  - dedicatedblockstoragecluster：专属块存储集群。 - diskreplicapair：异步复制关系。 - diskreplicagroup：一致性复制组。 |
| ClientToken | string | 否 | 保证请求幂等性。从您的客户端生成一个参数值，确保不同请求间该参数值唯一。**ClientToken**只支持ASCII字符，且不能超过64个字符。更多详情，请参见[如何保证幂等性](~~25693~~)。 |

**返回字段**

- `NextToken`：下一个查询开始Token。
- `TagResources`：由资源及其标签组成的集合，包含了资源ID、资源类型和标签键值等信息。
- `RequestId`：请求ID。

**错误码**

- `InvalidParameter`：The parameter %s is invalid.
- `InvalidParameter.Conflict`：The specified parameter %s and %s are not blank at the same time.
- `InvalidParameter.Format`：Specified parameter format is not valid.
- `MissingParameter`：The input parameter %s that is mandatory for processing this request is not supplied.
- `Duplicate.TagKey`：The Tag.N.Key contain duplicate key.
- `NumberExceed.ResourceIds`：The ResourceIds parameter number is exceed , Valid : 50
- `NumberExceed.Tags`：NumberExceed.Tags
- `OperationDenied.QuotaExceed`：The quota of tags on resource is beyond permitted range.
- `IdempotentParameterMismatch`：The specified parameter has changed while using an already used clientToken.
- `Forbidden`：User is not authorized to operate.

## TagResources

- 作用：为指定的EBS资源统一绑定标签。
- 说明：## 接口说明  绑定标签前，阿里云会校验资源已有标签数量。超过限制值后返回报错信息。更多详情，请参见[使用限制](~~25412~~)。
- 请求方式：GET,POST
- 版本：2021-07-30
- 文档：https://api.aliyun.com/document/ebs/2021-07-30/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源ID，最多包含50个子项。 |
| Tag | array | 是 | 标签列表，最多包含20个子项。 |
| RegionId | string | 是 | 资源所属的地域ID。您可以调用[DescribeRegions](~~25609~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型定义。取值范围：  - dedicatedblockstoragecluster：专属块存储集群。 - diskreplicapair：异步复制关系。 - diskreplicagroup：一致性复制组。 |
| ClientToken | string | 否 | 保证请求幂等性。从您的客户端生成一个参数值，确保不同请求间该参数值唯一。**ClientToken**只支持ASCII字符，且不能超过64个字符。更多详情，请参见[如何保证幂等性](~~25693~~)。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidParameter`：The parameter %s is invalid.
- `InvalidParameter.Conflict`：The specified parameter %s and %s are not blank at the same time.
- `InvalidParameter.Format`：Specified parameter format is not valid.
- `MissingParameter`：The input parameter %s that is mandatory for processing this request is not supplied.
- `Duplicate.TagKey`：The Tag.N.Key contain duplicate key.
- `NumberExceed.ResourceIds`：The ResourceIds parameter number is exceed , Valid : 50
- `NumberExceed.Tags`：NumberExceed.Tags
- `Forbidden`：User is not authorized to operate.
- `Forbidden.Action`：User is not authorized to operate this action.
- `InvalidAccountStatus.NotEnoughBalance`：Your account does not have enough balance.

## UntagResources

- 作用：为指定的EBS资源统一解绑标签。
- 说明：## 接口说明  - 每次解绑的标签数量不能超过20个。  - 任一标签在解绑后，如果没有绑定任何实例，则该标签会被删除。
- 请求方式：GET,POST
- 版本：2021-07-30
- 文档：https://api.aliyun.com/document/ebs/2021-07-30/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源ID，最多包含50个子项。 |
| TagKey | array | 否 | 标签键。最多包含20个子项。 |
| All | boolean | 否 | 是否解绑资源上全部的标签。当请求中未设置TagKey.N时，该参数才有效。取值范围： - true。 - false。  默认值：false。 |
| RegionId | string | 是 | 资源所属的地域ID。您可以调用[DescribeRegions](~~25609~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型定义。取值范围：  - dedicatedblockstoragecluster：专属块存储集群。 - diskreplicapair：异步复制关系。 - diskreplicagroup：一致性复制组。 |
| ClientToken | string | 否 | 保证请求幂等性。从您的客户端生成一个参数值，确保不同请求间该参数值唯一。**ClientToken**只支持ASCII字符，且不能超过64个字符。更多详情，请参见[如何保证幂等性](~~25693~~)。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidParameter`：The parameter %s is invalid.
- `InvalidParameter.Conflict`：The specified parameter %s and %s are not blank at the same time.
- `InvalidParameter.Format`：Specified parameter format is not valid.
- `MissingParameter`：The input parameter %s that is mandatory for processing this request is not supplied.
- `Duplicate.TagKey`：The Tag.N.Key contain duplicate key.
- `NumberExceed.ResourceIds`：The ResourceIds parameter number is exceed , Valid : 50
- `NumberExceed.Tags`：NumberExceed.Tags
- `OperationDenied.QuotaExceed`：The quota of tags on resource is beyond permitted range.
- `Forbidden`：User is not authorized to operate.
- `Forbidden.Action`：User is not authorized to operate this action.
