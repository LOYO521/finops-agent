# 容器镜像服务（cr）标签 API 文档

> 产品 code：`cr` · 中文名：容器镜像服务
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询资源已经绑定的标签列表。当前支持实例 Instance 资源。
- 说明：- 请求中ResourceId.N 及 (Tag.N.Key,Tag.N.Value) 至少存在一个，以确定检索对象。  - Tag.N是资源的标签，由一个键值对组成。仅指定Tag.N.Key时，则返回该标签键关联的所有标签值。仅指定Tag.N.Value会报错。  - ResourceId.N需满足所有输入的键值对。当输入多个键值对，查询结果为资源中包含指定多个键值对的资源。
- 请求方式：POST,GET
- 版本：2018-12-01
- 文档：https://api.aliyun.com/document/cr/2018-12-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型定义，当前支持实例Instance资源。 |
| ResourceId | array | 否 | 资源 ID。最多支持添加20个资源。 |
| RegionId | string | 是 | 资源所在的地域ID。 |
| Tag | array | 否 | 标签列表。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值：第一次查询和没有下一次查询时，均无需填写。如果有下一次查询，取值为上一次API调用返回的NextToken值。 |

**返回字段**

- `RequestId`：请求ID
- `TagResources`：
- `NextToken`：是否拥有下一次查询的令牌（Token）。取值：第一次查询和没有下一次查询时，均无需填写。如果有下一次查询，取值为上一次API调用返回的NextToken值。

**错误码**

- `SystemError`：A system error occurred while processing your request
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `MissingParameter.ResourceIdsOrTags`：You must specify ResourceId.N or Tags.
- `MissingParameter.ResourceType`：You must specify ResourceType.
- `MissingParameter.TagKey`：You must specify Tag.N.Key.
- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded.
- `NumberExceed.Tags`：The maximum number of Tags is exceeded.
- `Duplicate.TagKey`：The Tag.N.Key contains duplicate keys.
- `InvalidParameter.NextToken`：The NextToken parameter is invalid.
- `NoPermission	`：The operator is not permission for this operate

## TagResources

- 作用：给资源打标签。当前支持实例 Instance 资源。
- 说明：单个实例最多可绑定 20 条标签。绑定标签前，阿里云会校验资源已有标签数量，超过限制值会返回报错信息。
- 请求方式：POST,GET
- 版本：2018-12-01
- 文档：https://api.aliyun.com/document/cr/2018-12-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。当前支持实例Instance资源。 |
| ResourceId | array | 是 | 资源 ID。最多支持添加20个资源。 |
| RegionId | string | 是 | 地域ID。 |
| Tag | array | 是 | 标签列表。 |

**返回字段**

- `RequestId`：请求ID

**错误码**

- `SystemError`：A system error occurred while processing your request
- `InvalidParameter.ResourceId`：The ResourceId parameter is invalid.
- `InvalidResourceId.NotFound`：The specified ResourceIds are not found in our records.
- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded.
- `InvalidParameter.RegionId`：The RegionId parameter is invalid.
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `MissingParameter.ResourceIds`：You must specify ResourceId.N.
- `MissingParameter.ResourceType`：You must specify ResourceType.
- `MissingParameter.Tags`：You must specify Tags.
- `MissingParameter.TagKey`：You must specify Tag.N.Key.

## UntagResources

- 作用：删除资源标签。当前支持实例 Instance 资源。
- 请求方式：POST,GET
- 版本：2018-12-01
- 文档：https://api.aliyun.com/document/cr/2018-12-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。当前支持实例Instance资源。 |
| ResourceId | array | 否 | 资源 ID。最多支持添加20个资源。 |
| RegionId | string | 是 | 地域ID。 |
| TagKey | array | 否 | 标签键。N的取值范围为1~20。 |
| All | boolean | 否 | 是否解绑资源上全部的标签，取值：  - **true**：解绑资源上的全部标签。  - **false**：不解绑全部标签。  > 如果同时设置了**TagKey.n**和本参数，则本参数不生效。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `SystemError`：A system error occurred while processing your request
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `MissingParameter.ResourceIds`：You must specify ResourceId.N.
- `MissingParameter.ResourceType`：You must specify ResourceType.
- `InvalidParameter.TagKey`：The Tag.N.Key parameter is invalid.
- `InvalidParameter.TagKeysOrDeleteAll`：The TagKeys or DeleteAll parameter is invalid.
- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded.
- `NumberExceed.TagKeys`：The maximum number of TagKeys is exceeded.
- `Duplicate.TagKey`：The Tag.N.Key contains duplicate keys.
- `InvalidResourceId.NotFound`：The specified ResourceIds are not found in our records.
