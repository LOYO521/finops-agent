# 云数据库 OceanBase（oceanbasepro）标签 API 文档

> 产品 code：`oceanbasepro` · 中文名：云数据库 OceanBase
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTagValues

- 作用：该接口用于查询标签。
- 请求方式：POST,PUT
- 版本：2019-09-01
- 文档：https://api.aliyun.com/document/oceanbasepro/2019-09-01/DescribeTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。 |

**返回字段**

- `Map`：标签组和标签的映射关系。
- `RequestId`：请求 ID。

**错误码**

- `InternalError`：The request processing has failed due to some unknown error.
