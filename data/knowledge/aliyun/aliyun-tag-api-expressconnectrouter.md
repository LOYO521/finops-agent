# 高速通道 ECR（expressconnectrouter）标签 API 文档

> 产品 code：`expressconnectrouter` · 中文名：高速通道 ECR
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询专线网关绑定的标签列表。
- 请求方式：POST
- 版本：2023-09-01
- 文档：https://api.aliyun.com/document/expressconnectrouter/2023-09-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。支持的类型包括： - **EXPRESSCONNECTROUTER**：专线网关ECR实例。 - **EXPRESSCONNECTROUTERVPCASSOCIATION**：ECR与VPC的关联关系。 - **EXPRESSCONNECTROUTERTRASSOCIATION**：ECR与TR的关联关系。 - **ECRFLOWLOG**：ECR流日志。 |
| ResourceId | array | 否 | 资源的实例ID列表。  最多可以指定20个资源实例ID，超出时返回IllegalParamSize.ResourceIds错误。  > ResourceId和Tag至少需要提供其中之一，否则返回MissingParam.TagsAndResourceIds错误。 |
| Tag | array | 否 | 标签。  最多可以绑定20个标签。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值：  - 如果 NextToken 为空表示没有下一次查询。 - 如果 NextToken 有返回值，该取值表示下一次查询开始的令牌。 |
| MaxResults | integer | 否 | 单次请求返回结果的最大条数。默认值：20。 |

**返回字段**

- `RequestId`：请求ID。
- `Success`：是否调用成功。取值： - **True**：成功。 - **False**：失败。
- `Code`：判断调用是否成功。返回值为200表示加载成功，返回其他值表示加载失败，失败原因参见错误码。
- `Message`：操作返回信息。
- `TagResources`：标签列表。
- `TotalCount`：符合查询条件的记录总数。
- `NextToken`：是否拥有下一次查询的令牌（Token）。取值：  - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `MaxResults`：分页查询时每页行数。

## TagResources

- 作用：专线网关绑定标签。每次调用该 API 只能为一个专线网关绑定标签，可一次绑定多个标签。
- 请求方式：POST
- 版本：2023-09-01
- 文档：https://api.aliyun.com/document/expressconnectrouter/2023-09-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源的实例 ID 列表。  最多支持添加20个资源。 |
| Tag | array | 是 | 要进行绑定的标签列表。 |
| ResourceType | string | 是 | 资源类型。支持的类型包括： - **EXPRESSCONNECTROUTER**：专线网关ECR实例。 - **EXPRESSCONNECTROUTERVPCASSOCIATION**：ECR与VPC的关联关系。 - **EXPRESSCONNECTROUTERTRASSOCIATION**：ECR与TR的关联关系。 - **ECRFLOWLOG**：ECR流日志。 |
| DryRun | boolean | 否 | 是否只预检此次请求。取值：  - **true**：发送检查请求，不会修改服务资源。 - **false**（默认值）：发送正常请求。 |
| ClientToken | string | 否 | 客户端 Token，用于保证请求的幂等性。  从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken 只支持 ASCII 字符。  > 若您未指定，则系统自动使用 API 请求的 **RequestId** 作为 **ClientToken** 标识。每次 API 请求的 **RequestId** 不一样。 |

**返回字段**

- `RequestId`：请求ID。
- `Success`：是否调用成功。取值：  - **true**：成功。 - **false**：失败。
- `Code`：判断调用是否成功。返回值为200表示加载成功，返回其他值表示加载失败，失败原因参见错误码。
- `Message`：接口返回信息

## UntagResources

- 作用：解绑专线网关的标签。
- 请求方式：POST
- 版本：2023-09-01
- 文档：https://api.aliyun.com/document/expressconnectrouter/2023-09-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源的实例ID列表。 最多支持解绑 50 个资源实例ID。 |
| TagKey | array | 否 | 要解绑的专线网关实例的标签键。 |
| All | boolean | 否 | 是否解绑所有标签，只针对**TagKey**为空时有效。取值：  - **true**：解绑专线网关实例的所有标签。 - **false**（默认值）：不解绑专线网关实例的所有标签。  > 您必须输入参数 **TagKey** 和参数 **All** 中的任意一个。 |
| ResourceType | string | 是 | 资源类型。支持的类型包括： - **EXPRESSCONNECTROUTER**：专线网关ECR实例。 - **EXPRESSCONNECTROUTERVPCASSOCIATION**：ECR与VPC的关联关系。 - **EXPRESSCONNECTROUTERTRASSOCIATION**：ECR与TR的关联关系。 - **ECRFLOWLOG**：ECR流日志。 |
| DryRun | boolean | 否 | 是否只预检此次请求。取值：  - **true**：发送检查请求，不会修改服务资源。  - **false**（默认值）：发送正常请求。 |
| ClientToken | string | 否 | 客户端 Token，用于保证请求的幂等性。  从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken 只支持 ASCII 字符。  > 若您未指定，则系统自动使用 API 请求的 **RequestId** 作为 **ClientToken** 标识。每次 API 请求的 **RequestId** 不一样。 |

**返回字段**

- `RequestId`：请求ID。
- `Success`：是否调用成功。取值：  - **true**：成功。 - **false**：失败。
- `Code`：判断调用是否成功。返回值为200表示加载成功，返回其他值表示加载失败，失败原因参见错误码。
- `Message`：接口返回信息
