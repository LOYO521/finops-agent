# 云原生 API 网关（apig）标签 API 文档

> 产品 code：`apig` · 中文名：云原生 API 网关
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：获取资源标签列表。
- 请求方式：GET
- 版本：2024-03-27
- 文档：https://api.aliyun.com/document/apig/2024-03-27/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 否 | 资源类型注意：虽然文档标注默认值为 Gateway，但实际调用时必须显式传入此参数，否则 API 返回 InvalidParameter.UnsupportedTagResourceType(400)。当前允许值：Gateway。 |
| ResourceId | array | 否 | 资源ID,最多 50个子项，ResourceId 与 Tag 至少须提供其一，两者均为空时 API 返回 InvalidParameter.BothEmpty(400)。 |
| Tag | array | 否 | 对应新增标签列表，最多包含20个子项,ResourceId 与 Tag 至少须提供其一，两者均为空时 API 返回 InvalidParameter.BothEmpty(400)。 |
| NextToken | string | 否 | 下一个查询开始Token |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个
- `RequestId`：请求ID
- `TagResources`：资源列表

## TagResources

- 作用：打标签接口。
- 请求方式：POST
- 版本：2024-03-27
- 文档：https://api.aliyun.com/document/apig/2024-03-27/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 请求Body。 |

**返回字段**

- `requestId`：Id of the request

## UntagResources

- 作用：去除资源标签。
- 请求方式：DELETE
- 版本：2024-03-27
- 文档：https://api.aliyun.com/document/apig/2024-03-27/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 否 | 资源类型 |
| ResourceId | array | 否 | 资源ID,最多 50个子项 |
| TagKey | array | 否 | 对应标签键列表，最多包含20个子项 |
| All | boolean | 否 | 是否全部删除，只针对tags为空时有效。取值范围： true  false True False   默认是 false |

**返回字段**

- `requestId`：Id of the request
