# 运维编排 OOS（oos）标签 API 文档

> 产品 code：`oos` · 中文名：运维编排 OOS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：查询已创建的标签。
- 请求方式：POST,GET
- 版本：2019-06-01
- 文档：https://api.aliyun.com/document/oos/2019-06-01/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 否 | 地域ID |
| MaxResults | integer | 否 | 单页返回结果最大数量10到100，默认为50。 |
| NextToken | string | 否 | 翻下一页口令 |
| ResourceType | string | 否 | 查询被打标签的资源类型 |

**返回字段**

- `NextToken`：翻到下一页的口令
- `RequestId`：请求ID
- `MaxResults`：单页返回最大数
- `Keys`：标签键列表。

## ListTagResources

- 作用：查询可见的资源标签关系。
- 请求方式：POST,GET
- 版本：2019-06-01
- 文档：https://api.aliyun.com/document/oos/2019-06-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceIds | object | 否 | 资源ID，资源ID数量限制为1至50。 |
| ResourceType | string | 是 | 资源类型定义。取值范围： template:OOS模版 execution:OOS执行 |
| Tags | object | 否 | 标签键及值，键值对数量限制为1至20。 |
| NextToken | string | 否 | 查询返回结果承接上一页的Token，该参数需从上一页返回结果中获取。 |

**返回字段**

- `NextToken`：再次查询时，若期望返回结果承接本页，则在请求参数中的NextToken传入该值。若NextToken对应返回值为空，则表示不存在下一页。
- `RequestId`：请求ID。
- `TagResources`：

## ListTagValues

- 作用：查询已创建的标签值。
- 请求方式：POST,GET
- 版本：2019-06-01
- 文档：https://api.aliyun.com/document/oos/2019-06-01/ListTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 否 | 地域ID |
| MaxResults | integer | 否 | 单页最大结果数 |
| NextToken | string | 否 | 翻下一页的口令 |
| ResourceType | string | 否 | 已打标签的资源类型 |
| Key | string | 否 | 要查询的标签键 |

**返回字段**

- `NextToken`：翻下一页的口令
- `RequestId`：请求ID
- `MaxResults`：单页最大结果数
- `Values`：标签值列表。

## TagResources

- 作用：创建标签资源关系，即可为资源创建用户标签。
- 请求方式：POST,GET
- 版本：2019-06-01
- 文档：https://api.aliyun.com/document/oos/2019-06-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceIds | object | 是 | 需要修改资源组的云资源的资源ID列表，资源ID数量限制为1至50。  - 当ResourceType为template时，ResourceIds为\["TemplateName1","TemplateName2"\];  - 当ResourceType为parameter时，ResourceIds为\["Name1","Name2"\];  - 当ResourceType为secretparameter时，ResourceIds为\["Name1","Name2"\]; - 当ResourceType为stateconfiguration时，ResourceIds为\["StateConfig |
| ResourceType | string | 是 | 需要修改资源组的云资源类型，取值：  - template: 模板。 - parameter: 参数。 - secretparameter: 加密参数。 - stateconfiguration: 终态配置。 - application: 应用。 |
| Tags | object | 是 | 标签键值映射，键值对数量限制为1至20。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：删除用户标签资源关系，即可为资源删除用户标签。
- 请求方式：POST,GET
- 版本：2019-06-01
- 文档：https://api.aliyun.com/document/oos/2019-06-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域ID。 |
| ResourceIds | object | 是 | 需要修改资源组的云资源的资源ID列表，资源ID数量限制为1至50。  - 当ResourceType为template时，ResourceIds为\["TemplateName1","TemplateName2"\];  - 当ResourceType为parameter时，ResourceIds为\["Name1","Name2"\];  - 当ResourceType为secretparameter时，ResourceIds为\["Name1","Name2"\]; - 当ResourceType为stateconfiguration时，ResourceIds为\["StateConfig |
| ResourceType | string | 是 | 需要修改资源组的云资源类型，取值：  - template: 模板。 - parameter: 参数。 - secretparameter: 加密参数。 - stateconfiguration: 终态配置。 - application: 应用。 |
| TagKeys | object | 否 | 标签键列表，键的数量限制为1至20。 |
| All | boolean | 否 | 是否全部删除，仅当TagKeys为空时有效。取值范围：true或false，默认是false。当该参数为false时，TagKeys则是必选参数。 |

**返回字段**

- `RequestId`：请求ID。
