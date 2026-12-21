# 云架构设计工具 BPStudio（bpstudio）标签 API 文档

> 产品 code：`bpstudio` · 中文名：云架构设计工具 BPStudio
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：该接口用于查询应用或模板的标签。
- 请求方式：POST,GET
- 版本：2021-09-31
- 文档：https://api.aliyun.com/document/bpstudio/2021-09-31/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ClientToken | string | 否 | 幂等标记 |
| RegionId | string | 是 | 区域ID |
| NextToken | string | 否 | 下一个查询开始Token |
| ResourceType | string | 是 | 资源类型 |
| ResourceId | array | 是 | 资源ID,最多 50个子项 |
| Tag | array | 否 | 标签列表，最多包含20个子项 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个
- `RequestId`：请求ID
- `Code`：结果码，200代表成功
- `Message`：错误信息
- `TagResources`：TagResource

**错误码**

- `bp.java.nopowerContact`：You do not have permission to use this function. Please contact the main account or permission administrator to authorize the relevant permissions.
