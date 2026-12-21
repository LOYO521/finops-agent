# VPC 对等连接（vpcpeer）标签 API 文档

> 产品 code：`vpcpeer` · 中文名：VPC 对等连接
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources接口查询对等连接已经绑定的标签列表。
- 说明：- 请求中至少指定参数**ResourceId.N**或**Tag.N**（**Tag.N.Key**与**Tag.N.Value**），以确定检索对象。 - **Tag.N**是资源的标签，由一个键值对组成。仅指定**Tag.N.Key**时，则返回该标签键关联的所有标签值。仅指定**Tag.N.Value**会报错。 - 如果您同时指定**Tag.N**和**ResourceId.N**筛选标签，则**ResourceId.N**必须满足所有输入的标签键值对。 - 如果您同时指定多个标签键值对，返回结果为同时包含被指定的多个键值对的资源。
- 请求方式：POST,GET
- 版本：2022-01-01
- 文档：https://api.aliyun.com/document/vpcpeer/2022-01-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。取值：**PeerConnection**，VPC对等连接。 |
| ResourceId | array | 否 | 资源ID。最多支持20个资源ID。 |
| Tag | array | 否 | 标签信息。 |
| MaxResults | integer | 否 | 分批次查询时每次显示的条目数。取值范围：**1**~**50**，默认值：**50**。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值：  - 第一次查询和没有下一次查询时，均无需填写。  - 如果有下一次查询，取值为上一次API调用返回的**NextToken**值。 |
| RegionId | string | 是 | 资源所属的地域ID。  您可以通过调用[DescribeRegions](~~36063~~)接口获取地域ID。 |
| Category | string | 否 | 标签类型。 - All(默认值)  - Custom  - System |

**返回字段**

- `RequestId`：请求ID。
- `TagResources`：绑定标签的资源信息。
- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `MaxResults`：分批次查询时每次显示的条目数。

**错误码**

- `InvalidTagKey`：The tag keys are not valid.
- `NumberExceed.Tags`：The maximum number of tags is exceeded.
- `NumberExceed.ResourceIds`：The maximum number of resource IDs is exceeded.
- `Forbidden.TagKeys`：The tag key cannot be operated by the request.
- `Forbidden.TagKey.Duplicated`：The specified tag key already exists.
- `InvalidInstanceIds.NotFound`：The instance IDs are not found.
- `InvalidInstanceType.NotFound`：The instance type is not found.
- `BothEmpty.TagsAndResources`：The specified Tags and ResourcesIds are not allow to both empty.

## TagResources

- 作用：调用TagResources接口为指定的VPC对等连接统一创建并绑定标签。
- 说明：标签是您为实例分配的标记，每个标签都由一对键值对（Key-Value）组成。标签的使用说明如下：  - 一个实例上的每条标签的标签键（Key）必须唯一。 - 不支持未绑定实例的空标签存在，标签必须绑定在实例上。 - 不同地域下的标签信息不互通。       例如在华东1（杭州）地域创建的标签在华东2（上海）地域不可见。  - 同账号同地域下，不同VPC对等连接的实例标签信息互通。          例如在同账号同地域下，VPC对等连接实例绑定了某个标签，那么您可以在其他VPC对等连接实例的编辑标签页面，直接选择将该标签绑定到实例上，而无需手动输入标签的键值信息。您可以修改标签的键和值，也可以随时删除实例的标签。如果删除实例，绑定实例的所有标签也会被删除。  - 单个实例最多可绑定20条标签。绑定标签前，阿里云会校验资源已有标签数量。超过限制值后返回报错信息。
- 请求方式：POST,GET
- 版本：2022-01-01
- 文档：https://api.aliyun.com/document/vpcpeer/2022-01-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源ID，最多支持输入20个资源ID。 |
| Tag | array | 是 | 标签信息。 |
| ResourceType | string | 是 | 资源类型。取值：**PeerConnection**，表示VPC对等连接。 |
| ClientToken | string | 否 | 客户端Token，用于保证请求的幂等性。  从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken只支持ASCII字符。  > 若您未指定，则系统自动使用API请求的**RequestId**作为**ClientToken**标识。每次API请求的**RequestId**不一样。 |
| RegionId | string | 是 | 要创建并绑定标签的资源所在的地域ID。  您可以通过调用[DescribeRegions](~~36063~~)接口获取地域ID。 |

**返回字段**

- `RequestId`：请求ID。
- `Success`：是否创建并绑定成功。取值：  - **true**：创建并绑定成功。 - **false**：创建并绑定失败。

**错误码**

- `NumberExceed.Tags`：The maximum number of tags is exceeded.
- `NumberExceed.ResourceIds`：The maximum number of resource IDs is exceeded.
- `Forbidden.TagKeys`：The tag key cannot be operated by the request.
- `Forbidden.TagKey.Duplicated`：The specified tag key already exists.
- `InvalidInstanceIds.NotFound`：The instance IDs are not found.
- `InvalidInstanceType.NotFound`：The instance type is not found.
- `IllegalParam.TagKey`：The param of Tag.Key is illegal.
- `IllegalParam.TagValue`：The param of Tag.Value is illegal.

## UnTagResources

- 作用：调用UnTagResources接口为指定的VPC对等连接统一解绑标签。
- 请求方式：POST,GET
- 版本：2022-01-01
- 文档：https://api.aliyun.com/document/vpcpeer/2022-01-01/UnTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源ID。最多支持解绑20个资源ID。 |
| TagKey | array | 否 | 要解绑的标签键。最多支持输入20个标签键。如需传入该值，可以输入空字符串。   最多支持128个字符，不能以`aliyun`和`acs:`开头，不能包含`http://`或者`https://`。 |
| All | boolean | 否 | 是否解绑资源的所有标签。取值： - **true**：解除资源的所有标签。 - **false**（默认值）：不解除资源的所有标签。 |
| ResourceType | string | 是 | 资源类型。取值：**PeerConnection**，VPC对等连接。 |
| ClientToken | string | 否 | 客户端Token，用于保证请求的幂等性。  从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken只支持ASCII字符。  > 若您未指定，则系统自动使用API请求的**RequestId**作为**ClientToken**标识。每次API请求的**RequestId**不一样。 |
| RegionId | string | 是 | 标签所在的地域ID。   您可以通过调用[DescribeRegions](~~36063~~)接口获取地域ID。 |

**返回字段**

- `RequestId`：请求ID。
- `Success`：是否解绑成功。取值：  - **true**：创建并绑定成功。 - **false**：创建并绑定失败。

**错误码**

- `NumberExceed.Tags`：The maximum number of tags is exceeded.
- `NumberExceed.ResourceIds`：The maximum number of resource IDs is exceeded.
- `Forbidden.TagKeys`：The tag key cannot be operated by the request.
- `Forbidden.TagKey.Duplicated`：The specified tag key already exists.
- `InvalidInstanceIds.NotFound`：The instance IDs are not found.
- `InvalidInstanceType.NotFound`：The instance type is not found.
