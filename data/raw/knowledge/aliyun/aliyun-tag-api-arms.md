# 应用实时监控服务 ARMS（arms）标签 API 文档

> 产品 code：`arms` · 中文名：应用实时监控服务 ARMS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## TagResources

- 作用：用于给ARMS资源实例打标签。
- 请求方式：GET,POST
- 版本：2019-08-08
- 文档：https://api.aliyun.com/document/arms/2019-08-08/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| ResourceId | array | 是 | 应用的PID或实例ID，最多填写50个。 |
| Tag | array | 是 | 标签列表，最多20个。 |
| ResourceType | string | 是 | 需要修改标签的ARMS资源类型。  - WEB-前端监控 - APPLICATION-应用监控 - PROMETHEUS-可观测监控 Prometheus 版 - SYNTHETICTASK-云拨测 - ALERTRULE-应用监控告警 - PROMETHEUSALERTRULE-可观测监控 Prometheus 版告警 - XTRACEAPP - 可观测链路 OpenTelemetry 版应用 |

**返回字段**

- `RequestId`：请求ID。
- `Data`：是否创建成功。

**错误码**

- `DuplicateTagKey`：Param tagKey is duplicate.
- `NoPermissionKeyOperator`：user is no permission for operating param tagKey.
- `ResourceIdAndTagIsNull`：resourceId or tag param must have one
- `TagISNull`：param tag must be not null.
- `TagNumOUT`：the number of tag is out .
- `ResourceIdIsNull`：param resourceId must be not null.
- `ResourceTypeIllegal`：The ResourceType parameter is invalid.
- `NoPermissionUSER`：user no permission
- `ScopeDisAgreement`：Param scope is different from before.
- `ParameterNextTokenIllegal`：param nextToken is invalid.

## UntagResources

- 作用：用于删除ARMS资源实例标签。
- 请求方式：POST,GET
- 版本：2019-08-08
- 文档：https://api.aliyun.com/document/arms/2019-08-08/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| TagKey | array | 否 | 需要删除的标签键列表，不超过20个。不填可通过**All**参数删除所有标签。 |
| ResourceId | array | 是 | 应用的PID或实例ID，最多50个。 |
| ResourceType | string | 是 | 需要修改标签的ARMS资源类型。   - WEB-前端监控  - APPLICATION-应用监控  - PROMETHEUS-可观测监控 Prometheus 版  - SYNTHETICTASK-云拨测  - ALERTRULE-应用监控告警  - PROMETHEUSALERTRULE-可观测监控 Prometheus 版告警 - XTRACEAPP - 可观测链路 OpenTelemetry 版应用 |
| All | boolean | 否 | 是否全部删除，只针对TagKey.N为空时有效。取值范围：  - true：全部删除 - false（默认）：不全部删除 |
| Tags | array | 否 | 标签键值对，当您未输入ResourceIds参数时必填。取值说明如下：                                - key：标签键，字符长度范围[1,128]。                                  - value：标签值，字符长度范围[1,128]。                                   区分大小写。如果指定多个标签，则会为指定资源同时创建并绑定多个标签。同一个资源上的同一个标签键只能对应一个标签值。如果您尝试添加已有标签键，则对应的标签值会更新为新值。不能以`aliyun`和`acs:`开头，不能包含`http |

**返回字段**

- `RequestId`：请求ID。
- `Data`：是否删除成功。

**错误码**

- `NoPermissionKeyOperator`：user is no permission for operating param tagKey.
- `DuplicateTagKey`：Param tagKey is duplicate.
- `NoPermissionUSER`：user no permission
- `ResourceIdAndTagIsNull`：resourceId or tag param must have one
- `TagISNull`：param tag must be not null.
- `ScopeDisAgreement`：Param scope is different from before.
- `ParameterNextTokenIllegal`：param nextToken is invalid.
- `TagNumOUT`：the number of tag is out .
- `ResourceTypeIllegal`：The ResourceType parameter is invalid.
- `ResourceIdIsNull`：param resourceId must be not null.
