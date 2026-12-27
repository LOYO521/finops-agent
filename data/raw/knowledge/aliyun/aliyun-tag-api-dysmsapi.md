# 短信服务（dysmsapi）标签 API 文档

> 产品 code：`dysmsapi` · 中文名：短信服务
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：标签是您为模板添加的标记，每个标签都由一对键值对（Key-Value）组成。您可以查询标签键值对绑定的模板Code，也可以查询某个模板已绑定的所有标签。
- 说明：您可登录短信服务控制台[模板管理](https://dysms.console.aliyun.com/domestic/text/template)页面筛选标签键值对已绑定的短信模板，或单击操作列**详情**按钮查看当前模板已绑定的标签。 ### QPS限制 本接口的单用户QPS限制为50次/秒。超过限制，API调用会被限流，这可能会影响您的业务，请合理调用。
- 请求方式：POST,GET
- 版本：2017-05-25
- 文档：https://api.aliyun.com/document/dysmsapi/2017-05-25/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，默认填写TEMPLATE。 |
| RegionId | string | 是 | 地域ID。默认取值：**cn-hangzhou**。 |
| NextToken | string | 否 | 查询下一页标签的Token。 |
| PageSize | integer | 否 | 每页显示条数。 |
| ProdCode | string | 否 | 产品名。默认取值：**dysms**。 |
| Tag | array | 否 | 标签列表。标签列表和**ResourceId**(短信模板Code)不能同时为空。最多可输入20个标签。 |
| ResourceId | array | 否 | 短信模板Code。短信模板Code和标签列表**Tag**不能同时为空。 |

**返回字段**

- `Code`：请求状态码。  - 返回OK代表请求成功。 - 其他错误码，请参见[错误码列表](~~101346~~)。
- `NextToken`：查询下一页标签的Token。
- `RequestId`：本次调用请求的ID，是由阿里云为该请求生成的唯一标识符，可用于排查和定位问题。
- `TagResources`：

**错误码**

- `ForbiddenAction`：Access to the account is denied. Please contact the administrator.

## TagResources

- 作用：标签可以标记资源，允许企业或个人将同类型的模板进行资源归类，便于搜索和资源聚合。调用本接口对短信模板进行标签绑定。
- 说明：- 每个模板最多可以绑定20个标签。 - 同一个模板的标签键（Key）必须唯一，一个模板如果设置了同Key不同Value的两个标签，新值将覆盖旧值。 - 此功能仅适用于中国站短信服务的国内文本短信。  ### QPS限制 本接口的单用户QPS限制为50次/秒。超过限制，API调用会被限流，这可能会影响您的业务，请合理调用。
- 请求方式：POST,GET
- 版本：2017-05-25
- 文档：https://api.aliyun.com/document/dysmsapi/2017-05-25/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，默认取值：**TEMPLATE**。 |
| RegionId | string | 是 | 地域ID，默认取值：**cn-hangzhou**。更多地域ID请参见[服务接入点](~~419270~~)。 |
| ProdCode | string | 否 | 产品名。默认取值：**dysms**。 |
| Tag | array | 是 | 标签。单次添加的标签数量不超过20。 |
| ResourceId | array | 否 | 短信模板Code。数量不能超过20条。 |

**返回字段**

- `Code`：请求状态码。取值：  - OK：代表请求成功。 - 其他错误码，请参见[错误码列表](~~101346~~)。
- `Data`：添加标签的执行结果。取值：  - **true**：成功。 - **false**：失败。
- `RequestId`：请求ID。

**错误码**

- `ForbiddenAction`：Access to the account is denied. Please contact the administrator.

## UntagResources

- 作用：标签可以标记资源，允许企业或个人将同类型的模板进行资源归类，便于搜索和资源聚合。如果模板不再适用于当前已绑定的标签，可以从模板中解绑标签。您可以删除单个标签，也可以批量删除标签。
- 说明：### QPS限制 本接口的单用户QPS限制为50次/秒。超过限制，API调用会被限流，这可能会影响您的业务，请合理调用。
- 请求方式：POST,GET
- 版本：2017-05-25
- 文档：https://api.aliyun.com/document/dysmsapi/2017-05-25/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，默认填写TEMPLATE。 |
| RegionId | string | 是 | 地域ID，默认填写cn-hangzhou。 更多地域ID请参见[服务接入点](~~419270~~)。 |
| All | boolean | 否 | 是否删除该模板下的所有标签。取值：  - **true**：是。 - **false**：否。 |
| ProdCode | string | 否 | 产品名。默认取值：**dysms**。 |
| TagKey | array | 否 | 标签键。单次添加的标签数量不超过20。 |
| ResourceId | array | 否 | 短信模板Code。数量不能超过20条。 |

**返回字段**

- `Code`：请求状态码。取值：  - OK：代表请求成功。 - 其他错误码，请参见[错误码列表](~~101346~~)。
- `Data`：删除标签的执行结果。取值：  - **true**：成功。  - **false**：失败。
- `RequestId`：请求ID。

**错误码**

- `ForbiddenAction`：Access to the account is denied. Please contact the administrator.
