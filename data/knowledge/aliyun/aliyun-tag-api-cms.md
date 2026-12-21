# Cloud Monitor（cms）标签 API 文档

> 产品 code：`cms` · 中文名：Cloud Monitor
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查标签接口。
- 请求方式：GET
- 版本：2024-03-30
- 文档：https://api.aliyun.com/document/cms/2024-03-30/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| resourceType | string | 是 | 资源类型 |
| resourceId | array | 否 | 资源ID列表 |
| tag | array | 否 | 标签。查询的过滤条件。  最多可以指定 20 个标签。 |
| nextToken | string | 否 | 下一个查询开始Token |
| maxResults | integer | 否 | 最大返回结果数，最大值200 |

**返回字段**

- `requestId`：请求ID
- `maxResults`：最大返回结果数，最大值200
- `nextToken`：下一个查询开始Token
- `tagResources`：标签列表

**错误码**

- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `MissingParameter.ResourceIdsOrTags`：You must specify ResourceId.N or Tags.
- `MissingParameter.ResourceType`：You must specify ResourceType.
- `MissingParameter.TagKey`：You must specify Tag.N.Key.
- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded.
- `NumberExceed.Tags`：The maximum number of Tags is exceeded.
- `Duplicate.TagKey`：The Tag.N.Key contains duplicate keys.
- `InvalidParameter.NextToken`：The NextToken parameter is invalid.
- `NoPermission`：The operator is not permission for this operate
- `InternalError`：The request processing has failed due to some unknown error.

## TagResources

- 作用：打标签接口
- 请求方式：POST
- 版本：2024-03-30
- 文档：https://api.aliyun.com/document/cms/2024-03-30/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 请求体 |

**返回字段**

- `requestId`：请求ID

**错误码**

- `InvalidParameter.ResourceId`：The ResourceId parameter is invalid.
- `InvalidResourceId.NotFound`：The specified ResourceIds are not found in our records.
- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded.
- `InvalidParameter.RegionId`：The RegionId parameter is invalid.
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `MissingParameter.ResourceIds`：You must specify ResourceId.N.
- `MissingParameter.ResourceType`：You must specify ResourceType.
- `MissingParameter.Tags`：You must specify Tags.
- `MissingParameter.TagKey`：You must specify Tag.N.Key.
- `MissingParameter.TagValue`：You must specify Tag.N.Value.

## UntagResources

- 作用：删标签接口
- 请求方式：DELETE
- 版本：2024-03-30
- 文档：https://api.aliyun.com/document/cms/2024-03-30/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| resourceType | string | 是 | 资源类型 |
| resourceId | array | 是 | 资源ID列表 |
| tagKey | array | 否 | 标签键。  最多可以解绑 20 个标签键 |
| all | boolean | 否 | 是否解绑指定资源的全部标签。取值：  false（默认值）：否 true：是 |

**返回字段**

- `requestId`：请求ID

**错误码**

- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `MissingParameter.ResourceIds`：You must specify ResourceId.N.
- `MissingParameter.ResourceType`：You must specify ResourceType.
- `InvalidParameter.TagKey`：The Tag.N.Key parameter is invalid.
- `InvalidParameter.TagKeysOrDeleteAll`：The TagKeys or DeleteAll parameter is invalid.
- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded.
- `NumberExceed.TagKeys`：The maximum number of TagKeys is exceeded.
- `Duplicate.TagKey`：The Tag.N.Key contains duplicate keys.
- `InvalidResourceId.NotFound`：The specified ResourceIds are not found in our records.
- `NoPermission`：The operator is not permission for this operate
