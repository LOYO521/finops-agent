# 服务网格 ASM（servicemesh）标签 API 文档

> 产品 code：`servicemesh` · 中文名：服务网格 ASM
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources查询实例上的用户标签。
- 请求方式：GET,POST
- 版本：2020-01-11
- 文档：https://api.aliyun.com/document/servicemesh/2020-01-11/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 服务网格所在地域ID。 |
| ResourceType | string | 是 | 系统规定参数，固定为`servicemesh`。 |
| ResourceId | array | 否 | 网格实例ID列表。 |
| Tag | array | 否 | 标签列表，最多包含20个子项。 |
| NextToken | string | 否 | 表示当前调用返回读取到的位置。显示为空表示数据已经读取完毕。 |

**返回字段**

- `RequestId`：请求ID。
- `NextToken`：表示当前调用返回读取到的位置。显示为空表示数据已经读取完毕。
- `TagResources`：查询到的集群和标签的信息。

## TagResources

- 作用：调用TagResources添加或修改资源的用户标签。
- 请求方式：GET,POST
- 版本：2020-01-11
- 文档：https://api.aliyun.com/document/servicemesh/2020-01-11/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 服务网格所在地域ID。 |
| ResourceType | string | 是 | 系统规定参数，固定为`servicemesh`。 |
| ResourceId | array | 是 | 网格实例ID列表。 |
| Tag | array | 是 | 标签列表。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：调用UntagResources删除实例上的用户标签。
- 请求方式：GET,POST
- 版本：2020-01-11
- 文档：https://api.aliyun.com/document/servicemesh/2020-01-11/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 服务网格所在地域ID。 |
| ResourceType | string | 是 | 系统规定参数，固定为`servicemesh`。 |
| ResourceId | array | 是 | 网格实例ID列表。 |
| TagKey | array | 否 | 标签键列表。 |
| All | boolean | 否 | 是否全部删除，只针对TagKey.N为空时有效。取值范围：  - true：全部删除。 - false：不全部删除。  默认为 false。 |

**返回字段**

- `RequestId`：请求ID。
