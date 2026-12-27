# 无影云桌面（ecd）标签 API 文档

> 产品 code：`ecd` · 中文名：无影云桌面
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询云电脑已添加标签的列表。
- 说明：请求中至少指定一个参数：`ResourceId.N`、`Tag.N.Key`或者`Tag.N.Value`，以确定查询对象。
- 请求方式：POST,GET
- 版本：2020-09-30
- 文档：https://api.aliyun.com/document/ecd/2020-09-30/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。可以调用[DescribeRegions](~~196646~~)获取无影云电脑支持的地域列表。 |
| ResourceType | string | 是 | 资源类型。 |
| MaxResults | integer | 否 | 分页查询时每页行数。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| ResourceId | array | 否 | 资源ID列表，即云电脑ID列表。可包含1\~50个。 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `NextToken`：下一个查询开始的Token，NextToken为空表示没有下一个。
- `RequestId`：请求ID。
- `TagResources`：资源及其标签信息集合。

## TagResources

- 作用：为指定的云电脑添加标签，方便通过标签统一筛选和管理云电脑。
- 说明：如果设置的标签键（TagKey）已存在，则新设置的TagValue将覆盖原有TagValue。
- 请求方式：POST,GET
- 版本：2020-09-30
- 文档：https://api.aliyun.com/document/ecd/2020-09-30/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。可以调用[DescribeRegions](~~196646~~)获取无影云电脑支持的地域列表。 |
| ResourceType | string | 是 | 资源类型。 |
| ResourceId | array | 是 | 资源ID列表，即云电脑ID列表。可包含1\~50个。 |
| Tag | array | 是 | 标签列表。可包含1\~20个。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：为云电脑移除标签。移除标签后，如果该标签没有被添加到任何云电脑上，则标签会被自动删除。
- 请求方式：POST,GET
- 版本：2020-09-30
- 文档：https://api.aliyun.com/document/ecd/2020-09-30/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。可以调用[DescribeRegions](~~196646~~)获取无影云电脑支持的地域列表。 |
| ResourceType | string | 是 | 资源类型。 |
| All | boolean | 否 | 是否解绑资源上的所有标签。仅当未设置TagKey.N时，该参数生效。默认为false。 |
| ResourceId | array | 是 | 资源ID列表，即云电脑ID列表。可包含1\~50个。 |
| TagKey | array | 否 | 标签键。可包含1\~20个。 |

**返回字段**

- `RequestId`：请求ID。
