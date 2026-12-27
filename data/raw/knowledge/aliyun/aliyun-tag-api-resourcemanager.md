# 资源管理（resourcemanager）标签 API 文档

> 产品 code：`resourcemanager` · 中文名：资源管理
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：调用ListTagKeys查询资源目录成员的标签键列表。
- 请求方式：POST,GET
- 版本：2020-03-31
- 文档：https://api.aliyun.com/document/resourcemanager/2020-03-31/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| NextToken | string | 否 | 下一个查询开始的Token。 |
| MaxResults | integer | 否 | 单次请求返回结果的最大条数。  取值范围：1~100。默认值：10。 |
| ResourceType | string | 是 | 资源类型。  取值：Account，表示资源目录的成员。 |
| KeyFilter | string | 否 | 模糊查询的标签键。 |

**返回字段**

- `NextToken`：根据NextToken判断是否具备下一个查询开始的Token。取值：  - 如果NextToken为空，即`"NextToken": ""`，表示没有下一个。 - 如果NextToken有值，则该值就是下一个查询开始的Token。
- `RequestId`：请求ID。
- `Tags`：标签键信息。

## ListTagResources

- 作用：调用ListTagResources查询资源组或资源目录成员绑定的标签列表。
- 请求方式：POST,GET
- 版本：2020-03-31
- 文档：https://api.aliyun.com/document/resourcemanager/2020-03-31/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| NextToken | string | 否 | 下一个查询开始的Token。 |
| MaxResults | integer | 否 | 分页时每页显示的数据行数。  取值范围：1~100。默认值：10。 |
| Tag | array | 否 | 标签。查询的过滤条件。  最多可以指定20个标签。 |
| ResourceId | array | 否 | 资源组ID或资源目录成员ID。查询的过滤条件。  > 查询资源目录成员绑定的标签列表时，必须同时指定`ResourceId`和`ResourceType`，且`ResourceType`取值为`Account`。 |
| ResourceType | string | 否 | 资源类型。查询的过滤条件。取值：  - ResourceGroup（默认值）：查询资源组的标签。 - Account：查询资源目录成员的标签。 |

**返回字段**

- `NextToken`：根据`NextToken`判断是否具备下一个查询开始的`Token`。取值：  - 如果`NextToken`为空，即`"NextToken": ""`，表示没有下一个。 - 如果`NextToken`有值，则该值就是下一个查询开始的`Token`。
- `RequestId`：请求ID。
- `TagResources`：标签列表。

## ListTagValues

- 作用：调用ListTagValues查询指定标签键对应的标签值。
- 说明：### 使用说明 本文将提供一个示例，查询标签键k1对应的标签值。返回结果显示：标签键k1对应的标签值为v1。
- 请求方式：POST,GET
- 版本：2020-03-31
- 文档：https://api.aliyun.com/document/resourcemanager/2020-03-31/ListTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| NextToken | string | 否 | 下一个查询开始的Token。 |
| MaxResults | integer | 否 | 单次请求返回结果的最大条数。  取值范围：1~100。默认值：10。 |
| ResourceType | string | 是 | 资源类型。  取值：Account，表示资源目录的成员。 |
| TagKey | string | 是 | 标签键，用于查询的过滤条件。 |
| ValueFilter | string | 否 | 模糊查询的标签值。 |

**返回字段**

- `NextToken`：根据NextToken判断是否具备下一个查询开始的Token。取值：  - 如果NextToken为空，即`"NextToken": ""`，表示没有下一个。 - 如果NextToken有值，则该值就是下一个查询开始的Token。
- `RequestId`：请求ID。
- `Tags`：标签值信息。

## TagResources

- 作用：调用TagResources为资源组或资源目录的成员绑定标签。
- 请求方式：POST,GET
- 版本：2020-03-31
- 文档：https://api.aliyun.com/document/resourcemanager/2020-03-31/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 资源组ID或资源目录成员ID。  最多可以指定50个。 |
| Tag | array | 是 | 标签。  最多可以绑定20个标签。 |
| ResourceType | string | 否 | 资源类型。取值：  - ResourceGroup（默认值）：为资源组绑定标签。 - Account：为资源目录成员绑定标签。  > 当为资源目录成员绑定标签时，该参数为必选。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：调用UntagResources解绑资源组或资源目成员的标签。
- 请求方式：POST,GET
- 版本：2020-03-31
- 文档：https://api.aliyun.com/document/resourcemanager/2020-03-31/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| All | boolean | 否 | 是否解绑指定资源组或资源目录成员的全部标签。取值： - false（默认值）：否 - true：是 |
| ResourceId | array | 是 | 资源组ID或资源目录成员ID。  最多可以指定50个。 |
| TagKey | array | 否 | 标签键。  最多可以解绑20个标签键。  > 当解绑全部标签的参数`All`取值为`true`时，不需要设置标签键。 |
| ResourceType | string | 否 | 资源类型。取值：  - ResourceGroup（默认值）：解绑资源组的标签。 - Account：解绑资源目录成员的标签。  > 当解绑资源目录成员的标签时，该参数为必选。 |

**返回字段**

- `RequestId`：请求ID。
