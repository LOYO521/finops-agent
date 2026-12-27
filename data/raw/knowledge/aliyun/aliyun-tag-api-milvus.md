# 向量检索 Milvus（milvus）标签 API 文档

> 产品 code：`milvus` · 中文名：向量检索 Milvus
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## TagResources

- 作用：打标
- 请求方式：POST
- 版本：2023-10-12
- 文档：https://api.aliyun.com/document/milvus/2023-10-12/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 请求体参数。 |

**返回字段**

- `RequestId`：请求id

## UnTagResources

- 作用：删除标签
- 请求方式：DELETE
- 版本：2023-10-12
- 文档：https://api.aliyun.com/document/milvus/2023-10-12/UnTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| ResourceType | string | 是 | 资源类型 |
| ResourceId | array | 是 | 资源ID,最多 50个子项 |
| TagKey | array | 否 | 对应标签键列表，最多包含20个子项 |
| All | boolean | 否 | 是否全部删除，只针对tags为空时有效。取值范围： true  false True False   默认是 false |

**返回字段**

- `RequestId`：请求ID。
