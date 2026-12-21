# 网络型负载均衡 NLB（nlb）标签 API 文档

> 产品 code：`nlb` · 中文名：网络型负载均衡 NLB
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询指定资源标签。
- 请求方式：POST,GET
- 版本：2022-04-30
- 文档：https://api.aliyun.com/document/nlb/2022-04-30/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。取值：  - **loadbalancer**：网络型负载均衡实例。 - **securitypolicy**：安全策略。 - **servergroup**：服务器组。 - **listener**：监听。 |
| ResourceId | array | 否 | 资源ID。 |
| Tag | array | 否 | 标签。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值： - 第一次查询和没有下一次查询时，均无需填写。 - 如果有下一次查询，取值为上一次API调用返回的NextToken值。 |
| MaxResults | integer | 否 | 分批次查询时每次显示的条目数。取值范围：**1**~**50**，默认值为**50**。 |
| RegionId | string | 否 | 您可以通过调用[DescribeRegions](~~443657~~)接口获取地域ID。 |

**返回字段**

- `RequestId`：请求ID。
- `TagResources`：由资源及其标签组成的集合，包含了资源ID、资源类型和标签键值等信息。
- `TotalCount`：列表条目数。
- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `MaxResults`：分批次查询时每次显示的条目数。

**错误码**

- `SystemBusy`：System is busy, please try again later.
- `IllegalParam.resourceType`：The param of resourceType is illegal.
- `MissingParam.%s`：The parameter of %s is missing.
- `Forbidden.NoPermission`：Authentication is failed for NoPermission.
- `ResourceNotFound.securitypolicy`：The specified resource of securitypolicy is not found.
- `ResourceNotFound.loadBalancer`：The specified resource of loadbalancer is not found.
- `ResourceNotFound.listener`：The specified resource %s is not found.
- `ResourceNotFound.serverGroup`：The specified resource of serverGroup is not found.

## TagResources

- 作用：为指定的资源列表统一创建并绑定标签。
- 请求方式：POST,GET
- 版本：2022-04-30
- 文档：https://api.aliyun.com/document/nlb/2022-04-30/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源ID。一次调用最多支持添加50个资源ID。 |
| Tag | array | 是 | 标签。 |
| ResourceType | string | 是 | 资源类型，取值：  - **loadbalancer**：网络型负载均衡实例。 - **securitypolicy**：安全策略。 - **servergroup**：服务器组。 |
| DryRun | boolean | 否 | 是否只预检此次请求。取值： - **true**：发送检查请求，不会为资源创建并绑定标签。检查项包括是否填写了必需参数、请求格式、业务限制。如果检查不通过，则返回对应错误。如果检查通过，则返回错误码`DryRunOperation`。 - **false**（默认值）：发送正常请求，通过检查后返回HTTP 2xx状态码并直接进行操作。 |
| ClientToken | string | 否 | 客户端Token，用于保证请求的幂等性。  从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken只支持ASCII字符。  > 若您未指定，则系统自动使用API请求的**RequestId**作为**ClientToken**标识。每次API请求的**RequestId**不一样。 |
| RegionId | string | 否 | 资源所在的地域ID。  您可以通过调用[DescribeRegions](~~443657~~)接口获取地域ID。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `IllegalParam`：The param of %s is illegal.
- `MissingParam.%s`：The parameter of %s is missing.
- `Forbidden.NoPermission`：Authentication is failed for NoPermission.
- `ResourceNotFound.securitypolicy`：The specified resource of securitypolicy is not found.
- `ResourceNotFound.loadBalancer`：The specified resource of loadbalancer is not found.

## UntagResources

- 作用：为指定的资源列表统一解绑标签。
- 请求方式：POST,GET
- 版本：2022-04-30
- 文档：https://api.aliyun.com/document/nlb/2022-04-30/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源ID。一次调用最多支持添加50个资源ID。 |
| TagKey | array | 否 | 要删除标签的标签键。一次调用最多支持删除20个标签。 |
| All | boolean | 否 | 是否解绑资源的所有标签。取值：  - **true**：解绑资源的所有标签。 - **false**（默认值）：不解绑资源的所有标签。 |
| ResourceType | string | 是 | 资源类型。取值：  - **loadbalancer**：网络型负载均衡实例。 - **securitypolicy**：安全策略。 - **servergroup**：服务器组。 |
| DryRun | boolean | 否 | 是否只预检此次请求。取值： - **true**：发送检查请求，不会为资源解绑标签。检查项包括是否填写了必需参数、请求格式、业务限制。如果检查不通过，则返回对应错误。如果检查通过，则返回错误码`DryRunOperation`。 - **false**（默认值）：发送正常请求，通过检查后返回HTTP 2xx状态码并直接进行操作。 |
| ClientToken | string | 否 | 客户端Token，用于保证请求的幂等性。  从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken只支持ASCII字符。  > 若您未指定，则系统自动使用API请求的**RequestId**作为**ClientToken**标识。每次API请求的**RequestId**不一样。 |
| RegionId | string | 否 | 资源所在的地域ID。   您可以通过调用[DescribeRegions](~~443657~~)接口获取地域ID。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `IllegalParam`：The param of %s is illegal.
- `Forbidden.NoPermission`：Authentication is failed for NoPermission.
- `ResourceNotFound.loadBalancer`：The specified resource of loadbalancer is not found.
