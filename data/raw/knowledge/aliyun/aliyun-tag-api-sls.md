# 日志服务 SLS（sls）标签 API 文档

> 产品 code：`sls` · 中文名：日志服务 SLS
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：列出所查询资源的标签列表，可以一次查询多个同类型的资源，也可以按标签键值过滤查询。
- 说明：### 接口说明  - 请求语法中Host由Project名称和日志服务Endpoint构成，您需要在Host中指定Project。 - 已创建并获取AccessKey。更多信息，请参见[访问密钥](~~29009~~)。   阿里云账号AccessKey拥有所有API的访问权限，风险很高。强烈建议您创建并使用RAM用户进行API访问或日常运维。RAM用户需具备操作日志服务资源的权限。具体操作，请参见[创建RAM用户及授权](~~47664~~)。 - 已明确您查询日志所属的Project名称、所属地域等。如何查询，请参见[管理Project](~~48984~~)。 - 鉴权规则，请参见[鉴权概览](~~29049~~)。目前支持的资源包括project、logstore、dashboard、machineGroup和logtailConfig。 ### 鉴权资源 下表列出了API对应的授权信息。您可以在RAM权限策略语句的Action元素中添加该信息，用于为RAM用户或RAM角色授予调用此API的权限。 \|动作（Action）  \| 授权策略中的资源描述方式（Resource）  \| \| :------------ \| :------------ \| \| `log:ListTagResources`  \| <br> 不同类型资源对应不同格式。<br> -`acs:log:{#regionId}:{#accountId}:project/{#ProjectName}` <br> -`acs:log:${regionName}:${accountId}:project/${projectName}/logstore/${logstoreName} `<br> -`acs:log:${regionName}:${accountId}:project/${projectName}/dashboard/${dashboardName}` <br> -`acs:log:${regionName}:${accountId}:project/${projectName}/machinegroup/${machineGroupName}` <br> -`acs:log:${regionName}:${accountId}:project/${projectName}/logtailconfig/${logtailConfigName}` \|
- 请求方式：GET
- 版本：2020-12-30
- 文档：https://api.aliyun.com/document/sls/2020-12-30/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| resourceType | string | 是 | 资源的类型。 - project：项目。 - logstore：日志库。 - dashboard：仪表盘。 - machinegroup：机器组。 - logtailconfig：logtail配置。 |
| resourceId | array | 否 | 查询的资源ID列表。resourceId与tags应至少存在一个。 |
| tags | array | 否 | 精确查询时，用于过滤的标签键值对。resourceId与tags应至少配置一个。  最多设置20个tag。 |

**返回字段**

- `nextToken`：下一个查询开始Token。
- `tagResources`：返回的标签列表。

## TagResources

- 作用：为Project绑定标签，每次调用API只能为一个Project绑定标签，可一次绑定多个标签。
- 说明：### 接口说明  - 请求语法中Host由Project名称和日志服务Endpoint构成，您需要在Host中指定Project。 - 已创建并获取AccessKey。更多信息，请参见[访问密钥](~~29009~~)。   阿里云账号AccessKey拥有所有API的访问权限，风险很高。强烈建议您创建并使用RAM用户进行API访问或日常运维。RAM用户需具备操作日志服务资源的权限。具体操作，请参见[创建RAM用户及授权](~~47664~~)。 - 已明确您查询日志所属的Project名称、所属地域等。如何查询，请参见[管理Project](~~48984~~)。 - 鉴权规则，请参见[鉴权概览](~~29049~~)。目前支持的资源包括project、logstore、dashboard、machineGroup和logtailConfig。 ### 鉴权资源 下表列出了API对应的授权信息。您可以在RAM权限策略语句的Action元素中添加该信息，用于为RAM用户或RAM角色授予调用此API的权限。 \|动作（Action）  \| 授权策略中的资源描述方式（Resource）  \| \| :------------ \| :------------ \| \| `log:TagResources`  \| <br> 不同类型资源对应不同格式。<br> -`acs:log:{#regionId}:{#accountId}:project/{#ProjectName}` <br> -`acs:log:${regionName}:${accountId}:project/${projectName}/logstore/${logstoreName} `<br> -`acs:log:${regionName}:${accountId}:project/${projectName}/dashboard/${dashboardName}` <br> -`acs:log:${regionName}:${accountId}:project/${projectName}/machinegroup/${machineGroupName}` <br> -`acs:log:${regionName}:${accountId}:project/${projectName}/logtailconfig/${logtailConfigName}`\|
- 请求方式：POST
- 版本：2020-12-30
- 文档：https://api.aliyun.com/document/sls/2020-12-30/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 是 | 请求结构体。 |

## UntagResources

- 作用：为指定的资源解绑标签，现仅支持日志项目的标签，可以一次性为单个日志项目解绑多个或者全部标签。
- 说明：### 接口说明  - 请求语法中Host由Project名称和日志服务Endpoint构成，您需要在Host中指定Project。 - 已创建并获取AccessKey。更多信息，请参见[访问密钥](~~29009~~)。   阿里云账号AccessKey拥有所有API的访问权限，风险很高。强烈建议您创建并使用RAM用户进行API访问或日常运维。RAM用户需具备操作日志服务资源的权限。具体操作，请参见[创建RAM用户及授权](~~47664~~)。 - 已明确您查询日志所属的Project名称、所属地域等。如何查询，请参见[管理Project](~~48984~~)。- 鉴权规则，请参见[鉴权概览](~~29049~~)。目前支持的资源包括project、logstore、dashboard、machineGroup和logtailConfig。 ### 鉴权资源 下表列出了API对应的授权信息。您可以在RAM权限策略语句的Action元素中添加该信息，用于为RAM用户或RAM角色授予调用此API的权限。 \|动作（Action）  \| 授权策略中的资源描述方式（Resource）  \| \| :------------ \| :------------ \| \| `log:UntagResources`  \| <br> 不同类型资源对应不同格式。<br> -`acs:log:{#regionId}:{#accountId}:project/{#ProjectName}` <br> -`acs:log:${regionName}:${accountId}:project/${projectName}/logstore/${logstoreName} `<br> -`acs:log:${regionName}:${accountId}:project/${projectName}/dashboard/${dashboardName}` <br> -`acs:log:${regionName}:${accountId}:project/${projectName}/machinegroup/${machineGroupName}` <br> -`acs:log:${regionName}:${accountId}:project/${projectName}/logtailconfig/${logtailConfigName}` \|
- 请求方式：POST
- 版本：2020-12-30
- 文档：https://api.aliyun.com/document/sls/2020-12-30/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| body | object | 否 | 请求结构体。 |
