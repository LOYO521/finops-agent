# 密钥管理服务 KMS（kms）标签 API 文档

> 产品 code：`kms` · 中文名：密钥管理服务 KMS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询密钥或凭据的标签。
- 说明：RAM用户或RAM角色调用该OpenAPI需要被授予的权限策略详情，请参见[访问控制](~~2767210~~)。
- 请求方式：POST,GET
- 版本：2016-01-20
- 文档：https://api.aliyun.com/document/kms/2016-01-20/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。 >您可以调用[DescribeRegions](~~601478~~)查看当前阿里云账号的可用地域列表。 |
| NextToken | string | 否 | 下一个查询开始的Token。 >如果一次调用只返回了部分被查询到的结果条目数（默认每次返回200行数据），则会同步返回NextToken参数值。您可以再次调用该接口，设置上次调用该接口返回的NextToken参数值，以实现分页查询。 |
| ResourceType | string | 是 | 要查询标签的资源类型。取值：  - key：密钥  - secret：凭据 |
| ResourceId | array | 否 | 要查询标签的资源ID列表，最多可以输入50个资源ID。  输入多个资源ID时，格式为`["ResourceId.1","ResourceId.2",...]`。 |
| Tag | array | 否 | 要查询的标签列表。N的取值范围1~20。 |

**返回字段**

- `NextToken`：本次调用返回的Token，根据取值判断是否具备下一个查询开始的Token。  - 如果NextToken为空，即"NextToken": ""，表示没有下一个。  - 如果NextToken有值，则该值就是下一个查询开始的Token。
- `RequestId`：本次调用请求的ID，是由阿里云为该请求生成的唯一标识符，可用于排查和定位问题。
- `TagResources`：

**错误码**

- `Duplicate.TagKey`：The specified tagKey is duplicate.
- `InvalidAccessKeyId.NotFound`：The Access Key ID provided does not exist in our records.
- `InvalidResourceId.NotFound`：The specified ResourceId is not found.

## TagResources

- 作用：为密钥或凭据绑定标签。
- 说明：- RAM用户或RAM角色调用该OpenAPI需要被授予的权限策略详情，请参见[访问控制](~~2767210~~)。  - 支持一次为多个密钥或者多个凭据绑定多个标签。
- 请求方式：POST,GET
- 版本：2016-01-20
- 文档：https://api.aliyun.com/document/kms/2016-01-20/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。 >您可以调用[DescribeRegions](~~601478~~)查看当前阿里云账号的可用地域列表。 |
| ResourceType | string | 是 | 要绑定标签的资源类型。取值：  - key：密钥  - secret：凭据 |
| ResourceId | array | 是 | 要绑定标签的资源ID列表，最多可以输入50个资源ID。  输入多个资源ID时，格式为`["ResourceId.1","ResourceId.2",...]`。 |
| Tag | array | 是 | 标签列表，最多可以输入20个标签。  每个标签由一个键值对（Key:Value）组成，包含标签键（Key）、标签值（Value）。 输入多个标签时，格式为`[{"Key":"key1","Value":"value1"},{"Key":"key2","Value":"value2"},...]`。 |

**返回字段**

- `RequestId`：本次调用请求的ID，是由阿里云为该请求生成的唯一标识符，可用于排查和定位问题。

**错误码**

- `InvalidParameter.TagValue`：The specified parameter is not valid.
- `InvalidParameter.TagKey`：The specified parameter is not valid.
- `Duplicate.TagKey`：The specified tagKey is duplicate.
- `InvalidAccessKeyId.NotFound`：The Access Key ID provided does not exist in our records.
- `InvalidResourceId.NotFound`：The specified ResourceId is not found.

## UntagResources

- 作用：为密钥或凭据解绑标签。
- 说明：- RAM用户或RAM角色调用该OpenAPI需要被授予的权限策略详情，请参见[访问控制](~~2767210~~)。  - 您可以同时为多个密钥或多个凭据解绑多个标签，但不支持解绑以aliyun或acs:开头的标签。  - 如果请求参数中输入多个标签键，其中仅部分标签键与资源有关联，接口会调用成功，并为资源解绑这部分标签键对应的标签。
- 请求方式：POST,GET
- 版本：2016-01-20
- 文档：https://api.aliyun.com/document/kms/2016-01-20/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。 >您可以调用[DescribeRegions](~~601478~~)查看当前阿里云账号的可用地域列表。 |
| ResourceType | string | 是 | 要解绑标签的资源类型。取值：  - key：密钥  - secret：凭据 |
| All | boolean | 否 | 是否为资源解绑所有标签。取值：  - true：是  - false（默认值）：否  >仅当传入的标签键（TagKey）为空时，该参数生效。 |
| ResourceId | array | 是 | 要解绑标签的资源ID列表，最多可以输入50个资源ID。  输入多个资源ID时，格式为`["ResourceId.1","ResourceId.2",...]`。 |
| TagKey | array | 否 | 要解绑的标签的标签键，最多可以输入20个标签键。  输入多个标签键时，格式为`["key.1","key.2",...]`。 >标签键不能以aliyun和acs:开头。 |

**返回字段**

- `RequestId`：本次调用请求的ID，是由阿里云为该请求生成的唯一标识符，可用于排查和定位问题。

**错误码**

- `InvalidAccessKeyId.NotFound`：The Access Key ID provided does not exist in our records.
- `InvalidResourceId.NotFound`：The specified ResourceId is not found.
