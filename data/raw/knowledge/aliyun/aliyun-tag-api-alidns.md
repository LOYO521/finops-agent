# 云解析 DNS（alidns）标签 API 文档

> 产品 code：`alidns` · 中文名：云解析 DNS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTags

- 作用：查询已有标签。
- 请求方式：POST,GET
- 版本：2015-01-09
- 文档：https://api.aliyun.com/document/alidns/2015-01-09/DescribeTags

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| Lang | string | 否 | 部分返回参数语言。默认值：en。取值范围：en、zh、ja。 |
| ResourceType | string | 是 | 资源类型。取值： - **DOMAIN**：域名 |
| PageNumber | integer | 否 | 当前页数，起始值为**1**，默认为**1**。 |
| PageSize | integer | 否 | 分页数，默认值：200。 |

**返回字段**

- `TotalCount`：总计数。
- `PageSize`：分页数，默认值：200。
- `RequestId`：唯一请求识别码。
- `PageNumber`：当前页数，起始值为**1**，默认为**1**。
- `Tags`：标签列表。

## ListTagResources

- 作用：按照标签查询资源。
- 说明：- 请求中至少指定参数ResourceId.N或Tag.N（Tag.N.Key与Tag.N.Value），以确定检索对象。 - Tag.N是资源的标签，由一个键值对组成。仅指定Tag.N.Key时，则返回该标签键关联的所有标签值。仅指定Tag.N.Value会报错。 - 如果您同时指定Tag.N和ResourceId.N筛选标签，则ResourceId.N必须满足所有输入的标签键值对。 - 如果您同时指定多个标签键值对，返回结果为同时包含被指定的多个键值对的资源。
- 请求方式：POST,GET
- 版本：2015-01-09
- 文档：https://api.aliyun.com/document/alidns/2015-01-09/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| Lang | string | 否 | 设置请求和接收消息的语言类型，默认为**zh**。取值： - **zh**：中文 - **en**：英文 |
| ResourceType | string | 是 | 资源类型。取值： - **DOMAIN**：域名 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| Tag | array | 否 | 标签键值对数组。 |
| ResourceId | array | 否 | 资源id。 |

**返回字段**

- `NextToken`：下一个查询开始token，nexttoken为空说明没有下一个。
- `RequestId`：唯一请求识别码。
- `TagResources`：由资源及其标签组成的集合，包含了资源ID、资源类型和标签键值等信息。

## TagResources

- 作用：通过进行添加、修改资源的标签。
- 请求方式：POST,GET
- 版本：2015-01-09
- 文档：https://api.aliyun.com/document/alidns/2015-01-09/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| Lang | string | 否 | 设置请求和接收消息的语言类型，默认为**zh**。取值： - **zh**：中文 - **en**：英文 |
| ResourceType | string | 是 | 资源类型。取值： - **DOMAIN**：域名 |
| Tag | array | 是 | 标签键值对数组。 |
| ResourceId | array | 是 | 资源id。 |

**返回字段**

- `RequestId`：唯一请求识别码。

## UntagResources

- 作用：进行删除资源的标签。
- 请求方式：POST,GET
- 版本：2015-01-09
- 文档：https://api.aliyun.com/document/alidns/2015-01-09/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| Lang | string | 否 | 设置请求和接收消息的语言类型，默认为**zh**。取值： - **zh**：中文 - **en**：英文 |
| ResourceType | string | 是 | 资源类型。取值： - **DOMAIN**：域名 |
| All | boolean | 否 | 是否全部删除，默认是false。只针对tagkey数组为空时有效。取值范围：-true-false |
| ResourceId | array | 是 | 资源id。 |
| TagKey | array | 否 | 标签数组。 |

**返回字段**

- `RequestId`：唯一请求标识。
