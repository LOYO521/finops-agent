# 云数据库 SelectDB（selectdb）标签 API 文档

> 产品 code：`selectdb` · 中文名：云数据库 SelectDB
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## TagResources

- 作用：实例打标签
- 请求方式：POST,GET
- 版本：2023-05-22
- 文档：https://api.aliyun.com/document/selectdb/2023-05-22/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。 |
| ResourceId | array | 是 | 实例ID数组。 |
| RegionId | string | 是 | 地域ID。 |
| Tag | array | 是 | 标签数组。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `SystemError`：A system error occurred while processing your request.
- `DocumentConvertFailed.ExceedFileSizeLimit`：The conversion has been failed, exceed file size limit.
- `Forbidden`：User not authorized to operate on the specified resource, or this API does not support RAM.
- `InvalidDBName`：The specified database name is not allowed.
- `CreateOrderFailed`：Failed to create order.
- `NoPermission.TagResources`：The operator is not permission for this operate.
- `DBClusterNotSupported`：The requested operation can not be performed while the cluster is not sale.
- `IncorrectDBInstanceState`：Current DB instance state does not support this operation.
- `InstanceEngineType.NotSupport`：The instance engine and type does not support operations.
- `InvalidDBInstanceState.NotSupport`：The specified instance state does't support this operation.

## UntagResources

- 作用：实例去除标签
- 请求方式：POST,GET
- 版本：2023-05-22
- 文档：https://api.aliyun.com/document/selectdb/2023-05-22/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。 |
| ResourceId | array | 否 | 实例ID数组。 |
| RegionId | string | 是 | 地域ID。 |
| TagKey | array | 否 | 标签键数组。 |
| All | boolean | 否 | 是否去除实例上的所有标签。仅当未设置TagKey时，该参数生效。默认为false。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `SystemError`：A system error occurred while processing your request.
- `DocumentConvertFailed.ExceedFileSizeLimit`：The conversion has been failed, exceed file size limit.
- `Forbidden`：User not authorized to operate on the specified resource, or this API does not support RAM.
- `InvalidDBName`：The specified database name is not allowed.
- `CreateOrderFailed`：Failed to create order.
- `NoPermission.UntagResources`：The operator is not permission for this operate.
- `DBClusterNotSupported`：The requested operation can not be performed while the cluster is not sale.
- `IncorrectDBInstanceState`：Current DB instance state does not support this operation.
- `InstanceEngineType.NotSupport`：The instance engine and type does not support operations.
- `InvalidDBInstanceState.NotSupport`：The specified instance state does't support this operation.
