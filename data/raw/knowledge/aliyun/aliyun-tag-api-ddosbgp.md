# DDoS 原生防护（ddosbgp）标签 API 文档

> 产品 code：`ddosbgp` · 中文名：DDoS 原生防护
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：查询所有标签。
- 请求方式：POST,GET
- 版本：2018-07-20
- 文档：https://api.aliyun.com/document/ddosbgp/2018-07-20/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 要查询的地域ID。 |
| ResourceType | string | 是 | 资源类型，取值：**INSTANCE**。 |
| PageSize | integer | 否 | 分页查询时设置的每页行数，最大值为**50**，默认值为**10**。 |
| CurrentPage | integer | 否 | 列表的页码，起始值为**1**，默认值为**1**。 |
| ResourceGroupId | string | 否 | 资源组ID。 |

**返回字段**

- `CurrentPage`：列表的页码。
- `RequestId`：本次请求的ID。
- `PageSize`：每页的行数。
- `TotalCount`：标签的总数。
- `TagKeys`：标签信息。

## ListTagResources

- 作用：查询资源（DDoS原生防护实例）和标签的对应关系。
- 说明：本接口用于批量查询DDoS原生防护实例绑定的标签。  ### QPS限制  本接口的单用户QPS限制为10次/秒。超过限制，API调用将会被限流，这可能影响您的业务，请合理调用。
- 请求方式：POST,GET
- 版本：2018-07-20
- 文档：https://api.aliyun.com/document/ddosbgp/2018-07-20/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceGroupId | string | 否 | DDoS原生防护实例在资源管理服务中所属的资源组ID。  不设置该参数表示默认资源组。 |
| RegionId | string | 是 | DDoS原生防护实例所在地域ID。  > 您可以调用[DescribeRegions](~~118703~~)查询DDoS原生防护支持的所有地域ID。 |
| ResourceType | string | 是 | 要查询的资源的类型。取值固定为**INSTANCE**，表示实例。 |
| NextToken | string | 否 | 查询凭证（Token）。取值为上一次调用本接口返回的**NextToken**参数值，初次调用接口时无需设置该参数。 |
| ResourceId | array | 否 | 要查询的原生防护实例的ID列表。  > **ResourceId**和**Tag Key-Value对**不能同时为空。 |
| Tag | array | 否 | 要查询的标签键值对。 |

**返回字段**

- `NextToken`：本次调用返回的查询凭证（Token）。
- `RequestId`：本次请求的ID。
- `TagResources`：

## TagResources

- 作用：为指定资源（DDoS原生防护实例）绑定标签。
- 说明：本接口用于为单个或多个DDoS原生防护实例绑定标签。  ### QPS限制  本接口的单用户QPS限制为10次/秒。超过限制，API调用将会被限流，这可能影响您的业务，请合理调用。
- 请求方式：POST,GET
- 版本：2018-07-20
- 文档：https://api.aliyun.com/document/ddosbgp/2018-07-20/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceGroupId | string | 否 | DDoS原生防护实例在资源管理服务中所属的资源组ID。  不设置该参数表示默认资源组。 |
| RegionId | string | 是 | DDoS原生防护实例所在地域ID。  > 您可以调用[DescribeRegions](~~118703~~)查询DDoS原生防护支持的所有地域ID。 |
| ResourceType | string | 是 | 要绑定标签的资源的类型，取值固定为**INSTANCE**，表示实例。 |
| ResourceId | array | 是 | 要绑定标签的DDoS原生防护实例的ID列表。最多支持51个ID。 |
| Tag | array | 否 | 要绑定的标签（键值对）列表。该参数为必填项，至少传入一组 Tag.Key 和 Tag.Value。最多支持 21 个标签对。 |

**返回字段**

- `RequestId`：本次请求的ID。

## UntagResources

- 作用：移除指定资源（DDoS原生防护实例）的标签。调用前请确认目标实例处于 normal 状态（Status 不等于 3）。已释放实例（Status=3）的标签仍可通过 ListTagResources 查询，但不能通过 UntagResources 或 TagResources 修改。您可以调用 DescribeInstanceList 或 DescribeDdosOriginInstanceBill 查看 Status 字段，以确认实例状态。
- 请求方式：POST,GET
- 版本：2018-07-20
- 文档：https://api.aliyun.com/document/ddosbgp/2018-07-20/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceGroupId | string | 否 | 资源组ID。 |
| RegionId | string | 是 | 原生防护实例的地域ID。 |
| ResourceType | string | 是 | 资源类型，取值：**INSTANCE**。 |
| All | boolean | 否 | 是否移除实例上的所有标签。默认否。 |
| ResourceId | array | 是 | 要操作的原生防护实例ID。n的取值范围为 [1, 50]，最多可指定50个实例。例如：ResourceId.1、ResourceId.2、...、ResourceId.50。 |
| TagKey | array | 否 | 要移除的标签键。n的取值范围为 \[0, 19]，用于指定多个标签键，最多20个。例如：Tag.0.Key，Tag.1.Key，...，Tag.19.Key。 |

**返回字段**

- `RequestId`：本次请求的ID。
