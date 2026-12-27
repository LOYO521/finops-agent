# 弹性伸缩 ESS（ess）标签 API 文档

> 产品 code：`ess` · 中文名：弹性伸缩 ESS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：调用API ListTagKeys查询弹性伸缩资源标签键的列表，有利于您对弹性伸缩资源进行分类、识别以及监控等，提供更灵活和便捷的资源管理。
- 请求方式：POST,GET
- 版本：2022-02-22
- 文档：https://api.aliyun.com/document/ess/2022-02-22/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 弹性伸缩资源所属地域的ID。 |
| ResourceType | string | 是 | 弹性伸缩资源类型。取值：`scalinggroup`，表示标签绑定的对象是伸缩组。 |
| NextToken | string | 否 | 下一个查询开始的Token，该参数值为空表示没有下一个。 |
| PageSize | integer | 否 | 分页查询时设置的每页行数。最大值：50。  默认值：10。 |

**返回字段**

- `NextToken`：下一个查询开始的Token，该参数值为空表示没有下一个。
- `RequestId`：请求ID。
- `PageSize`：查询时设置的每页行数。
- `Keys`：标签键信息。

## ListTagResources

- 作用：调用API ListTagResources查询一个或多个弹性伸缩资源已经绑定的标签列表，可以帮助您更好地分类和管理弹性伸缩资源的使用情况，实现资源的自动化管理和权限控制等目标。
- 说明：- 请求参数中至少指定一个参数：`ResourceIds`或者`Tags`（即`Tags.Key`与`Tags.Value`），用以确定查询对象。 - 如果同时指定参数`ResourceIds`和`Tags`时，返回结果中仅包含同时满足这两个条件的弹性伸缩资源。
- 请求方式：POST,GET
- 版本：2022-02-22
- 文档：https://api.aliyun.com/document/ess/2022-02-22/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。您可以调用[DescribeRegions](~~2679950~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型，目前仅支持伸缩组。取值：scalinggroup。 |
| NextToken | string | 否 | 下一个查询开始的Token。 |
| ResourceIds | array | 否 | 资源ID。 |
| Tags | array | 否 | 标签信息的集合。 |

**返回字段**

- `NextToken`：下一个查询开始的Token。
- `RequestId`：请求ID。
- `TagResources`：由资源及其标签组成的集合，包含了资源ID、资源类型和标签键值等信息。

## ListTagValues

- 作用：调用API ListTagValues查询弹性伸缩资源标签键对应的标签值，能够帮助您更好地了解弹性伸缩资源，实现资源的有效分类和管理。
- 请求方式：POST,GET
- 版本：2022-02-22
- 文档：https://api.aliyun.com/document/ess/2022-02-22/ListTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 弹性伸缩资源所属地域的ID。 |
| ResourceType | string | 是 | 弹性伸缩资源类型。取值：scalinggroup，表示标签绑定的对象是伸缩组。 |
| NextToken | string | 否 | 下一个查询开始的Token，NextToken为空表示没有下一个。 |
| PageSize | integer | 否 | 分页查询时设置的每页行数。最大值：50。  默认值：10。 |
| Key | string | 是 | 标签键。 |

**返回字段**

- `NextToken`：下一个查询开始的Token，NextToken为空表示没有下一个。
- `RequestId`：请求ID。
- `PageSize`：输入时设置的每页行数。
- `Values`：标签值信息。

## TagResources

- 作用：调用API TagResources为指定的弹性伸缩资源列表统一创建并绑定标签，可以帮助您更好地管理和分类资源，通过标签了解资源使用情况，提高资源利用率。
- 说明：- 伸缩组最多支持绑定20个标签。   >绑定标签前，阿里云会校验资源已有标签数量，超过限制值时返回报错信息。 - 如果`Tags.Propagate`参数设置为`true`时，伸缩组设置的标签只会同步传播到伸缩组中新创建的实例上，而不会传播到已经在伸缩组中运行的实例上。 - 如果伸缩配置设置了标签，且将伸缩组设置的标签进行传播，则即将创建的实例标签预期如下：      - 包含伸缩配置与伸缩组设置传播的所有标签。     - 如果伸缩配置设置的标签与伸缩组传播的标签具有相同的标签键，则伸缩组传播的标签会被伸缩配置设置的标签覆盖。
- 请求方式：POST,GET
- 版本：2022-02-22
- 文档：https://api.aliyun.com/document/ess/2022-02-22/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。您可以调用[DescribeRegions](~~25609~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型定义，目前仅支持伸缩组。取值：scalinggroup。 |
| ResourceIds | array | 是 | 资源ID。 |
| Tags | array | 是 | 资源的标签信息。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：调用API UntagResources为指定的弹性伸缩资源列表统一解绑标签，可以简化资源管理、提高系统性能优化、降低安全风险。解绑标签后，如果该标签没有绑定其他任何资源，则会被自动删除。
- 请求方式：POST,GET
- 版本：2022-02-22
- 文档：https://api.aliyun.com/document/ess/2022-02-22/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。您可以调用[DescribeRegions](~~25609~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型，目前仅支持伸缩组。取值：scalinggroup。 |
| All | boolean | 否 | 是否解绑资源上全部的标签。当请求参数中未设置`TagKeys`时，该参数才有效。取值范围： - true：解绑资源上的全部标签。 - false：不解绑资源上的全部标签。  默认值：false。 |
| ResourceIds | array | 是 | 资源ID。 |
| TagKeys | array | 否 | 资源的标签键。 |

**返回字段**

- `RequestId`：请求ID。
