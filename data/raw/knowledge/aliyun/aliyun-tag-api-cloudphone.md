# 弹性云手机（cloudphone）标签 API 文档

> 产品 code：`cloudphone` · 中文名：弹性云手机
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：查询标签键列表。
- 请求方式：POST,GET
- 版本：2020-12-30
- 文档：https://api.aliyun.com/document/cloudphone/2020-12-30/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| NextToken | string | 否 | 下一个查询开始Token |
| ResourceType | string | 是 | 资源类型。取值范围： - instance：弹性云手机实例 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个
- `RequestId`：请求ID
- `MaxResults`：单页最大结果数
- `Keys`：

## ListTagResources

- 作用：查询多个云资源绑定的标签列表。
- 请求方式：POST,GET
- 版本：2020-12-30
- 文档：https://api.aliyun.com/document/cloudphone/2020-12-30/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| NextToken | string | 否 | 下一个查询开始Token |
| ResourceType | string | 是 | 资源类型。取值范围： - instance：弹性云手机实例 |
| ResourceId | array | 否 | 资源ID,最多 50个子项 |
| Tag | array | 否 | 标签列表，最多包含20个子项 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个
- `RequestId`：请求ID。
- `TagResources`：

## ListTagValues

- 作用：查询指定标签键对应的标签值。
- 请求方式：POST,GET
- 版本：2020-12-30
- 文档：https://api.aliyun.com/document/cloudphone/2020-12-30/ListTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| NextToken | string | 否 | 下一个查询开始Token |
| ResourceType | string | 是 | 资源类型。取值范围： - instance：弹性云手机实例 |
| Key | string | 是 | 要查询的标签键 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个
- `RequestId`：请求ID
- `MaxResults`：单页返回最大数
- `Values`：

## TagResources

- 作用：为多个云资源统一创建并绑定标签。
- 请求方式：POST,GET
- 版本：2020-12-30
- 文档：https://api.aliyun.com/document/cloudphone/2020-12-30/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| ResourceType | string | 是 | 资源类型。取值范围： - instance：弹性云手机实例 |
| ResourceId | array | 是 | 资源ID,最多 50个子项 |
| Tag | array | 是 | 标签列表，最多包含20个子项 |

**返回字段**

- `RequestId`：请求ID

## UntagResources

- 作用：为多个云资源统一解绑标签。
- 请求方式：POST,GET
- 版本：2020-12-30
- 文档：https://api.aliyun.com/document/cloudphone/2020-12-30/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| ResourceType | string | 是 | 资源类型。取值范围： - instance：弹性云手机实例 |
| All | boolean | 否 | 是否全部删除，只针对TagKey.N为空时有效。 取值范围： true  false True False  默认是 false |
| ResourceId | array | 是 | 资源ID，最多50个子项 |
| TagKey | array | 否 | 标签键，最多20个子项 |

**返回字段**

- `RequestId`：请求ID
