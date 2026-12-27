# 访问控制 RAM（ram）标签 API 文档

> 产品 code：`ram` · 中文名：访问控制 RAM
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询云资源（RAM角色、权限策略）绑定的标签列表。
- 请求方式：POST,GET
- 版本：2015-05-01
- 文档：https://api.aliyun.com/document/ram/2015-05-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。 |
| ResourceNames | array | 否 | 资源名称列表，一次最多支持输入50个资源名称。 |
| Tag | array | 否 | 标签列表。一次最多支持输入20个标签。 |
| PageSize | integer | 否 | 分页查询时设置的每页行数。取值范围：1~100。 |
| NextToken | string | 否 | 下一页查询开始的Token。 |

**返回字段**

- `RequestId`：请求ID。
- `TagResources`：云资源绑定的标签列表。
- `NextToken`：下一页查询开始的Token。

## TagResources

- 作用：调用TagResources为云资源（RAM角色、权限策略）创建并绑定标签。
- 请求方式：POST,GET
- 版本：2015-05-01
- 文档：https://api.aliyun.com/document/ram/2015-05-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。 |
| ResourceNames | array | 否 | 资源名称列表，一次最多支持输入50个资源名称。 |
| Tag | array | 是 | 标签列表。一次最多支持输入20个标签。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：调用UntagResources为云资源（RAM角色、权限策略）解绑标签。
- 请求方式：POST,GET
- 版本：2015-05-01
- 文档：https://api.aliyun.com/document/ram/2015-05-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。 |
| ResourceNames | array | 是 | 资源名称列表，一次最多支持输入50个资源名称。 |
| TagKeys | array | 否 | 资源的标签键列表。一次最多支持输入20个标签键。 |
| All | boolean | 否 | 是否解绑资源上的全部标签。 |

**返回字段**

- `RequestId`：请求ID。
