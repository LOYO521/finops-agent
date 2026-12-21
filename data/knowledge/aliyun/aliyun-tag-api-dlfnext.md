# 数据湖构建 DLF（dlfnext）标签 API 文档

> 产品 code：`dlfnext` · 中文名：数据湖构建 DLF
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## UntagResources

- 作用：为资源删除标签
- 请求方式：DELETE
- 版本：2025-03-10
- 文档：https://api.aliyun.com/document/dlfnext/2025-03-10/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| resourceType | string | 是 | 资源类型,取值 catalog |
| resourceId | array | 是 | 资源 ID 列表,最多 50 个 |
| tagKey | array | 否 | 标签键列表;与 All 二选一 |
| all | boolean | 否 | 是否删除资源上的全部标签;与 TagKey 二选一 |
