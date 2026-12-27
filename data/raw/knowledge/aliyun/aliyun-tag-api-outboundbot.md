# 智能外呼机器人（outboundbot）标签 API 文档

> 产品 code：`outboundbot` · 中文名：智能外呼机器人
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询资源标签关系。
- 请求方式：POST,GET
- 版本：2019-12-26
- 文档：https://api.aliyun.com/document/outboundbot/2019-12-26/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 已废弃 |
| ResourceType | string | 是 | 资源类型 |
| NextToken | string | 否 | 下一个查询开始Token |
| ResourceId | array | 否 | 资源ID列表，n 的取值范围为 [1, 50] |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `HttpStatusCode`：HTTP状态码
- `NextToken`：下一个查询开始Token
- `RequestId`：请求ID
- `Success`：是否成功
- `Code`：接口状态码
- `Message`：接口提示信息
- `TagResources`：资源列表

## TagResources

- 作用：给实例资源打标签。
- 说明：**
- 请求方式：POST,GET
- 版本：2019-12-26
- 文档：https://api.aliyun.com/document/outboundbot/2019-12-26/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 已废弃 |
| ResourceType | string | 是 | 资源类型 |
| ResourceId | array | 是 | 资源ID列表，n 的取值范围为 [1, 50] |
| Tag | array | 是 | 标签列表。 当key和value与已存标签不同时，会新建标签。 > 可通过ListResourceTags接口获取到实例标签列表。 |

**返回字段**

- `HttpStatusCode`：HTTP状态码
- `Code`：接口状态码
- `Message`：接口提示信息
- `RequestId`：请求ID
- `Success`：是否成功

## UntagResources

- 作用：删除资源标签。
- 请求方式：POST,GET
- 版本：2019-12-26
- 文档：https://api.aliyun.com/document/outboundbot/2019-12-26/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| ResourceType | string | 是 | 资源类型，默认为INSTANCE |
| All | boolean | 否 | 是否全部删除，只针对TagKey.N为空时有效。取值范围：  - true  - false  默认是 false |
| ResourceId | array | 是 | 资源ID列表，默认为实例ID列表，n 的取值范围为 1, 50 |
| TagKey | array | 否 | 标签键列表，n 的取值范围为 1, 20。 |

**返回字段**

- `HttpStatusCode`：HTTP状态码
- `Code`：接口状态码
- `Message`：接口提示信息
- `RequestId`：请求ID
- `Success`：是否成功
