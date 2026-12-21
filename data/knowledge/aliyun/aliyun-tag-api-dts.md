# 数据传输服务 DTS（dts）标签 API 文档

> 产品 code：`dts` · 中文名：数据传输服务 DTS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTagKeys

- 作用：调用DescribeTagKeys接口查找一个迁移、同步或订阅实例绑定的所有标签。
- 请求方式：POST,GET
- 版本：2020-01-01
- 文档：https://api.aliyun.com/document/dts/2020-01-01/DescribeTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| PageSize | integer | 否 | 当标签值过多时，选择一次返回的个数，默认为20。 |
| PageNumber | integer | 否 | 页码，取值为大于0且不超过Integer数据类型的最大值，通常与PageSize搭配使用，默认值为1。 |
| ResourceType | string | 否 | 系统服务规定参数，固定取值为：**ALIYUN::DTS::INSTANCE**。 |
| ResourceId | string | 否 | 数据迁移、同步或订阅的实例ID，可以通过调用[DescribeDtsJobs](~~209702~~)接口查询。 |
| Category | string | 否 | 标签类型，取值： - **System**：系统创建的标签。 - **Custom**：用户添加的标签。  > 当值为空时，默认返回可公示的标签。 |
| RegionId | string | 否 | DTS实例所属的地域，详情请参见[支持的地域列表](~~141033~~)。 |
| ResourceGroupId | string | 否 | 资源组ID。 |

**返回字段**

- `Category`：标签类型。
- `RequestId`：请求ID。
- `PageSize`：每页返回标签的数量。
- `PageNumber`：标签的起始页。
- `TotalCount`：标签键总数。
- `TagKeys`：标签键列表。

**错误码**

- `InvalidParameter.Category`：The specified Category is invalid. Valid values are Custom and System.
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `Throttling.User`：Request was denied due to user flow control.
- `InvalidSecurityToken.Expired`：Specified SecurityToken is expired.
- `ServiceUnavailable`：The request has failed due to a temporary failure of the server.

## DescribeTagValues

- 作用：调用DescribeTagValues接口查找一个迁移、同步或订阅实例绑定的标签键对应的所有值。
- 请求方式：POST,GET
- 版本：2020-01-01
- 文档：https://api.aliyun.com/document/dts/2020-01-01/DescribeTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| PageSize | integer | 否 | 当一个标签键对应多个标签值时，选择一次返回标签值的个数，默认为20。 |
| PageNumber | integer | 否 | 页码，当一个标签键对应多个标签值时，选择返回的起始页。取值为大于0且不超过Integer数据类型的最大值，通常与PageSize搭配使用，默认值为1。 |
| ResourceType | string | 否 | 系统服务规定参数，固定取值为：**ALIYUN::DTS::INSTANCE**。 |
| ResourceId | string | 否 | 数据迁移、同步或订阅的实例ID，可以通过调用[DescribeDtsJobs](~~209702~~)接口查询。  > 取值为空时，返回该用户下对应标签键的所有标签值。 |
| Category | string | 否 | 标签键类型，取值： - **Custom**：用户添加的标签键。 - **System**：系统创建的标签键。  > 当值为空时，默认返回所有的标签键。 |
| Key | string | 否 | 标签的键值。 > 本参数为必填参数。 |
| RegionId | string | 否 | DTS实例所属的地域，详情请参见[支持的地域列表](~~141033~~)。 |
| ResourceGroupId | string | 否 | 资源组ID。 |

**返回字段**

- `Category`：标签键类型。
- `RequestId`：请求ID。
- `PageSize`：每页返回标签值的数量。
- `PageNumber`：标签值的起始页。
- `TotalCount`：标签键对应标签值的总数。
- `TagValues`：标签信息。

**错误码**

- `InvalidParameter.Category`：The specified Category is invalid. Valid values are Custom and System.
- `InvalidParameter.ResourceType`：The ResourceType parameter is invalid.
- `Throttling.User`：Request was denied due to user flow control.
- `InvalidSecurityToken.Expired`：Specified SecurityToken is expired.
- `ServiceUnavailable`：The request has failed due to a temporary failure of the server.

## ListTagResources

- 作用：调用ListTagResources查询迁移、同步和订阅实例绑定的标签，也可以查询标签所绑定的实例。
- 说明：****
- 请求方式：POST,GET
- 版本：2020-01-01
- 文档：https://api.aliyun.com/document/dts/2020-01-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，传入本参数来指定实例所在地域，详情请参见[支持的地域列表](~~141033~~)。 |
| ResourceType | string | 是 | 资源类型定义，取值固定为：**ALIYUN::DTS::INSTANCE**。 |
| NextToken | string | 否 | 查询凭证。 > 如果一次查询没有返回全部结果，则可在后续查询中传入上一次查询返回的**NextToken**参数继续查询。 |
| ResourceId | array | 否 | 数据迁移、同步和订阅的实例ID，可以通过调用[DescribeDtsJobs](~~209702~~)。 > - N表示传入第几个实例ID。例如：ResourceId.0表示传入第一个实例ID；ResourceId.1表示传入第二个实例ID。可以同时查询1~50个实例ID。 - 该参数和**Tag.N.Key**参数至少传入一个。 |
| Tag | array | 否 | 标签键对应的标签值。 |
| ResourceGroupId | string | 否 | 资源组ID。 |

**返回字段**

- `NextToken`：查询凭证。 > 如果此次查询没有返回全部结果，则可在后续查询中传入此**NextToken**参数继续查询。
- `RequestId`：请求ID。
- `ErrCode`：调用出错时返回的错误码。
- `Success`：请求是否成功。
- `ErrMessage`：调用错误时返回对应的错误信息。
- `TagResources`：

**错误码**

- `Throttling.User`：Request was denied due to user flow control.
- `InvalidSecurityToken.Expired`：Specified SecurityToken is expired.
- `QuotaExceed.TagsPerResource`：The maximum number of tags for each resource is exceeded.
- `ServiceUnavailable`：The request has failed due to a temporary failure of the server.

## TagResources

- 作用：调用TagResources接口为一个或多个迁移、同步和订阅实例绑定标签。
- 说明：在实例数量较多的情况下，您可以创建多个标签，为实例绑定不同的标签对其进行分类，之后通过标签进行实例筛选。  - 标签由一对键（key）值（value）组成，键在同账号同地域下唯一，值无此限制。 - 若设置的标签不存在，则自动创建该标签并绑定到目标实例。 - 若实例已经绑定了有相同键的标签，则进行覆盖绑定。 - 每个实例最多可以绑定20个标签。 - 每次调用最多设置50个实例进行批量标签绑定。
- 请求方式：POST,GET
- 版本：2020-01-01
- 文档：https://api.aliyun.com/document/dts/2020-01-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，传入本参数来指定实例所在地域，详情请参见[支持的地域列表](~~141033~~)。 |
| ResourceType | string | 否 | 资源类型定义，固定取值为：**ALIYUN::DTS::INSTANCE**。 |
| ResourceId | array | 是 | 数据迁移、同步和订阅的实例ID，可以通过调用[DescribeDtsJobs](~~209702~~)接口查询。  > N表示传入第几个实例ID。例如ResourceId.0表示传入第一个实例ID；ResourceId.1表示传入第二个实例ID。 |
| Tag | array | 是 | 要绑定的标签（键值对）列表。 |
| ResourceGroupId | string | 否 | 资源组ID。 |

**返回字段**

- `RequestId`：请求ID。
- `ErrCode`：调用出错时返回的错误码。
- `Success`：请求是否成功。
- `ErrMessage`：调用错误时返回对应的错误信息。

**错误码**

- `Throttling.User`：Request was denied due to user flow control.
- `InvalidSecurityToken.Expired`：Specified SecurityToken is expired.
- `QuotaExceed.TagsPerResource`：The maximum number of tags for each resource is exceeded.
- `ServiceUnavailable`：The request has failed due to a temporary failure of the server.

## UntagResources

- 作用：为迁移、同步和订阅实例解绑标签。
- 说明：> 标签从一个实例解绑后，如果没有绑定到其它实例，则该标签自动被删除。
- 请求方式：POST,GET
- 版本：2020-01-01
- 文档：https://api.aliyun.com/document/dts/2020-01-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID，传入本参数来指定实例所在地域，详情请参见[支持的地域列表](~~141033~~)。 |
| ResourceType | string | 否 | 资源类型定义。唯一取值：**ALIYUN::DTS::INSTANCE**。 |
| All | boolean | 否 | 是否解绑实例的全部标签，取值：  - **true**：是。解绑实例的全部标签。 - **false**：否。需在**TagKey.N**参数传入需解绑的实例标签。  > - **TagKey.N**和本参数至少传入一个。 - 如果同时传入了**TagKey.N**和本参数，则本参数不生效。 |
| ResourceId | array | 是 | 数据迁移、同步和订阅实例的ID，可以通过调用[DescribeDtsJobs](~~209702~~)接口查询。 > N表示传入第几个实例ID。例如ResourceId.0表示传入第一个实例ID；ResourceId.1表示传入第二个实例ID。可以同时对1~50个实例解绑标签。 |
| TagKey | array | 否 | 标签键。 > - N表示传入第几个标签的键。例如TagKey.0表示传入第一个标签的键；TagKey.1表示传入第二个标签的键。可以同时解绑1~20个标签键。 - 不允许传入空字符串。 - **All**和本参数至少传入一个。 - 如果同时传入了**All**和本参数，则只有本参数生效。 |
| ResourceGroupId | string | 否 | 资源组ID。 |

**返回字段**

- `RequestId`：请求ID。
- `ErrCode`：调用出错时返回的错误码。
- `Success`：请求是否成功。
- `ErrMessage`：调用错误时返回对应的错误信息。

**错误码**

- `Throttling.User`：Request was denied due to user flow control.
- `InvalidSecurityToken.Expired`：Specified SecurityToken is expired.
- `ServiceUnavailable`：The request has failed due to a temporary failure of the server.
