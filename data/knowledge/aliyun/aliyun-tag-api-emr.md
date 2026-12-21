# E-MapReduce（emr）标签 API 文档

> 产品 code：`emr` · 中文名：E-MapReduce
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询EMR集群绑定的标签列表。
- 请求方式：GET,POST
- 版本：2021-03-20
- 文档：https://api.aliyun.com/document/emr/2021-03-20/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 区域ID。 |
| NextToken | string | 否 | 标记当前开始读取的位置。为空时表示从头开始读。 |
| MaxResults | integer | 否 | 一次获取的最大记录数。 |
| ResourceType | string | 是 | 资源类型。 取值：cluster。 |
| ResourceIds | array | 否 | 资源ID列表。数组元素个数N取值范围：1~1 |
| Tags | array | 否 | 标签数组。数组元素个数N取值范围：1~20。 |

**返回字段**

- `TagResources`：标签资源列表。包含了资源ID、资源类型和标签键值信息。
- `RequestId`：请求ID。
- `NextToken`：返回读取到的数据位置。空代表数据已经读取完毕。
- `MaxResults`：本次请求所返回的最大记录条数。
- `TotalCount`：本次请求条件下的数据总量。

**错误码**

- `ConflictParameters`：Parameters that must not be used together. %s
- `IncompleteSignature`：The request signature is invalid.
- `InvalidAction`：The action %s requested is invalid.
- `InvalidParameter`：The specified parameter %s is not valid.
- `InvalidParameterValue`：The input parameter %s is invalid or out of range.
- `MissingAction`：The action %s requested is missing.
- `MissingParameter`：The input parameter %s that is mandatory for processing this request is not supplied.
- `NotAuthorized`：You do not have permission to perform this action. %s
- `ThrottlingException`：The request was denied due to request throttling. %s
- `ResourceNotFound`：The resource not found by %s.

## TagResources

- 作用：为指定的EMR集群绑定标签。
- 请求方式：GET,POST
- 版本：2021-03-20
- 文档：https://api.aliyun.com/document/emr/2021-03-20/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 区域ID。 |
| ResourceType | string | 是 | 资源类型。 取值范围： - cluster：集群。 |
| ResourceIds | array | 是 | 资源ID列表。数组元素个数N的取值范围：1~1。 |
| Tags | array | 是 | 绑定的标签列表。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `ConflictParameters`：Parameters that must not be used together. %s
- `IncompleteSignature`：The request signature is invalid.
- `InvalidAction`：The action %s requested is invalid.
- `InvalidParameter`：The specified parameter %s is not valid.
- `InvalidParameterValue`：The input parameter %s is invalid or out of range.
- `MissingAction`：The action %s requested is missing.
- `MissingParameter`：The input parameter %s that is mandatory for processing this request is not supplied.
- `NotAuthorized`：You do not have permission to perform this action. %s
- `ThrottlingException`：The request was denied due to request throttling. %s
- `ResourceNotFound`：The resource not found by %s.

## UntagResources

- 作用：为指定的EMR集群列统一解绑标签。解绑后，如果该标签没有绑定其他任何资源，该标签会被自动删除。
- 请求方式：GET,POST
- 版本：2021-03-20
- 文档：https://api.aliyun.com/document/emr/2021-03-20/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 区域ID。 |
| ResourceType | string | 是 | 资源类型。取值：cluster。 |
| ResourceIds | array | 是 | 资源ID列表。 |
| TagKeys | array | 否 | 标签key值。数组元数个数N的取值范围：1~20。 |
| All | boolean | 否 | 是否全部删除。只针对**Tagkeys**为空时有效。取值范围： - true：全部删除。 - false：不全部删除。  默认值：false。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `ConflictParameters`：Parameters that must not be used together. %s
- `IncompleteSignature`：The request signature is invalid.
- `InvalidAction`：The action %s requested is invalid.
- `InvalidParameter`：The specified parameter %s is not valid.
- `InvalidParameterValue`：The input parameter %s is invalid or out of range.
- `MissingAction`：The action %s requested is missing.
- `MissingParameter`：The input parameter %s that is mandatory for processing this request is not supplied.
- `NotAuthorized`：You do not have permission to perform this action. %s
- `ThrottlingException`：The request was denied due to request throttling. %s
- `ResourceNotFound`：The resource not found by %s.
