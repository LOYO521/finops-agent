# 边缘节点服务 ENS（ens）标签 API 文档

> 产品 code：`ens` · 中文名：边缘节点服务 ENS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询一个或多个ENS资源（目前只支持实例资源）已经绑定的标签列表。
- 请求方式：POST,GET
- 版本：2017-11-10
- 文档：https://api.aliyun.com/document/ens/2017-11-10/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型定义。取值：instance（实例） |
| ResourceId | array | 否 | 资源ID，n 的取值范围为 [1, 50]  ResourceId 与 Tag 至少须指定一个，否则服务返回 MissingParameter.ResourceIdsOrTags。 |
| NextToken | string | 否 | 下一个查询开始的Token。 |
| Tag | array | 否 | 标签列表。  ResourceId 与 Tag 至少须指定一个，否则服务返回 MissingParameter.ResourceIdsOrTags。 |

**返回字段**

- `RequestId`：唯一请求ID。
- `TagResources`：标签资源集合
- `NextToken`：下一个查询开始的Token。

**错误码**

- `CallInterface`：Call Interface Happen Error.
- `NoPermission`：Permission denied.
- `InvalidParameter.%s`：The specified field %s invalid. Please check it again.
- `NoPermission	`：The operator is not permission for this operate

## TagResources

- 作用：调用TagResources为指定的ENS资源列表统一创建并绑定标签。
- 说明：绑定标签前，阿里云会校验资源已有标签数量。超过限制值后返回报错信息。当前只支持实例（虚机/祼机等）资源。
- 请求方式：POST,GET
- 版本：2017-11-10
- 文档：https://api.aliyun.com/document/ens/2017-11-10/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| Tag | array | 是 | 实例所绑定的标签 |
| ResourceId | array | 是 | 资源ID列表。一次调用最多支持添加50个资源ID。 |
| ResourceType | string | 是 | 资源类型。取值：instance（实例）。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidResourceId.NotFound`：The specified ResourceIds are not found in our records.
- `ens.interface.error`：Failed to call API.
- `NoPermission`：Permission denied.
- `InvalidParameter.%s`：The specified field %s invalid. Please check it again.
- `NoPermission`：The operator is not permission for this operate

## UntagResources

- 作用：资源去除用户标签
- 请求方式：POST,GET
- 版本：2017-11-10
- 文档：https://api.aliyun.com/document/ens/2017-11-10/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型 |
| ResourceId | array | 是 | 资源ID列表，最多50个子项 |
| TagKey | array | 否 | 标签键，n 的取值范围为 1, 20。 |
| All | boolean | 否 | 是否解绑资源上全部的标签。当请求中未设置 TagKey.N 时，该参数才有效。取值范围：  - **true**：解绑所有标签。  - **false**（默认值）：不解绑所有标签。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `SystemError`：A system error occurred while processing your request
- `NoPermission`：Permission denied.
- `InvalidParameter.%s`：The specified field %s invalid. Please check it again.
- `NoPermission`：The operator is not permission for this operate
