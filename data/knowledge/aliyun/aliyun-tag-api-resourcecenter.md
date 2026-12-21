# 资源中心（resourcecenter）标签 API 文档

> 产品 code：`resourcecenter` · 中文名：资源中心
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：查询当前账号下的标签键。
- 请求方式：POST,GET
- 版本：2022-12-01
- 文档：https://api.aliyun.com/document/resourcecenter/2022-12-01/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| MaxResults | integer | 否 | 每页的最大数据条数。  取值范围：1~100。  默认值：20。 |
| NextToken | string | 否 | 查询返回结果下一页的令牌。  当返回结果数据总条数超过`MaxResults`限制，则数据会被截断，您可以使用`NextToken`查询下一页数据。 |
| TagKey | string | 否 | 标签键。 |
| MatchType | string | 否 | 匹配方式。取值：  - Equals：相等匹配。 - Prefix：前缀匹配。 |

**返回字段**

- `NextToken`：下一个查询开始Token。
- `RequestId`：请求ID。
- `TagKeys`：标签键列表。

**错误码**

- `NoPermission`：You are not authorized to perform this operation.
- `InvalidParameter.MaxResults`：The specified parameter MaxResults is not valid.
- `InvalidParameter.MatchType`：The specified parameter MatchType is not valid.

## ListTagValues

- 作用：查询当前账号下的标签值。
- 请求方式：POST
- 版本：2022-12-01
- 文档：https://api.aliyun.com/document/resourcecenter/2022-12-01/ListTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| MaxResults | integer | 否 | 每页的最大数据条数。  取值范围：1~100。  默认值：20。 |
| NextToken | string | 否 | 查询返回结果下一页的令牌。  当返回结果数据总条数超过`MaxResults`限制，则数据会被截断，您可以使用`NextToken`查询下一页数据。 |
| TagKey | string | 是 | 标签键。 |
| TagValue | string | 否 | 标签值。 |
| MatchType | string | 否 | 匹配方式。取值：  - Equals：相等匹配。 - Prefix：前缀匹配。 |

**返回字段**

- `NextToken`：下一个查询开始的Token。
- `RequestId`：请求ID。
- `TagValues`：标签值列表。

**错误码**

- `NoPermission`：You are not authorized to perform this operation.
- `InvalidParameter.MaxResults`：The specified parameter MaxResults is not valid.
- `InvalidParameter.MatchType`：The specified parameter MatchType is not valid.
