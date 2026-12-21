# SSL 证书（cas）标签 API 文档

> 产品 code：`cas` · 中文名：SSL 证书
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：获取标签键值列表
- 说明：本接口用于通过私有CA实例的ID，查询您通过SSL证书服务控制台购买的私有CA实例的状态信息，例如，CA实例的状态、包含的证书数量、已签发的证书数量等。  调用本接口前，您必须已经通过[数字证书管理服务控制台](https://yundun.console.aliyun.com/?p=cas#/pca/rootlist)购买了私有CA。具体操作，请参见[购买私有CA](~~208553~~)。  ## QPS限制 本接口的单用户QPS限制为10次/秒。超过限制，API调用将会被限流，这可能影响您的业务，请合理调用。
- 请求方式：GET,POST
- 版本：2020-04-07
- 文档：https://api.aliyun.com/document/cas/2020-04-07/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域id。 |
| ResourceGroupId | string | 否 | 资源组id。 |
| ResourceType | string | 是 | 资源类型定义。取值固定为**instance**。 |
| PageSize | integer | 否 | 分页查询时，显示每页数据的最大条数。 |
| CurrentPage | integer | 否 | 分页查询时，显示的当前页的页码。 |
| MaxResults | integer | 否 | 分页参数：结果集的最大数量，默认值为20。 |
| NextToken | string | 否 | 下一个查询开始Token，NextToken为空说明没有下一个。 |

**返回字段**

- `CurrentPage`：分页查询时，显示的当前页的页码。
- `RequestId`：请求id。
- `PageSize`：分页查询时，显示每页数据的最大条数。
- `TotalCount`：列表条目数。
- `TagKeys`：标签键列表。
- `MaxResults`：本次读取的最大数据量。
- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个。

## ListTagResources

- 作用：查询资源（SSL证书实例）和标签的对应关系。
- 说明：本接口用于通过私有CA实例的ID，查询您通过SSL证书服务控制台购买的私有CA实例的状态信息，例如，CA实例的状态、包含的证书数量、已签发的证书数量等。  调用本接口前，您必须已经通过[数字证书管理服务控制台](https://yundun.console.aliyun.com/?p=cas#/pca/rootlist)购买了私有CA。具体操作，请参见[购买私有CA](~~208553~~)。  ## QPS限制 本接口的单用户QPS限制为10次/秒。超过限制，API调用将会被限流，这可能影响您的业务，请合理调用。
- 请求方式：POST,GET
- 版本：2020-06-30
- 文档：https://api.aliyun.com/document/cas/2020-06-30/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域id。 |
| ResourceType | string | 是 | 资源类型。默认值：**instance** |
| NextToken | string | 否 | 下一个查询开始token，nexttoken为空说明没有下一个。 |
| ResourceId | array | 否 | 资源id。 |
| Tag | array | 否 | 查询到的实例和标签的信息。 |
| MaxResults | integer | 否 | 本次读取的最大数据量。 |

**返回字段**

- `RequestId`：请求id。
- `Data`：请求接口返回的数据。

## TagResources

- 作用：为指定资源（SSL证书实例）绑定标签。
- 说明：本接口用于通过私有CA实例的ID，查询您通过SSL证书服务控制台购买的私有CA实例的状态信息，例如，CA实例的状态、包含的证书数量、已签发的证书数量等。  调用本接口前，您必须已经通过[数字证书管理服务控制台](https://yundun.console.aliyun.com/?p=cas#/pca/rootlist)购买了私有CA。具体操作，请参见[购买私有CA](~~208553~~)。  ## QPS限制 本接口的单用户QPS限制为10次/秒。超过限制，API调用将会被限流，这可能影响您的业务，请合理调用。
- 请求方式：POST,GET
- 版本：2020-06-30
- 文档：https://api.aliyun.com/document/cas/2020-06-30/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 证书所有者所属组织的区域。 |
| ResourceType | string | 是 | 资源类型。默认值：**instance** |
| ResourceId | array | 是 | 资源id。 |
| Tag | array | 否 | 资源的标签信息。 |

**返回字段**

- `RequestId`：请求id。

## UntagResources

- 作用：移除标签。
- 说明：本接口用于通过私有CA实例的ID，查询您通过SSL证书服务控制台购买的私有CA实例的状态信息，例如，CA实例的状态、包含的证书数量、已签发的证书数量等。  调用本接口前，您必须已经通过[数字证书管理服务控制台](https://yundun.console.aliyun.com/?p=cas#/pca/rootlist)购买了私有CA。具体操作，请参见[购买私有CA](~~208553~~)。  ## QPS限制 本接口的单用户QPS限制为10次/秒。超过限制，API调用将会被限流，这可能影响您的业务，请合理调用。
- 请求方式：POST,GET
- 版本：2020-06-30
- 文档：https://api.aliyun.com/document/cas/2020-06-30/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域id。 |
| ResourceType | string | 是 | 资源类型定义。取值固定为**instance**。 |
| All | boolean | 否 | 是否全部删除，仅当tagkey.n为空时有效。取值范围：-true-false默认值：false |
| ResourceId | array | 是 | 资源id。 |
| TagKey | array | 否 | 标签键。 |

**返回字段**

- `RequestId`：请求id。
