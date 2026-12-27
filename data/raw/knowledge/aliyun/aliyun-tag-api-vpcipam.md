# VPC IPAM（vpcipam）标签 API 文档

> 产品 code：`vpcipam` · 中文名：VPC IPAM
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询资源标签列表。
- 说明：### 使用说明  - 请求中至少指定参数**ResourceId.N**或**Tag.N**（**Tag.N.Key**与**Tag.N.Value**），以确定检索对象。 - **Tag.N**是资源的标签，由一个键值对组成。仅指定**Tag.N.Key**时，则返回该标签键关联的所有标签值。仅指定**Tag.N.Value**会报错。 - 如果您同时指定**Tag.N**和**ResourceId.N**筛选标签，则**ResourceId.N**必须满足所有输入的标签键值对。 - 如果您同时指定多个标签键值对，返回结果为同时包含被指定的多个键值对的资源。
- 请求方式：POST,GET
- 版本：2023-02-28
- 文档：https://api.aliyun.com/document/vpcipam/2023-02-28/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。 |
| ResourceId | array | 否 | 资源ID列表。 |
| ResourceType | string | 是 | 资源类型。取值：  - **IPAM**：表示资源类型为IPAM。 - **IPAMSCOPE**：表示资源类型为IPAM作用范围。 - **IPAMPOOL**：表示资源类型为IPAM地址池。 |
| Tag | array | 否 | 标签列表。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值：  - 第一次查询和没有下一次查询时，均无需填写。 - 如果有下一次查询，取值为上一次API调用返回的NextToken值。 |
| MaxResults | integer | 否 | 分批次查询时每次显示的条目数。取值范围：1~50，默认值为10。 |

**返回字段**

- `TagResources`：绑定标签的资源信息。
- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `RequestId`：请求ID。

**错误码**

- `IllegalParamSize.ResourceIds`：The number of Param ResourceIds exceeded the limit.
- `IllegalParamSize.Tags`：The number of Parameter Tags exceeded the limit.
- `MissingParameter.ResourceIds`：The input parameter ResourceIds that is mandatory for processing this request is not supplied.
- `MissingParameter.ResourceType`：The input parameter ResourceType that is mandatory for processing this request is not supplied.
- `MissingParameter.TagsAndResourceIds`：The input parameter Tags and ResourceIds that is mandatory for processing this request is not supplied.
- `MissingParameter.Tags`：The input parameter Tags that is mandatory for processing this request is not supplied.
- `DuplicatedParam.TagKey`：TagKey duplicate.
- `IllegalParam.TagKey`：The input parameter TagKey is invalid.

## TagResources

- 作用：为资源实例绑定资源标签。
- 说明：### 使用说明 标签是您为实例分配的标记，每个标签都由一对键值对（Key-Value）组成。标签的使用说明如下：  - 一个实例上的每条标签的标签键（Key）必须唯一。 - 不支持未绑定实例的空标签存在，标签必须绑定在实例上。 - 单个实例最多可绑定20条标签。绑定标签前，阿里云会校验资源已有标签数量。超过限制值后返回报错信息。
- 请求方式：GET,POST
- 版本：2023-02-28
- 文档：https://api.aliyun.com/document/vpcipam/2023-02-28/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。 |
| ResourceId | array | 是 | 资源ID列表。 |
| ResourceType | string | 是 | 资源类型。取值：  - **IPAM**：表示资源类型为IPAM。 - **IPAMSCOPE**：表示资源类型为IPAM作用范围。 - **IPAMPOOL**：表示资源类型为IPAM地址池。 |
| Tag | array | 是 | 标签列表。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `MissingParameter.ResourceIds`：The input parameter ResourceIds that is mandatory for processing this request is not supplied.
- `MissingParameter.ResourceType`：The input parameter ResourceType that is mandatory for processing this request is not supplied.
- `MissingParameter.TagKey`：The input parameter TagKey that is mandatory for processing this request is not supplied.
- `MissingParameter.Tags`：The input parameter Tags that is mandatory for processing this request is not supplied.
- `MissingParameter.TagValue`：The input parameter TagValue that is mandatory for processing this request is not supplied.
- `IllegalParamSize.ResourceIds`：The number of Param ResourceIds exceeded the limit.
- `IllegalParamSize.Tags`：The number of Parameter Tags exceeded the limit.
- `DuplicatedParam.TagKey`：TagKey duplicate.
- `ResourceNotFound.Ipam`：The specified resource of ipam is not found.
- `ResourceNotFound.IpamScope`：The specified resource of IPAM scope is not found.

## UntagResources

- 作用：为资源解绑资源标签。
- 请求方式：POST,GET
- 版本：2023-02-28
- 文档：https://api.aliyun.com/document/vpcipam/2023-02-28/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源的地域ID。 |
| ResourceId | array | 是 | 资源ID列表。 |
| ResourceType | string | 是 | 资源类型。取值：  - **IPAM**：表示资源类型为IPAM。 - **IPAMSCOPE**：表示资源类型为IPAM作用范围。 - **IPAMPOOL**：表示资源类型为IPAM地址池。 |
| TagKey | array | 否 | 要解绑的标签键列表。 |
| All | boolean | 否 | 是否解绑资源的所有标签。取值：  - **true**：解除资源的所有标签。 - **false**（默认值）：不解除资源的所有标签。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `MissingParameter.ResourceIds`：The input parameter ResourceIds that is mandatory for processing this request is not supplied.
- `MissingParameter.ResourceType`：The input parameter ResourceType that is mandatory for processing this request is not supplied.
- `IllegalParamSize.ResourceIds`：The number of Param ResourceIds exceeded the limit.
- `IllegalParamSize.Tags`：The number of Parameter Tags exceeded the limit.
- `IllegalParam.ResourceType`：The input parameter ResourceType is invalid.
- `MissingParameter.Tags`：The input parameter Tags that is mandatory for processing this request is not supplied.
- `IllegalParam.TagKey`：The input parameter TagKey is invalid.
- `ResourceNotFound.Ipam`：The specified resource of ipam is not found.
- `ResourceNotFound.IpamScope`：The specified resource of IPAM scope is not found.
- `DuplicatedParam.ResourceIds`：The parameter of ResourceIds contains duplicate values.
