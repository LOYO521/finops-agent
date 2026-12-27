# 微服务引擎 MSE（mse）标签 API 文档

> 产品 code：`mse` · 中文名：微服务引擎 MSE
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查标签接口
- 请求方式：POST,GET
- 版本：2019-05-31
- 文档：https://api.aliyun.com/document/mse/2019-05-31/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域。 |
| NextToken | string | 否 | 下一个查询开始Token。 |
| ResourceType | string | 是 | 资源类型：  - CLUSTER注册配置中心。  - GATEWAY云原生网关。 |
| ResourceId | array | 否 | 资源ID，最多 50个子项。  注意：ResourceId 和 Tag 至少须提供其一，均未提供时 API 返回 MissingParameter.ResourceId。 |
| Tag | array | 否 | 标签列表，最多包含20个子项。  注意：ResourceId 和 Tag 至少须提供其一，均未提供时 API 返回 MissingParameter.ResourceId。 |
| AcceptLanguage | string | 否 | 返回信息的语言类型：  - zh：中文 - en：英文 |

**返回字段**

- `NextToken`：下一个查询开始Token，NextToken为空说明没有下一个。
- `RequestId`：请求ID。
- `Message`：返回信息。
- `ErrorCode`：错误码。
- `Success`：请求结果，取值如下： - `true`：请求成功。 - `false`：请求失败。
- `TagResources`：

**错误码**

- `IllegalRequest`：Invalid request:%s
- `InvalidParameter`：Parameter error:%s
- `NoPermission`：You are not authorized to perform this operation:%s
- `NotFound`：Not found:%s
- `InternalError`：Console error. Try again later:%s

## TagResources

- 作用：为指定的资源打上标签。
- 请求方式：POST,GET
- 版本：2019-05-31
- 文档：https://api.aliyun.com/document/mse/2019-05-31/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域。 |
| ResourceType | string | 是 | 资源类型：  - CLUSTER 注册配置中心。 - GATEWAY 云原生网关。 - GOVERNANCEAPPLICATION 微服务治理应用 |
| ResourceId | array | 否 | 资源ID。  - *注册配置中心*：实例ID - *云原生网关*：网关唯一ID - *微服务治理应用*：微服务治理应用AppID（注意不是LicenseKey）  >表示传入第几个实例ID。例如：  - **ResourceId.0**表示传入第一个实例ID。  - **ResourceId.1**表示传入第二个实例ID。  注意：以 POP 形式传参时数组下标从 1 开始（ResourceId.1、ResourceId.2 …），不要使用 ResourceId.0，否则网关无法识别该资源。 |
| Tag | array | 是 | 标签列表，最多包含20个子项。 |
| AcceptLanguage | string | 否 | 返回信息的语言类型：  - zh：中文 - en：英文 |

**返回字段**

- `RequestId`：请求ID。
- `Message`：返回信息。
- `ErrorCode`：错误码。
- `Success`：请求结果，取值如下： - `true`：请求成功。 - `false`：请求失败。

**错误码**

- `IllegalRequest`：Invalid request:%s
- `InvalidParameter`：Parameter error:%s
- `NoPermission`：You are not authorized to perform this operation:%s
- `NotFound`：Not found:%s
- `InternalError`：Console error. Try again later:%s

## UntagResources

- 作用：删标签接口。
- 请求方式：POST,GET
- 版本：2019-05-31
- 文档：https://api.aliyun.com/document/mse/2019-05-31/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域。 |
| ResourceType | string | 是 | 资源类型：  - CLUSTER注册配置中心。  - GATEWAY云原生网关。 |
| All | boolean | 否 | 是否全部删除，只针对TagKey.N为空时有效。  取值范围： - true - false  默认取值为false。 |
| ResourceId | array | 是 | 资源ID，最多50个子项。 |
| TagKey | array | 否 | 标签键，最多20个子项。 |
| AcceptLanguage | string | 否 | 返回信息的语言类型：  - zh：中文 - en：英文 |

**返回字段**

- `RequestId`：请求ID。
- `Message`：返回信息。
- `ErrorCode`：错误码。
- `Success`：请求结果，取值如下： - `true`：请求成功。 - `false`：请求失败。

**错误码**

- `IllegalRequest`：Invalid request:%s
- `InvalidParameter`：Parameter error:%s
- `NoPermission`：You are not authorized to perform this operation:%s
- `NotFound`：Not found:%s
- `InternalError`：Console error. Try again later:%s
