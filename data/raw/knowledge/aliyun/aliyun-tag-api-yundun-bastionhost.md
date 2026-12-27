# 堡垒机（yundun-bastionhost）标签 API 文档

> 产品 code：`yundun-bastionhost` · 中文名：堡垒机
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：查询一个资源已经绑定的标签列表。
- 请求方式：POST,GET
- 版本：2019-12-09
- 文档：https://api.aliyun.com/document/yundun-bastionhost/2019-12-09/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 堡垒机实例的地域ID。 |
| ResourceType | string | 是 | 资源类型定义。  唯一取值为INSTANCE，表示堡垒机实例。 |
| PageSize | integer | 否 | 分页查询时，显示的每页数据的最大条数。 |
| PageNumber | integer | 否 | 分页查询时，显示当前页的页码。 |
| ResourceGroupId | string | 否 | 资源组ID。 |

**返回字段**

- `RequestId`：阿里云为该请求生成的唯一标识符。
- `PageNumber`：分页查询时，显示当前页的页码。
- `PageSize`：分页查询时，显示的每页数据的最大条数。
- `TotalCount`：标签的总数量。
- `TagKeys`：标签列表。

## ListTagResources

- 作用：查询一个或多个堡垒机实例已经绑定的标签列表。
- 请求方式：POST,GET
- 版本：2019-12-09
- 文档：https://api.aliyun.com/document/yundun-bastionhost/2019-12-09/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 堡垒机实例的地域ID。 |
| ResourceType | string | 是 | 资源类型定义。  唯一取值为INSTANCE，表示堡垒机实例。 |
| NextToken | string | 否 | 下一个查询开始的Token。 |
| ResourceId | array | 否 | 资源ID。 |
| Tag | array | 否 | 标签列表。 |
| ResourceGroupId | string | 否 | 资源组ID。 |

**返回字段**

- `NextToken`：下一个查询开始的Token。
- `RequestId`：阿里云为该请求生成的唯一标识符。
- `TagResources`：堡垒机实例及其绑定的标签列表。  包括实例ID、资源类型、标签键和标签值信息。

## TagResources

- 作用：为指定的堡垒机实例统一创建并绑定标签。
- 请求方式：POST,GET
- 版本：2019-12-09
- 文档：https://api.aliyun.com/document/yundun-bastionhost/2019-12-09/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 需要创建并绑定标签的堡垒机实例的地域ID。 > 地域ID和地域名称的对应关系，请参见[地域和可用区](~~40654~~)。 |
| ResourceType | string | 是 | 资源类型定义。  唯一取值为**INSTANCE** ，表示堡垒机实例。 |
| ResourceId | array | 是 | 堡垒机实例ID列表。  N的取值范围为1~20。 > 可通过调用[DescribeInstances](~~153281~~)接口获取堡垒机实例ID。 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `RequestId`：本次调用请求的ID，是由阿里云为该请求生成的唯一标识符，可用于排查和定位问题。

## UntagResources

- 作用：为指定堡垒机实例批量解绑并删除标签。
- 请求方式：POST,GET
- 版本：2019-12-09
- 文档：https://api.aliyun.com/document/yundun-bastionhost/2019-12-09/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 要查询堡垒机实例的地域ID。 > 地域ID和地域名称的对应关系，请参见[地域和可用区](~~40654~~)。 |
| ResourceType | string | 是 | 资源类型定义。  唯一取值为**INSTANCE**，表示堡垒机实例。 |
| All | boolean | 否 | 设置是否删除堡垒机实例上的全部标签。  - 设置TagKey.N时，All的值只能设置为**false**，删除某个标签。 - 未设置TagKey.N时，All设置为**true**，删除所有的标签。All设置为**false**，不删除标签。 |
| ResourceId | array | 是 | 实例ID。  N的取值范围：1~20。  > 可通过调用[DescribeInstances](~~153281~~)接口获取堡垒机实例ID。 |
| TagKey | array | 否 | 实例的标签键。  N的取值范围：1~20。 |

**返回字段**

- `RequestId`：本次调用请求的ID，是由阿里云为该请求生成的唯一标识符，可用于排查和定位问题。
