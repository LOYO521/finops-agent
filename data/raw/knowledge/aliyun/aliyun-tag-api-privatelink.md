# 私网连接（privatelink）标签 API 文档

> 产品 code：`privatelink` · 中文名：私网连接
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：当您需要查询资源标签时，可调用ListTagResources接口，查询资源已经绑定的标签列表。
- 说明：- 请求中至少指定参数**ResourceId.N**或**Tag.N**（**Tag.N.Key**与**Tag.N.Value**），以确定检索对象。  - **Tag.N**是资源的标签，由一个键值对组成。仅指定**Tag.N.Key**时，则返回该标签键关联的所有标签值。仅指定**Tag.N.Value**会报错。  - 如果您同时指定**Tag.N**和**ResourceId.N**筛选标签，则**ResourceId.N**必须满足所有输入的标签键值对。  - 如果您同时指定多个标签键值对，返回结果为同时包含被指定的多个键值对的资源。
- 请求方式：GET,POST
- 版本：2020-04-15
- 文档：https://api.aliyun.com/document/privatelink/2020-04-15/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 否 | 资源ID列表。最多支持50个资源ID。 |
| ResourceType | string | 是 | 资源类型。取值：  - **vpcendpoint**：终端节点。                                  - **vpcendpointservice**：终端节点服务。 |
| Tag | array | 否 | 标签列表。 |
| ClientToken | string | 否 | 客户端Token，用于保证请求的幂等性。  从您的客户端生成一个参数值，确保不同请求间该参数值唯一。**ClientToken**只支持ASCII字符。 |
| RegionId | string | 是 | 资源所属的地域ID。您可以通过调用[describeregions](~~120468~~)接口获取地域ID。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值：  - 第一次查询和没有下一次查询时，均无需填写。  - 如果有下一次查询，取值为上一次API调用返回的**NextToken**值。 |

**返回字段**

- `RequestId`：请求ID。
- `TagResources`：绑定标签的资源信息。
- `NextToken`：是否拥有下一次查询的令牌（Token）。取值：  - 第一次查询和没有下一次查询时，均无需填写。  - 如果有下一次查询，取值为上一次API调用返回的**NextToken**值。

**错误码**

- `DuplicatedTagKey`：The tag keys is duplicated.
- `MissingTagKeyParam`：The tag key is empty.
- `MissingTagValueParam`：The tag value is empty.
- `MissingResourceIdOrTagParam`：The resource id and tag is empty.
- `IllegalTagKeyParam`：IllegalTagKeyParam
- `IllegalTagValueParam`：The tag value is Illegal.

## TagResources

- 作用：当您需要标识一个或多个终端节点或终端节点服务时，可调用TagResources接口，为指定的资源列表统一绑定标签。
- 说明：> 单个实例最多可绑定20条标签。绑定标签前，阿里云会校验资源已有标签数量，超过限制值会返回报错信息。
- 请求方式：POST,GET
- 版本：2020-04-15
- 文档：https://api.aliyun.com/document/privatelink/2020-04-15/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源ID列表。最多支持50个资源ID。 |
| Tag | array | 是 | 标签列表。 |
| ResourceType | string | 是 | 资源类型。取值：  - **vpcendpoint**：终端节点。                                  - **vpcendpointservice**：终端节点服务。 |
| DryRun | boolean | 否 | 是否只预检此次请求。取值： - **true**：发送检查请求，不会创建并绑定标签。检查项包括是否填写了必需参数、请求格式、业务限制。如果检查不通过，则返回对应错误。如果检查通过，则返回错误码`DryRunOperation`。 - **false**（默认值）：发送正常请求，通过检查后返回HTTP 2xx状态码并直接进行操作。 |
| ClientToken | string | 否 | 客户端Token，用于保证请求的幂等性。  从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken只支持ASCII字符。  > 若您未指定，则系统自动使用API请求的**RequestId**作为**ClientToken**标识。每次API请求的**RequestId**不一样。 |
| RegionId | string | 是 | 私网连接实例所在的地域ID。  您可以通过调用[DescribeRegions](~~120468~~)接口查询地域ID。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `MissingTagKeyParam`：The tag key is empty.
- `MissingTagValueParam`：The tag value is empty.
- `IllegalTagKeyParam`：IllegalTagKeyParam
- `IllegalTagValueParam`：The tag value is Illegal.
- `DuplicatedTagKey`：The tag keys is duplicated.
- `QuotaExceed.TagsPerResource`：The maximum number of tags for each resource is exceeded
- `InvalidResourceId.NotFound`：The specified ResourceIds are not found in our records.

## UntagResources

- 作用：当您不需要标识一个或多个终端节点或终端节点服务时，可调用UntagResources接口，为指定的资源列表统一解绑标签。
- 请求方式：POST,GET
- 版本：2020-04-15
- 文档：https://api.aliyun.com/document/privatelink/2020-04-15/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源ID列表。最多支持50个资源ID。 |
| TagKey | array | 否 | 要解绑的标签键列表。最多支持20个标签键。 |
| ResourceType | string | 是 | 资源类型。取值：  - **vpcendpoint**：终端节点。                                  - **vpcendpointservice**：终端节点服务。 |
| All | boolean | 否 | 是否解绑资源上全部的标签，取值：  - **true**：解绑资源上的全部标签。  - **false**：不解绑全部标签。  > 如果同时设置了**TagKey**和本参数，则本参数不生效。 |
| DryRun | boolean | 否 | 是否只预检此次请求。取值：  - **true**：发送检查请求，不会解绑标签。检查项包括是否填写了必需参数、请求格式、业务限制。如果检查不通过，则返回对应错误。如果检查通过，则返回错误码`DryRunOperation`。  - **false**（默认值）：发送正常请求，通过检查后返回`HTTP 2xx`状态码并直接进行操作。 |
| ClientToken | string | 否 | 客户端Token，用于保证请求的幂等性。  从您的客户端生成一个参数值，确保不同请求间该参数值唯一。**ClientToken**只支持ASCII字符。 |
| RegionId | string | 是 | 地域ID。您可以通过调用[describeregions](~~36063~~)接口获取地域ID。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `TagInfoNotExist`：Tag info not exist
- `DuplicatedTagKey`：The tag keys is duplicated.
- `IllegalTagKeyParam`：IllegalTagKeyParam
- `IllegalTagValueParam`：The tag value is Illegal.
- `InvalidResourceId.NotFound`：The specified ResourceIds are not found in our records.
