# 计算巢供应商（computenestsupplier）标签 API 文档

> 产品 code：`computenestsupplier` · 中文名：计算巢供应商
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：查询已有标签键信息。
- 请求方式：POST,GET
- 版本：2021-05-21
- 文档：https://api.aliyun.com/document/computenestsupplier/2021-05-21/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| NextToken | string | 否 | 下一个查询开始token。 |
| ResourceType | string | 是 | 资源类型。可能的值：  - service：服务。  - serviceinstance：服务实例。 - artifact: 部署物 |

**返回字段**

- `NextToken`：查询凭证（Token），取值为上一次API调用返回的NextToken参数值。
- `RequestId`：请求ID。
- `Keys`：标签键列表。

## ListTagResources

- 作用：查询资源标签
- 请求方式：POST,GET
- 版本：2021-05-21
- 文档：https://api.aliyun.com/document/computenestsupplier/2021-05-21/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| NextToken | string | 否 | 下一个查询开始token。 |
| ResourceType | string | 是 | 资源类型。可选值： - service：服务。  - serviceinstance：服务实例。  - artifact：部署物。 |
| Tag | array | 否 | 用户自定义标签。 |
| ResourceId | array | 否 | 资源id。 |

**返回字段**

- `NextToken`：下一个查询开始token
- `RequestId`：请求id。
- `TagResources`：由资源及其标签组成的集合，包含了资源ID、资源类型和标签键值等信息。

## ListTagValues

- 作用：查询标签键对应的标签值。
- 请求方式：POST,GET
- 版本：2021-05-21
- 文档：https://api.aliyun.com/document/computenestsupplier/2021-05-21/ListTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| NextToken | string | 否 | 下一个查询开始token。 |
| ResourceType | string | 是 | 资源类型。可能的值：  - service：服务。  - serviceinstance：服务实例。 - artifact: 部署物 |
| Key | string | 是 | 标签键。 |

**返回字段**

- `NextToken`：查询凭证（Token），取值为上一次API调用返回的NextToken参数值。
- `RequestId`：请求ID。
- `Values`：标签值信息。

## TagResources

- 作用：调用TagResources为服务实例的资源列表统一创建并绑定标签
- 请求方式：POST,GET
- 版本：2021-05-21
- 文档：https://api.aliyun.com/document/computenestsupplier/2021-05-21/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| Tag | array | 否 | 资源标签。 |
| ResourceType | string | 是 | 资源类型。可能的值：  - service：服务。  - serviceinstance：服务实例。 - artifact: 部署物 |
| ResourceId | array | 是 | 资源ID。 |

**返回字段**

- `RequestId`：请求ID。

## UnTagResources

- 作用：调用UntagResources删除服务实例资源的标签
- 请求方式：POST,GET
- 版本：2021-05-21
- 文档：https://api.aliyun.com/document/computenestsupplier/2021-05-21/UnTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceType | string | 是 | 资源类型。可能的值：  - service：服务。  - serviceinstance：服务实例。 - artifact： 部署物 |
| ResourceId | array | 是 | 资源组ID。 |
| All | boolean | 否 | 是否删除资源上全部的标签。当请求中未设置TagKey时，该参数才有效。默认值：false。可选值：  - true  - false |
| TagKey | array | 否 | 资源的标签键。 |

**返回字段**

- `RequestId`：请求ID。
