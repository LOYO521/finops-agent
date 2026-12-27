# 资源共享（resourcesharing）标签 API 文档

> 产品 code：`resourcesharing` · 中文名：资源共享
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询共享单元绑定的标签。
- 请求方式：POST,GET
- 版本：2020-01-10
- 文档：https://api.aliyun.com/document/resourcesharing/2020-01-10/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。  取值为`ResourceShare`，表示共享单元。 |
| ResourceId | array | 否 | 共享单元ID。  最多可以添加20个共享单元。 |
| RegionId | string | 是 | 共享单元所属的地域ID。 |
| Tag | array | 否 | 标签列表。  查询的过滤条件。最多可以指定20个标签。 |
| NextToken | string | 否 | 当请求的返回结果被截断时，您可以使用`NextToken`再次发起请求，获取从当前截断位置之后的内容。 |

**返回字段**

- `NextToken`：当请求的返回结果被截断时，您可以使用`NextToken`再次发起请求，获取从当前截断位置之后的内容。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `InvalidParameter.NextToken`：The NextToken is invalid.
- `MissingParameter.ResourceIdOrTag`：You must specify ResourceId or Tag.
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `MissingParameter.ResourceType`：You must specify ResourceType.
- `MissingParameter.TagKey`：You must specify TagKey.
- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded.
- `NumberExceed.Tags`：The maximum number of Tags is exceeded.
- `Duplicate.TagKey`：The TagKey contains duplicate keys.
- `InvalidResourceId.NotFound`：The specified ResourceIds are not found in our records.
- `NoPermission`：You are not authorized to perform this action.

## TagResources

- 作用：为共享单元绑定标签。
- 请求方式：POST,GET
- 版本：2020-01-10
- 文档：https://api.aliyun.com/document/resourcesharing/2020-01-10/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。  取值为`ResourceShare`，表示共享单元。 |
| ResourceId | array | 是 | 共享单元ID。 |
| RegionId | string | 是 | 共享单元所属的地域ID。 |
| Tag | array | 是 | 标签列表。  最多可以绑定20个标签。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidParameter.ResourceId`：The ResourceId is invalid.
- `InvalidResourceId.NotFound`：The specified ResourceIds are not found in our records.
- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded.
- `InvalidParameter.RegionId`：The RegionId parameter is invalid.
- `MissingParameter.ResourceIds`：You must specify ResourceIds.
- `MissingParameter.ResourceType`：You must specify ResourceType.
- `MissingParameter.Tags`：You must specify Tags.
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `NoPermission`：You are not authorized to perform this action.
- `InternalError`：The request processing has failed due to some unknown error.

## UntagResources

- 作用：为共享单元解绑标签。
- 请求方式：POST,GET
- 版本：2020-01-10
- 文档：https://api.aliyun.com/document/resourcesharing/2020-01-10/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。  取值为`ResourceShare`，表示共享单元。 |
| ResourceId | array | 否 | 共享单元ID。  最多可以添加20个共享单元。 |
| RegionId | string | 是 | 共享单元所属的地域ID。 |
| TagKey | array | 否 | 标签键。  最多可以解绑20个标签键。 > 当解绑全部标签的参数`All`取值为`true`时，不需要设置标签键。 |
| All | boolean | 否 | 是否解绑指定资源的全部标签。取值： - false（默认值）：否。 - true：是。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `MissingParameter.ResourceIds`：You must specify ResourceIds.
- `MissingParameter.ResourceType`：You must specify ResourceType.
- `InvalidParameter.TagKey`：The TagKey parameter is invalid.
- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded.
- `NumberExceed.TagKeys`：The maximum number of TagKeys is exceeded.
- `Duplicate.TagKey`：The TagKey contains duplicate keys.
- `InvalidResourceId.NotFound`：The specified ResourceIds are not found in our records.
- `MissingParameter.TagKeysOrDeleteAll`：You must specify TagKeys or DeleteAll.
- `NoPermission`：You are not authorized to perform this action.
