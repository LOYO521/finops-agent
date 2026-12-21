# 无影云电脑企业版（eds-aic）标签 API 文档

> 产品 code：`eds-aic` · 中文名：无影云电脑企业版
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询云手机已添加的标签的列表。
- 说明：请求中至少指定一个参数：`ResourceId.N`、`Tag.N.Key`或者`Tag.N.Value`，以确定查询对象。
- 请求方式：POST,GET
- 版本：2023-09-30
- 文档：https://api.aliyun.com/document/eds-aic/2023-09-30/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 <props="china">该参数的值固定传入`cn-shanghai`。</props> <props="intl">该参数的值固定传入`ap-southeast-1`。</props> |
| ResourceType | string | 是 | 资源类型。 |
| MaxResults | integer | 否 | 分页查询时每页行数。 |
| NextToken | string | 否 | 用来标记当前开始读取的位置。置空表示从头开始。 |
| ResourceId | array | 否 | 资源 ID 列表，即云手机ID 列表。可包含 1~50 个。 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `NextToken`：用来表示当前开始读取的位置。置空表示从头开始。
- `RequestId`：请求ID。
- `TagResources`：资源及其标签信息集合。

## TagResources

- 作用：给云手机打标签。
- 请求方式：POST,GET
- 版本：2023-09-30
- 文档：https://api.aliyun.com/document/eds-aic/2023-09-30/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值固定为ALIYUN::ACP::INSTANCE。 |
| ResourceId | array | 是 | 资源 ID 列表，即云手机 ID 列表。可包含 1~50 个。 |
| Tag | array | 是 | 标签列表。可包含 1~20 个。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：为云手机移除标签。移除标签后，如果该标签没有被添加到任何云手机上，则标签会被自动删除。
- 请求方式：POST
- 版本：2023-09-30
- 文档：https://api.aliyun.com/document/eds-aic/2023-09-30/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。  枚举值： ALIYUN::ACP::INSTANCE：云手机。 |
| All | boolean | 否 | 是否解绑资源上的所有标签。仅当未设置 TagKey.N 时，该参数生效。默认为 false。 |
| ResourceId | array | 是 | 资源 ID 列表，即云手机 ID 列表。可包含 1~50 个。 |
| TagKey | array | 否 | 标签键。可包含 1~20 个。 |

**返回字段**

- `RequestId`：请求ID。
