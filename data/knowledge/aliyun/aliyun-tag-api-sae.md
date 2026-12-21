# SAE（sae）标签 API 文档

> 产品 code：`sae` · 中文名：SAE
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources接口查询应用和标签的对应关系。
- 请求方式：GET
- 版本：2019-05-06
- 文档：https://api.aliyun.com/document/sae/2019-05-06/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceType | string | 是 | 资源类型，仅支持`application`。 |
| NextToken | string | 否 | 一次查询最多返回50条结果，当结果超过50条时，会同时返回一个NextToken，下一次查询使用该NextToken即可查询前50条结果之外的结果。 |
| ResourceIds | string | 否 | 资源ID。可填写多个资源ID，用英文逗号（,）分隔。当您未输入**Tags**参数时必填。 |
| Tags | string | 否 | 标签键值对，当您未输入**ResourceIds**参数时必填。取值说明如下： - **key**：标签键，字符长度范围\[1,128]。 - **value**：标签值，字符长度范围\[1,128]。  区分大小写。如果指定多个标签，则会为指定资源同时创建并绑定多个标签。同一个资源上的同一个标签键只能对应一个标签值。如果您尝试添加已有标签键，则对应的标签值会更新为新值。  不能以`aliyun`和`acs:`开头，不能包含`http://`或者`https://`。 |

**返回字段**

- `RequestId`：请求ID。
- `Message`：附加信息。取值说明如下：  - 请求正常，返回**success**。 - 请求异常，返回具体异常错误码。
- `TraceId`：调用链ID，可用于精确查询调用信息。
- `Data`：返回数据。
- `ErrorCode`：错误码。取值说明如下：  - 请求成功：不返回**ErrorCode**字段。 - 请求失败：返回**ErrorCode**字段。具体信息，请参见本文的**错误码**列表。
- `Code`：接口状态或POP错误码。取值说明如下：  - **2xx**：成功。 - **3xx**：重定向。 - **4xx**：请求错误。 - **5xx**：服务器错误。
- `Success`：查询应用和标签的对应关系是否成功。取值说明如下：  - **true**：查询成功。 - **false**：查询失败。

**错误码**

- `InvalidParameter.Obviously`：The specified parameter is invalid {%s}.
- `InvalidResourceType.NotFound`：The specified resource type is not supported.
- `NumberExceed.Tags`：The specified parameter Tags count exceed.
- `Invalid.Param.Tag.Scope`：The specified parameter is invalid: tag scope.
- `No.Permission`：The account has no permission.
- `NumberExceed.ResourceIds`：The number of resource IDs cannot exceed 50.

## TagResources

- 作用：调用TagResources接口为指定资源添加标签。
- 请求方式：POST
- 版本：2019-05-06
- 文档：https://api.aliyun.com/document/sae/2019-05-06/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 否 | 地域ID。 |
| ResourceType | string | 是 | 资源类型，仅支持`application`。 |
| Tags | string | 否 | 标签键值对，当您未输入**ResourceIds**参数时必填。取值说明如下： - **key**：标签键，字符长度范围\[1,128]。 - **value**：标签值，字符长度范围\[1,128]。  区分大小写。如果指定多个标签，则会为指定资源同时创建并绑定多个标签。同一个资源上的同一个标签键只能对应一个标签值。如果您尝试添加已有标签键，则对应的标签值会更新为新值。  不能以`aliyun`和`acs:`开头，不能包含`http://`或者`https://`。 |
| ResourceIds | string | 是 | 资源ID。可填写多个资源ID，用英文逗号（,）分隔。当您未输入**Tags**参数时必填。 |

**返回字段**

- `RequestId`：请求ID。
- `Message`：附加信息。取值说明如下：  - 请求正常，返回**success**。 - 请求异常，返回具体异常错误码。
- `TraceId`：调用链ID，用于精确查询调用信息。
- `Data`：操作成功标识。
- `ErrorCode`：错误码。取值说明如下：  - 请求成功：不返回**ErrorCode**字段。 - 请求失败：返回**ErrorCode**字段。具体信息，请参见本文的**错误码**列表。
- `Code`：接口状态或POP错误码。取值说明如下：  - **2xx**：成功。 - **3xx**：重定向。 - **4xx**：请求错误。 - **5xx**：服务器错误。
- `Success`：为指定资源添加标签是否成功。取值说明如下：  - **true**：添加成功。 - **false**：添加失败。

**错误码**

- `Duplicate.TagKey`：The TagKey contains duplicate keys.
- `InvalidParameter.TagKey`：The specified TagKey is invalid.
- `InvalidParameter.TagValue`：The specified TagValue is invalid.
- `Missing.TagKey`：You must specify TagKey.
- `NumberExceed.Tags`：The maximum number of tags is exceeded.
- `InvalidResourceType.NotFound`：The specified resource type is not supported.
- `InvalidParameter.Obviously`：The specified parameter is invalid {%s}.
- `NumberExceed.ResourceIds`：The number of resource IDs cannot exceed 50.

## UntagResources

- 作用：调用UntagResources接口解除指定资源和标签之间的绑定关系。
- 请求方式：DELETE
- 版本：2019-05-06
- 文档：https://api.aliyun.com/document/sae/2019-05-06/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceType | string | 是 | 资源类型，只支持`application`。 |
| ResourceIds | string | 是 | 资源ID。可填写多个资源ID，用英文逗号（,）分隔。 |
| TagKeys | string | 否 | 标签键列表。可填写多个标签键，用英文逗号（,）分隔。 |
| DeleteAll | boolean | 否 | 是否删除所有标签，当已传入标签键时生效。取值说明如下：  - **true**：删除所有标签。 - **false**：不删除所有标签。 |

**返回字段**

- `RequestId`：请求ID。
- `Message`：附加信息。取值说明如下：  - 请求正常，返回**success**。 - 请求异常，返回具体异常错误码。
- `TraceId`：调用链ID，用于精确查询调用信息。
- `Data`：返回结果。
- `ErrorCode`：错误码。取值说明如下：  - 请求成功：不返回**ErrorCode**字段。 - 请求失败：返回**ErrorCode**字段。具体信息，请参见本文的**错误码**列表。
- `Code`：接口状态或POP错误码。取值说明如下：  - **2xx**：成功。 - **3xx**：重定向。 - **4xx**：请求错误。 - **5xx**：服务器错误。
- `Success`：删除标签是否成功。取值说明如下：  - **true**：删除成功。 - **false**：删除失败。

**错误码**

- `Duplicate.TagKey`：The TagKey contains duplicate keys.
- `InvalidParameter.Obviously`：The specified parameter is invalid {%s}.
- `InvalidResourceType.NotFound`：The specified resource type is not supported.
- `InvalidParameter.TagKey`：The specified TagKey is invalid.
- `InvalidParameter.TagValue`：The specified TagValue is invalid.
- `NumberExceed.Tags`：The specified parameter Tags count exceed.
- `NumberExceed.ResourceIds`：The number of resource IDs cannot exceed 50.
- `Invalid.Param.Tag.Scope`：The specified parameter is invalid: tag scope.
- `No.Permission`：The account has no permission.
