# 费用与成本（bssopenapi）标签 API 文档

> 产品 code：`bssopenapi` · 中文名：费用与成本
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## TagResources

- 作用：支持添加资源上配置的标签。
- 请求方式：POST,GET
- 版本：2017-12-14
- 文档：https://api.aliyun.com/document/bssopenapi/2017-12-14/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型 instance 节省计划实例 |
| ResourceId | array | 是 | 资源id列表 |
| Tag | array | 是 | 标签列表 |

**返回字段**

- `Code`：状态码。
- `Message`：错误信息。
- `Data`：返回数据
- `RequestId`：请求ID
- `Success`：是否成功

## UntagResources

- 作用：取消资源上配置的标签。
- 请求方式：POST,GET
- 版本：2017-12-14
- 文档：https://api.aliyun.com/document/bssopenapi/2017-12-14/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型 instance 节省计划实例 |
| All | boolean | 否 | 是否全部删除，仅当未传入tagkey.n时有效。取值范围：-true-false |
| ResourceId | array | 是 | 资源id列表 |
| TagKey | array | 否 | 标签键列表 |

**返回字段**

- `Code`：状态码
- `Message`：错误信息
- `Data`：返回数据
- `RequestId`：请求ID
- `Success`：是否成功
