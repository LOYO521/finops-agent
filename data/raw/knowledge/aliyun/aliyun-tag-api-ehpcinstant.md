# EHPC  instant（ehpcinstant）标签 API 文档

> 产品 code：`ehpcinstant` · 中文名：EHPC  instant
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询一个或多个Instant资源已经绑定的标签列表。
- 请求方式：POST,GET
- 版本：2023-07-01
- 文档：https://api.aliyun.com/document/ehpcinstant/2023-07-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型定义。取值范围：  - Job - Executor |
| ResourceId | array | 否 | 资源ID列表。N 的取值范围为：1~50 |
| Tag | array | 否 | 标签列表，最多包含20个子项。 |
| NextToken | string | 否 | 下一个查询开始 Token。 |
| MaxResult | integer | 否 | 分页大小。 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `InvalidParams`：The specified parameter %s is invalid.
- `JobNotFound`：The specified job id is not found.
- `DuplicateTagKey`：Duplicate tag key exists: %s.
- `ExecutorNotFound`：The specified job executor was not found.
- `PoolNotFound`：The specified pool was not found.
- `TagError`：Tag operation error.
- `NotAuthorized`：No authorization is granted.

## TagResources

- 作用：为Instant资源列表统一创建并绑定标签。
- 请求方式：POST,GET
- 版本：2023-07-01
- 文档：https://api.aliyun.com/document/ehpcinstant/2023-07-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型定义。取值范围： - Job - Executor |
| ResourceId | array | 是 | 资源ID列表。N 的取值范围为：1~50 |
| Tag | array | 是 | 标签列表，最多包含20个子项。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidParams`：The specified parameter %s is invalid.
- `JobNotFound`：The specified job id is not found.
- `DuplicateTagKey`：Duplicate tag key exists: %s.
- `ExecutorNotFound`：The specified job executor was not found.
- `PoolNotFound`：The specified pool was not found.
- `TagError`：Tag operation error.
- `NotAuthorized`：No authorization is granted.

## UnTagResources

- 作用：为Instant资源列表统一解绑标签。解绑后，如果该标签没有绑定其他任何资源，会被自动删除。
- 请求方式：POST,GET
- 版本：2023-07-01
- 文档：https://api.aliyun.com/document/ehpcinstant/2023-07-01/UnTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型定义。取值范围：  - Job - Executor |
| ResourceId | array | 是 | 资源ID列表。N 的取值范围为：1~50 |
| TagKey | array | 否 | 标签键列表，最多包含20个子项。 |
| All | boolean | 否 | 是否删除目标资源的所有标签，仅TagKey.N为空时生效。默认 False |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidParams`：The specified parameter %s is invalid.
- `JobNotFound`：The specified job id is not found.
- `DuplicateTagKey`：Duplicate tag key exists: %s.
- `ExecutorNotFound`：The specified job executor was not found.
- `PoolNotFound`：The specified pool was not found.
- `TagError`：Tag operation error.
- `NotAuthorized`：No authorization is granted.
