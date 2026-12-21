# 云数据库 ClickHouse（clickhouse）标签 API 文档

> 产品 code：`clickhouse` · 中文名：云数据库 ClickHouse
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询云数据库ClickHouse集群已绑定的标签列表。
- 请求方式：POST,GET
- 版本：2019-11-11
- 文档：https://api.aliyun.com/document/clickhouse/2019-11-11/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 >您可以通过调用[DescribeRegions](~~170875~~)接口查询地域ID。 |
| ResourceType | string | 是 | 资源类型。取值为**DBCLUSTER**。 |
| NextToken | string | 否 | 用来返回更多结果。第一次查询不需要提供这个参数，如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的NextToken继续查询。 |
| ResourceId | array | 否 | 资源ID。 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `RequestId`：请求ID。
- `NextToken`：用来返回更多结果。如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的NextToken继续查询。
- `TagResources`：查询到的集群和标签的信息。

## TagResources

- 作用：为云数据库ClickHouse集群创建并绑定标签。
- 请求方式：POST,GET
- 版本：2019-11-11
- 文档：https://api.aliyun.com/document/clickhouse/2019-11-11/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 >您可以通过调用[DescribeRegions](~~170875~~)接口查询地域ID。 |
| ResourceId | array | 是 | 资源ID。 |
| ResourceType | string | 是 | 资源类型。唯一取值为**DBCLUSTER**。 |
| Tag | array | 是 | 标签列表。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：解绑云数据库ClickHouse集群的标签。
- 请求方式：POST,GET
- 版本：2019-11-11
- 文档：https://api.aliyun.com/document/clickhouse/2019-11-11/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 >您可以通过调用[DescribeRegions](~~170875~~)接口查询地域ID。 |
| ResourceId | array | 是 | 资源ID。 |
| ResourceType | string | 是 | 资源类型。取值为**DBCLUSTER**。 |
| All | boolean | 否 | 是否删除集群的全部标签。取值说明：   - **true**  - **false**（默认值）  >当参数**TagKey.N**为空时，该参数有效。 |
| TagKey | array | 否 | 标签键。 |

**返回字段**

- `RequestId`：请求ID。
