# 服务器迁移中心 SMC（smc）标签 API 文档

> 产品 code：`smc` · 中文名：服务器迁移中心 SMC
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources查询一个或多个SMC资源（迁移源和迁移任务）已经绑定的标签列表。
- 请求方式：POST,GET
- 版本：2019-06-01
- 文档：https://api.aliyun.com/document/smc/2019-06-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | SMC资源类型。取值范围：  - sourceserver：表示迁移源 - replicationjob：表示迁移任务 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| ResourceId | array | 否 | SMC资源ID列表。SMC资源包括迁移源和迁移任务。列表最大长度 50 |
| Tag | array | 否 | 标签列表。 |

**返回字段**

- `NextToken`：下一个查询开始Token。  NextToken为空，说明当页已显示完所有信息。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `NumberExceed.Tags`：The maximum number of the Tag parameters cannot exceed 20.
- `MissingParameter.ResourceType`：You must specify ResourceType.
- `InvalidResourceType.NotFound`：The specified ResourceType does not exist.
- `NumberExceed.ResourceIds`：The maximum number of ResourceId parameters cannot exceed 50.
- `Duplicate.ResourceId`：The ResourceId contains duplicate values.
- `InvalidResourceId.NotFound`：The specified ResourceIds do not exist.

## TagResources

- 作用：调用TagResources为指定的SMC资源（迁移源和迁移任务）列表统一创建并绑定标签。
- 说明：## 接口说明  每个SMC资源可绑定的标签限额为20。  绑定标签前，阿里云会校验资源已有标签数量，超过限额后返回报错信息。
- 请求方式：POST,GET
- 版本：2019-06-01
- 文档：https://api.aliyun.com/document/smc/2019-06-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | SMC资源类型。取值范围：  - sourceserver：迁移源  - replicationjob：迁移任务 |
| ResourceId | array | 是 | SMC资源ID。SMC资源包括迁移源和迁移任务。N的取值范围：1~50 |
| Tag | array | 是 | 标签信息列表。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NumberExceed.Tags`：The maximum number of the Tag parameters cannot exceed 20.
- `MissingParameter.ResourceType`：You must specify ResourceType.
- `InvalidResourceType.NotFound`：The specified ResourceType does not exist.
- `NumberExceed.ResourceIds`：The maximum number of ResourceId parameters cannot exceed 50.
- `Duplicate.ResourceId`：The ResourceId contains duplicate values.
- `InvalidResourceId.NotFound`：The specified ResourceIds do not exist.

## UntagResources

- 作用：为指定的SMC资源（迁移源和迁移任务）统一解绑并删除标签。
- 说明：如果标签不再使用，您可以使用此接口为迁移源和迁移任务统一解绑并删除标签。
- 请求方式：POST,GET
- 版本：2019-06-01
- 文档：https://api.aliyun.com/document/smc/2019-06-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | SMC资源类型。取值范围：  - sourceserver：迁移源。  - replicationjob：迁移任务。 |
| All | boolean | 否 | 是否删除SMC资源绑定的全部标签。仅当请求中未设置`TagKey.N`时该参数有效。取值范围：  - true：删除指定SMC资源绑定的全部标签。若指定的SMC资源未绑定任何标签，则不做处理。 - false：不删除指定SMC资源绑定的任何标签。  默认值：false。 |
| ResourceId | array | 是 | SMC资源ID。SMC资源包括迁移源和迁移任务。N的取值范围：1~50。 |
| TagKey | array | 否 | SMC资源的标签键。标签键大小写敏感。N的取值范围：1~20。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NumberExceed.Tags`：The maximum number of the Tag parameters cannot exceed 20.
- `MissingParameter.ResourceType`：You must specify ResourceType.
- `InvalidResourceType.NotFound`：The specified ResourceType does not exist.
- `NumberExceed.ResourceIds`：The maximum number of ResourceId parameters cannot exceed 50.
- `Duplicate.ResourceId`：The ResourceId contains duplicate values.
- `InvalidResourceId.NotFound`：The specified ResourceIds do not exist.
