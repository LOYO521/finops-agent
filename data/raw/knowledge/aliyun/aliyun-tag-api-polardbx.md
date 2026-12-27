# PolarDB-X（polardbx）标签 API 文档

> 产品 code：`polardbx` · 中文名：PolarDB-X
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTags

- 作用：获取标签信息。
- 请求方式：POST
- 版本：2020-02-02
- 文档：https://api.aliyun.com/document/polardbx/2020-02-02/DescribeTags

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| DBInstanceName | string | 否 | 实例名称 |
| TagKey | string | 否 | 标签Key |

**返回字段**

- `RequestId`：Id of the request
- `TagInfos`：标签信息列表

## ListTagResources

- 作用：标签列表获取。
- 请求方式：POST,GET
- 版本：2020-02-02
- 文档：https://api.aliyun.com/document/polardbx/2020-02-02/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| NextToken | string | 否 | 下一个查询开始Token |
| ResourceType | string | 是 | 资源类型，必须填写：PolarDBXInstance |
| ResourceId | array | 否 | 资源ID,最多 50个子项 |
| Tag | array | 否 | 标签列表，最多包含20个子项 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个
- `RequestId`：请求Id
- `TagResources`：

## TagResources

- 作用：调用TagResources接口为资源打标签。
- 请求方式：POST,GET
- 版本：2020-02-02
- 文档：https://api.aliyun.com/document/polardbx/2020-02-02/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| ResourceType | string | 是 | 资源类型,必须为：PolarDBXInstance |
| ResourceId | array | 是 | 资源ID,最多 50个子项 |
| Tag | array | 是 | 标签列表，最多包含20个子项 |

**返回字段**

- `RequestId`：requestId

## UntagResources

- 作用：资源删除标签。
- 请求方式：POST,GET
- 版本：2020-02-02
- 文档：https://api.aliyun.com/document/polardbx/2020-02-02/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| ResourceType | string | 是 | 资源类型,必须为：PolarDBXInstance |
| All | boolean | 否 | 是否全部删除，只针对TagKey.N为空时有效。 取值范围： true  false True False  默认是 false |
| ResourceId | array | 是 | 资源ID，最多50个子项 |
| TagKey | array | 否 | 标签键，最多20个子项 |

**返回字段**

- `RequestId`：RequestId
