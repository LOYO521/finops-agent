# PAI-DLC（pai-dlc）标签 API 文档

> 产品 code：`pai-dlc` · 中文名：PAI-DLC
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## TagResources

- 作用：新增标签接口
- 说明：绑定标签前，阿里云会校验资源已有标签数量。超过限制值后返回报错信息。
- 请求方式：POST
- 版本：2020-12-03
- 文档：https://api.aliyun.com/document/pai-dlc/2020-12-03/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 请求 body |

**返回字段**

- `RequestId`：Id of the request

## UntagResources

- 作用：为指定的资源列表统一解绑标签。
- 请求方式：DELETE
- 版本：2020-12-03
- 文档：https://api.aliyun.com/document/pai-dlc/2020-12-03/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型 |
| ResourceId | array | 是 | 资源 ID,最多 50 个子项 |
| TagKey | array | 否 | 对应标签键列表，最多包含 20 个子项 |
| All | string | 否 | 是否解绑实例上的所有标签，取值：  - true：解绑实例上的所有标签。  - false：不解绑实例上的所有标签。  默认值为 false。 |

**返回字段**

- `RequestId`：Id of the request
