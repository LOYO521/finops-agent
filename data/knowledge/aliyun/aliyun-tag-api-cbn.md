# 云企业网 CEN（cbn）标签 API 文档

> 产品 code：`cbn` · 中文名：云企业网 CEN
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询云企业网实例绑定的标签信息。
- 说明：在调用ListTagResources接口时，请求参数**ResourceId.N**和**Tag.N.Key**至少选择输入一个：  - 如果只输入**ResourceId.N**，表示要查询指定云企业网实例下已经绑定的标签信息。 - 如果只输入**Tag.N.Key**，表示要查询已绑定此标签键的所有云企业网实例的信息。 - 如果同时输入**ResourceId.N**和**Tag.N.Key**，表示要查询指定云企业网实例下绑定的指定标签的信息。     - 请确保**ResourceId.N**和**Tag.N.Key**的值相互对应，如果不对应，则返回结果为空。     - 如果同时输入了多个标签键，则多个标签键之间为**与**的关系。
- 请求方式：POST,GET
- 版本：2017-09-12
- 文档：https://api.aliyun.com/document/cbn/2017-09-12/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。取值：  **Cen**，表示云企业网实例。  **BandwidthPackage**，表示带宽包实例。  **TransitRouter**，表示转发路由器实例。  **TransitRouterVpcAttachment**，表示Vpc连接实例。  **TransitRouterVbrAttachment**，表示Vbr连接实例。  **TransitRouterPeerAttachment**，表示跨地域连接实例。  **TransitRouterVpnAttachment**，表示Vpn连接实例。  **TransitRouterRouteTable**，表示路由表实例。  |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值：  - 第一次查询和没有下一次查询时，均无需填写。  - 如果有下一次查询，取值为上一次API调用返回的NextToken值。 |
| PageSize | integer | 否 | 分批次查询时每批次显示的条目数。取值范围：**1**~**50**。默认值：**10**。 |
| ResourceId | array | 否 | 云企业网实例ID。  一次最多支持输入20个云企业网实例ID。 |
| Tag | array | 否 | 云企业网实例的标签信息。  一次最多支持查询20个标签。 |
| RegionId | string | 否 | 资源实例所属地域ID。  当资源类型为Cen和BandwidthPackage不需要填写，其余类型必填。 |

**返回字段**

- `NextToken`：是否拥有下一次查询的令牌（Token）。取值：  - 如果**NextToken**为空表示没有下一次查询。  - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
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
- `InvalidTagScope.NotFound`：The tag scope is not found
- `Forbidden.NotAllowedCategary`：The System tag is not valid
- `SizeLimitExceeded.ResourceIdNum`：The ResourceIds parameter's number is exceed , Valid : 20

## TagResources

- 作用：为资源创建并绑定标签。
- 说明：- 标签由标签键和标签值组成。添加标签时，标签键和标签值为必填项。 - 如果要为一个云企业网实例添加多个标签，则该实例下多个标签的标签键不能重复。 - 一个云企业网实例最多可绑定20个标签。
- 请求方式：POST,GET
- 版本：2017-09-12
- 文档：https://api.aliyun.com/document/cbn/2017-09-12/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。取值：  **Cen**，表示云企业网实例。  **BandwidthPackage**，表示带宽包实例。  **TransitRouter**，表示转发路由器实例。  **TransitRouterVpcAttachment**，表示Vpc连接实例。  **TransitRouterVbrAttachment**，表示Vbr连接实例。  **TransitRouterPeerAttachment**，表示跨地域连接实例。  **TransitRouterVpnAttachment**，表示Vpn连接实例。  **TransitRouterRouteTable**，表示路由表实例。  |
| ResourceId | array | 是 | 资源列表。 |
| Tag | array | 是 | 标签列表。 |
| RegionId | string | 否 | 资源实例所属地域ID。  当资源类型为Cen和BandwidthPackage不需要填写，其余类型必填。 |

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
- `SizeLimitExceeded.ResourceIdNum`：The ResourceIds parameter's number is exceed , Valid : 20

## UntagResources

- 作用：为资源解绑标签。
- 请求方式：POST,GET
- 版本：2017-09-12
- 文档：https://api.aliyun.com/document/cbn/2017-09-12/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。取值：  **Cen**，表示云企业网实例。  **BandwidthPackage**，表示带宽包实例。  **TransitRouter**，表示转发路由器实例。  **TransitRouterVpcAttachment**，表示Vpc连接实例。  **TransitRouterVbrAttachment**，表示Vbr连接实例。  **TransitRouterPeerAttachment**，表示跨地域连接实例。  **TransitRouterVpnAttachment**，表示Vpn连接实例。  **TransitRouterRouteTable**，表示路由表实例。  |
| All | boolean | 否 | 是否删除全部标签。取值： - **true** ：是 - **false**（默认值）：否  > 仅针对**TagKey.N**为空时生效。 |
| ResourceId | array | 是 | 资源ID。**N**的取值范围为**1**~**50**。 |
| TagKey | array | 否 | 标签键。  标签键最多支持64个字符，不能以`aliyun`和`acs:`开头，不能包含`http://`或者`https://`。  如果您同时输入了多个标签键，各个标签键之间为**或**的关系。**N**的取值范围：**1**~**20**。 |
| RegionId | string | 否 | 资源实例所属地域ID。  当资源类型为Cen和BandwidthPackage不需要填写，其余类型必填。 |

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
- `SizeLimitExceeded.ResourceIdNum`：The ResourceIds parameter's number is exceed , Valid : 20
