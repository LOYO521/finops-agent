# 逻辑编排（composer）标签 API 文档

> 产品 code：`composer` · 中文名：逻辑编排
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：获取指定标签的资源列表。
- 请求方式：POST,GET
- 版本：2018-12-12
- 文档：https://api.aliyun.com/document/composer/2018-12-12/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型定义，可取的值有：  - ALIYUN::LC::FLOW：逻辑编排工作流 |
| NextToken | string | 否 | 下一个查询开始Token |
| MaxResults | integer | 否 | 单页返回最大数 |
| ResourceId | array | 否 | 资源 ID 列表 |
| Tag | array | 否 | 标签列表。列表最大长度为 20 |

**返回字段**

- `NextToken`：下一个查询开始Token
- `RequestId`：请求ID
- `TotalCount`：资源总数
- `TagResources`：资源和标签的关系列表。

## TagResources

- 作用：为一个或多个资源打标签。
- 请求方式：POST,GET
- 版本：2018-12-12
- 文档：https://api.aliyun.com/document/composer/2018-12-12/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，可取的值有：  - ALIYUN::LC::FLOW：逻辑编排工作流 |
| ResourceId | array | 是 | 资源ID列表。最多可输入50个资源ID。 |
| Tag | array | 是 | 标签列表。列表最大长度为 20 |

**返回字段**

- `Success`：请求是否成功
- `RequestId`：请求ID

## UntagResources

- 作用：删除一个或多个资源的标签。
- 请求方式：POST,GET
- 版本：2018-12-12
- 文档：https://api.aliyun.com/document/composer/2018-12-12/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型定义，可取的值有：  - ALIYUN::LC::FLOW：逻辑编排工作流 |
| All | boolean | 否 | 是否全部删除，只针对TagKey.N为空时有效。取值范围：  - true，全部删除 - false，不全部删除  默认是 false |
| ResourceId | array | 是 | 资源ID列表。最多可输入50个资源ID。 |
| TagKey | array | 否 | 资源的标签键列表。最大长度为20。一旦传入该值，则不允许为空字符串。最多支持128个字符，不能以`aliyun`和`acs:`开头，不能包含`http://`或者`https://`。 |

**返回字段**

- `Success`：是否成功
- `RequestId`：请求ID
