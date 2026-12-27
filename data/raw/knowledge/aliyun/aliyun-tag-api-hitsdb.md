# Lindorm（hitsdb）标签 API 文档

> 产品 code：`hitsdb` · 中文名：Lindorm
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：获取Lindorm实例和标签的绑定关系。
- 请求方式：POST,GET
- 版本：2020-06-15
- 文档：https://api.aliyun.com/document/hitsdb/2020-06-15/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 实例所属的地域ID，可调用[DescribeRegions](~~426062~~)接口获取。 |
| ResourceId | array | 否 | 资源ID列表。 |
| NextToken | string | 否 | 下一个查询开始Token，用来返回更多结果。  > 第一次查询不需要提供本参数，如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的**NextToken**值以继续查询。 |
| ResourceType | string | 是 | 资源类型，取值固定为**INSTANCE**。 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `RequestId`：请求ID。
- `TagResources`：资源列表。
- `NextToken`：下一个查询开始Token。  > 如果一次查询没有返回全部结果，则会返回本参数，您可以后续查询中传入本参数返回的值以继续查询。

**错误码**

- `Lindorm.Errorcode.MissingParameter`：You must specify ResourceId.N or Tags
- `Lindorm.Errorcode.NumberExceed.Tags`：The maximum number of Tags is exceeded.
- `Lindorm.Errorcode.NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded.
- `API.Forbidden`：The  API operation is forbidden in this environment.
- `Lindorm.Errorcode.OperationDenied`：You  are not authorized to operate on the specified resource.
- `Lindorm.Errorcode.ServiceLinkedRoleNoPermission`：No  permission to create service linked role.
- `Lindorm.Errorcode.InstanceNotFound`：The  instance is not found.

## TagResources

- 作用：为一个或多个Lindorm实例绑定标签。
- 请求方式：POST,GET
- 版本：2020-06-15
- 文档：https://api.aliyun.com/document/hitsdb/2020-06-15/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 实例所属的地域ID，可调用[DescribeRegions](~~426062~~)接口获取。 |
| ResourceType | string | 是 | 资源类型，取值固定为**INSTANCE**。 |
| ResourceId | array | 是 | 资源ID列表。 |
| Tag | array | 是 | 标签列表。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `Lindorm.Errorcode.ParameterInvaild`：The parameter is invalid.
- `Lindorm.Errorcode.InvalidParameter.TagValue`：The Tag.N.Value parameter is invalid.
- `Lindorm.Errorcode.InvalidParameter.TagKey`：The Tag.N.Key parameter is invalid.
- `Lindorm.Errorcode.Duplicate.TagKey`：The Tag.N.Key contains duplicate keys.
- `Lindorm.Errorcode.NumberExceed.ResourceIds`：The maximum number of ResourceIds is exceeded.
- `Lindorm.Errorcode.NumberExceed.Tags`：The maximum number of Tags is exceeded.
- `Lindorm.Errorcode.QuotaExceed.TagsPerResource`：The maximum number of tags for each resource is exceeded
- `Lindorm.Errorcode.OperationDenied`：You are not authorized to operate on the specified resource.
- `Lindorm.Errorcode.ServiceLinkedRoleNoPermission`：No permission to create service linked role.
- `Lindorm.Errorcode.InvalidResourceId`：The specified ResourceIds are not found in our records.

## UntagResources

- 作用：为Lindorm实例解绑标签。
- 说明：如果标签没有绑定到任何Lindorm实例，则该标签会被删除。
- 请求方式：POST,GET
- 版本：2020-06-15
- 文档：https://api.aliyun.com/document/hitsdb/2020-06-15/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值固定为**INSTANCE**。 |
| ResourceId | array | 是 | 实例ID列表。 |
| TagKey | array | 否 | 标签的键列表。 |
| All | boolean | 否 | 是否解绑实例上的所有标签，取值：  - **true**：解绑实例上的所有标签。 - **false**：不解绑实例上的所有标签。  > - 默认值为false。 - 如果同时传入TagKey和本参数，本参数不生效。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `Lindorm.Errorcode.ParameterInvaild`：The parameter is invalid.
- `Lindorm.Errorcode.InvalidParameter.TagKey`：The Tag.N.Key parameter is invalid.
- `Lindorm.Errorcode.Tags.ExceedLimitation`：The maximum number of Tags is exceeded.
- `Lindorm.Errorcode.Duplicate.TagKey`：The Tag.N.Key contains duplicate keys.
- `Lindorm.Errorcode.InvalidTagKey.Malformed`：The Tag.N.Key parameter is invalid.
- `Lindorm.Errorcode.ParameterInvaild.TagKeysOrDeleteAll`：The TagKeys or DeleteAll parameter is invalid.
- `Lindorm.Errorcode.InvalidResourceId.NotFound`：The specified ResourceIds are not found in our records.
- `Lindorm.Errorcode.NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed.
- `Lindorm.Errorcode.OperationDenied`：You are not authorized to operate on the specified resource.
- `Lindorm.Errorcode.ServiceLinkedRoleNoPermission`：No permission to create service linked role.
