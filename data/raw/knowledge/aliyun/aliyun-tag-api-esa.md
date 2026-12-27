# 边缘安全加速 ESA（esa）标签 API 文档

> 产品 code：`esa` · 中文名：边缘安全加速 ESA
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：根据地域ID以及资源类型查询标签。
- 请求方式：GET,POST
- 版本：2024-09-10
- 文档：https://api.aliyun.com/document/esa/2024-09-10/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，取值范围如下： - 中国站：cn-hangzhou - 国际站：ap-southeast-1 |
| ResourceId | array | 否 | 资源ID。请输入站点ID或者DNS记录ID。ResourceId 和 Tag 至少须提供其一。 |
| Tag | array | 否 | 标签列表。最多可输入20个标签。ResourceId 和 Tag 至少须提供其一。 |
| ResourceType | string | 是 | 资源类型。取值范围如下：  - 站点：site - DNS记录：record |
| NextToken | string | 否 | 下一个查询开始Token，用来返回更多结果。 > 第一次查询不需要提供本参数，如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的**NextToken**值以继续查询。 |
| MaxItem | integer | 否 | 最多个数。 |

**返回字段**

- `RequestId`：请求ID。
- `NextToken`：下一个查询开始Token。NextToken为空，说明当页已显示完所有信息。
- `TagResources`：资源标签。
- `TotalCount`：总条数。

**错误码**

- `InvalidParameter.TagValue`：The specified TagValue is invalid.
- `InvalidNextToken`：The specified parameter NextToken is invalid.
- `InvalidResourceId.NotFound`：The specified resource does not exist or is released.

## TagResources

- 作用：调用TagResources添加资源标签。
- 请求方式：POST,GET
- 版本：2024-09-10
- 文档：https://api.aliyun.com/document/esa/2024-09-10/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，取值范围如下：  - 中国站：cn-hangzhou - 国际站：ap-southeast-1 |
| ResourceId | array | 是 | 资源ID。请输入站点ID或者DNS记录ID。 |
| Tag | array | 是 | 标签列表。最多可输入20个标签。 |
| ResourceType | string | 是 | 资源类型。取值范围如下：  - 站点：**site** - DNS记录：**record** |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `SiteNotFound`：The website does not exist or does not belong to you.
- `Record.NotFound`：The record does not exist. Check your configurations and try again.

## UntagResources

- 作用：根据指定的资源ID删除资源标签。
- 请求方式：POST,GET
- 版本：2024-09-10
- 文档：https://api.aliyun.com/document/esa/2024-09-10/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，取值范围如下：  - 中国站：cn-hangzhou - 国际站：ap-southeast-1 |
| ResourceId | array | 是 | 资源ID。请输入站点ID或者DNS记录ID。 |
| TagKey | array | 否 | 标签键。N的取值范围：**1**~**20**。 |
| ResourceType | string | 是 | 资源类型。取值范围如下：  - 站点：site - DNS记录：record |
| All | boolean | 否 | 删除所有标签。取值： - **true**：是。 - **false**：否。  默认取值为**false**。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidResourceId.NotFound`：The specified resource does not exist or is released.
- `SiteNotFound`：The website does not exist or does not belong to you.
- `Record.NotFound`：The record does not exist. Modify it and try again.
