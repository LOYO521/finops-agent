# Hologres（hologram）标签 API 文档

> 产品 code：`hologram` · 中文名：Hologres
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTags

- 作用：列出所有标签
- 请求方式：GET
- 版本：2022-06-01
- 文档：https://api.aliyun.com/document/hologram/2022-06-01/DescribeTags

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 否 | 地域id。 |
| tagsOnly | boolean | 否 | 是否展示标签。 |

**返回字段**

- `RequestId`：Id of the request
- `Success`：请求是否成功，与业务无关。
- `ErrorCode`：错误码。
- `ErrorMessage`：错误信息。
- `HttpStatusCode`：http状态码。
- `TagResources`：资源集合。

## TagResources

- 作用：新增tag
- 请求方式：POST
- 版本：2022-06-01
- 文档：https://api.aliyun.com/document/hologram/2022-06-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 否 | 地域id。 |
| body | object | 否 | 请求体。 |
| ResourceType | string | 否 | 实例类型 |

**返回字段**

- `RequestId`：Id of the request
- `Data`：操作成功标识。
- `Success`：请求是否成功，与业务无关。
- `ErrorCode`：错误码。
- `ErrorMessage`：错误信息。
- `HttpStatusCode`：http状态码。

## UntagResources

- 作用：删除实例标签
- 请求方式：POST
- 版本：2022-06-01
- 文档：https://api.aliyun.com/document/hologram/2022-06-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 否 | 地域id。 |
| body | object | 否 | 请求体。 |

**返回字段**

- `RequestId`：Id of the request
- `Data`：操作成功标识。
- `Success`：请求是否成功，与业务无关。
- `ErrorCode`：错误码。
- `ErrorMessage`：错误信息。
- `HttpStatusCode`：http状态码。
