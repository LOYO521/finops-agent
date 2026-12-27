# Elasticsearch（elasticsearch）标签 API 文档

> 产品 code：`elasticsearch` · 中文名：Elasticsearch
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：获取所有实例和标签的关系。
- 请求方式：GET
- 版本：2017-06-13
- 文档：https://api.aliyun.com/document/elasticsearch/2017-06-13/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| Page | integer | 否 | 资源关系列表的分页数，废弃字段。 |
| Size | integer | 否 | 分页查询时设置的每页条数，废弃字段。 |
| ResourceType | string | 是 | 资源类型定义。 |
| NextToken | string | 否 | 下一个查询开始的Token。 |
| ResourceIds | string | 否 | 要查询的实例ID列表。采用JSON数组格式，最多支持20个子项。 |
| Tags | string | 否 | 要查询的Tags列表，采用JSON字符串的形式，最多包含20个子项。 |

**返回字段**

- `PageSize`：分页数。
- `RequestId`：请求ID。
- `Headers`：返回头信息。该参数为空，仅供参考，程序中不能强制依赖此参数。 > 返回示例中不包含此参数。
- `TagResources`：标签资源组。

## TagResources

- 作用：指定实例创建标签资源关系。
- 请求方式：POST
- 版本：2017-06-13
- 文档：https://api.aliyun.com/document/elasticsearch/2017-06-13/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 要创建的资源及标签信息。 |

**返回字段**

- `Result`：返回结果：  - true：标签资源关系创建成功。 - false：标签资源关系创建失败。
- `RequestId`：请求ID。

## UntagResources

- 作用：删除指定实例的用户资源标签关系。
- 说明：调用该接口时，请注意： - 只能删除用户标签。        > 用户标签是指用户手动给实例添加的标签。对应的系统标签是指云产品（即阿里云服务）给用户实例添加的标签。系统标签分为可见标签和不可见标签。  - 对于没有关联任何资源的标签，在删除资源标签关系时，对应标签也要被删除。
- 请求方式：DELETE
- 版本：2017-06-13
- 文档：https://api.aliyun.com/document/elasticsearch/2017-06-13/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceIds | string | 否 | 要删除的资源列表。 |
| ResourceType | string | 否 | 资源类型。固定为**INSTANCE**。 |
| TagKeys | string | 否 | 要删除的标签列表，最多包含20个子项。 |
| All | boolean | 否 | 是否全部删除，默认为**false**。仅当**TagKeys**为空时有效。 |
| body | string | 否 | 此接口使用 ResourceIds、ResourceType、TagKeys 和 All 查询参数删除标签，无需填写 body 参数。 |

**返回字段**

- `Result`：返回结果：  - true：删除成功 - false：删除失败
- `RequestId`：请求ID。
