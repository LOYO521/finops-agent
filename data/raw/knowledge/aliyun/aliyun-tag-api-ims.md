# 身份管理服务 IMS（ims）标签 API 文档

> 产品 code：`ims` · 中文名：身份管理服务 IMS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：调用ListTagResources查询资源与标签的关系。
- 说明：### 使用说明 请求中至少指定以下任一参数，以确定查询对象： - `ResourceId.N` - `Tag.N.Key` - `Tag.N.Key`和`Tag.N.Value`
- 请求方式：POST,GET
- 版本：2019-08-15
- 文档：https://api.aliyun.com/document/ims/2019-08-15/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourcePrincipalName | array | 否 | 资源名称。  N的取值范围为：1~50。 当资源类型为user时，资源名称为RAM用户名。 > 必须指定 ResourceId、ResourcePrincipalName两个参数中的一个参数，但不能同时指定。 |
| NextToken | string | 否 | 当请求的返回结果被截断时，可以使用NextToken获取从当前截断位置之后的内容。 |
| PageSize | integer | 否 | 返回结果的条数。当返回结果达到PageSize限制被截断时，返回参数IsTruncated将等于true。 取值范围：1~100。默认值：100。 |
| ResourceType | string | 否 | 资源类型。取值： - user：RAM用户。 |
| ResourceId | array | 否 | 资源ID。  N的取值范围为：1~50。 当资源类型为user时，资源ID为RAM用户ID。 > 必须指定 ResourceId、ResourcePrincipalName两个参数中的一个参数，但不能同时指定。 |
| Tag | array | 否 | 标签列表，最多包含20个子项。 |

**返回字段**

- `NextToken`：当IsTruncated为true时才有此参数，当返回true时，需要继续调用此接口，使用NextToken获取截断后的内容。
- `RequestId`：请求ID。
- `TagResources`：
- `IsTruncated`：请求返回结果是否被截断。取值： - true - false

## TagResources

- 作用：调用TagResources接口给资源打上标签。
- 请求方式：POST,GET
- 版本：2019-08-15
- 文档：https://api.aliyun.com/document/ims/2019-08-15/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 否 | 资源类型。取值：  - user：RAM用户。 |
| ResourceId | array | 否 | 资源ID。  N的取值范围为：1~50。 当资源类型为user时，资源ID为RAM用户ID。 >必须指定 `ResourceId`、`ResourcePrincipalName`两个参数中的一个参数，但不能同时指定。 |
| ResourcePrincipalName | array | 否 | 资源名称。  N的取值范围为：1~50。 当资源类型为user时，资源名称为RAM用户名。 >必须指定 `ResourceId`、`ResourcePrincipalName`两个参数中的一个参数，但不能同时指定。 |
| Tag | array | 否 | 资源的标签键。  N的取值范围：1~20。一旦传入该值，则不允许为空字符串。最多支持128个字符，不能以aliyun和acs:开头，不能包含`http://`或者`https://`。 |

**返回字段**

- `RequestId`：请求ID。

## UntagResources

- 作用：调用UntagResources接口解绑资源的标签。
- 请求方式：POST,GET
- 版本：2019-08-15
- 文档：https://api.aliyun.com/document/ims/2019-08-15/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 否 | 资源类型。取值：  - user：RAM用户。 |
| All | boolean | 否 | 是否解绑资源上全部的标签。取值： - true：解绑全部标签。 - false（默认值）：不解绑全部标签。  > 当请求中未设置TagKey时，该参数才有效。 |
| ResourcePrincipalName | array | 否 | 资源名称。  N的取值范围为：1~50。 当资源类型为user时，资源名称为RAM用户名。 > 必须指定 ResourceId、ResourcePrincipalName两个参数中的一个参数，但不能同时指定。 |
| ResourceId | array | 否 | 资源ID。  N的取值范围为：1~50。 当资源类型为user时，资源ID为RAM用户ID。  > 必须指定 ResourceId、ResourcePrincipalName两个参数中的一个参数，但不能同时指定。 |
| TagKey | array | 否 | 资源的标签键。  N的取值范围：1~20，N必须连续。 |

**返回字段**

- `RequestId`：请求ID。
