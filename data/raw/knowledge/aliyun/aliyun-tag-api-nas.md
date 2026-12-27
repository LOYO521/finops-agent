# 文件存储 NAS（nas）标签 API 文档

> 产品 code：`nas` · 中文名：文件存储 NAS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询标签列表。
- 请求方式：POST,GET
- 版本：2017-06-26
- 文档：https://api.aliyun.com/document/nas/2017-06-26/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。取值： - filesystem，表示文件系统。 - accesspoint，表示接入点。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| ResourceId | array | 否 | 资源ID列表。  目标资源ID，N的取值范围：1~50。 |
| Tag | array | 否 | 标签数组。数组长度：1~20。如果数组中有多个标签对象，标签键Key不允许重复。 |

**返回字段**

- `NextToken`：下一个查询开始Token。NextToken为空说明为最后一个。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `MissingParameter.ResourceIdOrTag`：Either ResourceId or Tag must be specified.
- `InvalidNextToken`：The NextToken is invalid.
- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded. The maximum is 50.
- `MissingParameter.ResourceIds`：You must specify ResourceIds.
- `Duplicate.ResourceId`：The request contains duplicated ResourceId.
- `NumberExceed.Tags`：The maximum number of Tags is exceeded. The maximum is 20.
- `Duplicate.TagKey`：The Tag.N.Key contains a duplicated key.
- `InvalidResourceId.NotFound`：The ResourceId does not exist.
- `InvalidParameter.TagKey`：The specified Tag.n.Key is invalid.
- `InvalidParameter.TagValue`：The specified Tag.n.Value is invalid.

## TagResources

- 作用：为指定资源创建并绑定标签。支持文件系统和接入点。
- 请求方式：POST,GET
- 版本：2017-06-26
- 文档：https://api.aliyun.com/document/nas/2017-06-26/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。 取值： - filesystem，表示文件系统。 - accesspoint，表示为接入点。 |
| ResourceId | array | 是 | 资源ID。取值范围：1~50。 |
| Tag | array | 是 | 标签数组。数组长度：1~20。如果数组中有多个标签对象，标签键Key不允许重复。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded. The maximum is 50.
- `MissingParameter.ResourceIds`：You must specify ResourceIds.
- `Duplicate.ResourceId`：The request contains duplicated ResourceId.
- `NumberExceed.Tags`：The maximum number of Tags is exceeded. The maximum is 20.
- `Duplicate.TagKey`：The Tag.N.Key contains a duplicated key.
- `InvalidResourceId.NotFound`：The ResourceId does not exist.
- `InvalidParameter.TagKey`：The specified Tag.n.Key is invalid.
- `InvalidParameter.TagValue`：The specified Tag.n.Value is invalid.
- `CustomTag.NumberExceed`：The maximum number of system tags for each resource is 20.
- `OperationDenied.KeyValueNotNull`：The key value cannot be null.

## UntagResources

- 作用：删除指定资源标签。
- 请求方式：POST,GET
- 版本：2017-06-26
- 文档：https://api.aliyun.com/document/nas/2017-06-26/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。  取值： - filesystem，表示为文件系统。 - accesspoint，表示为接入点。 |
| All | boolean | 否 | 是否解绑目标文件系统的所有标签。  当TagKey.N为空时，该参数有效。  取值：  - true：解绑目标文件系统的所有标签。没有标签的文件系统则不处理，直接返回成功。 - false（默认值）：不执行该接口，直接返回成功。 |
| ResourceId | array | 是 | 资源ID列表。  目标资源ID，N的取值范围：1~50。 |
| TagKey | array | 否 | 资源的标签键列表。可输入最多 20 个标签键。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded. The maximum is 50.
- `Duplicate.ResourceId`：The request contains duplicated ResourceId.
- `MissingParameter.ResourceIds`：You must specify ResourceIds.
- `InvalidParameter.TagKey`：The specified Tag.n.Key is invalid.
- `InvalidParameter.TagValue`：The specified Tag.n.Value is invalid.
- `Duplicate.TagKey`：The Tag.N.Key contains a duplicated key.
