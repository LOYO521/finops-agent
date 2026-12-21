# 表格存储 Tablestore（tablestore）标签 API 文档

> 产品 code：`tablestore` · 中文名：表格存储 Tablestore
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：获取标签资源列表。
- 请求方式：GET
- 版本：2020-12-09
- 文档：https://api.aliyun.com/document/tablestore/2020-12-09/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| MaxResults | integer | 否 | 返回标签资源的最大个数，取值范围为0~200。不设置此参数或者设置为0时，则默认值为100。 |
| ResourceType | string | 否 | 资源类型。  instance：实例。 |
| ResourceIds | array | 否 | 资源ID列表（即实例名称列表）。 |
| Tags | array | 否 | 标签列表。 |
| NextToken | string | 否 | 查询凭证（Token），取值为上一次API调用返回的NextToken参数值。从NextToken开始按字典序返回资源标签列表。第一次调用此接口时，设置为空。 |

**返回字段**

- `requestId`：请求ID，可用于排查和定位问题。
- `NextToken`：当预期返回的标签资源总数大于设置的MaxResults时，将作为查询后续页的凭证。只有当资源标签未全部返回时，此参数才有值。
- `MaxResults`：本次请求返回标签资源的最大个数。
- `TagResources`：标签列表。

## TagResources

- 作用：为实例创建并绑定标签。
- 请求方式：POST
- 版本：2020-12-09
- 文档：https://api.aliyun.com/document/tablestore/2020-12-09/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 请求体参数。 |

**返回字段**

- `RequestId`：请求ID，可用于排查和定位问题。

## UntagResources

- 作用：解绑资源标签。
- 说明：解绑资源标签可以简化资源管理、提高系统性能优化、降低安全风险。解绑标签后，如果该标签没有绑定其他任何资源，则会被自动删除。
- 请求方式：POST
- 版本：2020-12-09
- 文档：https://api.aliyun.com/document/tablestore/2020-12-09/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 请求体参数。 |

**返回字段**

- `requestId`：请求ID，可用于排查和定位问题。
