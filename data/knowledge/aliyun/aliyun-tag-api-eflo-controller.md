# E-Link（eflo-controller）标签 API 文档

> 产品 code：`eflo-controller` · 中文名：E-Link
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询资源标签。
- 请求方式：POST,GET
- 版本：2022-12-15
- 文档：https://api.aliyun.com/document/eflo-controller/2022-12-15/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。 |
| ResourceId | array | 否 | 资源ID列表。 |
| RegionId | string | 是 | 地域ID。 |
| Tag | array | 否 | 标签列表。 |
| NextToken | string | 否 | 查询凭证（Token），取值为上一次API调用返回的NextToken参数值。 |

**返回字段**

- `RequestId`：请求ID。
- `TagResources`：
- `NextToken`：下一页的NextToken，请求下一页时带上此返回值。

**错误码**

- `SystemError`：A system error occurred while processing your request
- `NoPermission	`：The operator is not permission for this operate

## TagResources

- 作用：资源打用户标签。
- 请求方式：POST,GET
- 版本：2022-12-15
- 文档：https://api.aliyun.com/document/eflo-controller/2022-12-15/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。 |
| ResourceId | array | 是 | 资源ID列表。 |
| RegionId | string | 是 | 地域ID。 |
| Tag | array | 是 | 标签。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `SystemError`：A system error occurred while processing your request
- `NoPermission`：The operator is not permission for this operate

## UntagResources

- 作用：删除资源自定义标签。
- 请求方式：POST,GET
- 版本：2022-12-15
- 文档：https://api.aliyun.com/document/eflo-controller/2022-12-15/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型 |
| ResourceId | array | 是 | 资源id列表 |
| RegionId | string | 是 | 地域Id |
| TagKey | array | 否 | 标签键列表 |
| All | boolean | 否 | 是否全部删除，只针对TagKey.N为空时有效。取值范围：  - True，全部删除 - False，不全部删除  默认是 False |

**返回字段**

- `RequestId`：请求id

**错误码**

- `SystemError`：A system error occurred while processing your request
- `NoPermission`：The operator is not permission for this operate
