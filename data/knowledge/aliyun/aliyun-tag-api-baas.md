# 区块链服务 BaaS（baas）标签 API 文档

> 产品 code：`baas` · 中文名：区块链服务 BaaS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：获取资源的标记。
- 请求方式：POST,GET,PUT
- 版本：2018-12-21
- 文档：https://api.aliyun.com/document/baas/2018-12-21/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 取值"consortium"（联盟）或"organization"（组织）。 |
| NextToken | string | 否 | NextToken，用于查询时提供的查询断点。 |
| ResourceId | array | 否 | 实例Id，N取值0,50。不可重复。 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `NextToken`：NextToken，用于查询时提供的查询断点。
- `RequestId`：请求ID。
- `TagResources`：数组长度最大为20。

**错误码**

- `InvalidParameter.%s`：%s
- `MissingParameter.%s`：%s
- `MatchResource.%s`：Could't match resource [%s]
- `InvalidTagsCount.%s`：Could't insert/update resouce [%s] tag
- `ConvertFailed.%s`：Could't convert parameter [%s]
- `ParameterConstraints.%s`：Could't accept duplicate keys [%s]
- `InvalidAuthority.%s`：Could't operate resource [%s]
- `%s`：%s

## TagResources

- 作用：对联盟或组织做标记。
- 请求方式：POST,GET,PUT
- 版本：2018-12-21
- 文档：https://api.aliyun.com/document/baas/2018-12-21/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 取值"consortium"（联盟）或"organization"（组织）。 |
| ResourceId | array | 否 | 实例Id，N取值[1,50]。 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `RequestId`：请求ID。
- `Result`：结果值。
- `Success`：调用是否成功。
- `ErrorCode`：错误码。

**错误码**

- `InvalidParameter.%s`：%s
- `MissingParameter.%s`：%s
- `MatchResource.%s`：Could't match resource [%s]
- `InvalidTagsCount.%s`：Could't insert/update resouce [%s] tag
- `ConvertFailed.%s`：Could't convert parameter [%s]
- `ParameterConstraints.%s`：Could't accept duplicate keys [%s]
- `InvalidAuthority.%s`：Could't operate resource [%s]
- `%d`：%s

## UntagResources

- 作用：删除资源的标记。
- 请求方式：POST,GET,PUT
- 版本：2018-12-21
- 文档：https://api.aliyun.com/document/baas/2018-12-21/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 取值"consortium"（联盟）或"organization"（组织）。 |
| All | boolean | 否 | 是否删除实例所有的TagKey，仅当TagKey为空时有效。 |
| ResourceId | array | 否 | 资源ID列表，N的取值范围为0~50，列表内不可重复。 |
| TagKey | array | 否 | 标签键列表，N的取值范围为1~20，列表内不可重复。 |

**返回字段**

- `RequestId`：请求ID。
- `Result`：结果值。
- `Success`：调用是否成功。
- `ErrorCode`：错误码。

**错误码**

- `InvalidParameter.%s`：%s
- `MissingParameter.%s`：%s
- `MatchResource.%s`：Could't match resource [%s]
- `InvalidTagsCount.%s`：Could't insert/update resouce [%s] tag
- `ConvertFailed.%s`：Could't convert parameter [%s]
- `ParameterConstraints.%s`：Could't accept duplicate keys [%s]
- `InvalidAuthority.%s`：Could't operate resource [%s]
- `%s`：%s
