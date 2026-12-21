# 标签服务 Tag（tag）标签 API 文档

> 产品 code：`tag` · 中文名：标签服务 Tag
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：查询标签键列表。
- 请求方式：POST,GET
- 版本：2018-08-28
- 文档：https://api.aliyun.com/document/tag/2018-08-28/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。  关于地域ID的详情，请参见[服务接入点](~~2330902~~)。 |
| RegionId | string | 是 | 地域ID。  关于地域ID的详情，请参见[服务接入点](~~2330902~~)。 |
| NextToken | string | 否 | 下一个查询开始的Token。 |
| PageSize | integer | 否 | 分页时每页显示的标签键个数。  最大值：1000。默认值：50。 |
| Category | string | 否 | 资源标签类型，用于查询的过滤条件。取值：  - all（默认值）：全部标签。 - custom：自定义标签。 - system：系统标签。  > 取值不区分大小写。 |
| ResourceType | string | 否 | 资源类型，用于查询的过滤条件。  格式：`ALIYUN::${ProductCode}::${ResourceType}`，全部大写。  - `ProductCode`：云服务code。从[ListSupportResourceTypes](~~2330915~~)返回参数中获取。 - `ResourceType`：资源类型。从[ListSupportResourceTypes](~~2330915~~)返回参数中获取。 |
| QueryType | string | 否 | 标签类型，用于查询的过滤条件。取值：  - ResourceTag（默认值）：资源标签。包括自定义标签和系统标签。 - MetaTag：预置标签。  > 取值不区分大小写。 |
| FuzzyType | string | 否 | 模糊查询类型。取值：  - EQUAL（默认值）：精确查询。 - PREFIX：根据前缀进行模糊查询。 |
| TagFilter.Key | string | 否 | 模糊查询的标签键。  该参数与`FuzzyType`配合使用。 |

**返回字段**

- `NextToken`：根据`NextToken`判断是否具备下一个查询开始的Token。取值：  - 如果`NextToken`为空，即`"NextToken": ""`，表示没有下一个。 - 如果`NextToken`有值，则该值就是下一个查询开始的Token。
- `RequestId`：请求ID。
- `Keys`：

**错误码**

- `FuzzyQuery.NotSupport`：The fuzzy query is not supported.
- `Invalid.NextToken`：The parameter NextToken is invalid.
- `NoPermission.Operator`：The user is not authorized to operate on the specified resource.
- `InvalidParameter.Category`：The specified Category is invalid. Valid values are Custom and System.
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.

## ListTagResources

- 作用：查询多个云产品的多个云资源绑定的标签列表。
- 说明：支持标签的云服务，请参见[支持标签的云服务](~~171455~~)。
- 请求方式：POST,GET
- 版本：2018-08-28
- 文档：https://api.aliyun.com/document/tag/2018-08-28/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。取值：  - 对于中心化部署的云服务，您需要参照[标签支持的中心化云服务的对应地域](~~2579691~~)填写资源对应的地域ID。 - 对于非中心化部署的云服务，您需要填写资源所属的地域ID。 |
| NextToken | string | 否 | 下一个查询开始的Token。 |
| PageSize | integer | 否 | 分页时每页显示的数据行数。  最大值：1000。默认值：50。 |
| Tags | string | 否 | 标签键和标签值，键值对取值范围：1~10。  如果指定多个标签，则会查询同时绑定了该多个标签的资源。  约束如下：  - 标签键取值范围：1~128个字符。 - 标签值取值范围：1~128个字符。 - 区分大小写。 - 同一个资源上的同一个标签键只能对应一个标签值。如果您尝试添加已有标签键，则对应的标签值会更新为新值。 |
| Category | string | 否 | 标签类型。取值：  - Custom：自定义标签。 - System：系统标签。 - All：全部标签。  默认值：All。 |
| ResourceARN | array | 否 | 资源ARN（Aliyun Resource Name）。  N的取值范围：1~50。  资源ARN的格式：`arn:acs:${ProductCode}:${Region}:${Account}:${ResourceType}/${ResourceId}`。各字段含义如下：  - `ProductCode`：云服务code。从[ListSupportResourceTypes](~~2330915~~)返回参数中获取。 - `Region`：资源所属的地域ID。支持使用星号（*）表示当前地域。 - `Account`：资源所属的阿里云账号（主账号）ID。支持使用星号（*）表示当前登录的阿里云账 |

**返回字段**

- `NextToken`：根据`NextToken`判断是否具备下一个查询开始的Token。取值：  - 如果`NextToken`为空，即`"NextToken": ""`，表示没有下一个。 - 如果`NextToken`有值，则该值就是下一个查询开始的Token。
- `RequestId`：请求ID。
- `TagResources`：资源绑定的标签信息。

**错误码**

- `InvalidResourceARN.Account`：The Account specified in the ResourceARN parameter does not match the actual account, specifically: %s.
- `InvalidResourceARN.FormatError`：The format of parameter ResourceARN: %s is not valid, for the correct format, you can refer to the Recommend.
- `InvalidResourceARN.Region`：The Region specified in the ResourceARN parameter does not match the RegionId parameter, specifically: %s.
- `InvalidParameter.TagKey`：The TagKey parameter  is invalid. The following TagKeys are invalid: %s.
- `InvalidParameter.Tags`：The Tags parameter cannot be empty, and JSON parsing should adhere to the format of a Map.
- `InvalidParameter.RegionId`：%s.
- `Throttling`：You have exceeded the maximum traffic. To increase the limit, submit a ticket.
- `Duplicate.TagKey`：The Tag.N.Key contains duplicate keys.
- `InvalidParameter.Category`：The specified Category is invalid. Valid values are Custom and System.
- `MissingParameter.ResourceIds`：You must specify ResourceIds.

## ListTagValues

- 作用：查询指定标签键对应的标签值。
- 请求方式：POST,GET
- 版本：2018-08-28
- 文档：https://api.aliyun.com/document/tag/2018-08-28/ListTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。  关于地域ID的详情，请参见[服务接入点](~~2330902~~)。 |
| RegionId | string | 是 | 地域ID。  关于地域ID的详情，请参见[服务接入点](~~2330902~~)。 |
| Key | string | 是 | 标签键，用于查询的过滤条件。 |
| NextToken | string | 否 | 下一个查询开始的Token。 |
| PageSize | integer | 否 | 分页时每页显示的标签值个数。  最大值：1000。默认值：50。 |
| ResourceType | string | 否 | 资源类型，用于查询的过滤条件。  格式：`ALIYUN::${ProductCode}::${ResourceType}`，全部大写。  - `ProductCode`：云服务code。从[ListSupportResourceTypes](~~2330915~~)返回参数中获取。 - `ResourceType`：资源类型。从[ListSupportResourceTypes](~~2330915~~)返回参数中获取。 |
| QueryType | string | 否 | 标签类型，用于查询的过滤条件。取值：  - ResourceTag（默认值）：资源标签。包括自定义标签和系统标签。 - MetaTag：预置标签。  > 取值不区分大小写。 |
| FuzzyType | string | 否 | 模糊查询类型。取值：  - EQUAL（默认值）：精确查询。 - PREFIX：根据前缀进行模糊查询。 |
| TagFilter.Value | string | 否 | 模糊查询的标签值。  该参数与`FuzzyType`配合使用。 |

**返回字段**

- `NextToken`：根据`NextToken`判断是否具备下一个查询开始的Token。取值：  - 如果`NextToken`为空，即`"NextToken": ""`，表示没有下一个。 - 如果`NextToken`有值，则该值就是下一个查询开始的Token。
- `RequestId`：请求ID。
- `Values`：

**错误码**

- `FuzzyQuery.NotSupport`：The fuzzy query is not supported.
- `Invalid.NextToken`：The parameter NextToken is invalid.
- `NoPermission.Operator`：The user is not authorized to operate on the specified resource.
- `NoPermissionKey.Operator`：You are not authorized to operate the tag key.
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `InvalidParameter.TagKey`：The Tag.N.Key parameter  is invalid.
- `MetaTagKeyNotFound`：The meta tag key is not found.
- `Missing.TagKey`：Tag.N.Value has been specified and you must specify Tag.N.Key.
- `MissingParameter.TagKey`：You must specify TagKey.

## TagResources

- 作用：为指定的多个云产品的多个云资源统一创建并绑定标签。
- 说明：标签是云资源的标识，可以帮助您从不同维度对具有相同特征的云资源进行分类、搜索和聚合，让资源管理变得更加轻松。更多信息，请参见[标签概述](~~156983~~)。  支持标签的云服务，请参见[支持标签的云服务](~~171455~~)。
- 请求方式：POST,GET
- 版本：2018-08-28
- 文档：https://api.aliyun.com/document/tag/2018-08-28/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。取值：  - 对于中心化部署的云服务，您可以填写通用地域`cn-hangzhou`，或者参照[标签支持的中心化云服务的对应地域](~~2579691~~)填写资源对应的地域ID。 - 对于非中心化部署的云服务，您需要填写资源所属的地域ID。 |
| RegionId | string | 是 | 地域ID。取值：  - 对于中心化部署的云服务，您可以填写通用地域`cn-hangzhou`，或者参照[标签支持的中心化云服务的对应地域](~~2579691~~)填写资源对应的地域ID。 - 对于非中心化部署的云服务，您需要填写资源所属的地域ID。 |
| Tags | string | 是 | 标签键和标签值。键值对取值范围：1~10。  如果指定多个标签，则会为指定资源同时创建并绑定该多个标签。  约束如下：  - 标签键长度范围：1~128个字符。 - 标签值长度范围：1~128个字符。 - 区分大小写。 - 同一个资源上的同一个标签键只能对应一个标签值。如果您尝试添加已有标签键，则对应的标签值会更新为新值。 |
| ResourceARN | array | 是 | 资源ARN（Aliyun Resource Name）。  N的取值范围：1~50。  资源ARN的格式：`arn:acs:${ProductCode}:${Region}:${Account}:${ResourceType}/${ResourceId}`。各字段含义如下：  - `ProductCode`：云服务code。从[ListSupportResourceTypes](~~2330915~~)返回参数中获取。 - `Region`：资源所属的地域ID。支持使用星号（*）表示当前地域。 - `Account`：资源所属的阿里云账号（主账号）ID。支持使用星号（*）表示当前登录的阿里云账 |

**返回字段**

- `RequestId`：请求ID。
- `FailedResources`：

**错误码**

- `InvalidResourceARN.Region`：The Region specified in the ResourceARN parameter does not match the RegionId parameter, specifically: %s.
- `InvalidResourceARN.Account`：The Account specified in the ResourceARN parameter does not match the actual account, specifically: %s.
- `InvalidResourceARN.FormatError`：The format of parameter ResourceARN: %s is not valid, for the correct format, you can refer to the Recommend.
- `InvalidParameter.ResourceType`：The parameter resource type: %s in ResourceARN is not valid or not support.
- `InvalidParameter.ServiceCode`：The parameter service code: %s in  ResourceARN is not valid or not support.
- `InvalidParameter.TagKey`：The TagKey parameter  is invalid. The following TagKeys are invalid: %s.
- `InvalidParameter.TagValue`：The TagValue parameter is invalid. The following TagValues are invalid: %s.
- `InvalidParameter.Tags`：The Tags parameter cannot be empty, and JSON parsing should adhere to the format of a Map.
- `Duplicate.TagKey`：The Tag.N.Key contains duplicate keys.
- `InvalidParameter.Category`：The specified Category is invalid. Valid values are Custom and System.

## UntagResources

- 作用：为指定的多个云产品的多个云资源统一解绑标签。
- 说明：解绑后，如果该标签没有绑定其他任何资源，系统会在24小时内自动将其删除。  支持标签的云服务，请参见[支持标签的云服务](~~171455~~)。
- 请求方式：POST,GET
- 版本：2018-08-28
- 文档：https://api.aliyun.com/document/tag/2018-08-28/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。取值：  - 对于中心化部署的云服务，您可以填写通用地域`cn-hangzhou`，或者参照[标签支持的中心化云服务的对应地域](~~2579691~~)填写资源对应的地域ID。 - 对于非中心化部署的云服务，您需要填写资源所属的地域ID。 |
| RegionId | string | 是 | 地域ID。取值：  - 对于中心化部署的云服务，您可以填写通用地域`cn-hangzhou`，或者参照[标签支持的中心化云服务的对应地域](~~2579691~~)填写资源对应的地域ID。 - 对于非中心化部署的云服务，您需要填写资源所属的地域ID。 |
| ResourceARN | array | 是 | 资源ARN（Aliyun Resource Name）。  N的取值范围：1~50。  资源ARN的格式：`arn:acs:${ProductCode}:${Region}:${Account}:${ResourceType}/${ResourceId}`。各字段含义如下：  - `ProductCode`：云服务code。从[ListSupportResourceTypes](~~2330915~~)返回参数中获取。 - `Region`：资源所属的地域ID。支持使用星号（*）表示当前地域。 - `Account`：资源所属的阿里云账号（主账号）ID。支持使用星号（*）表示当前登录的阿里云账 |
| TagKey | array | 是 | 标签键。  N的取值范围：1~10。 |

**返回字段**

- `RequestId`：请求ID。
- `FailedResources`：

**错误码**

- `InvalidResourceARN.Account`：The Account specified in the ResourceARN parameter does not match the actual account, specifically: %s.
- `InvalidResourceARN.FormatError`：The format of parameter ResourceARN: %s is not valid, for the correct format, you can refer to the Recommend.
- `InvalidResourceARN.Region`：The Region specified in the ResourceARN parameter does not match the RegionId parameter, specifically: %s.
- `InvalidParameter.ResourceType`：The parameter resource type: %s in ResourceARN is not valid or not support.
- `InvalidParameter.ServiceCode`：The parameter service code: %s in  ResourceARN is not valid or not support.
- `InvalidParameter.TagKey`：The TagKey parameter  is invalid. The following TagKeys are invalid: %s.
- `InvalidParameter.TagValue`：The TagValue parameter is invalid. The following TagValues are invalid: %s.
- `Duplicate.TagKey`：The Tag.N.Key contains duplicate keys.
- `InvalidParameter.Category`：The specified Category is invalid. Valid values are Custom and System.
- `MissingParameter.Createby`：You must specify Createby.
