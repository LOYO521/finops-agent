# 云数据库 MongoDB（dds）标签 API 文档

> 产品 code：`dds` · 中文名：云数据库 MongoDB
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTags

- 作用：调用DescribeTags接口查询云数据库MongoDB指定地域的所有标签信息。
- 请求方式：POST,GET
- 版本：2015-12-01
- 文档：https://api.aliyun.com/document/dds/2015-12-01/DescribeTags

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。您可以通过调用[DescribeRegions](~~61933~~)接口查询。 |
| ResourceType | string | 否 | 资源类型，取值固定为**INSTANCE**。 |
| ResourceGroupId | string | 否 | 资源组ID。 |
| NextToken | string | 否 | 下一个查询开始Token，用来返回更多结果。 >第一次查询不需要提供本参数，如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的NextToken值以继续查询。 |

**返回字段**

- `NextToken`：下一个查询开始Token。 >如果一次查询没有返回全部结果，则会返回本参数，您可以后续查询中传入本参数的值以继续查询。
- `RequestId`：请求ID。
- `Tags`：标签信息。

**错误码**

- `InvalidTagKey.Malformed`：The specified parameter 'Tag.n.Key' or 'TagKey.n' is not valid.
- `InvalidTagValue.Malformed`：The specified parameter 'Tag.n.Value' is not valid.
- `InvalidParameter.ResourceId`：The specified parameter 'ResourceId.n' is not valid.
- `MissParameter.TagOrResourceId`：The parameter 'Tag.n'' or 'ResourceId.n' is needed.
- `InvalidParameter.Scope`：The specified parameter 'Scope' is not valid.
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed.
- `NumberExceed.Tags`：The Tags parameter's number is exceed.
- `Duplicate.TagKey`：The specified parameter 'Tag.n.Key' is duplicated.
- `InvalidParameter.ResourceType`：The specified parameter 'ResourceType' is not valid.
- `InvalidDbInstanceId.NotFound`：Specified instance does not exist.

## ListTagResources

- 作用：查询MongoDB实例和标签的绑定关系。
- 请求方式：POST,GET
- 版本：2015-12-01
- 文档：https://api.aliyun.com/document/dds/2015-12-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 实例所属的地域ID，您可以调用[DescribeDBInstanceAttribute](~~62010~~)接口查询。 |
| ResourceType | string | 是 | 资源类型，取值固定为**INSTANCE**。 |
| NextToken | string | 否 | 下一个查询开始Token，用来返回更多结果。 > 第一次查询不需要提供本参数，如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的**NextToken**值以继续查询。 |
| ResourceId | array | 否 | 实例ID。 > - **N**表示传入第几个实例ID。例如：**ResourceId.1**表示传入第一个实例ID；**ResourceId.2**表示传入第二个实例ID。 > - 本参数和**Tag.N.Key**参数两者中必须传入一项。 |
| Tag | array | 否 | 标签信息列表。 |

**返回字段**

- `NextToken`：下一个查询开始Token。 > 如果一次查询没有返回全部结果，则会返回本参数，您可以后续查询中传入本参数返回的值以继续查询。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `InvalidTagKey.Malformed`：The specified parameter 'Tag.n.Key' or 'TagKey.n' is not valid.
- `InvalidTagValue.Malformed`：The specified parameter 'Tag.n.Value' is not valid.
- `InvalidParameter.ResourceId`：The specified parameter 'ResourceId.n' is not valid.
- `MissParameter.TagOrResourceId`：The parameter 'Tag.n'' or 'ResourceId.n' is needed.
- `InvalidParameter.Scope`：The specified parameter 'Scope' is not valid.
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed.
- `NumberExceed.Tags`：The Tags parameter's number is exceed.
- `Duplicate.TagKey`：The specified parameter 'Tag.n.Key' is duplicated.
- `InvalidParameter.ResourceType`：The specified parameter 'ResourceType' is not valid.
- `InvalidDbInstanceId.NotFound`：Specified instance does not exist.

## TagResources

- 作用：为一个或多个MongoDB实例绑定标签。
- 说明：在实例数量较多的情况下，您可以创建多个标签，为实例绑定不同的标签对其进行分类，后续可通过标签筛选实例。 - 标签由一对键（key）值（value）组成，键在同账号同地域下唯一，值无此限制。 - 若设置的标签不存在，则自动创建该标签并绑定到目标实例。 - 若实例已经绑定了有相同键的标签，则会覆盖绑定。 - 每个实例最多可以绑定20个标签。 - 每次调用最多可以对50个实例执行批量标签绑定。
- 请求方式：POST,GET
- 版本：2015-12-01
- 文档：https://api.aliyun.com/document/dds/2015-12-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 实例所属的地域ID，您可以调用[DescribeDBInstanceAttribute](~~62010~~)接口查询。 |
| ResourceType | string | 是 | 资源类型，取值固定为**INSTANCE**。 |
| ResourceGroupId | string | 否 | 资源组ID。 |
| ResourceId | array | 是 | 实例和标签信息列表。 |
| Tag | array | 是 | 标签信息列表。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidTagKey.Malformed`：The specified parameter 'Tag.n.Key' or 'TagKey.n' is not valid.
- `InvalidTagValue.Malformed`：The specified parameter 'Tag.n.Value' is not valid.
- `InvalidParameter.ResourceId`：The specified parameter 'ResourceId.n' is not valid.
- `MissParameter.TagOrResourceId`：The parameter 'Tag.n'' or 'ResourceId.n' is needed.
- `InvalidParameter.Scope`：The specified parameter 'Scope' is not valid.
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed.
- `NumberExceed.Tags`：The Tags parameter's number is exceed.
- `NumberExceed.CustomTags`：The Custom Tags parameter's number is exceed. Valid 20.
- `Duplicate.TagKey`：The specified parameter 'Tag.n.Key' is duplicated.
- `InvalidParameter.ResourceType`：The specified parameter 'ResourceType' is not valid.

## UntagResources

- 作用：如果该标签没有绑定到其他实例，则该标签会被删除。
- 说明：> - 单次解绑的标签数量不能超过20个。 > - 当某个标签从所有绑定的实例中解绑后，该标签会被自动删除。
- 请求方式：POST,GET
- 版本：2015-12-01
- 文档：https://api.aliyun.com/document/dds/2015-12-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 实例所属的地域ID，您可以调用[DescribeDBInstanceAttribute](~~62010~~)接口查询。 |
| ResourceType | string | 是 | 资源类型，取值固定为**INSTANCE**。 |
| All | boolean | 否 | 是否解绑实例上的所有标签，取值： - **true**：解绑实例上的所有标签。 - **false**：不解绑实例上的所有标签。  > - 默认值为**false**。 > - 如果同时传入**TagKey**和本参数，本参数不生效。 |
| ResourceGroupId | string | 否 | 资源组ID。 |
| ResourceId | array | 是 | 实例ID列表。 |
| TagKey | array | 否 | 资源的标签键列表。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidTagKey.Malformed`：The specified parameter 'Tag.n.Key' or 'TagKey.n' is not valid.
- `InvalidTagValue.Malformed`：The specified parameter 'Tag.n.Value' is not valid.
- `InvalidParameter.ResourceId`：The specified parameter 'ResourceId.n' is not valid.
- `MissParameter.TagOrResourceId`：The parameter 'Tag.n'' or 'ResourceId.n' is needed.
- `InvalidParameter.Scope`：The specified parameter 'Scope' is not valid.
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed.
- `NumberExceed.Tags`：The Tags parameter's number is exceed.
- `Duplicate.TagKey`：The specified parameter 'Tag.n.Key' is duplicated.
- `InvalidParameter.ResourceType`：The specified parameter 'ResourceType' is not valid.
- `InvalidDbInstanceId.NotFound`：Specified instance does not exist.
