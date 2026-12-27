# 云数据库 Tair（兼容 Redis）（r-kvstore）标签 API 文档

> 产品 code：`r-kvstore` · 中文名：云数据库 Tair（兼容 Redis）
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTags

- 作用：查询目标地域中所有的标签信息。
- 请求方式：POST,GET
- 版本：2015-01-01
- 文档：https://api.aliyun.com/document/r-kvstore/2015-01-01/DescribeTags

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceType | string | 否 | 资源类型，取值为**INSTANCE**或**instance**。 |
| NextToken | string | 否 | 下一个查询开始Token，用来返回更多结果。 > 第一次查询不需要提供本参数，如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的**NextToken**值以继续查询。 |

**返回字段**

- `NextToken`：下一个查询开始 Token。 > 如果一次查询没有返回全部结果，则会返回本参数，您可以后续查询中传入本参数的值以继续查询。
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

- 作用：查询云数据库 Tair（兼容 Redis）实例和标签的绑定关系。
- 说明：该API对应的控制台操作请参见[根据标签筛选实例](~~119160~~)和[查看实例绑定的标签](~~134038~~)。
- 请求方式：POST,GET
- 版本：2015-01-01
- 文档：https://api.aliyun.com/document/r-kvstore/2015-01-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 实例所属的地域ID。 |
| ResourceType | string | 是 | 资源类型，取值固定为**INSTANCE**。 |
| NextToken | string | 否 | 下一个查询开始Token，用来返回更多结果。 > 第一次查询不需要提供本参数，如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的**NextToken**值以继续查询。 |
| ResourceId | array | 否 | 实例ID列表。  > * 本参数和**Tag**参数两者中必须传入一项。 |
| Tag | array | 否 | 实例的标签信息。本参数和**ResourceId**参数两者中必须传入一项。 |

**返回字段**

- `NextToken`：如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的token继续查询。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `InvalidTagKey.Malformed`：The specified parameter Tag.n.Key or TagKey.n is not valid.
- `InvalidTagValue.Malformed`：The specified parameter Tag.n.Value is not valid.
- `InvalidParameter.ResourceId`：The specified parameter ResourceId.n is not valid.
- `MissParameter.TagOrResourceId`：The parameter Tag.n or ResourceId.n is needed.
- `InvalidParameter.Scope`：The specified parameter Scope is not valid.
- `NumberExceed.ResourceIds`：The ResourceIds parameter number is exceed.
- `NumberExceed.Tags`：The Tags parameter number is exceed.
- `Duplicate.TagKey`：The specified parameter Tag.n.Key is duplicated.
- `InvalidParameter.ResourceType`：The specified parameter ResourceType is not valid.
- `InvalidDbInstanceId.NotFound`：Specified instance does not exist.

## TagResources

- 作用：为一个或多个云数据库 Tair（兼容 Redis）实例绑定标签。
- 说明：在实例数量较多的情况下，您可以创建多个标签，为实例绑定不同的标签对其进行分类，之后通过标签进行实例筛选。  * 标签由一对键（key）值（value）组成，键在同账号同地域下唯一，值无此限制。 * 若设置的标签不存在，则自动创建该标签并绑定到目标实例。 * 若实例已经绑定了有相同键的标签，则进行覆盖绑定。 * 每个实例最多可以绑定20个标签。 * 每次调用最多设置50个实例进行批量标签绑定。  该API对应的控制台操作请参见[新建标签](~~118779~~)。
- 请求方式：POST,GET
- 版本：2015-01-01
- 文档：https://api.aliyun.com/document/r-kvstore/2015-01-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 实例所属的地域ID。 |
| ResourceType | string | 是 | 资源类型，取值固定为**INSTANCE**。 |
| ResourceId | array | 是 | 实例ID。 |
| Tag | array | 是 | 实例的标签信息。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NumberExceed.Tags`：The Tags parameter number is exceed, Valid is 20.
- `InvalidTagKey.Malformed`：The specified parameter Tag.n.Key or TagKey.n is not valid.
- `InvalidTagValue.Malformed`：The specified parameter Tag.n.Value is not valid.
- `InvalidParameter.ResourceId`：The specified parameter ResourceId.n is not valid.
- `MissParameter.TagOrResourceId`：The parameter Tag.n or ResourceId.n is needed.
- `InvalidParameter.Scope`：The specified parameter Scope is not valid.
- `NumberExceed.ResourceIds`：The ResourceIds parameter number is exceed.
- `NumberExceed.CustomTags`：The Custom Tags parameter number is exceed. Valid is 20.
- `Duplicate.TagKey`：The specified parameter Tag.n.Key is duplicated.
- `InvalidParameter.ResourceType`：The specified parameter ResourceType is not valid.

## UntagResources

- 作用：将标签从云数据库 Tair（兼容 Redis）实例解绑。
- 说明：* 每次解绑的标签数量不能超过20个； * 标签从一个实例解绑后，如果没有绑定到其它实例，则该标签自动被删除。  该API对应的控制台操作请参见[解绑标签](~~119157~~)。
- 请求方式：POST,GET
- 版本：2015-01-01
- 文档：https://api.aliyun.com/document/r-kvstore/2015-01-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，可调用[DescribeRegions](~~473763~~)查询。 |
| ResourceType | string | 是 | 资源类型，取值：**INSTANCE**。 |
| All | boolean | 否 | 是否解绑实例上的所有标签，取值： * **true**：解绑实例上的所有标签。 * **false**：不解绑实例上的所有标签，默认值。  > 如果同时设置了**TagKey.N**和本参数，则本参数不生效。 |
| ResourceId | array | 是 | 实例ID列表。 |
| TagKey | array | 否 | 标签键列表。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidTagKey.Malformed`：The specified parameter Tag.n.Key or TagKey.n is not valid.
- `InvalidTagValue.Malformed`：The specified parameter Tag.n.Value is not valid.
- `InvalidParameter.ResourceId`：The specified parameter ResourceId.n is not valid.
- `MissParameter.TagOrResourceId`：The parameter Tag.n or ResourceId.n is needed.
- `InvalidParameter.Scope`：The specified parameter Scope is not valid.
- `NumberExceed.ResourceIds`：The ResourceIds parameter number is exceed.
- `NumberExceed.Tags`：The Tags parameter number is exceed.
- `Duplicate.TagKey`：The specified parameter Tag.n.Key is duplicated.
- `InvalidParameter.ResourceType`：The specified parameter ResourceType is not valid.
- `InvalidDbInstanceId.NotFound`：Specified instance does not exist.
