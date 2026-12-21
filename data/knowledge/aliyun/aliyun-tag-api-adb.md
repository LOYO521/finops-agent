# AnalyticDB MySQL（adb）标签 API 文档

> 产品 code：`adb` · 中文名：AnalyticDB MySQL
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources查询一个或多个AnalyticDB MySQL集群已绑定的标签列表，或者查询一个或多个标签绑定的AnalyticDB MySQL集群列表。
- 请求方式：POST,GET
- 版本：2021-12-01
- 文档：https://api.aliyun.com/document/adb/2021-12-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，您可通过接口[DescribeRegions](~~143074~~)查看可用的地域ID。 |
| ResourceType | string | 是 | 资源类型定义。唯一取值：**dbclusterlakeversion**。 |
| NextToken | string | 否 | 用来返回更多结果。第一次查询不需要提供这个参数，如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的 Token 继续查询。 |
| ResourceId | array | 否 | 集群ID。支持同时传入多个集群ID，N的取值范围为：1~50。 > ResourceId.N参数和Tag.N.Key参数至少传入一个。 |
| Tag | array | 否 | 标签。 |

**返回字段**

- `NextToken`：用来返回更多结果。如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的 token 继续查询。
- `RequestId`：请求ID。
- `TagResources`：

## TagResources

- 作用：为AnalyticDB MySQL集群绑定标签。
- 请求方式：POST,GET
- 版本：2019-03-15
- 文档：https://api.aliyun.com/document/adb/2019-03-15/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，您可通过接口[DescribeRegions](~~143074~~)查看可用的地域ID。 |
| ResourceType | string | 是 | 集群类型，取值：**ALIYUN::ADB::CLUSTER**。 |
| ResourceId | array | 是 | 绑定标签的集群ID。若需要为多个集群同时添加标签，请单击**添加**并输入集群ID。  > - 一次最多为50个集群同时绑定标签。 > - 您可以调用[DescribeDBClusters](~~129857~~)接口查看目标地域下所有AnalyticDB MySQL集群的详情，包括集群ID。 |
| Tag | array | 是 | 标签列表信息。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：解绑后，如果该标签没有绑定其他任何实例。
- 请求方式：POST,GET
- 版本：2019-03-15
- 文档：https://api.aliyun.com/document/adb/2019-03-15/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 > 您可以调用[DescribeRegions](~~143074~~)接口查看AnalyticDB MySQL版支持的地域和可用区信息，包括地域ID。 |
| ResourceType | string | 是 | 资源类型，取值固定为**ALIYUN::ADB::CLUSTER**。 |
| All | boolean | 否 | 是否解绑实例上的所有标签，默认值为false，取值：  - **true**：解绑实例上的所有标签。 - **false**：不解绑实例上的所有标签。  > 如果同时传入TagKey和本参数，本参数不生效。 |
| ResourceId | array | 是 | 集群ID，N的取值范围：1~50。 |
| TagKey | array | 否 | 资源的标签键，N的取值范围：1~20。 |

**返回字段**

- `RequestId`：请求ID。
