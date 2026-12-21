# 函数计算 FC（fc）标签 API 文档

> 产品 code：`fc` · 中文名：函数计算 FC
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：列出所有被打标签的资源。
- 请求方式：GET
- 版本：2023-03-30
- 文档：https://api.aliyun.com/document/fc/2023-03-30/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。 |
| ResourceId | array | 否 | 资源ID列表。 |
| Tag | array | 否 | 标签列表。  一次最多支持查询20个标签。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| Limit | integer | 否 | 返回的资源数量。 |

## TagResources

- 作用：给指定资源打标签。
- 请求方式：POST
- 版本：2023-03-30
- 文档：https://api.aliyun.com/document/fc/2023-03-30/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body |  | 是 | 资源标签配置 |

## UntagResources

- 作用：删除资源的标签。
- 请求方式：DELETE
- 版本：2023-03-30
- 文档：https://api.aliyun.com/document/fc/2023-03-30/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型 |
| ResourceId | array | 是 | 资源标识列表 |
| TagKey | array | 否 | 要移除的标签。最多指定50个。 |
| All | boolean | 否 | 是否删除所有标签 |
