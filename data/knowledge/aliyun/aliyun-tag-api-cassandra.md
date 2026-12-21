# 云数据库 Cassandra（cassandra）标签 API 文档

> 产品 code：`cassandra` · 中文名：云数据库 Cassandra
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：通过ResourceId或者Tag（Key查询、key和value同时查询）获取标签列表。
- 请求方式：POST,GET
- 版本：2019-01-01
- 文档：https://api.aliyun.com/document/cassandra/2019-01-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域Id。 |
| NextToken | string | 否 | 如果数据过多，会返回NextToken，用于查询下一页。 |
| ResourceId | array | 否 | 第N个资源Id，此处是为集群Id。可同时查询多个资源，可以传参数名为ResourceId.2、ResourceId.3等等。N为正整数。 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `NextToken`：下一页开始的Token，NextToken为空说明没有下一页。
- `RequestId`：请求Id。
- `TagResources`：

## TagResources

- 作用：调用TagResources接口为实例增加Tag标签。
- 说明：****
- 请求方式：POST,GET
- 版本：2019-01-01
- 文档：https://api.aliyun.com/document/cassandra/2019-01-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceId | array | 是 | 第N个资源ID，此处是为集群ID。如果有多个，可以传参数名为ResourceId.2、ResourceId.3等等，会给所有资源ID加上Tag里的标签。N为正整数。 |
| Tag | array | 是 | 标签列表。 |

**返回字段**

- `RequestId`：请求ID。

## UnTagResources

- 作用：调用UnTagResources接口删除资源标签。对照TagResources创建接口。
- 请求方式：POST,GET
- 版本：2019-01-01
- 文档：https://api.aliyun.com/document/cassandra/2019-01-01/UnTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域id。 |
| All | boolean | 否 | 是否删除全部标签。如果传入了TagKey，则只按TagKey删除。为true/false，为true时切未传入TagKey时删除全部标签。 |
| ResourceId | array | 是 | 要删除的第N个资源Id，此处是为集群Id。如果有多个，可以传参数名为ResourceId.2、ResourceId.3等等。N为正整数。 |
| TagKey | array | 否 | 第N个要删除的标签的键，可传多个，TagKey.2、TagKey.3等待。N为正整数。 |

**返回字段**

- `RequestId`：请求id。
