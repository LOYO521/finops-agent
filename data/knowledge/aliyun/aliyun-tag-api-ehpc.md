# 弹性高性能计算 EHPC（ehpc）标签 API 文档

> 产品 code：`ehpc` · 中文名：弹性高性能计算 EHPC
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources查询资源绑定的标签信息。
- 请求方式：POST,GET
- 版本：2018-04-12
- 文档：https://api.aliyun.com/document/ehpc/2018-04-12/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| ResourceType | string | 是 | 资源类型定义。目前仅支持cluster，即E-HPC集群。 |
| ResourceId | array | 否 | 资源ID，最多50个。 |
| Tag | array | 否 | 标签列表，最多20个。 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `InvalidParams`：The specified parameter %s is invalid.
- `ClusterNotFound`：The specified cluster does not exist.
- `TagError`：TAG API request failed.
- `NotAuthorized`：You are not authorized by RAM for this request.
- `ServiceUnavailable`：The request has failed due to a temporary failure of the server

## TagResources

- 作用：调用TagResources为指定资源创建并绑定标签。
- 请求方式：POST,GET
- 版本：2018-04-12
- 文档：https://api.aliyun.com/document/ehpc/2018-04-12/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。 |
| ResourceType | string | 是 | 资源类型。目前仅支持cluster，即E-HPC集群。 |
| ResourceId | array | 是 | 资源ID，最多50个。 |
| Tag | array | 是 | 标签列表，最多20个。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidParams`：The specified parameter %s is invalid.
- `Duplicate.TagKey`：The Tag.N.Key contain duplicate key.
- `ClusterNotFound`：The specified cluster does not exist.
- `TagError`：TAG API request failed.
- `NotAuthorized`：You are not authorized by RAM for this request.
- `ServiceUnavailable`：The request has failed due to a temporary failure of the server

## UnTagResources

- 作用：调用UnTagResources为指定的资源解绑标签。
- 请求方式：POST,GET
- 版本：2018-04-12
- 文档：https://api.aliyun.com/document/ehpc/2018-04-12/UnTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 否 | 资源所属的地域ID。 |
| ResourceType | string | 是 | 资源类型。目前仅支持cluster，即E-HPC集群。 |
| ResourceId | array | 是 | 资源ID，最多50个。 |
| TagKey | array | 否 | 资源的标签键，最多20个。 |
| All | boolean | 否 | 是否解绑资源上全部的标签。当请求中未设置TagKey.N时，该参数才有效。取值范围：  - true  - false  默认值：false。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidParams`：The specified parameter %s is invalid.
- `ClusterNotFound`：The specified cluster does not exist.
- `TagError`：TAG API request failed.
- `NotAuthorized`：You are not authorized by RAM for this request.
- `ServiceUnavailable`：The request has failed due to a temporary failure of the server
