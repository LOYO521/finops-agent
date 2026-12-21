# 任播弹性公网 IP（eipanycast）标签 API 文档

> 产品 code：`eipanycast` · 中文名：任播弹性公网 IP
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources接口查询任播弹性公网IP已绑定的标签列表信息。
- 请求方式：POST,GET
- 版本：2020-03-09
- 文档：https://api.aliyun.com/document/eipanycast/2020-03-09/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 否 | 资源ID列表。 |
| ResourceType | string | 是 | 资源类型，取值：**ANYCASTEIPADDRESS**。 |
| Tag | array | 否 | 标签信息。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值：  - 第一次查询和没有下一次查询时，均无需填写。  - 如果有下一次查询，取值为上一次API调用返回的**NextToken**值。 |
| MaxResults | string | 否 | 分页查询时每页的最大条目数。取值范围：**1**~**50**，默认值：**50**。 |

**返回字段**

- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `RequestId`：请求ID。
- `TagResources`：绑定标签的资源信息。

**错误码**

- `InvalidTagKey`：The tag keys are not valid.
- `NumberExceed.Tags`：The maximum number of tags is exceeded.
- `NumberExceed.ResourceIds`：The maximum number of resource IDs is exceeded.
- `Forbidden.TagKeys`：The tag key cannot be operated by the request.
- `Forbidden.TagKey.Duplicated`：The specified tag key already exists.
- `InvalidInstanceIds.NotFound`：The instance IDs are not found.
- `InvalidInstanceType.NotFound`：The instance type is not found.

## TagResources

- 作用：调用TagResources接口为指定的资源统一创建并绑定标签。
- 请求方式：POST,GET
- 版本：2020-03-09
- 文档：https://api.aliyun.com/document/eipanycast/2020-03-09/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源ID，最多支持输入20个资源ID。 |
| ResourceType | string | 是 | 资源类型，取值：**ANYCASTEIPADDRESS**。 |
| Tag | array | 是 | 标签信息。 |

**返回字段**

- `Success`：是否调用成功。取值：  **true**：调用成功。  **false**：调用失败。
- `RequestId`：请求ID。

**错误码**

- `NumberExceed.Tags`：The maximum number of tags is exceeded.
- `NumberExceed.ResourceIds`：The maximum number of resource IDs is exceeded.
- `Forbidden.TagKeys`：The tag key cannot be operated by the request.
- `Forbidden.TagKey.Duplicated`：The specified tag key already exists.
- `InvalidInstanceIds.NotFound`：The instance IDs are not found.
- `InvalidInstanceType.NotFound`：The instance type is not found.

## UntagResources

- 作用：调用UntagResources接口为指定的Anycast EIP资源批量解绑标签。
- 请求方式：POST,GET
- 版本：2020-03-09
- 文档：https://api.aliyun.com/document/eipanycast/2020-03-09/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源ID。最多支持解绑20个资源ID。 |
| ResourceType | string | 是 | 资源类型，取值：**ANYCASTEIPADDRESS**。 |
| TagKey | array | 否 | 要解绑的标签键。最多支持输入20个标签键。一旦传入该值，则不允许为空字符串。  一个标签键最多支持128个字符，不能以aliyun和acs:开头，不能包含`http://`或者`https://`。 |

**返回字段**

- `Success`：是否调用成功。取值：  **true**：调用成功。  **false**：调用失败。
- `RequestId`：请求ID。

**错误码**

- `NumberExceed.Tags`：The maximum number of tags is exceeded.
- `NumberExceed.ResourceIds`：The maximum number of resource IDs is exceeded.
- `Forbidden.TagKeys`：The tag key cannot be operated by the request.
- `Forbidden.TagKey.Duplicated`：The specified tag key already exists.
- `InvalidInstanceIds.NotFound`：The instance IDs are not found.
- `InvalidInstanceType.NotFound`：The instance type is not found.
