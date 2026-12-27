# 云解析 PrivateZone（pvtz）标签 API 文档

> 产品 code：`pvtz` · 中文名：云解析 PrivateZone
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTags

- 作用：调用DescribeTags查询内网DNS解析（PrivateZone）资源的标签列表。
- 说明：#### **使用限制** 目前仅支持查询Zone资源的标签信息。
- 请求方式：POST,GET
- 版本：2018-01-01
- 文档：https://api.aliyun.com/document/pvtz/2018-01-01/DescribeTags

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| Lang | string | 否 | 返回值语言，取值：  - zh：中文。  - en：英文。  默认值：en |
| ResourceType | string | 是 | 资源类型：ZONE |
| PageNumber | integer | 否 | 分页查询时设置查询的页码，起始值为 1，默认为 1。 |
| PageSize | integer | 否 | 分页查询时设置的每页数据量，最大值 100，默认为 20。 |

**返回字段**

- `TotalCount`：返回数据的总量。
- `PageSize`：每页返回的数据量。
- `RequestId`：唯一请求识别码。
- `PageNumber`：返回数据的当前页码。
- `Tags`：资源标签列表。

## ListTagResources

- 作用：调用ListTagResources查询内网DNS解析（PrivateZone）资源标签关系列表。
- 说明：#### **使用限制** 目前仅支持查询Zone资源的标签关系列表。
- 请求方式：POST,GET
- 版本：2018-01-01
- 文档：https://api.aliyun.com/document/pvtz/2018-01-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| Lang | string | 否 | 返回值语言，取值：  - zh：中文。  - en：英文。  默认值：en |
| ResourceType | string | 是 | 资源类型：ZONE。 |
| NextToken | string | 否 | 下一个查询开始Token。取值在上一次调用后返回。 |
| Size | integer | 否 | 分页查询时设置的每页数据量，最大值 200，默认为 20。 |
| ResourceId | array | 否 | 资源ID列表，即ZoneId列表。传入内容数量最大值为50 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个。
- `RequestId`：唯一请求识别码。
- `TagResources`：标签资源列表。

## TagResources

- 作用：调用TagResources标记内网DNS解析（PrivateZone）资源，批量增加或修改资源Zone的标签信息。
- 说明：##### 使用限制 目前仅支持设置Zone资源的标签信息。
- 请求方式：POST,GET
- 版本：2018-01-01
- 文档：https://api.aliyun.com/document/pvtz/2018-01-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| Lang | string | 否 | 返回值语言，取值：  - zh：中文。  - en：英文。  默认值：en |
| ResourceType | string | 是 | 资源类型：ZONE。 |
| OverWrite | boolean | 否 | 修改Tag列表。取值：  - True：全量覆盖原有Tag列表。 - False（默认）：在原有的Tag列表追加Tag，若Key相同Value不同，则覆盖Value。 |
| ResourceId | array | 是 | 资源ID列表，即ZoneId列表。传入内容数量最大值为50。 |
| Tag | array | 是 | 标签列表。 |

**返回字段**

- `RequestId`：唯一请求识别码。

## UntagResources

- 作用：调用UntagResources取消内网DNS解析（PrivateZone）标记资源，批量删除Zone标签信息。
- 说明：#### **使用限制** 目前仅支持取消Zone资源的标记。
- 请求方式：POST,GET
- 版本：2018-01-01
- 文档：https://api.aliyun.com/document/pvtz/2018-01-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| Lang | string | 否 | 返回值语言，取值：  - zh：中文。  - en：英文。  默认值：en |
| ResourceType | string | 是 | 资源类型：ZONE。 |
| All | boolean | 否 | 是否删除所有标签。取值：  - true ：删除所传Zone的所有标签。 - false ：只删除指定标签键（TagKey.N）的标签。  默认：false |
| ResourceId | array | 是 | 资源ID列表，即ZoneId列表。传入内容数量最大值为50。 |
| TagKey | array | 否 | 资源标签键列表。传入内容数量最大值为20。 |

**返回字段**

- `RequestId`：唯一请求识别码。
