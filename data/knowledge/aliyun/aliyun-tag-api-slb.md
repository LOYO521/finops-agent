# 负载均衡 SLB（slb）标签 API 文档

> 产品 code：`slb` · 中文名：负载均衡 SLB
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## DescribeTags

- 作用：查询标签列表。
- 说明：调用该接口时，请注意：  * 允许根据实例ID、Tagkey、Tagvalue等条件查询所有符合条件的Tags。  * 指定的条件为and关系，只有满足所有指定条件的TagSet才会被返回。  * 如果指定了Tagkey而没有指定Tagvalue，就查询所有该Tagkey关联的Tag。  * 不允许用户只指定Tagvalue而不指定Tagkey。  * 若指定了Tagkey/Tagvalue对，则精确匹配该Tag。
- 请求方式：POST,GET
- 版本：2014-05-15
- 文档：https://api.aliyun.com/document/slb/2014-05-15/DescribeTags

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 负载均衡实例的地域ID。 |
| LoadBalancerId | string | 否 | 负载均衡实例ID。 |
| Tags | string | 否 | 要查询的标签列表。 |
| DistinctKey | boolean | 否 | 是否为DistinctKey。   取值：true或false。 |
| PageSize | integer | 否 | 单页结果数量，接口默认50，最大100。 |
| PageNumber | integer | 否 | 实例列表页码，起始值1，默认值1。 |

**返回字段**

- `RequestId`：请求ID。
- `PageSize`：默认50，最大100。
- `PageNumber`：实例列表页码，起始值1，默认值1。
- `TotalCount`：根据过滤条件得到的实例总个数。
- `TagSets`：

**错误码**

- `NoPermission.Operator`：The operator is not permission for this operate.

## ListTagResources

- 作用：查询实例已经绑定的标签列表。
- 说明：- 请求中至少指定参数**ResourceId.N**或**Tag.N**（**Tag.N.Key**与**Tag.N.Value**），以确定检索对象。  - **Tag.N**是资源的标签，由一个键值对组成。仅指定**Tag.N.Key**时，则返回该标签键关联的所有标签值。仅指定**Tag.N.Value**会报错。  - 如果您同时指定**Tag.N**和**ResourceId.N**筛选标签，则**ResourceId.N**必须满足所有输入的标签键值对。  - 如果您同时指定多个标签键值对，返回结果为同时包含被指定的多个键值对的资源。
- 请求方式：POST,GET
- 版本：2014-05-15
- 文档：https://api.aliyun.com/document/slb/2014-05-15/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 传统型负载均衡实例所在的地域ID。  您可以通过调用[DescribeRegions](~~27584~~)接口查询地域ID。 |
| ResourceType | string | 是 | 资源类型定义，取值：  - **instance**：负载均衡实例。  - **certificate**：证书。  - **acl**：访问控制。  - **listener**：监听。  - **vservergroup**：虚拟服务器组。  - **masterslaveservergroup**：主备服务器组。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值： - 第一次查询和没有下一次查询时，均无需填写。 - 如果有下一次查询，取值为上一次API调用返回的NextToken值。 |
| ResourceId | array | 否 | 资源ID。最多支持添加20个资源。  > **listener**的**ResourceId**取值为**LoadBalancerId\_监听协议\_Port**，其中LoadBalancerId为实例ID，port为监听端口。示例：lb\-bp1qnnvj18yy6h****\_http\_80。 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `TagTypeNotSame`：The category of tags in the same request must be the same.
- `ResourceNotExist`：%s.
- `QueryTokenNotExist`：The specified NextToken does not exist.
- `InvalidParam.NextToken`：The specified NextToken is invalid.
- `InvalidParam.Scope`：The specified Scope is invalid.
- `InvalidParam.ResourceType`：The specified ResourceType is invalid.
- `InvalidParam.TagKey`：The specified TagKey is invalid.
- `InvalidParam.TagValue`：The specified TagValue is invalid.
- `InvalidParam.TagKeyOrValue`：The specified TagKey or TagValue is invalid.
- `InvalidParam.TagOwnerUid`：The specified TagOwnerUid is invalid.

## TagResources

- 作用：为指定的资源列表统一创建并绑定标签。
- 说明：> 单个实例最多可绑定20条标签。绑定标签前，阿里云会校验资源已有标签数量，超过限制值会返回报错信息。
- 请求方式：POST,GET
- 版本：2014-05-15
- 文档：https://api.aliyun.com/document/slb/2014-05-15/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 负载均衡实例所在的地域ID。  您可以通过调用[DescribeRegions](~~27584~~)接口查询地域ID。 |
| ResourceType | string | 是 | 资源类型定义，取值：  - **instance**：负载均衡实例。  - **certificate**：证书。  - **acl**：访问控制。  - **listener**：监听。  - **vservergroup**：虚拟服务器组。  - **masterslaveservergroup**：主备服务器组。 |
| ResourceId | array | 是 | 资源ID，最多支持20个资源ID。 > **listener**的**ResourceId**取值为**LoadBalancerId\_监听协议\_Port**，其中LoadBalancerId为实例ID，port为监听端口。示例：lb\-bp1snb10sbml4****\_http\_80。 |
| Tag | array | 是 | 标签列表。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `TagTypeNotSame`：The category of tags in the same request must be the same.
- `ResourceNotExist`：%s.
- `DeniedForNoneTagCreator`：%s.
- `DeniedForScopeNotEqual`：%s.
- `QuotaLimitExceeds`：%s.
- `InvalidParam.Scope`：The specified Scope is invalid.
- `InvalidParam.ResourceType`：The specified ResourceType is invalid.
- `InvalidParam.TagKey`：The specified TagKey is invalid.
- `InvalidParam.TagValue`：The specified TagValue is invalid.
- `InvalidParam.TagKeyOrValue`：The specified TagKey or TagValue is invalid.

## UntagResources

- 作用：为指定的资源列表统一解绑标签。
- 请求方式：POST,GET
- 版本：2014-05-15
- 文档：https://api.aliyun.com/document/slb/2014-05-15/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 传统型负载均衡实例所在的地域ID。  您可以通过调用[DescribeRegions](~~27584~~)接口查询地域ID。 |
| ResourceType | string | 是 | 资源类型定义，取值：  - **instance**：负载均衡实例。  - **certificate**：证书。  - **acl**：访问控制。  - **listener**：监听。  - **vservergroup**：虚拟服务器组。  - **masterslaveservergroup**：主备服务器组。 |
| All | boolean | 否 | 是否全部删除，只针对**TagKey.N**为空时有效。  取值：**true**或**false**。 |
| ResourceId | array | 是 | 资源ID，最多支持20个资源ID。 > **listener**的**ResourceId**取值为**LoadBalancerId\_监听协议\_Port**，其中LoadBalancerId为实例ID，port为监听端口。 |
| TagKey | array | 否 | 资源的标签键。最多支持20个标签键。一旦传入该值，则不允许为空字符串。  最多支持64个字符，不能以`aliyun`和`acs:`开头，不能包含`http://`或者`https://`。 > 如果不指定**TagKey**，这个实例的所有标签将被删除。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `TagTypeNotSame`：The category of tags in the same request must be the same.
- `ResourceNotExist`：%s.
- `DeniedForNoneTagCreator`：%s.
- `DeniedForScopeNotEqual`：%s.
- `InvalidParam.ResourceType`：The specified ResourceType is invalid.
- `InvalidParam.TagKey`：The specified TagKey is invalid.
- `InvalidParam.TagValue`：The specified TagValue is invalid.
- `InvalidParam.TagKeyOrValue`：The specified TagKey or TagValue is invalid.
- `InvalidParam.TagOwnerUid`：The specified TagOwnerUid is invalid.
- `InvalidParam.TagOwnerBid`：The specified TagOwnerBid is invalid.
