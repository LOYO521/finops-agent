# DDoS 高防（ddoscoo）标签 API 文档

> 产品 code：`ddoscoo` · 中文名：DDoS 高防
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTagKeys

- 作用：查询所有标签键及标签键关联的DDoS高防（中国内地）实例的数量。
- 说明：本接口用于分页查询所有标签键及标签键关联的DDoS高防（中国内地）实例的数量。  > 只有DDoS高防（中国内地）服务支持标签功能。  ### QPS限制  本接口的单用户QPS限制为10次/秒。超过限制，API调用将会被限流，这可能影响您的业务，请合理调用。
- 请求方式：POST,GET
- 版本：2020-01-01
- 文档：https://api.aliyun.com/document/ddoscoo/2020-01-01/DescribeTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | DDoS高防实例所属地域ID。取值固定为**cn-hangzhou**，表示中国内地，即DDoS高防（中国内地）服务。 |
| ResourceGroupId | string | 否 | DDoS高防实例在资源管理服务中所属的资源组ID。  不设置该参数表示默认资源组。 |
| ResourceType | string | 是 | 资源类型。取值固定为**INSTANCE**，表示DDoS高防实例。 |
| PageSize | integer | 否 | 分页查询时，设置每页包含标签键的数量。默认值为**10**。 |
| PageNumber | integer | 否 | 分页查询时，设置当前页面的页码。默认值为**1**。 |

**返回字段**

- `RequestId`：本次请求的ID。
- `PageNumber`：当前页面的页码。
- `PageSize`：每页包含标签键的数量。
- `TotalCount`：查询到的标签键的总数量。
- `TagKeys`：标签键详情列表。
