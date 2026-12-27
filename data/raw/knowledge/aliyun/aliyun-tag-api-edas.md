# 企业级分布式应用服务 EDAS（edas）标签 API 文档

> 产品 code：`edas` · 中文名：企业级分布式应用服务 EDAS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询云资源已经绑定的标签列表。
- 请求方式：GET
- 版本：2017-08-01
- 文档：https://api.aliyun.com/document/edas/2017-08-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值：  - **application**：EDAS应用。  - **cluster**：EDAS集群。 |
| ResourceIds | string | 否 | 资源ID列表， 列表的长度范围为1~20，JSON数组格式。 |
| Tags | string | 否 | 标签键值对。 - 单个资源最多贴20个标签。 - key不能以**aliyun**和**acs:**开头，不能包含**http://**或者**https://**。 - key和value最大不超过128字符，仅支持英文字母、数字和短划线（-）、半角逗号（,）、星号（*）、正斜线（/）、半角问号（?）和半角冒号（:）的组合。 - JSON数组格式。 |
| ResourceRegionId | string | 是 | 资源所属地域。 |

**返回字段**

- `Code`：接口状态码。
- `Message`：返回信息。
- `RequestId`：唯一请求ID。
- `TagResources`：

**错误码**

- `Edas.errorcode.InstanceNotExist.Instance.message`：The instance does not exist.

## TagResources

- 作用：调用TagResources为指定的资源统一创建并绑定标签。
- 请求方式：POST
- 版本：2017-08-01
- 文档：https://api.aliyun.com/document/edas/2017-08-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值： - **application：EDAS**应用。  - **cluster**：EDAS集群。 |
| ResourceIds | string | 是 | 资源ID列表， 列表的长度范围为1~20，JSON数组格式。 |
| Tags | string | 是 | 标签键值对。设置时，请注意以下限制： - 单个资源最多贴20个标签。 - key不能以**aliyun**和**acs:**开头，不能包含**http://**或者**https://**。 - key和value最大不超过128字符，仅支持英文字母、数字和短划线（-）、半角逗号（,）、星号（*）、正斜线（/）、半角问号（?）和半角冒号（:）的组合。 - JSON格式字符串。 |
| ResourceRegionId | string | 是 | 资源所属地域。 |

**返回字段**

- `Code`：接口状态码。
- `Message`：返回信息。
- `RequestId`：唯一请求ID。

**错误码**

- `Edas.errorcode.InstanceNotExist.Instance.message`：The instance does not exist.

## UntagResources

- 作用：调用UntagResources接口为指定的资源列表统一解绑标签。
- 请求方式：DELETE
- 版本：2017-08-01
- 文档：https://api.aliyun.com/document/edas/2017-08-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceRegionId | string | 是 | 资源所属地域。 |
| ResourceType | string | 是 | 资源类型，取值： - **application**：EDAS应用。  - **cluster**：EDAS集群。 |
| ResourceIds | string | 是 | 资源ID列表，列表范围为1~20。 |
| TagKeys | string | 否 | 要解绑的标签键列表，列表的取值范围1~20，json数组格式。 |
| DeleteAll | boolean | 否 | 是否删除选定资源下所有的用户标签，默认为false。  - **true**：删除资源的标签。  - **false**：不删除资源的标签。  > 仅当**tagKeys**为空，**deleteAll=true**时，才可以删除所有的客户标签。 |

**返回字段**

- `Code`：接口状态码。
- `Message`：附加信息。
- `RequestId`：唯一请求ID。

**错误码**

- `Edas.errorcode.InstanceNotExist.Instance.message`：The instance does not exist.
