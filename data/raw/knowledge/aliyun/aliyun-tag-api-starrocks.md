# 云数据库 StarRocks（starrocks）标签 API 文档

> 产品 code：`starrocks` · 中文名：云数据库 StarRocks
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## TagResources

- 作用：为指定资源绑定标签。
- 请求方式：POST
- 版本：2022-10-19
- 文档：https://api.aliyun.com/document/starrocks/2022-10-19/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 请求体参数。 |

**返回字段**

- `RequestId`：请求 ID。

## UnTagResources

- 作用：为指定的资源列表统一解绑标签。
- 请求方式：DELETE
- 版本：2022-10-19
- 文档：https://api.aliyun.com/document/starrocks/2022-10-19/UnTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 ID。 |
| ResourceType | string | 是 | 资源类型。 |
| ResourceId | array | 是 | 资源 ID列表，最多包含 50个子项。 |
| TagKey | array | 否 | 待解绑的标签键列表，最多包含 20 个子项。 |
| All | boolean | 否 | 是否全部删除，只针对 tags 为空时有效。默认为 false。 |

**返回字段**

- `RequestId`：请求 ID。
