# 云数据库 PolarDB（polardb）标签 API 文档

> 产品 code：`polardb` · 中文名：云数据库 PolarDB
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询一个或多个PolarDB集群已绑定的标签列表，或者查询一个或多个标签绑定的PolarDB集群列表。
- 请求方式：POST,GET
- 版本：2017-08-01
- 文档：https://api.aliyun.com/document/polardb/2017-08-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，您可以通过接口[DescribeRegions](~~98041~~)查看可用的地域ID。 |
| ResourceType | string | 是 | 资源类型定义，取值固定为**cluster**。 |
| NextToken | string | 否 | 用来返回更多结果。第一次查询不需要提供这个参数，如果第一次查询没有返回全部结果，则可在后续查询中传入前一次返回的token继续查询。 |
| ResourceId | array | 否 | 目标集群ID。若您需要查询多个集群的标签情况，请单击**添加**来添加目标集群ID。  > * `ResourceId.N`参数和`Tag.N.Key`参数至少传入一个。 > * 若选择传入`ResourceId.N`参数，则每次最多添加50个集群ID。 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `NextToken`：用来返回更多结果。如果一次查询没有返回全部结果，则会返回该参数。您可以在后续查询中传入前一次返回的token继续查询。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `NumberExceed.Tags`：The Tags parameter`s number is exceed.
- `MissParameter.TagOrResourceId`：The parameter Tag.n or ResourceId.n is needed.
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed.
- `InvalidDBClusterId.NotFound`：The DBInstanceId provided does not exist in our records.

## TagResources

- 作用：对实例进行打标操作。
- 请求方式：POST,GET
- 版本：2017-08-01
- 文档：https://api.aliyun.com/document/polardb/2017-08-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceType | string | 是 | 资源类型，取值固定为**cluster**。 |
| ResourceId | array | 是 | 目标集群ID。 |
| Tag | array | 是 | 标签列表。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NumberExceed.Tags`：The number of tags is exceed , Valid : 20
- `InvalidTagKey.Malformed`：The specified parameter TagKey.n is not valid.
- `Duplicate.TagKey`：The specified parameter Tag.n.Key is duplicated.
- `InvalidTagValue.Malformed`：The specified parameter Tag.n.Value is not valid.
- `InvalidParameter.ResourceId`：The specified parameter ResourceId.n is not valid.
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed.
- `InvalidDBClusterId.NotFound`：The DBInstanceId provided does not exist in our records.

## UntagResources

- 作用：将标签从PolarDB集群上解绑。
- 请求方式：POST,GET
- 版本：2017-08-01
- 文档：https://api.aliyun.com/document/polardb/2017-08-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。  > 可通过接口[DescribeRegions](~~98041~~)查看可用的地域。 |
| ResourceType | string | 是 | 资源类型，取值固定为**cluster**。 |
| All | boolean | 否 | 是否解绑全部标签，取值为**true**或**false**，默认值为**false**。 > 仅当`TagKey.n`取值为空时该参数生效。 |
| ResourceId | array | 是 | 目标集群ID。 |
| TagKey | array | 否 | 标签键。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NumberExceed.Tags`：The Tags parameter`s number is exceed.
- `InvalidTagKey.Malformed`：The specified parameter TagKey.n is not valid.
- `InvalidParameter.TagKeysOrAll`：The specified parameter TagKeys or All is not valid.
- `InvalidDBClusterId.NotFound`：The DBInstanceId provided does not exist in our records.
