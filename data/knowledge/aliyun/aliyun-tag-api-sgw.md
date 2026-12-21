# 云存储网关（sgw）标签 API 文档

> 产品 code：`sgw` · 中文名：云存储网关
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询一个或多个网关已经绑定的标签列表。
- 请求方式：POST,GET
- 版本：2018-05-11
- 文档：https://api.aliyun.com/document/sgw/2018-05-11/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，可以通过接口DescribeRegions查看可用的地域ID。 |
| ResourceRegionId | string | 否 | 资源区域ID。 |
| ResourceType | string | 是 | 资源类型定义。唯一取值：GATEWAY。 |
| NextToken | string | 否 | 用来返回更多结果。第一次查询不需要提供这个参数，如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的token继续查询。 |
| ResourceId | array | 否 | 网关ID列表, 可以同时查询N个网关的标签， >  > - ResourceId 和 Tag 不能同时为空，请至少填写其中一项。 |
| Tag | array | 否 | 标签。  >  > - ResourceId 和 Tag 不能同时为空，请至少填写其中一项。 |

**返回字段**

- `NextToken`：如果一次查询没有返回全部结果，则可在后续查询中传入前一次返回的token继续查询。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `MissingParameter.ResourceIds`：The parameter - ResourceIds.N should not be null.
- `MissingParameter.Tags`：The parameter - Tags should not be null.
- `Missing.TagKey`：The Tag.N.Key parameter is blank.
- `InvalidParameter.TagKey`：The Tag.N.Key parameter is invalid.
- `InvalidParameter.TagValue`：The Tag.N.Value parameter is invalid.
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `Duplicate.TagKey`：The Tag.N.Key contain duplicate key.
- `MissingParameter.TagOrResourceId`：The specified Tags and ResourcesIds are not allow to both empty.
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed , Valid : 50
- `NumberExceed.Tags`：The Tags parameter's number is exceed , Valid : 20

## TagResources

- 作用：为指定的网关创建并绑定标签。
- 说明：在实例数量较多的情况下，您可以创建多个标签，为实例绑定不同的标签对其进行分类，之后通过标签进行实例筛选。 - 标签由一对键（key）值（value）组成，键在同账号同地域下唯一，值无此限制。 - 若设置的标签不存在，则自动创建该标签并绑定到目标实例。 - 若实例已经绑定了有相同键的标签，则进行覆盖绑定。 - 每个实例最多可以绑定20个标签。 - 每次调用最多设置50个实例进行批量标签绑定。
- 请求方式：POST,GET
- 版本：2018-05-11
- 文档：https://api.aliyun.com/document/sgw/2018-05-11/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，可以通过接口DescribeRegions查看可用的地域ID。 |
| ResourceRegionId | string | 否 | 资源地域ID。 |
| ResourceType | string | 是 | 资源类型定义。唯一取值：GATEWAY。 |
| Tag | array | 是 | 标签信息。 |
| ResourceId | array | 是 | 网关ID列表。可以同时对N个实例绑定标签，N的取值范围为1~50。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `MissingParameter.ResourceIds`：The parameter - ResourceIds.N should not be null.
- `MissingParameter.Tags`：The parameter - Tags should not be null.
- `Missing.TagKey`：The Tag.N.Key parameter is blank.
- `InvalidParameter.TagKey`：The Tag.N.Key parameter is invalid.
- `InvalidParameter.TagValue`：The Tag.N.Value parameter is invalid.
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `Duplicate.TagKey`：The Tag.N.Key contain duplicate key.
- `MissingParameter.TagOrResourceId`：The specified Tags and ResourcesIds are not allow to both empty.
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed , Valid : 50
- `NumberExceed.Tags`：The Tags parameter's number is exceed , Valid : 20

## UntagResources

- 作用：为指定的网关解绑标签。
- 说明：调用该接口时，您需要注意： - 每次解绑的标签数量不能超过20个。 - 标签从一个实例解绑后，如果没有绑定到其它实例，则该标签自动被删除。
- 请求方式：POST,GET
- 版本：2018-05-11
- 文档：https://api.aliyun.com/document/sgw/2018-05-11/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，可以通过接口DescribeRegions查看可用的地域ID。 |
| ResourceRegionId | string | 否 | 资源地域ID。 |
| ResourceType | string | 是 | 资源类型定义。唯一取值：GATEWAY。 |
| All | boolean | 否 | 是否删除实例的全部标签，默认值为false。取值范围： - true。 - false。 |
| ResourceId | array | 是 | 资源ID列表。 |
| TagKey | array | 否 | 标签键。 >  > - 如果 All 字段未传递或设置为 false，则 TagKey 必须填写。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `MissingParameter.ResourceIds`：The parameter - ResourceIds.N should not be null.
- `MissingParameter.Tags`：The parameter - Tags should not be null.
- `Missing.TagKey`：The Tag.N.Key parameter is blank.
- `InvalidParameter.TagKey`：The Tag.N.Key parameter is invalid.
- `InvalidParameter.TagValue`：The Tag.N.Value parameter is invalid.
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `Duplicate.TagKey`：The Tag.N.Key contain duplicate key.
- `The specified ResourceId is not found in our records.`：The specified Tags and ResourcesIds are not allow to both empty.
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed , Valid : 50
- `NumberExceed.Tags`：The Tags parameter's number is exceed , Valid : 20
