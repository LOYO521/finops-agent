# 智能开放搜索（searchengine）标签 API 文档

> 产品 code：`searchengine` · 中文名：智能开放搜索
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询资源标签关系列表。
- 说明：### 方法  ```java GET ```  ### URI  ```java /openapi/ha3/resource-tags ```
- 请求方式：GET
- 版本：2021-10-25
- 文档：https://api.aliyun.com/document/searchengine/2021-10-25/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| resourceType | string | 是 | 资源类型 |
| resourceId | array | 否 | 资源ID,最多 50个子项 |
| tag | array | 否 | 对应新增标签列表，最多包含20个子项 |
| nextToken | string | 否 | 下一个查询开始Token |

**返回字段**

- `requestId`：请求id
- `nextToken`：下一个查询开始Token
- `tagResources`：资源列表

## TagResources

- 作用：批量增加/更新标签。
- 说明：### 方法  ```java POST ```  ### URI  ```java /openapi/ha3/resource-tags ```
- 请求方式：POST
- 版本：2021-10-25
- 文档：https://api.aliyun.com/document/searchengine/2021-10-25/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 请求体参数 |

**返回字段**

- `requestId`：请求id

## UntagResources

- 作用：批量删除标签。
- 说明：### 方法  ```java DELETE ```  ### URI  ```java /openapi/ha3/resource-tags ```
- 请求方式：DELETE
- 版本：2021-10-25
- 文档：https://api.aliyun.com/document/searchengine/2021-10-25/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| resourceType | string | 是 | 资源类型 |
| resourceId | array | 是 | 资源ID,最多 50个子项 |
| tagKey | array | 否 | 对应标签键列表，最多包含20个子项 |
| all | boolean | 否 | 是否全部删除，只针对tags为空时有效。取值范围： true  false True False   默认是 false |

**返回字段**

- `tequestId`：请求id
