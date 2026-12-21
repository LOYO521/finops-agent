# 数据库文件存储 DBFS（dbfs）标签 API 文档

> 产品 code：`dbfs` · 中文名：数据库文件存储 DBFS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagKeys

- 作用：调用ListTagKeys查询用户创建的所有标签键。
- 请求方式：POST,GET
- 版本：2020-04-18
- 文档：https://api.aliyun.com/document/dbfs/2020-04-18/ListTagKeys

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 所属的地域ID。您可以调用[DescribeRegions](https://help.aliyun.com/document_detail/25609.html)查看最新的阿里云地域列表。 |

**返回字段**

- `RequestId`：请求ID。
- `TagKeys`：标签键列表。
- `AccessDeniedDetail`：

**错误码**

- `InvalidRegion.DBFS`：The region is not supported.

## ListTagValues

- 作用：调用ListTagValues查询标签键下的所有标签值。
- 请求方式：POST,GET
- 版本：2020-04-18
- 文档：https://api.aliyun.com/document/dbfs/2020-04-18/ListTagValues

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 所属的地域ID。您可以调用[DescribeRegions](https://help.aliyun.com/document_detail/25609.html)查看最新的阿里云地域列表。 |
| TagKey | string | 是 | 资源的标签键。取值范围：最大长度为64个字符，可包含英文大小写字母、中文、数字和特殊符号@_-=+;:,<.>/? |

**返回字段**

- `RequestId`：请求ID。
- `TagValues`：标签值列表。
- `AccessDeniedDetail`：

**错误码**

- `InvalidRegion.DBFS`：The region is not supported.
