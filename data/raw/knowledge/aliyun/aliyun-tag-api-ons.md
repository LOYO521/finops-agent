# 消息队列 RocketMQ（ons）标签 API 文档

> 产品 code：`ons` · 中文名：消息队列 RocketMQ
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources查询资源绑定的标签列表。
- 说明：><notice>阿里云提供的OpenAPI属于管控类API，用于管理和查询阿里云服务的相关资源。仅推荐在管控链路集成，消息收发的核心数据链路中严禁依赖OpenAPI实现，否则可能会导致链路产生风险。></notice>  调用**ListTagResources**接口时，标签键**Tag.N.Key**和资源ID **ResourceId.N**至少需要输入一个。您可以查询某资源下的所有标签，也可以根据指定标签键查询标签值及标签所绑定的资源。 - 若输入标签键**Tag.N.Key**，则可以查询标签值**Tag.N.Value**和标签所绑定的资源ID **ResourceId.N**。 - 若输入资源ID **ResourceId.N**，则可以查询指定资源下所有的标签信息，包括标签键**Tag.N.Key**及标签值**Tag.N.Value**。
- 请求方式：POST,GET
- 版本：2019-02-14
- 文档：https://api.aliyun.com/document/ons/2019-02-14/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| InstanceId | string | 否 | 需查询的标签所绑定资源所在的实例ID。 > 如果您需查询的是Topic、Group的标签，则必须填写该参数。 |
| ResourceType | string | 是 | 资源类型。枚举类型。取值如下：  - **INSTANCE** - **TOPIC** - **GROUP** |
| NextToken | string | 否 | 下一页查询开始的Token。 |
| Tag | array | 否 | 标签列表。列表元素个数不得超过 20。 |
| ResourceId | array | 否 | 资源ID列表。 |

**返回字段**

- `NextToken`：下一页查询开始的Token。
- `RequestId`：公共参数，每个请求的ID都是唯一的，可用于排查和定位问题。
- `TagResources`：由资源及其标签组成的集合，包含了资源ID、资源类型和标签键值等信息。

## TagResources

- 作用：调用TagResources为资源绑定标签。
- 说明：><notice>阿里云提供的OpenAPI属于管控类API，用于管理和查询阿里云服务的相关资源。仅推荐在管控链路集成，消息收发的核心数据链路中严禁依赖OpenAPI实现，否则可能会导致链路产生风险。></notice>本接口一般在需要对云消息队列 RocketMQ 版的资源进行归类时使用，便于搜索和资源聚合。
- 请求方式：POST,GET
- 版本：2019-02-14
- 文档：https://api.aliyun.com/document/ons/2019-02-14/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| InstanceId | string | 否 | 所需绑定标签的资源所在的实例的ID。 > 如需为Topic或Group ID绑定标签，则必须填写该参数。 |
| ResourceType | string | 是 | 资源类型。枚举类型。取值：  - **INSTANCE** - **TOPIC** - **GROUP** |
| Tag | array | 是 | 标签列表。 |
| ResourceId | array | 是 | 资源ID列表 |

**返回字段**

- `RequestId`：公共参数，每个请求的ID都是唯一的，可用于排查和定位问题。

## UntagResources

- 作用：调用UntagResources为资源解绑并删除标签。
- 说明：><notice>阿里云提供的OpenAPI属于管控类API，用于管理和查询阿里云服务的相关资源。仅推荐在管控链路集成，消息收发的核心数据链路中严禁依赖OpenAPI实现，否则可能会导致链路产生风险。></notice>
- 请求方式：POST,GET
- 版本：2019-02-14
- 文档：https://api.aliyun.com/document/ons/2019-02-14/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| InstanceId | string | 否 | 如需解除Topic和Group ID与标签的绑定关系，该参数为必填。 |
| ResourceType | string | 是 | 资源类型。枚举类型，目前支持的资源类型：  - **INSTANCE** - **TOPIC** - **GROUP** |
| All | boolean | 否 | 是否删除资源绑定的全部标签。当请求中未设置**TagKey**时该参数有效。默认值**false**。 |
| ResourceId | array | 是 | 资源ID列表。 |
| TagKey | array | 否 | 资源的标签键列表。 |

**返回字段**

- `RequestId`：公共参数，每个请求的ID都是唯一的，可用于排查和定位问题。
