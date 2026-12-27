# ELP（epg）标签 API 文档

> 产品 code：`epg` · 中文名：ELP
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询指定资源绑定的标签。
- 请求方式：GET,POST
- 版本：2026-07-15
- 文档：https://api.aliyun.com/document/epg/2026-07-15/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值：  - **EgressProxyGateway**：出口代理网关实例。 - **EgressProxyIpPool**：出口代理地址池。 - **EgressProxyConfiguration**：出口配置。 - **EgressProxyRuleGroup**：出口规则组。 |
| ResourceId | array | 否 | 资源 ID 列表。一次调用最多支持输入 50 个资源 ID。ResourceId 与 Tag 至少指定其中一个。 |
| Tag | array | 否 | 标签列表。一次调用最多支持输入 20 个标签。ResourceId 与 Tag 至少指定其中一个。 |
| NextToken | string | 否 | 是否拥有下一次查询的令牌（Token）。取值：  - 第一次查询和没有下一次查询时，均无需填写。 - 如果有下一次查询，取值为上一次 API 调用返回的 NextToken 值。 |
| MaxResults | integer | 否 | 分页查询时每页的最大条目数。取值范围：1~1000。默认值：20。 |

**返回字段**

- `NextToken`：是否拥有下一次查询的令牌（Token）。取值：  - 如果 NextToken 为空表示没有下一次查询。 - 如果 NextToken 有返回值，该取值表示下一次查询开始的令牌。
- `RequestId`：请求 ID。
- `TagResources`：标签资源列表。
- `MaxResults`：本次请求所返回的最大条目数。

**错误码**

- `MissingParam.TagsOrResourceIds`：The param of %s is missing.
- `DuplicatedParam.ResourceId`：The param of %s is duplicated.
- `MissingParam.TagKey`：The param of %s is missing.
- `DuplicatedParam.TagKey`：The param of %s is duplicated.
- `ResourceNotFound.EgressProxyGateway`：The specified resource of %s is not found.
- `ResourceNotFound.EgressProxyIpPool`：The specified resource of %s is not found.
- `ResourceNotFound.EgressProxyConfiguration`：The specified resource of %s is not found.
- `ResourceNotFound.EgressProxyRuleGroup`：The specified resource of %s is not found.

## TagResources

- 作用：为指定的资源列表创建并绑定标签。
- 请求方式：GET,POST
- 版本：2026-07-15
- 文档：https://api.aliyun.com/document/epg/2026-07-15/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值：  - **EgressProxyGateway**：出口代理网关实例。 - **EgressProxyIpPool**：出口代理地址池。 - **EgressProxyConfiguration**：出口配置。 - **EgressProxyRuleGroup**：出口规则组。 |
| ResourceId | array | 是 | 资源 ID 列表。一次调用最多支持输入 50 个资源 ID。 |
| Tag | array | 是 | 标签列表。一次调用最多支持输入 20 个标签。 |
| DryRun | boolean | 否 | 是否只预检此次请求。取值：  - **true**：发送检查请求，不会添加资源标签。检查项包括是否填写了必需参数、请求格式、业务限制。如果检查不通过，则返回对应错误；如果检查通过，则返回错误码 DryRunOperation。  - **false**（默认值）：发送正常请求，通过检查后返回 HTTP 2xx 状态码并直接执行操作。 |
| ClientToken | string | 否 | 客户端 Token，用于保证请求的幂等性。  由客户端生成该参数值，要保证在不同请求间唯一。ClientToken 只支持 ASCII 字符。  > 说明 若您未指定，则系统自动使用 API 请求的 RequestId 作为 ClientToken 标识。每次 API 请求的 RequestId 不一样。 |

**返回字段**

- `RequestId`：请求 ID。

**错误码**

- `DuplicatedParam.ResourceId`：The param of %s is duplicated.
- `MissingParam.TagKey`：The param of %s is missing.
- `MissingParam.TagValue`：The param of %s is missing.
- `DuplicatedParam.TagKey`：The param of %s is duplicated.
- `IllegalParam.TagKey`：The param of %s is illegal.
- `IllegalParam.TagValue`：The param of %s is illegal.
- `ResourceQuotaExceeded.TagNum`：The quota of %s is exceeded for resource %s, usage %s/%s.
- `ResourceNotFound.EgressProxyGateway`：The specified resource of %s is not found.
- `ResourceNotFound.EgressProxyIpPool`：The specified resource of %s is not found.
- `ResourceNotFound.EgressProxyConfiguration`：The specified resource of %s is not found.

## UntagResources

- 作用：为指定的资源列表解绑标签。
- 请求方式：GET,POST
- 版本：2026-07-15
- 文档：https://api.aliyun.com/document/epg/2026-07-15/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceType | string | 是 | 资源类型，取值：  - **EgressProxyGateway**：出口代理网关实例。 - **EgressProxyIpPool**：出口代理地址池。 - **EgressProxyConfiguration**：出口配置。 - **EgressProxyRuleGroup**：出口规则组。 |
| ResourceId | array | 是 | 资源 ID 列表。一次调用最多支持输入 50 个资源 ID。 |
| TagKey | array | 否 | 要删除标签的标签键列表。一次调用最多支持删除 20 个标签。 |
| All | boolean | 否 | 是否解绑资源的所有标签。取值：  - **true**：解绑资源的所有标签。 - **false**（默认值）：不解绑资源的所有标签。 |
| DryRun | boolean | 否 | 是否只预检此次请求。取值：  - **true**：发送检查请求，不会删除资源标签。检查项包括是否填写了必需参数、请求格式、业务限制。如果检查不通过，则返回对应错误；如果检查通过，则返回错误码 DryRunOperation。  - **false**（默认值）：发送正常请求，通过检查后返回 HTTP 2xx 状态码并直接执行操作。 |
| ClientToken | string | 否 | 客户端 Token，用于保证请求的幂等性。  由客户端生成该参数值，要保证在不同请求间唯一。ClientToken 只支持 ASCII 字符。  > 说明 若您未指定，则系统自动使用 API 请求的 RequestId 作为 ClientToken 标识。每次 API 请求的 RequestId 不一样。 |

**返回字段**

- `RequestId`：请求 ID。

**错误码**

- `ExclusiveParam.TagKeyAndAll`：The param of %s and %s are mutually exclusive.
- `DuplicatedParam.ResourceId`：The param of %s is duplicated.
- `MissingParam.TagKey`：The param of %s is missing.
- `DuplicatedParam.TagKey`：The param of %s is duplicated.
- `IllegalParam.TagKey`：The param of %s is illegal.
- `ResourceNotFound.EgressProxyGateway`：The specified resource of %s is not found.
- `ResourceNotFound.EgressProxyIpPool`：The specified resource of %s is not found.
- `ResourceNotFound.EgressProxyConfiguration`：The specified resource of %s is not found.
- `ResourceNotFound.EgressProxyRuleGroup`：The specified resource of %s is not found.
