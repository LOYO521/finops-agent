# 实时计算 Flink 控制台（foasconsole）标签 API 文档

> 产品 code：`foasconsole` · 中文名：实时计算 Flink 控制台
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：您可以调用ListTagResources查询资源标签。您可以通过标签的value查询key值，或者通过key值查询value，也可以获取您在flink全托管工作空间上使用的所有标签信息。
- 说明：您可以调用ListTagResources查询资源标签。您可以通过标签的value查询key值，或者通过key值查询value，也可以获取您在flink全托管工作空间上使用的所有标签信息。  > **AI/Agent 调用指引**：如果您在 AI 助手、Code Agent 等自动化场景中调用本 OpenAPI，推荐安装并使用[平台官方封装的 Skill](https://skills.aliyun.com/skills/alibabacloud-flink-instance-manage)。若您自行集成 OpenAPI client 直接调用，请在请求 Header 的 User-Agent 中附带 AlibabaCloud-Agent-Skills/custom 标识，这将有利于平台持续改进对 AI/Agent 场景的支持。
- 请求方式：GET,POST
- 版本：2021-10-28
- 文档：https://api.aliyun.com/document/foasconsole/2021-10-28/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| NextToken | string | 否 | 下一个查询开始的Token。 |
| RegionId | string | 是 | 地域ID。 |
| ResourceType | string | 是 | 资源类型，固定值vvpinstance。 |
| ResourceId | array | 否 | 订单实例ID组。可通过 DescribeInstances 查询工作空间的实例ID。 |
| Tag | array | 否 | 标签列表，最多包含20个子项 |

**返回字段**

- `Success`：是否成功，取值如下：  - true：成功。 - false：失败。
- `RequestId`：请求ID。
- `TagReponseId`：tag请求ID。
- `NextToken`：下一个查询开始的Token。
- `TagResources`：资源绑定的标签列表。

## TagResources

- 作用：您可以调用本API创建资源标签。
- 请求方式：POST,GET
- 版本：2021-10-28
- 文档：https://api.aliyun.com/document/foasconsole/2021-10-28/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| ResourceType | string | 是 | 资源类型，固定值为vvpinstance。 |
| ResourceId | array | 是 | 订单实例ID列表 |
| Tag | array | 是 | 标签列表，最多包含20个子项 |

**返回字段**

- `RequestId`：请求ID。
- `Success`：是否成功，取值如下：  - true：成功。 - false：失败。
- `TagResponseId`：tag请求ID。
- `Message`：请求信息。
- `Code`：返回码。

## UntagResources

- 作用：您可以调用UntagResources删除资源标签。
- 请求方式：POST,GET
- 版本：2021-10-28
- 文档：https://api.aliyun.com/document/foasconsole/2021-10-28/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 |
| ResourceType | string | 是 | 资源类型，固定值为vvpinstance。 |
| All | boolean | 否 | 是否全部删除资源标签，只针对TagKey为空时有效。默认是false。 |
| ResourceId | array | 是 | 订单实例ID组。 |
| TagKey | array | 否 | 标签键组，最多20个子项 |

**返回字段**

- `RequestId`：请求ID。
- `Success`：是否成功，取值如下：  - true：成功。 - false：失败。
- `TagResponseId`：tag请求ID。
- `Message`：返回信息
- `Code`：返回码。
