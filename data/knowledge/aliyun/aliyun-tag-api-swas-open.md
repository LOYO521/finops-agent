# 轻量应用服务器（swas-open）标签 API 文档

> 产品 code：`swas-open` · 中文名：轻量应用服务器
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources查询一个或多个轻量资源（实例、快照、磁盘、镜像、命令、防火墙规则）已经绑定的标签信息。
- 请求方式：POST,GET
- 版本：2020-06-01
- 文档：https://api.aliyun.com/document/swas-open/2020-06-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ClientToken | string | 否 | 保证请求幂等性。从您的客户端生成一个参数值，确保不同请求间该参数值唯一。**ClientToken**只支持ASCII字符，且不能超过64个字符。更多信息，请参见[如何保证幂等性](~~25693~~)。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| ResourceType | string | 是 | 资源类型，取值范围：  - instance：实例。 - snapshot：快照。 - customimage：镜像。 - command：命令。 - firewallrule：防火墙规则。 - disk：磁盘。 |
| ResourceId | array | 否 | 资源ID，最多50个资源ID。 |
| Tag | array | 否 | 标签列表，最多包含20个标签。 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个。
- `RequestId`：请求ID。
- `TagResources`：

## TagResources

- 作用：对轻量应用服务器、快照、自定义镜像、命令、防火墙规则和磁盘绑定标签，便于查看和管理轻量资源。
- 请求方式：POST,GET
- 版本：2020-06-01
- 文档：https://api.aliyun.com/document/swas-open/2020-06-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ClientToken | string | 否 | 保证请求幂等性。从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken只支持ASCII字符，且不能超过64个字符。更多详情，请参见[如何保证幂等性](~~25693~~)。 |
| ResourceType | string | 是 | 资源类型，取值范围：  - instance：实例。 - snapshot：快照。 - customimage：自定义镜像。 - command：命令。 - firewallrule：防火墙规则。 - disk：磁盘。 |
| ResourceId | array | 是 | 资源ID，最多 50个子项。 |
| Tag | array | 是 | 标签列表，最多包含20个子项。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：为指定的轻量资源（实例、快照、磁盘、镜像、命令、防火墙规则）统一解绑并删除标签。
- 请求方式：POST,GET
- 版本：2020-06-01
- 文档：https://api.aliyun.com/document/swas-open/2020-06-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ClientToken | string | 否 | 保证请求幂等性。从您的客户端生成一个参数值，确保不同请求间该参数值唯一。ClientToken只支持ASCII字符，且不能超过64个字符。更多信息，请参见[如何保证幂等性](~~25693~~)。 |
| ResourceType | string | 是 | 资源类型，取值范围：   - instance：实例。 - snapshot：快照。 - customimage：自定义镜像。 - command：命令。 - firewallrule：防火墙规则。 - disk：磁盘。 |
| All | boolean | 否 | 是否全部删除，只针对TagKey.N为空时有效。 取值范围：  - true：删除指定轻量资源绑定的全部标签。若指定的轻量资源未绑定任何标签，则不做处理。 - false：不删除指定轻量资源绑定的任何标签。  默认是 false。 |
| ResourceId | array | 是 | 资源ID，最多50个子项。 |
| TagKey | array | 否 | 标签键，最多20个子项。 |

**返回字段**

- `RequestId`：请求ID。
