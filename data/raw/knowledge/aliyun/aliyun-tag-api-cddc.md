# ApsaraDB for MyBase（cddc）标签 API 文档

> 产品 code：`cddc` · 中文名：ApsaraDB for MyBase
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询主机和标签的绑定关系。
- 请求方式：GET,POST
- 版本：2020-03-20
- 文档：https://api.aliyun.com/document/cddc/2020-03-20/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 主机所属的地域ID。 |
| ResourceType | string | 是 | 资源类型，取值固定为DEDICATEDHOST。 |
| ResourceId | array | 否 | 主机ID，可以设置多个。 |
| Tag | array | 否 | 标签。 |

**返回字段**

- `RequestId`：请求ID。
- `TagResources`：主机和标签的信息。

**错误码**

- `MissingResourceType`：The specified parameter ResourceType is not valid.
- `MissParameter.TagOrResourceId`：The parameter Tag.n or ResourceId.n is needed.
- `InvalidParameter.TagValue`：The Tag.%s.Value parameter - %s is invalid
- `InvalidParameter.TagKey`：The Tag.%s.Key parameter - %s is invalid
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed , Valid : 50
- `InvalidTagValue.Malformed`：The specified parameter "Tag.n.Value" is not valid.
- `InvalidDedicatedHostId.NotFound`：The parameter - ResourceIds.N is not found.
- `InvalidParameter.ResourceType`：The specified parameter "ResourceType" is not valid.
- `NumberExceed.Tags`：The Tags parameter's number is exceed, Valid : 20.
- `MissingParameter.ResourceIds`：The parameter - ResourceIds.N should not be null.

## TagResources

- 作用：为一个或多个主机绑定标签。
- 请求方式：GET,POST
- 版本：2020-03-20
- 文档：https://api.aliyun.com/document/cddc/2020-03-20/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 主机所属的地域ID。 |
| ResourceId | array | 是 | 主机ID，可以设置多个。 |
| Tag | array | 是 | 标签 |
| ResourceType | string | 是 | 资源类型，取值固定为DEDICATEDHOST。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `OperationDenied.QuotaExceed`：The Tags parameter number is exceed. Valid is 20.
- `NoPermission.SystemTag`：The operator is not permission for the system tag
- `InvalidParameter.TagValue`：The Tag.%s.Value parameter - %s is invalid
- `InvalidParameter.TagKey`：The Tag.%s.Key parameter - %s is invalid
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed , Valid : 50
- `InvalidTagValue.Malformed`：The specified parameter "Tag.n.Value" is not valid.
- `InvalidDedicatedHostId.NotFound`：The parameter - ResourceIds.N is not found.
- `InvalidParameter.ResourceType`：The specified parameter "ResourceType" is not valid.
- `NumberExceed.Tags`：The Tags parameter's number is exceed, Valid : 20.
- `MissingParameter.ResourceIds`：The parameter - ResourceIds.N should not be null.

## UntagResources

- 作用：将主机的标签解绑。
- 请求方式：GET,POST
- 版本：2020-03-20
- 文档：https://api.aliyun.com/document/cddc/2020-03-20/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 主机所属的地域ID。 |
| ResourceId | array | 是 | 主机ID，可以设置多个。 |
| TagKey | array | 否 | 标签的键。 |
| All | boolean | 否 | 是否解绑主机上的所有标签，取值：  - **true**：解绑主机上的所有标签。  - **false**：不解绑上主机的所有标签，默认值。  > 如果同时设置了TagKey.N和本参数，则本参数不生效。 |
| ResourceType | string | 是 | 资源类型，取值固定为DEDICATEDHOST。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NoPermission.SystemTag`：The operator is not permission for the system tag
- `InvalidParameter.TagValue`：The Tag.%s.Value parameter - %s is invalid
- `InvalidParameter.TagKey`：The Tag.%s.Key parameter - %s is invalid
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed , Valid : 50
- `InvalidTagValue.Malformed`：The specified parameter "Tag.n.Value" is not valid.
- `InvalidDedicatedHostId.NotFound`：The parameter - ResourceIds.N is not found.
- `InvalidParameter.ResourceType`：The specified parameter "ResourceType" is not valid.
- `NumberExceed.Tags`：The Tags parameter's number is exceed, Valid : 20.
- `MissingParameter.ResourceIds`：The parameter - ResourceIds.N should not be null.
- `Duplicate.TagKey`：The Tag.N.Key contain duplicate key.
