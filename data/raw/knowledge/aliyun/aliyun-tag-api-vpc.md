# 专有网络 VPC（vpc）标签 API 文档

> 产品 code：`vpc` · 中文名：专有网络 VPC
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTagKeys

- 作用：调用DescribeTagKeys接口返回标签键。
- 请求方式：POST,GET
- 版本：2016-04-28
- 文档：https://api.aliyun.com/document/vpc/2016-04-28/DescribeTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 否 | 资源类型。取值：  - **VPC**：专有网络实例。 - **VSWITCH**：交换机实例。 - **ROUTETABLE**：路由表实例。 - **EIP**：弹性公网IP实例。 - **VpnGateWay**：VPN网关实例。 - **NATGATEWAY**：NAT网关实例。 - **COMMONBANDWIDTHPACKAGE**：共享带宽实例。 |
| Keyword | string | 否 | 标签键。 |
| RegionId | string | 是 | 资源所属的地域ID。  您可以通过调用[DescribeRegions](~~36063~~)接口获取地域ID。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值： - 第一次查询和没有下一次查询时，均无需填写。 - 如果有下一次查询，取值为上一次API调用返回的NextToken值。 |
| MaxResult | integer | 否 | 分页大小，取值范围：1~50，默认值：50。 |
| ResourceId | array | 否 | 资源ID。最多支持输入50个资源ID。 |

**返回字段**

- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `RequestId`：请求ID。
- `TagKeys`：

**错误码**

- `BothEmpty.TagsAndResources`：The specified Tags and ResourcesIds are not allow to both empty.
- `MissingParameter.TagKey`：The input parameter TagKey that is mandatory for processing this request is not supplied.
- `MissingParameter.TagValue`：The input parameter TagValue that is mandatory for processing this request is not supplied.
- `InvalidTagKey`：The tag keys are not valid.
- `InvalidTagValue`：The tag values are not valid.
- `MissingParam`：%s
- `InvalidInstanceType.NotFound`：The instance type is not found
- `InvalidInstanceIds.NotFound`：The instanceIds are not found
- `Forbidden.TagKeys`：The request do not allow to operate the tag keys
- `QuotaExceeded.TagNum`：Custom Tags quota exceeded

## DescribeTags

- 作用：调用DescribeTags接口查询满足筛选条件的标签列表。
- 说明：- 请求中至少指定参数**ResourceId.N**或**Tag.N**（**Tag.N.Key**与**Tag.N.Value**），以确定检索对象。  - **Tag.N**是资源的标签，由一个键值对组成。仅指定**Tag.N.Key**时，则返回该标签键关联的所有标签值。仅指定**Tag.N.Value**会报错。  - 如果您同时指定**Tag.N**和**ResourceId.N**筛选标签，则**ResourceId.N**须满足任意输入的标签键值对。  - 如果您同时指定多个标签键值对，返回结果为所有满足任意标签值对的标签。
- 请求方式：POST,GET
- 版本：2016-04-28
- 文档：https://api.aliyun.com/document/vpc/2016-04-28/DescribeTags

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 否 | 资源类型。取值： - **VPC**：表示资源类型为专有网络实例。 - **VSWITCH**：表示资源类型为交换机实例。 - **ROUTETABLE**：表示资源类型为路由表实例。 - **EIP**：表示资源类型为弹性公网IP实例。 - **VPNGATEWAY**：表示资源类型为VPN网关实例。 - **NATGATEWAY**：表示资源类型为NAT网关实例。 - **COMMONBANDWIDTHPACKAGE**：表示资源类型为共享带宽实例。 - **PREFIXLIST**：表示资源类型为前缀列表实例。 - **PUBLICIPADDRESSPOOL**：表示资源类型为IP地址池 |
| RegionId | string | 是 | 资源所属的地域ID。  您可以通过调用[DescribeRegions](~~36063~~)接口获取地域ID。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值： - 第一次查询和没有下一次查询时，均无需填写。 - 如果有下一次查询，取值为上一次API调用返回的NextToken值。 |
| MaxResult | integer | 否 | 分页大小，取值范围：1~50，默认值：50。 |
| ResourceId | array | 否 | 资源ID。最多支持输入50个资源ID。 |
| Tag | array | 否 | 资源的标签集合。 |

**返回字段**

- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `BothEmpty.TagsAndResources`：The specified Tags and ResourcesIds are not allow to both empty.
- `MissingParameter.TagKey`：The input parameter TagKey that is mandatory for processing this request is not supplied.
- `MissingParameter.TagValue`：The input parameter TagValue that is mandatory for processing this request is not supplied.
- `InvalidTagKey`：The tag keys are not valid.
- `InvalidTagValue`：The tag values are not valid.
- `MissingParam`：%s
- `InvalidInstanceType.NotFound`：The instance type is not found
- `InvalidInstanceIds.NotFound`：The instanceIds are not found
- `Forbidden.TagKeys`：The request do not allow to operate the tag keys
- `QuotaExceeded.TagNum`：Custom Tags quota exceeded

## ListTagResources

- 作用：查询云资源已经绑定的标签列表。
- 说明：- 请求中至少指定参数**ResourceId.N**或**Tag.N**（**Tag.N.Key**与**Tag.N.Value**），以确定检索对象。  - **Tag.N**是资源的标签，由一个键值对组成。仅指定**Tag.N.Key**时，则返回该标签键关联的所有标签值。仅指定**Tag.N.Value**会报错。  - 如果您同时指定**Tag.N**和**ResourceId.N**筛选标签，则**ResourceId.N**必须满足所有输入的标签键值对。  - 如果您同时指定多个标签键值对，返回结果为同时包含被指定的多个键值对的资源。
- 请求方式：POST,GET
- 版本：2016-04-28
- 文档：https://api.aliyun.com/document/vpc/2016-04-28/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。取值： - **VPC**：表示资源类型为专有网络实例。 - **VSWITCH**：表示资源类型为交换机实例。 - **ROUTETABLE**：表示资源类型为路由表实例。 - **EIP**：表示资源类型为弹性公网IP实例。 - **VPNGATEWAY**：表示资源类型为VPN网关实例。 - **NATGATEWAY**：表示资源类型为NAT网关实例。 - **COMMONBANDWIDTHPACKAGE**：表示资源类型为共享带宽实例。 - **PREFIXLIST**：表示资源类型为前缀列表实例。 - **PUBLICIPADDRESSPOOL**：表示资源类型为IP地址池 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值：  - 第一次查询和没有下一次查询时，均无需填写。  - 如果有下一次查询，取值为上一次API调用返回的**NextToken**值。 |
| MaxResults | integer | 否 | 分页大小，取值范围：**1**~**50**，默认值：**50**。 |
| ResourceId | array | 否 | 资源ID。最多支持50个资源ID。 |
| RegionId | string | 是 | 资源所属的地域ID。  您可以通过调用[DescribeRegions](~~36063~~)接口获取地域ID。 |
| Tag | array | 否 | 标签信息。 |

**返回字段**

- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `InvalidTagKey`：The tag keys are not valid.
- `InvalidTagValue`：The tag values are not valid.
- `MissingParam`：%s
- `InvalidInstanceType.NotFound`：The instance type is not found
- `InvalidInstanceIds.NotFound`：The instanceIds are not found
- `Forbidden.TagKeys`：The request do not allow to operate the tag keys
- `QuotaExceeded.TagNum`：Custom Tags quota exceeded
- `Forbidden.NotAllowedCategary`：The System tag is not valid
- `Forbidden.TagKey.Duplicated`：The specified tag key already exists.
- `SizeLimitExceeded.TagNum`：The maximum number of tags is exceeded.

## TagResources

- 作用：为指定的资源统一创建并绑定标签。
- 说明：标签是您为实例分配的标记，每个标签都由一对键值对（Key-Value）组成。标签的使用说明如下：   - 一个实例上的每条标签的标签键（Key）必须唯一。  - 不支持未绑定实例的空标签存在，标签必须绑定在实例上。  - 不同地域下的标签信息不互通。       例如在华东1（杭州）地域创建的标签在华东2（上海）地域不可见。  - 同账号同地域下，专有网络、路由表、交换机和弹性公网IP的标签信息互通。       例如在同账号同地域下，专有网络绑定了某个标签，那么您可以在交换机、路由表或弹性公网IP的编辑标签页面，直接选择将该标签绑定到实例上，而无需手动输入标签的键值信息。您可以修改标签的键和值，也可以随时删除实例的标签。如果删除实例，绑定实例的所有标签也会被删除。  - 单个实例最多可绑定20条标签。绑定标签前，阿里云会校验资源已有标签数量。超过限制值后返回报错信息。
- 请求方式：POST,GET
- 版本：2016-04-28
- 文档：https://api.aliyun.com/document/vpc/2016-04-28/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值： - **VPC**：表示资源类型为专有网络实例。 - **VSWITCH**：表示资源类型为交换机实例。 - **ROUTETABLE**：表示资源类型为路由表实例。 - **EIP**：表示资源类型为弹性公网IP实例。 - **VPNGATEWAY**：表示资源类型为VPN网关实例。 - **NATGATEWAY**：表示资源类型为NAT网关实例。 - **COMMONBANDWIDTHPACKAGE**：表示资源类型为共享带宽实例。 - **PREFIXLIST**：表示资源类型为前缀列表实例。 - **PUBLICIPADDRESSPOOL**：表示资源类型为IP地址池 |
| ResourceId | array | 是 | 资源ID，最多支持输入50个资源ID。 |
| RegionId | string | 是 | 要创建并绑定标签的资源所在的地域ID。  您可以通过调用[DescribeRegions](~~36063~~)接口获取地域ID。 |
| Tag | array | 是 | 标签信息。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidTagKey`：The tag keys are not valid.
- `InvalidTagValue`：The tag values are not valid.
- `MissingParam`：%s
- `InvalidInstanceType.NotFound`：The instance type is not found
- `InvalidInstanceIds.NotFound`：The instanceIds are not found
- `Forbidden.TagKeys`：The request do not allow to operate the tag keys
- `QuotaExceeded.TagNum`：Custom Tags quota exceeded
- `InvalidTagScope.NotFound`：The tag scope is not found
- `Forbidden.NotAllowedCategary`：The System tag is not valid
- `Forbidden.TagKey.Duplicated`：The specified tag key already exists.

## UnTagResources

- 作用：为指定的资源列表统一解绑标签。
- 请求方式：POST,GET
- 版本：2016-04-28
- 文档：https://api.aliyun.com/document/vpc/2016-04-28/UnTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。取值： - **VPC**：表示资源类型为专有网络实例。 - **VSWITCH**：表示资源类型为交换机实例。 - **ROUTETABLE**：表示资源类型为路由表实例。 - **EIP**：表示资源类型为弹性公网IP实例。 - **VPNGATEWAY**：表示资源类型为VPN网关实例。 - **NATGATEWAY**：表示资源类型为NAT网关实例。 - **COMMONBANDWIDTHPACKAGE**：表示资源类型为共享带宽实例。 - **PREFIXLIST**：表示资源类型为前缀列表实例。 - **PUBLICIPADDRESSPOOL**：表示资源类型为IP地址池 |
| All | boolean | 否 | 是否解绑资源的所有标签。取值： - **true**：解除资源的所有标签。 - **false**（默认值）：不解除资源的所有标签。 |
| ResourceId | array | 是 | 资源ID。最多支持解绑50个资源ID。 |
| TagKey | array | 否 | 要解绑的标签键。最多支持输入20个标签键。   一个标签键最多支持128个字符，可以为空字符串，不能以`aliyun`和`acs:`开头，不能包含`http://`或者`https://`。 |
| RegionId | string | 是 | 资源所属的地域ID。  您可以通过调用[DescribeRegions](~~36063~~)接口获取地域ID。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidTagKey`：The tag keys are not valid.
- `InvalidTagValue`：The tag values are not valid.
- `MissingParam`：%s
- `InvalidInstanceType.NotFound`：The instance type is not found
- `InvalidInstanceIds.NotFound`：The instanceIds are not found
- `Forbidden.TagKeys`：The request do not allow to operate the tag keys
- `QuotaExceeded.TagNum`：Custom Tags quota exceeded
- `Forbidden.NotAllowedCategary`：The System tag is not valid
- `Forbidden.TagKey.Duplicated`：The specified tag key already exists.
- `SizeLimitExceeded.TagNum`：The maximum number of tags is exceeded.
