# AnalyticDB PostgreSQL（gpdb）标签 API 文档

> 产品 code：`gpdb` · 中文名：AnalyticDB PostgreSQL
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTags

- 作用：查询AnalyticDB PostgreSQL版实例的标签列表。
- 请求方式：POST,GET
- 版本：2016-05-03
- 文档：https://api.aliyun.com/document/gpdb/2016-05-03/DescribeTags

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceGroupId | string | 否 | 该参数已废弃，无需传入该参数。 |
| RegionId | string | 是 | 地域ID。  > 您可以调用[DescribeRegions](~~86912~~)接口查看可用的地域ID。 |
| ResourceType | string | 是 | 资源类型。取值为：**instance**。 |

**返回字段**

- `RequestId`：请求ID。
- `Tags`：标签列表。

## ListTagResources

- 作用：列出所有标签资源。
- 请求方式：POST,GET
- 版本：2016-05-03
- 文档：https://api.aliyun.com/document/gpdb/2016-05-03/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。您可以调用[DescribeRegions](~~86912~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型，取值固定为instance。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| ResourceId | array | 否 | 实例ID。 > 参数ResourceId与Tag需要至少填写一项。 |
| Tag | array | 否 | 标签列表。 > 参数ResourceId与Tag需要至少填写一项。 |

**返回字段**

- `NextToken`：下一个查询开始Token。
- `RequestId`：请求ID。
- `TagResources`：

## TagResources

- 作用：创建并绑定标签。
- 请求方式：POST,GET
- 版本：2016-05-03
- 文档：https://api.aliyun.com/document/gpdb/2016-05-03/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。  > 您可以调用[DescribeRegions](~~86912~~)接口查看可用的地域ID。 |
| ResourceType | string | 是 | 资源类型。取值固定为`instance`。 |
| ResourceId | array | 是 | 第N个实例。N的取值范围：1~50。 |
| Tag | array | 是 | 第N个标签。N的取值范围：1~20。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NumberExceed.Tags`：The Tags parameter number is exceed , Valid : 20

## UntagResources

- 作用：为指定的AnalyticDB PostgreSQL实例列表统一解绑标签。解绑后，如果该标签没有绑定其他任何实例，会被自动删除。
- 请求方式：POST,GET
- 版本：2016-05-03
- 文档：https://api.aliyun.com/document/gpdb/2016-05-03/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，您可通过接口[DescribeRegions](~~86912~~)查看可用的地域ID。 |
| ResourceType | string | 是 | 资源类型。取值范围： - `instance`：预留模式实例。 - `ALIYUN::GPDB::INSTANCE`：弹性模式实例。 |
| All | boolean | 否 | 是否解绑实例上全部的标签。当请求中未设置TagKey.N时，该参数才有效。取值范围：  - true - false  默认值：false |
| ResourceId | array | 是 | 实例ID。N的取值范围：1~50 |
| TagKey | array | 否 | 资源的标签键。N的取值范围：1~20 |

**返回字段**

- `RequestId`：请求ID。
