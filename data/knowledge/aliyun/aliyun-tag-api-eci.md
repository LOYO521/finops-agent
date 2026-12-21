# 弹性容器实例 ECI（eci）标签 API 文档

> 产品 code：`eci` · 中文名：弹性容器实例 ECI
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources查询ECI资源绑定的标签信息。
- 请求方式：POST,GET
- 版本：2018-08-08
- 文档：https://api.aliyun.com/document/eci/2018-08-08/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。 |
| ResourceId | array | 否 | 资源ID列表。 |
| Tag | array | 否 | 标签列表。 |
| ResourceType | string | 是 | 资源类型。取值范围：  - ContainerGroup：ECI实例 - ImageCache：镜像缓存 - DataCache：数据缓存 - VirtualNode：虚拟节点 |
| Limit | string | 否 | 查询结果条数上限。 |
| NextToken | string | 否 | 查询凭证（Token），取值为上一次API调用返回的NextToken参数值。 |

**返回字段**

- `NextToken`：本次调用返回的查询凭证值。
- `RequestId`：请求ID。
- `TagResources`：资源列表。

**错误码**

- `NoPermission.Tag`：No permissions to operate tags.
- `NumberExceed.Tags`：The length of tags exceeded limit: 20.

## TagResources

- 作用：调用TagResources为指定的ECI资源绑定标签。
- 请求方式：POST,GET
- 版本：2018-08-08
- 文档：https://api.aliyun.com/document/eci/2018-08-08/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。 |
| ResourceId | array | 是 | 资源ID列表。 |
| Tag | array | 是 | 标签列表。一个资源最多可以绑定20个标签。 |
| ResourceType | string | 是 | 资源类型。取值范围：  - ContainerGroup：ECI实例 - ImageCache：镜像缓存 - DataCache：数据缓存 - VirtualNode：虚拟节点 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `IncorrectStatus`：%s
- `OperationConflict`：Request was denied due to conflict with a previous request.
- `NoPermission.Tag`：No permissions to operate tags.
- `NumberExceed.Tags`：The length of tags exceeded limit: 20.

## UntagResources

- 作用：调用UntagResources为指定的ECI资源解绑标签。
- 请求方式：POST,GET
- 版本：2018-08-08
- 文档：https://api.aliyun.com/document/eci/2018-08-08/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。 |
| ResourceId | array | 是 | 资源ID列表。 |
| TagKey | array | 否 | 要解绑的标签键列表。最多可输入20个标签键。 |
| ResourceType | string | 是 | 资源类型。取值范围：  - ContainerGroup：ECI实例 - ImageCache：镜像缓存 - DataCache：数据缓存 - VirtualNode：虚拟节点 |
| All | boolean | 否 | 是否解绑资源上全部的标签。当请求中未设置 `TagKey`时，该参数才有效。取值范围：  - true - false  默认值：false |
| ClientToken | string | 否 | 保证请求幂等性。从您的客户端生成一个参数值，确保不同请求间该参数值唯一。只支持ASCII字符，且不能超过64个字符。更多信息，请参见[如何保证幂等性](~~25693~~)。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `IncorrectStatus`：%s
- `OperationConflict`：Request was denied due to conflict with a previous request.
- `NoPermission.Tag`：No permissions to operate tags.
- `NumberExceed.Tags`：The length of tags exceeded limit: 20.
