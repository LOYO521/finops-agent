# 云服务器 ECS（ecs）标签 API 文档

> 产品 code：`ecs` · 中文名：云服务器 ECS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询一个或多个ECS资源已经绑定的标签列表
- 说明：## 接口说明  请求中至少指定以下任一参数，以确定查询对象。  - `ResourceId.N` - `Tag.N`（`Tag.N.Key`与`Tag.N.Value`） - `TagFilter.N`  同时指定下列参数时，返回结果中仅包含同时满足这两个条件的ECS资源。  - `Tag.N`和`ResourceId.N` - `TagFilter.N`和`ResourceId.N`
- 请求方式：POST,GET
- 版本：2014-05-26
- 文档：https://api.aliyun.com/document/ecs/2014-05-26/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID，您可以调用[DescribeRegions](~~25609~~)查看最新的阿里云地域列表。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| ResourceType | string | 是 | 资源类型定义。取值范围：  - instance：ECS实例。 - disk：磁盘。 - snapshot：快照。 - image：镜像。 - securitygroup：安全组。 - volume：存储卷。 - eni：弹性网卡。 - ddh：专有宿主机。 - ddhcluster：专有宿主机集群。 - keypair：SSH密钥对。 - launchtemplate：启动模板。 - reservedinstance：预留实例券。 - snapshotpolicy：自动快照策略。 - elasticityassurance：弹性保障。 - capacityreservation：容量预定。  |
| ResourceId | array | 否 | ECS资源ID。N的取值范围为1~50。 |
| Tag | array | 否 | 标签列表。 |
| TagFilter | array | 否 | Tag过滤规则。   > 该参数正在邀测中，暂未开放使用。 |

**返回字段**

- `NextToken`：下一个查询开始Token。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `InvalidDefaultResourceGroup.NotSupported`：The specified parameter Tag is not support for default resource group.
- `InvalidTag.NotSupported`：You can only specify Tag for either resource tag or resource group.
- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed , Valid : 50.
- `NumberExceed.Tags`：The Tags parameter's number is exceed , Valid : 20.
- `Duplicate.TagKey`：The Tag.N.Key contain duplicate key.
- `InvalidTagKey.Malformed`：The specified Tag.n.Key is not valid.
- `InvalidTagValue.Malformed`：The specified Tag.n.Value is not valid.
- `OperationDenied.QuotaExceed`：The quota of tags on resource is beyond permitted range.
- `InvalidTag.Mismatch`：The specified Tag.n.Key and Tag.n.Value are not match.
- `InvalidTagCount`：The specified tags are beyond the permitted range.

## TagResources

- 作用：为指定的ECS资源列表统一创建并绑定标签。
- 说明：## 接口说明  绑定标签前，阿里云会校验资源已有标签数量。超过限制值后返回报错信息。更多信息，请参见[使用限制](~~25412~~)。
- 请求方式：POST,GET
- 版本：2014-05-26
- 文档：https://api.aliyun.com/document/ecs/2014-05-26/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。您可以调用[DescribeRegions](~~25609~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型定义。取值范围：  - instance：ECS实例。 - disk：磁盘。 - snapshot：快照。 - image：镜像。 - securitygroup：安全组。 - volume：存储卷。 - eni：弹性网卡。 - ddh：专有宿主机。 - ddhcluster：专有宿主机集群。 - keypair：SSH密钥对。 - launchtemplate：启动模板。 - reservedinstance：预留实例券。 - snapshotpolicy：自动快照策略。 - elasticityassurance：弹性保障。 - capacityreservation：容量预定。  |
| ResourceId | array | 是 | 资源ID数组。数组长度：1~50。 |
| Tag | array | 是 | 标签数组。数组长度：1~20。如果数组中有多个标签对象，标签键`Key`不允许重复。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed , Valid : 50.
- `NumberExceed.Tags`：The Tags parameter's number is exceed , Valid : 20.
- `Duplicate.TagKey`：The Tag.N.Key contain duplicate key.
- `InvalidTagKey.Malformed`：The specified Tag.n.Key is not valid.
- `InvalidTagValue.Malformed`：The specified Tag.n.Value is not valid.
- `OperationDenied.QuotaExceed`：The quota of tags on resource is beyond permitted range.
- `InvalidTag.Mismatch`：The specified Tag.n.Key and Tag.n.Value are not match.
- `InvalidTagCount`：The specified tags are beyond the permitted range.
- `Invalid.Scope`：The specified scope is invalid.
- `PermissionDenied.TagOwnerBid`：The specified operator not have permission to set TagOwnerBid value.

## UntagResources

- 作用：调用UntagResources为指定的ECS资源列表统一解绑标签。解绑后，如果该标签没有绑定其他任何资源，会被自动删除。
- 请求方式：POST,GET
- 版本：2014-05-26
- 文档：https://api.aliyun.com/document/ecs/2014-05-26/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 资源所属的地域ID。您可以调用[DescribeRegions](~~25609~~)查看最新的阿里云地域列表。 |
| ResourceType | string | 是 | 资源类型定义。取值范围：  - instance：ECS实例。 - disk：磁盘。 - snapshot：快照。 - image：镜像。 - securitygroup：安全组。 - volume：存储卷。 - eni：弹性网卡。 - ddh：专有宿主机。 - ddhcluster：专有宿主机集群。 - keypair：SSH密钥对。 - launchtemplate：启动模板。 - reservedinstance：预留实例券。 - snapshotpolicy：自动快照策略。 - elasticityassurance：弹性保障。 - capacityreservation：容量预定。  |
| All | boolean | 否 | 是否解绑资源上全部的标签。当请求中未设置TagKey.N时，该参数才有效。取值范围： - true - false  默认值：false |
| ResourceId | array | 是 | 资源ID列表。可输入最多50个资源ID。 |
| TagKey | array | 否 | 资源的标签键列表。可输入最多20个标签键。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `NumberExceed.ResourceIds`：The ResourceIds parameter's number is exceed , Valid : 50
- `NumberExceed.Tags`：The Tags parameter's number is exceed , Valid : 20
- `Duplicate.TagKey`：The Tag.N.Key contain duplicate key.
- `InvalidTagKey.Malformed`：The specified Tag.n.Key is not valid.
- `InvalidTagValue.Malformed`：The specified Tag.n.Value is not valid.
- `OperationDenied.QuotaExceed`：The quota of tags on resource is beyond permitted range.
- `InvalidTag.Mismatch`：The specified Tag.n.Key and Tag.n.Value are not match.
- `InvalidTagCount`：The specified tags are beyond the permitted range.
- `Invalid.Scope`：The specified scope is invalid.
- `PermissionDenied.TagOwnerBid`：The specified operator not have permission to set TagOwnerBid value.
