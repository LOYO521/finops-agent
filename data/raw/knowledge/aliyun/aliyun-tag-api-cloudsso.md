# 云 SSO（cloudsso）标签 API 文档

> 产品 code：`cloudsso` · 中文名：云 SSO
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources查询资源与标签的关系。
- 请求方式：GET,POST
- 版本：2021-05-15
- 文档：https://api.aliyun.com/document/cloudsso/2021-05-15/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| DirectoryId | string | 否 | 目录ID。 |
| ResourceId | array | 否 | 资源ID列表。一次调用最多支持添加 50 个资源 ID。 >  > - 资源类型支持用户、访问配置： > - - 资源类型为用户：填写用户ID > - - 资源类型为访问配置：填写访问配置ID  <notice>若未指定目录ID参数，资源ID需要添加前缀"${目录ID}_"</notice>  `ResourceId`与`Tag`至少需要指定一个，两者都不指定时请求会返回`MissingParameter.ResourceIdsOrTags`错误。 |
| ResourceType | string | 是 | 资源类型定义，当前支持用户、访问配置。  - 资源类型为用户填写：user  - 资源类型为访问配置填写：accessConfiguration |
| Tag | array | 否 | 标签列表。一次调用最多支持添加 20 个标签。  `ResourceId`与`Tag`至少需要指定一个，两者都不指定时请求会返回`MissingParameter.ResourceIdsOrTags`错误。 |
| NextToken | string | 否 | 当请求的返回结果被截断时，可以使用 NextToken 获取从当前截断位置之后的内容。 |

**返回字段**

- `NextToken`：查询返回结果下一页的令牌。  若NextToken为空则说明没有结果未被截断。
- `RequestId`：请求 ID。
- `TagResources`：资源标签关系列表。

## TagResources

- 作用：调用TagResources接口给资源打上标签。
- 请求方式：POST
- 版本：2021-05-15
- 文档：https://api.aliyun.com/document/cloudsso/2021-05-15/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| DirectoryId | string | 否 | 目录ID。 |
| ResourceId | array | 是 | 资源ID列表。一次调用最多支持添加 50 个资源 ID。 >  > - 资源类型支持用户、访问配置： > - - 资源类型为用户：填写用户ID > - - 资源类型为访问配置：填写访问配置ID  <notice>若未指定目录ID参数，资源ID需要添加前缀"${目录ID}_"</notice> |
| ResourceType | string | 是 | 资源类型定义，当前支持用户、访问配置。  - 资源类型为用户填写：user  - 资源类型为访问配置填写：accessConfiguration |
| Tag | array | 是 | 标签列表。一次调用最多支持添加 20 个标签。 |

**返回字段**

- `RequestId`：请求 ID。

## UntagResources

- 作用：调用UntagResources接口解绑资源的标签。
- 请求方式：POST
- 版本：2021-05-15
- 文档：https://api.aliyun.com/document/cloudsso/2021-05-15/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| DirectoryId | string | 否 | 目录ID。 |
| ResourceId | array | 是 | 资源ID列表。一次调用最多支持添加 50 个资源 ID。 >  > - 资源类型支持用户、访问配置： > - - 资源类型为用户：填写用户ID > - - 资源类型为访问配置：填写访问配置ID  <notice>若未指定目录ID参数，资源ID需要添加前缀"${目录ID}_"</notice> |
| ResourceType | string | 是 | 资源类型定义，当前支持用户、访问配置。  - 资源类型为用户填写：user  - 资源类型为访问配置填写：accessConfiguration |
| TagKey | array | 否 | 标签键列表。一次调用最多支持添加 20 个 标签键。 |
| All | boolean | 否 | 是否全部删除，标签键列表为空时有效。 |

**返回字段**

- `RequestId`：请求 ID。
