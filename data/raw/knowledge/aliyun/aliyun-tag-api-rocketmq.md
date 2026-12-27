# 消息队列 RocketMQ（rocketmq）标签 API 文档

> 产品 code：`rocketmq` · 中文名：消息队列 RocketMQ
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询可见的资源标签关系。
- 请求方式：GET
- 版本：2022-08-01
- 文档：https://api.aliyun.com/document/rocketmq/2022-08-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| regionId | string | 是 | 地域ID。 |
| resourceType | string | 是 | 资源类型。 |
| resourceId | string | 否 | 资源ID列表，JSON格式。 |
| tag | string | 否 | 标签列表，JSON格式。 |
| nextToken | string | 否 | 下一个查询开始的位置。 |
| resourceGroupId | string | 否 | 资源组ID。 |

**返回字段**

- `requestId`：请求ID
- `success`：是否成功
- `data`：返回结果
- `code`：错误码
- `message`：错误信息
- `httpStatusCode`：HTTP状态码
- `dynamicCode`：动态错误码
- `dynamicMessage`：动态错误信息

## TagResources

- 作用：用户创建标签资源关系。
- 请求方式：POST
- 版本：2022-08-01
- 文档：https://api.aliyun.com/document/rocketmq/2022-08-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| regionId | string | 是 | 地域ID。 |
| resourceType | string | 是 | 资源类型。 |
| resourceId | string | 是 | 资源ID列表，JSON格式。 |
| tag | string | 是 | 标签列表，JSON格式。 |

**返回字段**

- `requestId`：请求ID
- `success`：是否成功
- `data`：返回结果
- `code`：错误码
- `message`：错误信息
- `httpStatusCode`：HTTP状态码
- `dynamicCode`：动态错误码
- `dynamicMessage`：动态错误信息

## UntagResources

- 作用：用户删除标签资源关系。
- 请求方式：DELETE
- 版本：2022-08-01
- 文档：https://api.aliyun.com/document/rocketmq/2022-08-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| regionId | string | 是 | 地域ID。 |
| resourceType | string | 是 | 资源类型。 |
| resourceId | string | 是 | 资源ID列表，JSON格式。 |
| tagKey | string | 否 | 标签键列表，JSON格式。 |
| all | boolean | 否 | 是否删除所有标签。 |

**返回字段**

- `requestId`：请求ID
- `success`：是否成功
- `data`：返回结果
- `code`：错误码
- `message`：错误信息
- `httpStatusCode`：HTTP状态码
- `dynamicCode`：动态错误码
- `dynamicMessage`：动态错误信息
