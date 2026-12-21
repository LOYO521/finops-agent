# 计算巢（computenest）标签 API 文档

> 产品 code：`computenest` · 中文名：计算巢
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：查询已有标签键信息。
- 请求方式：POST,GET
- 版本：2021-06-01
- 文档：https://api.aliyun.com/document/computenest/2021-06-01/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| ResourceType | string | 是 | 资源类型。可能的值：  - service：服务。  - serviceinstance：服务实例。 - artifact：部署物。 - dataset：数据集。 |

**返回字段**

- `NextToken`：下一个查询开始Token。
- `RequestId`：请求ID。
- `Keys`：标签键列表。

## ListTagResources

- 作用：查询标签资源列表
- 请求方式：POST,GET
- 版本：2021-06-01
- 文档：https://api.aliyun.com/document/computenest/2021-06-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。 |
| NextToken | string | 否 | 查询凭证（Token），取值为上一次API调用返回的NextToken参数值。 |
| ResourceType | string | 是 | 资源类型。可能的值：  - service：服务。 - serviceinstance：服务实例。 - artifact：部署物 |
| Tag | array | 否 | 标签列表。 |
| ResourceId | array | 否 | 资源ID，n的取值范围为1~50 |

**返回字段**

- `NextToken`：下一个查询开始的Token。
- `RequestId`：请求ID。
- `TagResources`：由资源及其标签组成的合集，包含了资源ID、资源类型和标签键值等信息。

## ListTagValues

- 作用：查询标签键对应的标签值。
- 请求方式：POST,GET
- 版本：2021-06-01
- 文档：https://api.aliyun.com/document/computenest/2021-06-01/ListTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| ResourceType | string | 是 | 资源类型。可能的值：  - service：服务。  - serviceinstance：服务实例。 - artifact：部署物。 - dataset：数据集。 |
| Key | string | 是 | 标签键。 |

**返回字段**

- `NextToken`：下一个查询开始的Token。
- `RequestId`：请求ID。
- `Values`：标签值信息。

## TagResources

- 作用：调用TagResources为资源列表统一创建并绑定标签
- 请求方式：POST,GET
- 版本：2021-06-01
- 文档：https://api.aliyun.com/document/computenest/2021-06-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| Tag | array | 否 | 资源标签。 |
| ResourceType | string | 是 | 资源类型。可能的值：  - service：服务。  - serviceinstance：服务实例。 - artifact：部署物。 - dataset：数据集。 |
| ResourceId | array | 是 | 资源ID。 |

**返回字段**

- `RequestId`：请求ID。

## UnTagResources

- 作用：调用UntagResources为指定的资源列表统一解绑标签
- 请求方式：POST,GET
- 版本：2021-06-01
- 文档：https://api.aliyun.com/document/computenest/2021-06-01/UnTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceType | string | 是 | 资源类型。可能的值：  - service：服务。  - serviceinstance：服务实例。 - artifact：部署物。  - dataset：数据集。 |
| ResourceId | array | 是 | 资源组ID。 |
| All | boolean | 否 | 是否删除资源上全部的标签。当请求中未设置TagKey时，该参数才有效。默认值：false。可选值：  - true  - false |
| TagKey | array | 否 | 资源的标签键。 |

**返回字段**

- `RequestId`：请求ID。
