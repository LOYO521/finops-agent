# API 网关（cloudapi）标签 API 文档

> 产品 code：`cloudapi` · 中文名：API 网关
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询可见的资源标签关系。
- 说明：- 对于Tag.N.Key及Tag.N.Value中相同的N是一对键值对。 - ResourceId.N需满足所有输入的键值对。当输入多个键值对，查询结果为资源中包含指定多个键值对的资源。 - 查询返回符合条件的标签资源关系，当过滤后没有匹配的资源标签关系则返回空列表。 - 用户同时查询用户标签跟可见系统标签。 - 除必填参数传入外，传入ResourceId.N，查询某个region的指定资源的可见资源标签关系。 - 除必填参数传入外，传入Tag.N.Key，查询某个region的指定Key下的可见资源标签关系。 - ResourceId.N 及 (Tag.N.Key,Tag.N.Value) 至少存在一个。 - 单次操作，标签可以为相同类型的，也可以不同类型。 - 用户对于用户标签全部的查询权限，用户有查询可见系统标签的权限。
- 请求方式：POST,GET
- 版本：2016-07-14
- 文档：https://api.aliyun.com/document/cloudapi/2016-07-14/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型定义。  目前分组，插件，应用接入了标签，API相关操作基于分组的标签： - **apiGroup** - **plugin** - **app** - **api** |
| NextToken | string | 否 | 下一个查询开始Token |
| ResourceId | array | 否 | 资源ID。  N的取值范围为：`[1, 50]` |
| Tag | array | 否 | 指定规则所适用的对象标签，可设置多个。 |

**返回字段**

- `NextToken`：下一个查询开始的Token。  NextToken为**-1**表示没有下一个。
- `RequestId`：请求ID
- `TagResources`：

## TagResources

- 作用：创建标签资源关系（用户标签）。
- 说明：- 所有的Tag应用于所有的ResoureId的列表，即ResourceId.N是作用于所有的键值对。 - 对于Tag.N.Key及Tag.N.Value中相同的N是一对键值对。 - 批量标记资源，接口同成功同失败。 - 除必填参数，传入Tag.1.Value，则入参必须有Tag.1.Key，否则报InvalidParameter.TagKey。也就是指定某个Tag.N.Value对应N的Key必须存在，但是可以为空字符串。 - 当传入资源及Tag key，如果自定义Tag已经存在则覆盖之前的Tag value。
- 请求方式：POST,GET
- 版本：2016-07-14
- 文档：https://api.aliyun.com/document/cloudapi/2016-07-14/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型定义，目前分组，插件，应用接入了标签，API相关操作基于分组的标签： - **apiGroup** - **plugin** - **app** - **api** |
| Tag | array | 是 | 资源的标签值。 |
| ResourceId | array | 是 | 资源ID。  n的取值范围为`[1, 50]` |

**返回字段**

- `RequestId`：请求ID

## UntagResources

- 作用：删除用户标签和资源的关系。
- 说明：- 批量取消标记资源，接口同成功同失败。 - 当传入ResourceId列表，没有传入TagKeys，同时All = true时，删除资源下所有资源标签关系。存在没有标签的资源，则不处理同时返回成功。 - 当传入的ResourceId列表，没有传入TagKeys，同时All = false时，不处理接口返回成功。 - 当TagKeys有值的时候，All是true/false都没有关系，这个字段无效。 - 当传入多个资源及多个键值时，删除资源中存在的指定标签，资源中不存在的标签不处理。
- 请求方式：POST,GET
- 版本：2016-07-14
- 文档：https://api.aliyun.com/document/cloudapi/2016-07-14/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型定义，目前分组，插件，应用接入了标签，API相关操作基于分组的标签： - **apiGroup** - **plugin** - **app** |
| All | boolean | 否 | 是否全部删除。只针对**TagKey.N**为空时有效。取值范围： - **true** - **false**：默认值 |
| ResourceId | array | 是 | 资源ID。  n的取值范围为`[1, 50]` |
| TagKey | array | 否 | 标签键。  n 的取值范围为 `[1, 20]` |

**返回字段**

- `RequestId`：请求ID
