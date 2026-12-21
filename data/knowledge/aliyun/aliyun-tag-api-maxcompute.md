# MaxCompute（maxcompute）标签 API 文档

> 产品 code：`maxcompute` · 中文名：MaxCompute
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：按地域和资源类型查询 MaxCompute 资源的标签绑定关系。可按资源 ID 或标签筛选，并使用 NextToken 查询下一页。
- 请求方式：GET
- 版本：2022-01-04
- 文档：https://api.aliyun.com/document/maxcompute/2022-01-04/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所在地域的 ID。 |
| ResourceType | string | 是 | 资源类型。配额使用 Quota。 |
| ResourceId | array | 否 | 用于筛选的资源 ID 列表。 |
| Tag | array | 否 | 用于筛选的标签列表，每个标签包含键和值。 |
| NextToken | string | 否 | 查询下一页时传入上一次响应的 NextToken。 |

**返回字段**

- `RequestId`：本次调用的请求 ID，可用于查询请求日志和定位异常。
- `PageSize`：这次查询返回的分页大小。
- `NextToken`：用于读取下一页结果的分页游标。
- `TagResources`：标签绑定关系的集合。

## TagResources

- 作用：为指定地域的 MaxCompute 资源批量绑定标签。请求中提供资源类型、资源 ID 列表及标签键值。
- 请求方式：POST
- 版本：2022-01-04
- 文档：https://api.aliyun.com/document/maxcompute/2022-01-04/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 要绑定标签的资源及标签集合。 |

**返回字段**

- `RequestId`：本次调用的请求 ID，可用于查询请求日志和定位异常。
- `data`：接口在标签处理流程返回后给出的响应值。

## UntagResources

- 作用：从指定地域和类型的 MaxCompute 资源移除标签。可指定标签键，或者请求移除资源上的全部标签。
- 请求方式：DELETE
- 版本：2022-01-04
- 文档：https://api.aliyun.com/document/maxcompute/2022-01-04/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所在地域的 ID。 |
| ResourceId | array | 是 | 要处理的资源 ID 列表。 |
| ResourceType | string | 是 | 资源类型。配额使用 Quota。 |
| TagKey | array | 否 | 要移除的标签键列表。 |
| All | string | 否 | 是否移除资源上的全部标签。传入字符串 true 时请求移除全部标签。 |

**返回字段**

- `RequestId`：本次调用的请求 ID，可用于查询请求日志和定位异常。
- `data`：接口在标签处理流程返回后给出的响应值。
