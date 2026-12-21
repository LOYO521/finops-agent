# 消息队列 Kafka（alikafka）标签 API 文档

> 产品 code：`alikafka` · 中文名：消息队列 Kafka
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources查询资源绑定的标签列表。
- 请求方式：POST,GET
- 版本：2019-09-16
- 文档：https://api.aliyun.com/document/alikafka/2019-09-16/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源的地域ID。 |
| ResourceType | string | 是 | 资源类型。枚举类型。取值：  - **INSTANCE**：实例。  - **TOPIC**：主题。  - **CONSUMERGROUP**：消费组。 |
| NextToken | string | 否 | 下一个查询开始的Token。 |
| ResourceId | array | 否 | 打标的资源ID 。资源ID规则：  - 实例：instanceId  - Topic ：Kafka_alikafka_instanceId_topic  - Group：Kafka_alikafka_instanceId_consumerGroup  例如：实例ID为alikafka_post-cn-v0h1fgs2xxxx、Topic名称为test-topic、Group名称为test-consumer-group，则各资源ID分别为alikafka_post-cn-v0h1fgs2xxxx、Kafka_alikafka_post-cn-v0h1fgs2xxxx_test-topic、Kaf |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `NextToken`：下一个查询开始Token。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `Acl.AddSasl.Error`：Failed to add a user. Please refer to the document and try again. If in doubt, submit a work order.
- `Acl.DelSasl.Error`：Failed to delete the user. Check the request parameters and try again.
- `Acl.Disable.Error`：The Acl function is disabled. Enable it by referring to the documentation and try again.
- `Acl.DuplicatedAuth.Error`：The authorization has already been granted, please do not repeat the authorization.
- `ADMIN_GET_BROKER_CONFIG_ERROR`：%s. Please check and try again later.
- `ADMIN_UPDATE_BROKER_CONFIG_ERROR`：%s. Please check and try again later.
- `ADMIN_UPDATE_SUB_PERM_ERROR`：%s. Please check and try again later.
- `ADMIN_UPDATE_TOPIC_PERM_ERROR`：%s. Please check and try again later.
- `AgentBusinessError`：Internal error, please try again, if invalid, please submit the work order.
- `AgentError`：A system exception occurred. Please submit a ticket.

## TagResources

- 作用：调用TagResources为资源绑定标签。
- 请求方式：POST,GET
- 版本：2019-09-16
- 文档：https://api.aliyun.com/document/alikafka/2019-09-16/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源的地域ID。 |
| ResourceType | string | 是 | 资源类型。枚举类型。取值：  - **INSTANCE**  - **TOPIC**  - **CONSUMERGROUP**  >不区分大小写。 |
| ResourceId | array | 是 | 资源ID列表。 |
| Tag | array | 是 | 标签列表。 |
| InstanceId | string | 否 | 所需绑定标签的资源所在的实例的ID。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `Acl.AddSasl.Error`：Failed to add a user. Please refer to the document and try again. If in doubt, submit a work order.
- `Acl.DelSasl.Error`：Failed to delete the user. Check the request parameters and try again.
- `Acl.Disable.Error`：The Acl function is disabled. Enable it by referring to the documentation and try again.
- `Acl.DuplicatedAuth.Error`：The authorization has already been granted, please do not repeat the authorization.
- `ADMIN_GET_BROKER_CONFIG_ERROR`：%s. Please check and try again later.
- `ADMIN_UPDATE_BROKER_CONFIG_ERROR`：%s. Please check and try again later.
- `ADMIN_UPDATE_SUB_PERM_ERROR`：%s. Please check and try again later.
- `ADMIN_UPDATE_TOPIC_PERM_ERROR`：%s. Please check and try again later.
- `AgentBusinessError`：Internal error, please try again, if invalid, please submit the work order.
- `AgentError`：A system exception occurred. Please submit a ticket.

## UntagResources

- 作用：调用UntagResources为资源解绑标签。
- 请求方式：POST,GET
- 版本：2019-09-16
- 文档：https://api.aliyun.com/document/alikafka/2019-09-16/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源的地域ID。 |
| ResourceType | string | 是 | 资源类型。枚举类型，目前支持的资源类型： - **INSTANCE**  - **TOPIC**  - **CONSUMERGROUP**  > 不区分大小写。 |
| All | boolean | 否 | 是否解除资源绑定的全部标签。TagKey.N为空时，该参数有效。默认值为**false**。 |
| ResourceId | array | 是 | 需要解绑的资源ID。 |
| TagKey | array | 否 | 资源的标签键。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `Acl.AddSasl.Error`：Failed to add a user. Please refer to the document and try again. If in doubt, submit a work order.
- `Acl.DelSasl.Error`：Failed to delete the user. Check the request parameters and try again.
- `Acl.Disable.Error`：The Acl function is disabled. Enable it by referring to the documentation and try again.
- `Acl.DuplicatedAuth.Error`：The authorization has already been granted, please do not repeat the authorization.
- `ADMIN_GET_BROKER_CONFIG_ERROR`：%s. Please check and try again later.
- `ADMIN_UPDATE_BROKER_CONFIG_ERROR`：%s. Please check and try again later.
- `ADMIN_UPDATE_SUB_PERM_ERROR`：%s. Please check and try again later.
- `ADMIN_UPDATE_TOPIC_PERM_ERROR`：%s. Please check and try again later.
- `AgentBusinessError`：Internal error, please try again, if invalid, please submit the work order.
- `AgentError`：A system exception occurred. Please submit a ticket.
