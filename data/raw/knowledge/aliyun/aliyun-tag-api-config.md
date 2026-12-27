# 配置审计（config）标签 API 文档

> 产品 code：`config` · 中文名：配置审计
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询配置审计中资源绑定的标签。
- 请求方式：POST
- 版本：2020-09-07
- 文档：https://api.aliyun.com/document/config/2020-09-07/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 标签所属的地域ID。 |
| NextToken | string | 否 | 下一个查询开始的Token。 |
| ResourceType | string | 是 | 配置审计的资源类型。取值： - `ACS::Config::Rule`：单账号下的规则。 - `ACS::Config::AggregateConfigRule`：多账号下的规则。 - `ACS::Config::Aggregator`：账号组。 - `ACS::Config::CompliancePack`：单账号下的合规包。 - `ACS::Config::AggregateCompliancePack`：多账号下的合规包。 |
| ResourceId | array | 否 | 资源ID。  最多支持为50个资源绑定标签。 |
| Tag | array | 否 | 资源的标签。  最多支持绑定20个标签。 |

**返回字段**

- `NextToken`：下一个查询开始的Token。  > 如果为空，则说明无下一页。
- `RequestId`：请求ID。
- `TagResources`：

## TagResources

- 作用：为配置审计的规则、账号组和合规包绑定标签。
- 请求方式：POST
- 版本：2020-09-07
- 文档：https://api.aliyun.com/document/config/2020-09-07/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 标签所属的地域ID。 |
| ResourceType | string | 是 | 配置审计的资源类型。取值： - `ACS::Config::Rule`：单账号下的规则。 - `ACS::Config::AggregateConfigRule`：多账号下的规则。 - `ACS::Config::Aggregator`：账号组。 - `ACS::Config::CompliancePack`：单账号下的合规包。 - `ACS::Config::AggregateCompliancePack`：多账号下的合规包。 |
| ResourceId | array | 是 | 资源ID。 |
| Tag | array | 是 | 资源的标签。  最多支持绑定20个标签。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：为配置审计中的资源解绑标签。
- 请求方式：POST
- 版本：2020-09-07
- 文档：https://api.aliyun.com/document/config/2020-09-07/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 标签所属的地域ID。 |
| ResourceType | string | 是 | 配置审计的资源类型。取值： - `ACS::Config::Rule`：单账号下的规则。 - `ACS::Config::AggregateConfigRule`：多账号下的规则。 - `ACS::Config::Aggregator`：账号组。 - `ACS::Config::CompliancePack`：单账号下的合规包。 - `ACS::Config::AggregateCompliancePack`：多账号下的合规包。 |
| ResourceId | array | 是 | 资源ID。  单次最多支持为50个资源解绑标签。 |
| TagKey | array | 否 | 资源的标签。 |
| All | boolean | 否 | 是否解绑资源上全部的标签。取值：  - true：解绑资源上全部的标签。  - false（默认值）：解绑资源上指定的标签。 |

**返回字段**

- `RequestId`：请求ID。
