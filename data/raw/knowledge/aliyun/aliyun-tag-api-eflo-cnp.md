# E-Link 云网聚合（eflo-cnp）标签 API 文档

> 产品 code：`eflo-cnp` · 中文名：E-Link 云网聚合
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询资源标签
- 请求方式：POST
- 版本：2023-08-28
- 文档：https://api.aliyun.com/document/eflo-cnp/2023-08-28/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型 |
| ResourceId | array | 否 | 资源 ID 列表。ResourceId 与 Tag 至少需要指定其中一个，否则返回 400 MissingParameter.ResourceIdOrTag；最多 50 个，超出返回 NumberExceed.ResourceIds，存在重复时返回 Duplicate.ResourceId。 |
| Tag | array | 否 | 要查询的标签列表，需成对传入 Tag.N.Key 与 Tag.N.Value。N 的取值范围为 1~20，最多 20 个标签（超出返回 NumberExceed.Tags），Key 不可重复（返回 Duplicate.TagKey）。 |
| NextToken | string | 否 | 下一个查询开始Token |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个
- `TagResources`：资源列表
- `RequestId`：请求id
- `AccessDeniedDetail`：无权限信息
- `TotalCount`：查询总数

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

- 作用：资源打用户标签
- 请求方式：POST
- 版本：2023-08-28
- 文档：https://api.aliyun.com/document/eflo-cnp/2023-08-28/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型 |
| ResourceId | array | 是 | 资源Id |
| Tag | array | 是 | 标签列表，最多20个。 |

**返回字段**

- `Data`：数据
- `RequestId`：请求id
- `AccessDeniedDetail`：无权限信息
- `TotalCount`：查询总数

## UntagResources

- 作用：资源去除用户标签
- 请求方式：POST
- 版本：2023-08-28
- 文档：https://api.aliyun.com/document/eflo-cnp/2023-08-28/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型 |
| ResourceId | array | 是 | 资源Id |
| TagKey | array | 是 | 标签键组，最多20个子项 |
| All | boolean | 否 | 是否全部删除，只针对TagKey.N为空时有效。 取值范围： true  false True False  默认是 false |

**返回字段**

- `Data`：数据
- `RequestId`：请求id
- `AccessDeniedDetail`：无权限信息
- `TotalCount`：查询总数
