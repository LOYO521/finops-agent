# PAI Studio（paistudio）标签 API 文档

> 产品 code：`paistudio` · 中文名：PAI Studio
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查标签接口。
- 说明：请求中至少指定以下任一参数，以确定查询对象。  - ResourceId.N - Tag.N（Tag.N.Key与Tag.N.Value）  同时指定下列参数时，返回结果中仅包含同时满足这两个条件的资源。 - Tag.N和ResourceId.N
- 请求方式：GET
- 版本：2022-01-12
- 文档：https://api.aliyun.com/document/paistudio/2022-01-12/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| ResourceType | string | 是 | 资源类型 |
| ResourceId | array | 否 | 资源ID,最多 50个子项 |
| Tag | array | 否 | 对应新增标签列表，最多包含20个子项 |
| NextToken | string | 否 | 下一个查询开始Token |

**返回字段**

- `RequestId`：请求id
- `NextToken`：下一个查询开始Token
- `TagResources`：资源列表

## TagResources

- 作用：打标签接口。
- 说明：绑定标签前，阿里云会校验资源已有标签数量。超过限制值后返回报错信息。
- 请求方式：POST
- 版本：2022-01-12
- 文档：https://api.aliyun.com/document/paistudio/2022-01-12/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 请求body。 |

**返回字段**

- `RequestId`：请求id

## UntagResources

- 作用：为指定的资源列表统一解绑标签。解绑后，如果该标签没有绑定其他任何资源，会被自动删除。
- 请求方式：DELETE
- 版本：2022-01-12
- 文档：https://api.aliyun.com/document/paistudio/2022-01-12/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| ResourceType | string | 是 | 资源类型 |
| ResourceId | array | 是 | 资源ID,最多 50个子项 |
| TagKey | array | 否 | 对应标签键列表，最多包含20个子项 |
| All | boolean | 否 | 是否解绑实例上的所有标签，取值：  - **true**：解绑实例上的所有标签。 - **false**：不解绑实例上的所有标签。  > - 默认值为false。 - 如果同时传入TagKey和本参数，本参数不生效。 |

**返回字段**

- `RequestId`：公共参数，每个请求的ID都是唯一的，可用于排查和定位问题。
