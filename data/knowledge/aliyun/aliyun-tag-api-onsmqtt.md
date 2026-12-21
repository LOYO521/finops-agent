# 消息队列 MQTT（onsmqtt）标签 API 文档

> 产品 code：`onsmqtt` · 中文名：消息队列 MQTT
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询标签。
- 请求方式：POST,GET
- 版本：2020-04-20
- 文档：https://api.aliyun.com/document/onsmqtt/2020-04-20/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。唯一取值为instance。 |
| ResourceId | array | 否 | 资源ID列表。 |
| Tag | array | 否 | 资源标签列表，ResourceId和Tag不能同时为空。 |
| NextToken | string | 否 | 下一个查询开始Token。 |

**返回字段**

- `RequestId`：Id of the request
- `Code`：响应code。
- `Message`：信息
- `Success`：请求是否成功。
- `NextToken`：下一个查询开始Token。
- `TagResources`：资源和标签的关系列表。

**错误码**

- `MqttOwnerCheckError`：Failed to validate the instance permission
- `ResourceIdNotFound`：resourceId does not exist.
- `PermissionCheckFailed`：Failed to verify API permissions.

## TagResources

- 作用：为资源新增标签。
- 请求方式：POST,GET
- 版本：2020-04-20
- 文档：https://api.aliyun.com/document/onsmqtt/2020-04-20/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。唯一取值为instance。 |
| ResourceId | array | 是 | 资源ID列表。 |
| Tag | array | 是 | 资源标签列表，一次最多添加20个标签，一个资源最多可以添加20个标签 |

**返回字段**

- `RequestId`：Id of the request
- `Code`：接口状态码。
- `Data`：调用结果
- `Message`：信息

**错误码**

- `MqttOwnerCheckError`：Failed to validate the instance permission
- `ResourceIdNotFound`：resourceId does not exist.
- `PermissionCheckFailed`：Failed to verify API permissions.

## UntagResources

- 作用：删除标签。
- 请求方式：POST,GET
- 版本：2020-04-20
- 文档：https://api.aliyun.com/document/onsmqtt/2020-04-20/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| TagKey | array | 否 | 要删除的资源的标签键列表。 |
| ResourceId | array | 是 | 资源ID列表。 |
| ResourceType | string | 是 | 资源类型。唯一取值为instance。 |
| All | boolean | 否 | 是否全部删除资源的标签，只针对`TagKey.N`为空时有效。取值范围：  - true   - false   默认：false |

**返回字段**

- `RequestId`：Id of the request
- `Code`：接口状态码。
- `Data`：调用结果
- `Message`：信息

**错误码**

- `ResourceIdNotFound`：resourceId does not exist.
- `MqttOwnerCheckError`：Failed to validate the instance permission
- `PermissionCheckFailed`：Failed to verify API permissions.
