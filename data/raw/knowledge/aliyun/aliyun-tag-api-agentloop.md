# AgentLoop（agentloop）标签 API 文档

> 产品 code：`agentloop` · 中文名：AgentLoop
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：列出标签下资源
- 请求方式：GET
- 版本：2026-05-20
- 文档：https://api.aliyun.com/document/agentloop/2026-05-20/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| resourceType | string | 是 | 资源类型，固定为 agentspace。 |
| resourceId | array | 否 | 资源 ID 列表 |
| tag | array | 否 | 标签筛选条件，多个条件取 AND。resourceId 与 tag 至少一项非空。 |
| nextToken | string | 否 | 分页Token，没有下一页则为空 |

**返回字段**

- `requestId`：请求ID
- `tagResources`：标签信息列表
- `nextToken`：分页Token，没有下一页则为空

## TagResources

- 作用：添加或更新标签
- 请求方式：POST
- 版本：2026-05-20
- 文档：https://api.aliyun.com/document/agentloop/2026-05-20/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 请求体 |

**返回字段**

- `requestId`：请求ID

## UntagResources

- 作用：解绑标签
- 请求方式：DELETE
- 版本：2026-05-20
- 文档：https://api.aliyun.com/document/agentloop/2026-05-20/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| resourceType | string | 是 | 资源类型，固定为 agentspace。 |
| resourceId | array | 是 | 资源 ID 列表 |
| tagKey | array | 否 | 待解绑的标签 Key列表，最多 20 项，不允许重复。非空时优先于 all。 |
| all | string | 否 | 是否解绑全部用户自定义标签。支持字符串 "true"、"false"、""；不传或传空字符串时按 false 处理。仅在 tagKey 未传或为空数组时，"true" 才表示解绑全部标签。 |

**返回字段**

- `requestId`：请求 ID
