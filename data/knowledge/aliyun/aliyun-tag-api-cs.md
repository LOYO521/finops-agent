# 容器服务 Kubernetes（cs）标签 API 文档

> 产品 code：`cs` · 中文名：容器服务 Kubernetes
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：您可以为集群添加标签键值对，让集群开发或运维人员能够更灵活地对集群进行分类管理，更好的支持监控、成本分析、租户隔离等需求。您可以调用ListTagResources接口，获取资源标签的列表并查询标签的详细信息，例如键值对、绑定的集群等。
- 请求方式：GET
- 版本：2015-12-15
- 文档：https://api.aliyun.com/document/cs/2015-12-15/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| resource_ids | array | 是 | 要查询的资源ID列表。 |
| resource_type | string | 是 | 资源类型。  CLUSTER：集群。 |
| region_id | string | 是 | 地域ID。 |
| tags | array | 否 | 要查询的标签列表，限制最多包含20个子项。 |
| next_token | string | 否 | 下一个查询开始的令牌。 |

**返回字段**

- `next_token`：下一个查询开始的令牌。
- `request_id`：请求ID。
- `tag_resources`：标签资源集。

## TagResources

- 作用：您可以为集群添加标签键值对，让集群开发或运维人员能够更灵活地对集群进行分类管理，更好的支持监控、成本分析、租户隔离等需求。您可以调用TagResources接口，为集群绑定标签。
- 请求方式：PUT
- 版本：2015-12-15
- 文档：https://api.aliyun.com/document/cs/2015-12-15/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 请求体参数。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：当您无需使用集群的标签键值对时，您可以调用UntagResources接口，删除资源标签。
- 请求方式：DELETE
- 版本：2015-12-15
- 文档：https://api.aliyun.com/document/cs/2015-12-15/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| region_id | string | 是 | 资源所属的地域ID。 |
| resource_ids | array | 是 | 资源ID列表。最多支持添加50个资源ID。 |
| resource_type | string | 是 | 资源类型。  CLUSTER：集群。 |
| tag_keys | array | 是 | 资源的标签键列表。最多支持添加20个资源的标签键。 |
| all | boolean | 否 | 是否删除全部自定义标签，仅当`tag_keys`为空时生效。取值范围：  - `true`: 删除全部标签。 - `false`: 不删除全部标签。 |

**返回字段**

- `RequestId`：请求ID。
