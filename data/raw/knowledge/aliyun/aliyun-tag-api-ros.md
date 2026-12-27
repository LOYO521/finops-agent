# 资源编排 ROS（ros）标签 API 文档

> 产品 code：`ros` · 中文名：资源编排 ROS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：在一个阿里云地域下查询资源栈或模板的标签键。
- 说明：本文将提供一个示例，为您查询杭州地域资源栈已绑定标签的标签键。
- 请求方式：POST,GET
- 版本：2019-09-10
- 文档：https://api.aliyun.com/document/ros/2019-09-10/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 标签键所属的地域ID。您可以调用[DescribeRegions](~~131035~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型定义。取值：  - stack：资源栈。    - stackgroup：资源栈组。  - template：模板。  - templatescratch：资源场景。 |
| NextToken | string | 否 | 下一个查询开始的Token。 |

**返回字段**

- `NextToken`：下一个查询开始的Token。
- `RequestId`：请求ID。
- `Keys`：标签键列表。

## ListTagResources

- 作用：在一个阿里云地域下查询模板或资源栈中一个或多个资源已经绑定的标签。
- 说明：### 使用说明  - 请求中至少指定ResourceId或者Tag（Key与Value）其中一个参数，以确定查询对象。  - 同时指定ResourceId和Tag时，返回结果中仅包含同时满足这两个条件的ROS资源。     本文将提供一个示例，为您查询杭州地域ID为`6bc589b5-9c02-4944-8fc3-f3624234****`的资源栈已经绑定的标签。
- 请求方式：POST,GET
- 版本：2019-09-10
- 文档：https://api.aliyun.com/document/ros/2019-09-10/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 标签所属的地域ID。您可以调用[DescribeRegions](~~131035~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型。取值：  - stack：资源栈。    - stackgroup：资源栈组。  - template：模板。  - templatescratch：资源场景。 |
| NextToken | string | 否 | 下一个查询开始的Token。 |
| ResourceId | array | 否 | 资源ID。 |
| Tag | array | 否 | 资源的标签。最多支持指定20个标签。 |

**返回字段**

- `NextToken`：下一个查询开始的Token。
- `RequestId`：请求ID。
- `TagResources`：资源绑定的标签信息。

## ListTagValues

- 作用：在一个阿里云地域下查询模板或资源栈中指定标签键对应的标签值。
- 说明：本文将提供一个示例，为您查询杭州地域资源栈已绑定标签的标签键`TagKey1`对应的标签值。
- 请求方式：POST,GET
- 版本：2019-09-10
- 文档：https://api.aliyun.com/document/ros/2019-09-10/ListTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 标签值所属的地域ID。您可以调用[DescribeRegions](~~131035~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型定义。取值：  - stack：资源栈。    - stackgroup：资源栈组。  - template：模板。  - templatescratch：资源场景。 |
| NextToken | string | 否 | 下一个查询开始的Token。 |
| Key | string | 是 | 标签键。 |

**返回字段**

- `NextToken`：下一个查询开始的Token。
- `RequestId`：请求ID。
- `Values`：标签值。

## TagResources

- 作用：指定一个或多个资源创建并绑定标签。
- 说明：本文将提供一个示例，为杭州地域ID为`7fee80e1-8c48-4c2f-8300-0f6dc40b****`的资源栈创建并绑定标签，标签键为`FinanceDept`、标签值为`FinanceJoshua`。
- 请求方式：POST,GET
- 版本：2019-09-10
- 文档：https://api.aliyun.com/document/ros/2019-09-10/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 标签所属的地域ID。您可以调用[DescribeRegions](~~131035~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型。取值：  - stack：资源栈。    - stackgroup：资源栈组。  - template：模板。  - templatescratch：资源场景。 |
| ResourceId | array | 是 | 资源ID。 |
| Tag | array | 是 | 资源的标签。最多支持指定20个标签。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：为指定的一个或多个资源统一解绑并删除标签。
- 说明：本文将提供一个示例，为杭州地域ID为`46ec7b78-9d5e-4b21-aefd-448c90aa****`的资源栈解绑全部标签。
- 请求方式：POST,GET
- 版本：2019-09-10
- 文档：https://api.aliyun.com/document/ros/2019-09-10/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 标签所属的地域ID。您可以调用[DescribeRegions](~~131035~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型定义。取值：  - stack：资源栈。    - stackgroup：资源栈组。  - template：模板。  - templatescratch：资源场景。 |
| All | boolean | 否 | 是否解绑资源上全部的标签，当请求中未设置TagKey.N时该参数有效。取值：    - true：解绑资源上全部的标签。    - false（默认值）：解绑资源上指定的标签。 |
| ResourceId | array | 是 | 资源ID。  > 当ResourceType取值为stackgroup时，资源ID需指定资源栈组名称。 |
| TagKey | array | 否 | 资源的标签值。N的取值范围：1~20。 |

**返回字段**

- `RequestId`：请求ID。
