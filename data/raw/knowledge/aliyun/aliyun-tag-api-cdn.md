# CDN（cdn）标签 API 文档

> 产品 code：`cdn` · 中文名：CDN
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources查询资源标签列表。
- 请求方式：GET,POST
- 版本：2018-05-10
- 文档：https://api.aliyun.com/document/cdn/2018-05-10/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| TagOwnerUid | string | 否 | 标签所属阿里云账号ID。 |
| TagOwnerBid | string | 否 | 标签拥有者Bid。 |
| ResourceType | string | 是 | 资源类型。固定值：**DOMAIN**。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| ResourceId | array | 否 | 资源ID。 |
| Tag | array | 否 | 标签组合。 |

**返回字段**

- `NextToken`：下一个查询开始Token。
- `RequestId`：请求ID。
- `TagResources`：

**错误码**

- `InvalidRegionId.Malformed`：The specified RegionId is invalid.
- `MissParameter.TagOrResourceId`：Either Tag or ResourceId must be specified.
- `TagIsInvalid`：The number of Tag exceeds 20.
- `ResourceIdIsInvalid`：The number of ResourceId exceeds 50.
- `TagKeyIsInvalid`：The specified TagKey is invalid.
- `TagValueIsInvalid`：The specified TagValue is invalid.

## TagResources

- 作用：调用TagResources添加资源标签。
- 说明：> 单用户调用频率：100次/秒。
- 请求方式：GET,POST
- 版本：2018-05-10
- 文档：https://api.aliyun.com/document/cdn/2018-05-10/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。固定值：**DOMAIN**。 |
| ResourceId | array | 是 | 资源ID列表。列表元素数量最大：50。 |
| Tag | array | 是 | 标签列表。列表元素数量最大：20。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `InvalidRegionId.Malformed`：The specified RegionId is invalid.
- `Resource.NotExist`：Resources does not exist.
- `TagKeyIsInvalid`：The specified TagKey is invalid.
- `TooManyTags`：Too many tags.
- `InvalidTagKey`：The key should not be null, start with "acs:" or "aliyun", contain "http://" or "https://" or have special symbols:.!@#$%?/^&*)(+={}[]",'<>~·`?;.
- `InvalidTagValue`：The tag value cannot contain these special symbols:http://, https://
- `ReservedTagKey`：The tag key is used internally as a reserved field and is not allowed to be used.
- `TagValueIsInvalid`：The specified TagValue is invalid.
- `TagKeyRepeated`：The specified TagKey is duplicated.
- `TagIsInvalid`：The number of Tag exceeds 20.

## UntagResources

- 作用：调用UntagResources删除资源标签。
- 说明：> 单用户调用频率：100次/秒。
- 请求方式：GET,POST
- 版本：2018-05-10
- 文档：https://api.aliyun.com/document/cdn/2018-05-10/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型。固定值：**DOMAIN**。 |
| All | boolean | 否 | 删除所有标签。取值： - **true**：是。 - **false**：否。  默认取值为**false**。 |
| ResourceId | array | 是 | 资源ID列表。列表元素数量最多50个。 |
| TagKey | array | 否 | 标签键列表。列表元素数量最大20个。 |

**返回字段**

- `RequestId`：请求ID。

**错误码**

- `TagIsInvalid`：The number of Tag exceeds 20.
- `ResourceIdIsInvalid`：The number of ResourceId exceeds 50.
- `TagKeyRepeated`：The specified TagKey is duplicated.
