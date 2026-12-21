# 全球加速 GA（ga）标签 API 文档

> 产品 code：`ga` · 中文名：全球加速 GA
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources接口查询全球加速资源已经绑定的标签列表。
- 说明：- 请求中至少指定参数**ResourceId**或**Tag**（**Key**与**Value**），以确定检索对象。 - **Tag**是资源的标签，由一个键值对组成。仅指定**Key**时，则返回该标签键关联的所有标签值。仅指定**Value**会报错。 - 如果您同时指定**Tag**和**ResourceId**筛选标签，则**ResourceId**必须满足所有输入的标签键值对。 - 如果您同时指定多个标签键值对，返回结果为同时包含被指定的多个键值对的资源。
- 请求方式：POST,GET
- 版本：2019-11-20
- 文档：https://api.aliyun.com/document/ga/2019-11-20/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 全球加速实例所在的地域ID，仅取值**cn-hangzhou**。 |
| ClientToken | string | 否 | 客户端Token，用于保证请求的幂等性。  从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken只支持ASCII字符。  > 若您未指定，则系统自动使用API请求的**RequestId**作为**ClientToken**标识。每次API请求的**RequestId**不一样。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值： - 第一次查询和没有下一次查询时，均无需填写。 - 如果有下一次查询，取值为上一次API调用返回的NextToken值。 |
| ResourceType | string | 是 | 待查询标签信息的全球加速资源类型。取值： - **accelerator**：标准型全球加速实例。 - **basicaccelerator**：基础型全球加速实例。 - **bandwidthpackage**：带宽包。 - **acl**：访问控制策略组。 - **endpointgroup**：终端节点组。 |
| ResourceId | array | 否 | 待查询标签信息的全球加速资源ID。 - 当**ResourceType**取值为**accelerator**时，取值为标准型全球加速实例ID。 - 当**ResourceType**取值为**basicaccelerator**时，取值为基础型全球加速实例ID。 - 当**ResourceType**取值为**bandwidthpackage**时，取值为带宽包ID。 - 当**ResourceType**取值为**acl**时，取值为访问控制策略组ID。 - 当**ResourceType**取值为**endpointgroup**时，取值为终端节点组ID。  最多支持输入50个全球加速资 |
| Tag | array | 否 | 全球加速资源的标签列表。  最多输入20个标签。 |

**返回字段**

- `NextToken`：是否拥有下一次查询的令牌（Token）。取值： - 如果**NextToken**为空表示没有下一次查询。 - 如果**NextToken**有返回值，该取值表示下一次查询开始的令牌。
- `RequestId`：请求ID。
- `TagResources`：
- `TotalCount`：列表条目数。

## TagResources

- 作用：调用TagResources接口为全球加速资源添加标签。
- 说明：单个全球加速资源最多可绑定20条标签。绑定标签前，阿里云会校验资源已有标签数量，超过限制值会返回报错信息。
- 请求方式：POST,GET
- 版本：2019-11-20
- 文档：https://api.aliyun.com/document/ga/2019-11-20/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 全球加速实例所在的地域ID，仅取值**cn-hangzhou**。 |
| ClientToken | string | 否 | 客户端Token，用于保证请求的幂等性。  从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken只支持ASCII字符。  > 若您未指定，则系统自动使用API请求的**RequestId**作为**ClientToken**标识。每次API请求的**RequestId**不一样。 |
| ResourceType | string | 是 | 待添加标签的全球加速资源类型。取值： - **accelerator**：标准型全球加速实例。 - **basicaccelerator**：基础型全球加速实例。 - **bandwidthpackage**：带宽包。 - **acl**：访问控制策略组。 - **endpointgroup**：终端节点组。 |
| ResourceId | array | 是 | 待添加标签的全球加速资源ID。 - 当**ResourceType**取值为**accelerator**时，取值为标准型全球加速实例ID。 - 当**ResourceType**取值为**basicaccelerator**时，取值为基础型全球加速实例ID。 - 当**ResourceType**取值为**bandwidthpackage**时，取值为带宽包ID。 - 当**ResourceType**取值为**acl**时，取值为访问控制策略组ID。 - 当**ResourceType**取值为**endpointgroup**时，取值为终端节点组ID。  至少输入1个全球加速资源ID，最 |
| Tag | array | 是 | 全球加速资源的标签列表。  最多输入20个标签。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：调用UntagResources接口为全球加速相关资源删除标签。
- 请求方式：POST,GET
- 版本：2019-11-20
- 文档：https://api.aliyun.com/document/ga/2019-11-20/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 全球加速实例所在的地域ID，仅取值**cn-hangzhou**。 |
| ClientToken | string | 否 | 客户端Token，用于保证请求的幂等性。  从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken只支持ASCII字符。  > 若您未指定，则系统自动使用API请求的**RequestId**作为**ClientToken**标识。每次API请求的**RequestId**不一样。 |
| ResourceType | string | 是 | 待删除标签的全球加速资源类型。取值： - **accelerator**：标准型全球加速实例。 - **basicaccelerator**：基础型全球加速实例。 - **bandwidthpackage**：带宽包。 - **acl**：访问控制策略组。 - **endpointgroup**：终端节点组。 |
| All | boolean | 否 | 是否将指定全球加速资源下所有标签全部删除。 取值：   - **true**：是。    - **false**（默认值）：否。 |
| ResourceId | array | 是 | 待删除标签的全球加速资源ID。 - 当**ResourceType**取值为**accelerator**时，取值为标准型全球加速实例ID。 - 当**ResourceType**取值为**basicaccelerator**时，取值为基础型全球加速实例ID。 - 当**ResourceType**取值为**bandwidthpackage**时，取值为带宽包ID。 - 当**ResourceType**取值为**acl**时，取值为访问控制策略组ID。 - 当**ResourceType**取值为**endpointgroup**时，取值为终端节点组ID。  最多支持输入50个全球加速资源I |
| TagKey | array | 否 | 指定待删除标签的标签键。  系统会删除全球加速资源上所有该标签键的标签。  最多支持输入20个标签键。  > **All**取值为**true**时，本参数不生效。 |

**返回字段**

- `RequestId`：请求ID。
