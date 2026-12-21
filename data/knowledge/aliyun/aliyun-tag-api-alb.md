# 应用型负载均衡 ALB（alb）标签 API 文档

> 产品 code：`alb` · 中文名：应用型负载均衡 ALB
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：查询指定标签的键。
- 请求方式：GET,POST
- 版本：2020-06-16
- 文档：https://api.aliyun.com/document/alb/2020-06-16/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值： - 第一次查询和没有下一次查询时，均无需填写。 - 如果有下一次查询，取值为上一次API调用返回的**NextToken**值。 |
| MaxResults | integer | 否 | 分批次查询时每次显示的条目数。取值范围：**1**~**100**，默认值为**20**。 |
| ResourceType | string | 是 | 资源类型，取值：  - **acl**：访问控制。  - **loadbalancer**：应用型负载均衡实例。  - **securitypolicy**：安全策略。  - **servergroup**：服务器组。 |
| Category | string | 否 | 标签类型。  取值：**Custom**、**System**或**All**。  默认值：**All**。 |
| Keyword | string | 否 | 标签键。最多支持128个字符，不能以`aliyun`或`acs:`开头，不能包含`http://`或`https://`。 |

**返回字段**

- `MaxResults`：分批次查询时每次显示的条目数。
- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `RequestId`：请求ID。
- `TagKeys`：标签键列表。
- `TotalCount`：列表条目数。

## ListTagResources

- 作用：查询指定资源标签。
- 请求方式：GET,POST
- 版本：2020-06-16
- 文档：https://api.aliyun.com/document/alb/2020-06-16/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值： - 第一次查询和没有下一次查询时，均无需填写。 - 如果有下一次查询，取值为上一次API调用返回的**NextToken**值。 |
| MaxResults | integer | 否 | 分批次查询时每次显示的条目数。取值范围：**1**~**100**。默认值：**20**。 |
| ResourceType | string | 是 | 资源类型，取值：  - **acl**：访问控制。  - **loadbalancer**：应用型负载均衡实例。  - **securitypolicy**：安全策略。  - **servergroup**：服务器组。 |
| ResourceId | array | 否 | 资源ID。 |
| Tag | array | 否 | 标签。  > **ResourceId**和**Tag**参数至少填写其中一个。 |

**返回字段**

- `MaxResults`：分批次查询时每次显示的条目数。
- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `RequestId`：请求ID。
- `TagResources`：返回符合标签键和标签值的标签。

**错误码**

- `ResourceNotFound.Acl`：The specified resource %s is not found.
- `ResourceNotFound.LoadBalancer`：The specified resource %s is not found.
- `ResourceNotFound.SecurityPolicy`：The specified resource %s is not found.
- `ResourceNotFound.ServerGroup`：The specified resource %s is not found.

## ListTagValues

- 作用：查询指定标签的值。
- 请求方式：GET,POST
- 版本：2020-06-16
- 文档：https://api.aliyun.com/document/alb/2020-06-16/ListTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值： - 第一次查询和没有下一次查询时，均无需填写。 - 如果有下一次查询，取值为上一次API调用返回的**NextToken**值。 |
| MaxResults | integer | 否 | 分批次查询时每次显示的条目数。取值范围：**1**~**100**，默认值为**20**。 |
| ResourceType | string | 否 | 资源类型，取值：  - **loadbalancer**：应用型负载均衡实例。  - **acl**：访问控制。  - **securitypolicy**：安全策略。  - **servergroup**：服务器组。 |
| ResourceId | string | 否 | 资源实例ID。 |
| TagKey | string | 是 | 标签键。最多支持128个字符，不能以`aliyun`或`acs:`开头，不能包含`http://`或`https://`。 |

**返回字段**

- `MaxResults`：分批次查询时每次显示的条目数。
- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `RequestId`：请求ID。
- `TagValues`：标签值。
- `TotalCount`：列表条目数。

**错误码**

- `ResourceNotFound.Acl`：The specified resource %s is not found.
- `ResourceNotFound.LoadBalancer`：The specified resource %s is not found.
- `ResourceNotFound.SecurityPolicy`：The specified resource %s is not found.
- `ResourceNotFound.ServerGroup`：The specified resource %s is not found.

## TagResources

- 作用：给指定资源添加标签。
- 请求方式：GET,POST
- 版本：2020-06-16
- 文档：https://api.aliyun.com/document/alb/2020-06-16/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值：  - **acl**：访问控制。  - **loadbalancer**：应用型负载均衡实例。  - **securitypolicy**：安全策略。  - **servergroup**：服务器组。 |
| ResourceId | array | 是 | 资源ID。 |
| Tag | array | 是 | 标签。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `ResourceNotFound.Acl`：The specified resource %s is not found.
- `ResourceNotFound.LoadBalancer`：The specified resource %s is not found.
- `ResourceNotFound.SecurityPolicy`：The specified resource %s is not found.
- `ResourceNotFound.ServerGroup`：The specified resource %s is not found.

## UnTagResources

- 作用：删除资源上配置的标签。
- 请求方式：GET,POST
- 版本：2020-06-16
- 文档：https://api.aliyun.com/document/alb/2020-06-16/UnTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值：  - **acl**：访问控制。  - **loadbalancer**：应用型负载均衡实例。  - **securitypolicy**：安全策略。  - **servergroup**：服务器组。 |
| ResourceId | array | 是 | 要删除标签的资源ID列表。 |
| Tag | array | 否 | 要删除的标签列表。 |
| TagKey | array | 否 | 要删除标签的标签键列表。 |
| All | boolean | 否 | 是否解绑资源的所有标签。取值：  - **true**：解绑资源的所有标签。 - **false**（默认值）：不解绑资源的所有标签。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `ResourceNotFound.Acl`：The specified resource %s is not found.
- `ResourceNotFound.LoadBalancer`：The specified resource %s is not found.
- `ResourceNotFound.SecurityPolicy`：The specified resource %s is not found.
- `ResourceNotFound.ServerGroup`：The specified resource %s is not found.
