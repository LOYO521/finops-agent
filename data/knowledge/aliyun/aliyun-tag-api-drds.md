# 分布式关系型数据库 DRDS（drds）标签 API 文档

> 产品 code：`drds` · 中文名：分布式关系型数据库 DRDS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources查询资源标签。
- 请求方式：POST,GET
- 版本：2019-01-23
- 文档：https://api.aliyun.com/document/drds/2019-01-23/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceType | string | 是 | 资源类型，取值固定为INSTANCE。 |
| NextToken | string | 否 | 分页token。 |
| Tag | array | 否 | 标签列表。 |
| ResourceId | array | 否 | 资源列表。 |

**返回字段**

- `NextToken`：分页token。
- `RequestId`：请求ID。
- `Success`：请求是否成功。
- `TagResources`：

**错误码**

- `InvalidParameter.tagKey`：Check the parameter tagKey %s
- `InvalidParameter.tagValue`：Check the parameter tagValue %s
- `InvalidParameter.tags.exceed`：Tags num exceed 10
- `InvalidParameter.instanceId.and.tags`：you must have one of Tags and InstanceId
- `InvalidParameter.tags.json.error`：The parameter tags is not a JsonArray
- `TagService.%s`：TagService return errorMsg: %s
- `TagApi.InvalidParameter.resourceId.exceed`：ResourceId num exceed 50
- `InternalError`：The request processing has failed due to some unknown error.

## TagResources

- 作用：调用TagResources接口为资源打标签。
- 请求方式：POST,GET
- 版本：2019-01-23
- 文档：https://api.aliyun.com/document/drds/2019-01-23/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceType | string | 是 | 资源类型，取值固定为INSTANCE。 |
| Tag | array | 是 | 标签列表。 |
| ResourceId | array | 是 | 资源列表。 |

**返回字段**

- `Success`：请求是否成功。
- `RequestId`：请求ID。

**错误码**

- `InvalidParameter.tagKey`：Check the parameter tagKey %s
- `InvalidParameter.tagValue`：Check the parameter tagValue %s
- `InvalidParameter.tags.exceed`：Tags num exceed 10
- `InvalidParameter.tags.notFound`：Tags connot be empty
- `TagService.%s`：TagService return errorMsg: %s
- `TagApi.InvalidParameter.resourceId.exceed`：ResourceId num exceed 50
- `InternalError`：The request processing has failed due to some unknown error.

## UntagResources

- 作用：调用UntagResources接口取消资源的标签。
- 请求方式：POST,GET
- 版本：2019-01-23
- 文档：https://api.aliyun.com/document/drds/2019-01-23/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceType | string | 是 | 资源类型，取值固定为INSTANCE。 |
| All | boolean | 否 | 是否删除资源的所有标签。 |
| ResourceId | array | 是 | 资源ID。 |
| TagKey | array | 否 | 标签的键。 > N表示传入第几个标签的键。例如：* Tag.1.Key表示传入第一个标签的键。* Tag.2.Key表示传入第二个标签的键。 |

**返回字段**

- `Success`：请求结果。
- `RequestId`：请求ID。

**错误码**

- `InvalidParameter.tagKey`：Check the parameter tagKey %s
- `InvalidParameter.tagValue`：Check the parameter tagValue %s
- `InvalidParameter.tags.exceed`：Tags num exceed 10
- `InvalidParameter.tags.notFound`：Tags connot be empty
- `InvalidParameter.tags.json.error`：Thr parameter tags is not a JsonArray
- `TagService.%s`：TagService return errorMsg: %s
- `TagApi.InvalidParameter.resourceId.exceed`：ResourceId num exceed 50
- `InternalError`：The request processing has failed due to some unknown error.
