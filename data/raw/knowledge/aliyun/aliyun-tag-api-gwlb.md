# 网关型负载均衡（gwlb）标签 API 文档

> 产品 code：`gwlb` · 中文名：网关型负载均衡
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询指定资源绑定的标签。
- 请求方式：POST,GET
- 版本：2024-04-15
- 文档：https://api.aliyun.com/document/gwlb/2024-04-15/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值：  - **loadbalancer**：网关型负载均衡实例。 - **listener**：监听。 - **servergroup**：服务器组。 |
| ResourceId | array | 否 | 资源 ID列表。一次调用最多支持添加 50 个资源 ID。 |
| Tag | array | 否 | 标签列表。一次调用最多支持 20 个标签。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。 |
| MaxResults | integer | 否 | 使用NextToken方式查询时，每次最多返回的结果数。取值范围：1~1000。默认值：20。 |

**返回字段**

- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `RequestId`：请求ID。
- `TagResources`：标签资源列表。

**错误码**

- `MissingParam.TagsOrResourceIds`：The param of TagsOrResourceIds is missing.
- `MissingParam.TagKey`：The param of TagKey is missing.
- `DuplicatedParam.ResourceId`：The param of %s is duplicated.
- `DuplicatedParam.TagKey`：The param of %s is duplicated.

## TagResources

- 作用：为指定的资源列表创建并绑定标签。
- 请求方式：POST,GET
- 版本：2024-04-15
- 文档：https://api.aliyun.com/document/gwlb/2024-04-15/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值：  - **loadbalancer**：网关型负载均衡实例。 - **listener**：监听。 - **servergroup**：服务器组。 |
| ResourceId | array | 是 | 资源 ID列表。一次调用最多支持添加 50 个资源 ID。 |
| Tag | array | 是 | 标签列表。一次调用最多支持 20 个标签。 |
| DryRun | boolean | 否 | 是否只预检此次请求。取值： - **true**：发送检查请求，不会添加标签。检查项包括是否填写了必需参数、请求格式、业务限制。如果检查不通过，则返回对应错误。如果检查通过，则返回错误码`DryRunOperation`。 - **false**（默认值）：发送正常请求，通过检查后返回HTTP 2xx状态码并直接进行操作。 |
| ClientToken | string | 否 | 客户端Token，用于保证请求的幂等性。从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken只支持ASCII字符。  > 若您未指定，则系统自动使用API请求的RequestId作为ClientToken标识。每次API请求的RequestId不一样。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `MissingParam.TagKey`：The param of TagKey is missing.
- `MissingParam.TagValue`：The param of TagValue is missing.
- `ResourceQuotaExceeded.TagNum`：The quota of %s is exceeded for resource %s, usage %s/%s.
- `DuplicatedParam.TagKey`：The param of %s is duplicated.
- `IllegalParam.TagKey`：The param of %s is illegal.
- `IllegalParam.TagValue`：The param of %s is illegal.
- `DuplicatedParam.ResourceId`：The param of %s is duplicated.
- `ResourceNotFound.LoadBalancer`：The specified resource of %s is not found.
- `ResourceNotFound.Listener`：The specified resource of %s is not found.
- `ResourceNotFound.ServerGroup`：The specified resource of %s is not found.

## UntagResources

- 作用：为指定的资源列表解绑标签。
- 请求方式：POST,GET
- 版本：2024-04-15
- 文档：https://api.aliyun.com/document/gwlb/2024-04-15/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值：  - **loadbalancer**：网关型负载均衡实例。 - **listener**：监听。 - **servergroup**：服务器组。 |
| ResourceId | array | 是 | 资源 ID列表。一次调用最多支持添加 50 个资源 ID。 |
| TagKey | array | 否 | 要删除标签的标签键列表。一次调用最多支持删除 20 个标签 |
| All | boolean | 否 | 是否解绑资源的所有标签。当填写了TagKey参数时，本参数将被忽略。取值：  - **true**：解绑资源的所有标签。 - **false**（默认值）：不解绑资源的所有标签。 |
| DryRun | boolean | 否 | 是否只预检此次请求。取值： - **true**：发送检查请求，不会删除标签。检查项包括是否填写了必需参数、请求格式、业务限制。如果检查不通过，则返回对应错误。如果检查通过，则返回错误码`DryRunOperation`。 - **false**（默认值）：发送正常请求，通过检查后返回HTTP 2xx状态码并直接进行操作。 |
| ClientToken | string | 否 | 客户端Token，用于保证请求的幂等性。从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken只支持ASCII字符。  > 若您未指定，则系统自动使用API请求的RequestId作为ClientToken标识。每次API请求的RequestId不一样。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `ExclusiveParam.TagKeyAndAll`：The param of %s and %s are mutually exclusive.
- `MissingParam.TagKey`：The param of TagKey is missing.
- `DuplicatedParam.ResourceId`：The param of %s is duplicated.
- `DuplicatedParam.TagKey`：The param of %s is duplicated.
- `IllegalParam.TagKey`：The param of %s is illegal.
- `ResourceNotFound.Listener`：The specified resource of %s is not found.
- `ResourceNotFound.LoadBalancer`：The specified resource of %s is not found.
- `ResourceNotFound.ServerGroup`：The specified resource of %s is not found.
