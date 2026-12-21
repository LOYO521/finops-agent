# Web 应用防火墙（waf-openapi）标签 API 文档

> 产品 code：`waf-openapi` · 中文名：Web 应用防火墙
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：查询标签键。
- 请求方式：POST,GET
- 版本：2021-10-01
- 文档：https://api.aliyun.com/document/waf-openapi/2021-10-01/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | WAF实例所属地域。取值：  - **cn-hangzhou**：表示中国内地。  - **ap-southeast-1**：表示非中国内地。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| ResourceType | string | 是 | 资源类型定义。取值：ALIYUN::WAF::DEFENSERESOURCE |
| InstanceId | string | 是 | WAF实例的ID。  > 您可以调用[DescribeInstance](~~433756~~)查询当前WAF实例的ID。 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个。
- `RequestId`：本次请求的ID。
- `Keys`：标签键及类型列表。

## ListTagResources

- 作用：查询资源已经绑定的标签。
- 请求方式：POST,GET
- 版本：2021-10-01
- 文档：https://api.aliyun.com/document/waf-openapi/2021-10-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | WAF实例所属地域。取值：  - **cn-hangzhou**：表示中国内地。  - **ap-southeast-1**：表示非中国内地。 |
| NextToken | string | 否 | 下一个查询开始Token |
| ResourceType | string | 是 | 资源类型定义。取值：ALIYUN::WAF::DEFENSERESOURCE |
| ResourceId | array | 否 | 资源ID，最多 50 个子项。  > - 本参数实际为条件必填，调用时必须提供至少一个 ResourceId.N 值。当 ResourceType 为 ALIYUN::WAF::DEFENSERESOURCE 时，ResourceId 的取值对应[DescribeDefenseResources](~~461612~~)接口返回的 Resources[].Resource 字段。 |
| Tag | array | 否 | 标签列表，最多包含20个子项 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个
- `RequestId`：请求ID。
- `TagResources`：资源列表

## ListTagValues

- 作用：查询指定标签键对应的标签值。
- 请求方式：POST,GET
- 版本：2021-10-01
- 文档：https://api.aliyun.com/document/waf-openapi/2021-10-01/ListTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| NextToken | string | 否 | 下一个查询开始Token |
| ResourceType | string | 是 | 资源类型定义。固定取值：ALIYUN::WAF::DEFENSERESOURCE |
| InstanceId | string | 是 | WAF实例ID。  > 您可以通过调用[DescribeInstance](~~433756~~)接口查看当前WAF实例ID。 |
| Key | string | 是 | 标签键。 |
| RegionId | string | 是 | WAF实例所属地域。取值：  - **cn-hangzhou**：表示中国内地。  - **ap-southeast-1**：表示非中国内地。 |
| ResourceManagerResourceGroupId | string | 否 | 阿里云资源组ID。 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个。
- `RequestId`：请求ID。
- `Values`：标签值列表。

## TagResources

- 作用：指定一个或多个资源创建并绑定标签。
- 请求方式：POST,GET
- 版本：2021-10-01
- 文档：https://api.aliyun.com/document/waf-openapi/2021-10-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | WAF实例所属地域。取值：  - **cn-hangzhou**：表示中国内地。  - **ap-southeast-1**：表示非中国内地。 |
| ResourceType | string | 是 | 资源类型定义。取值：ALIYUN::WAF::DEFENSERESOURCE |
| ResourceId | array | 是 | 资源ID,最多 50个子项 |
| Tag | array | 是 | 标签列表，最多包含20个子项 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：为指定的一个或多个资源统一解绑并删除标签。
- 请求方式：POST,GET
- 版本：2021-10-01
- 文档：https://api.aliyun.com/document/waf-openapi/2021-10-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | WAF实例所属地域。取值：  - **cn-hangzhou**：表示中国内地。  - **ap-southeast-1**：表示非中国内地。 |
| ResourceType | string | 是 | 资源类型定义。取值：ALIYUN::WAF::DEFENSERESOURCE |
| All | boolean | 否 | 是否解绑指定资源组或资源目录成员的全部标签。取值： - false（默认值）：否 - true：是 |
| ResourceId | array | 是 | 资源ID列表，最多50个子项 |
| TagKey | array | 否 | 标签键列表，最多20个子项。 |

**返回字段**

- `RequestId`：请求ID。
