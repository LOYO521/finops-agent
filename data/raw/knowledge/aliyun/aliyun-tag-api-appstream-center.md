# App Stream（appstream-center）标签 API 文档

> 产品 code：`appstream-center` · 中文名：App Stream
> 数据源：阿里云官方 OpenAPI 元数据 api.aliyun.com

## ListTagResources

- 作用：查询一个或多个交付组已绑定的标签，或按标签键值筛选出绑定了指定标签的交付组。
- 说明：本接口遵循阿里云标签规范，用于查询无影云应用交付组上绑定的标签。您可以按资源 ID 查看资源已绑定的标签，也可以按标签键值筛选出绑定了指定标签的资源。  ## 前置条件  - 已创建交付组，交付组 ID 可通过 ListAppInstanceGroup 接口获取。 - 交付组已绑定标签。标签可通过 TagResources 接口绑定，也可以在控制台或标签服务中绑定。  ## 参数说明  - **ResourceType 为必填参数**，当前仅支持 `APPINSTANCEGROUP`（交付组），传入其他值会返回错误码 `InvalidResourceType.Invalid`。 - **ResourceId.N 与 Tag.N 至少指定一个**，两者都不传时返回错误码 `MissingParameter.ResourceIdsOrTags`。   - 仅传 ResourceId.N：返回这些资源上已绑定的全部标签。   - 仅传 Tag.N：返回绑定了指定标签的全部资源及其匹配的标签。   - 同时传入：仅返回指定资源中绑定了指定标签的记录。 - Tag.N.Key 为必填项，为空时返回错误码 `InvalidTagPolicy.KeyInvalid`；Tag.N.Value 可不传，表示不限制该标签键对应的值。 - 多个 Tag.N 之间为“且”关系，资源需同时绑定全部指定标签才会被返回。  ## 返回结果说明  - 返回结果以“资源 + 标签键值”为一条记录，一个资源绑定了多个标签时会返回多条记录。 - TotalCount 为本次返回的记录条数。 - 本接口会一次性返回全部匹配结果，返回的 NextToken 为空即表示没有更多数据。  ## 调用顺序  1. 调用 ListAppInstanceGroup 获取交付组 ID。 2. 调用 TagResources 为交付组绑定标签。 3. 调用本接口按资源 ID 或标签条件查询绑定关系。
- 请求方式：POST
- 版本：2021-09-01
- 文档：https://api.aliyun.com/document/appstream-center/2021-09-01/ListTagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 ID。 |
| ResourceType | string | 是 | 资源类型。取值：  - APPINSTANCEGROUP：交付组。  不区分大小写。当前仅支持该取值，传入其他值会返回错误码 `InvalidResourceType.Invalid`。 |
| ResourceId | array | 否 | 资源 ID 列表，最多支持 50 个。  资源类型为交付组时，传入交付组 ID（以 `aig-` 开头），可通过 ListAppInstanceGroup 接口获取。  > ResourceId.N 与 Tag.N 至少指定一个。仅传 ResourceId.N 时，返回这些资源上已绑定的全部标签。 |
| Tag | array | 否 | 标签条件列表，最多支持 20 个。  > ResourceId.N 与 Tag.N 至少指定一个。多个标签之间为“且”关系，仅返回同时绑定了全部指定标签的资源。 |
| NextToken | string | 否 | 分页查询凭证。首次查询无需传入；如果上一次调用返回了非空的 NextToken，请将其原样传入以获取后续结果。 |

**返回字段**

- `NextToken`：下一次查询的起始凭证。为空表示没有更多数据。本接口会一次性返回全部匹配结果，该字段通常为空。
- `RequestId`：请求 ID。
- `TagResources`：资源与标签的绑定记录列表。每条记录对应一个资源上的一个标签键值。
- `TotalCount`：本次返回的标签记录条数。一个资源绑定了多个标签时，每个标签键值计为一条记录。

**错误码**

- `ServiceUnavailable`：Service unavailable. Please try again later.

## TagResources

- 作用：按阿里云标签规范为指定的无影交付组创建并绑定标签。资源上已存在相同标签键时，标签值会被更新为本次传入的值。当前仅支持交付组（`APPINSTANCEGROUP`）资源类型。
- 说明：## 使用前提  使用 RAM 用户或 STS 凭证调用时，需要具有 `appstreaming:TagResources` 权限。  要绑定标签的资源必须属于当前阿里云账号。**本接口当前仅支持交付组资源**，`ResourceType` 只能传入 `APPINSTANCEGROUP`；交付组 ID 可通过 [ListAppInstanceGroup](~~ListAppInstanceGroup~~) 获取。  ## 标签规则  - 单次请求最多为 **50 个资源**绑定 **20 个标签**，重复传入的资源 ID 会自动去重。 - 标签键长度为 1～128 个字符，标签值长度为 0～256 个字符，均区分大小写。 - 标签键不能以 `aliyun` 或 `acs:` 开头（不区分大小写）；标签键和标签值都不能包含 `http://` 或 `https://`。 - 同一请求中的标签键不能重复，否则返回错误码 `InvalidTag.Duplicated`。 - 同一个资源上的同一个标签键只能对应一个标签值。资源上已存在该标签键时，标签值会被更新为新值。 - 单个资源最多绑定 20 个自定义标签，超出时返回错误码 `ResourceTag.CustomTagCountExceed`。  ## 执行结果  - **传入的任一交付组不存在或不属于当前账号时，整个请求失败**，返回错误码 `InvalidAppInstanceGroup.NotFound`，不会为任何资源绑定标签。 - 绑定成功时响应仅包含 `RequestId`，不返回标签明细。 - 当传入多个资源且仅部分资源绑定失败时，接口仍返回成功，且响应中不包含失败明细；请通过 `ListTagResources` 核对绑定结果。仅传入一个资源且绑定失败时，接口直接返回对应错误码。  ## 调用顺序  1. 调用 [ListAppInstanceGroup](~~ListAppInstanceGroup~~) 获取需要打标签的交付组 ID。 2. 调用本接口，传入 `ResourceType=APPINSTANCEGROUP`、`ResourceId.N` 和 `Tag.N.Key`/`Tag.N.Value`。 3. 需要查看资源已绑定的标签时调用 `ListTagResources`；需要解绑标签时调用 `UntagResources`。  示例中的脱敏标识用于展示格式，调用时应替换为您的实际标识。
- 请求方式：POST
- 版本：2021-09-01
- 文档：https://api.aliyun.com/document/appstream-center/2021-09-01/TagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 ID，必填。传入交付组所在地域的 ID，例如 `cn-hangzhou`。 |
| ResourceType | string | 是 | 资源类型，必填。**当前仅支持交付组**，取值不区分大小写，建议使用大写形式：  - `APPINSTANCEGROUP`：无影交付组。  传入其他取值时返回错误码 `InvalidResourceType.Invalid`。 |
| ResourceId | array | 是 | 需要绑定标签的资源 ID 列表，必填。传入交付组 ID，单次最多 50 个，重复的 ID 会自动去重。  **所有 ID 必须是当前阿里云账号下已存在的交付组。** 任一 ID 不存在或不属于当前账号时，整个请求失败并返回错误码 `InvalidAppInstanceGroup.NotFound`，不会为任何资源绑定标签。 |
| Tag | array | 是 | 要绑定的标签列表，必填。单次最多 20 个标签，每个标签必须同时传入 `Key` 和 `Value`。  - 同一请求中的标签键不能重复，否则返回错误码 `InvalidTag.Duplicated`。 - 资源上已存在相同标签键时，标签值会被更新为本次传入的值。 - 单个资源最多绑定 20 个自定义标签，超出时返回错误码 `ResourceTag.CustomTagCountExceed`。  以 `System/` 开头的标签键为无影系统标签，仅支持以下取值，且标签值只能为 `true` 或 `false`：  - `System/Scheduler/GRAYSCALE`：交付组灰度标签。 |

**返回字段**

- `RequestId`：请求 ID，可用于定位请求问题。

**错误码**

- `ServiceUnavailable`：Service unavailable. Please try again later.

## UntagResources

- 作用：按阿里云标签规范为指定的无影交付组解绑标签。可按标签键解绑指定标签，也可以在不传标签键时通过 `All=true` 一次解绑资源上的全部自定义标签。当前仅支持交付组（`APPINSTANCEGROUP`）资源类型。
- 说明：## 使用前提  使用 RAM 用户或 STS 凭证调用时，需要具有 `appstreaming:UntagResources` 权限。  要解绑标签的资源必须属于当前阿里云账号。**本接口当前仅支持交付组资源**，`ResourceType` 只能传入 `APPINSTANCEGROUP`；交付组 ID 可通过 [ListAppInstanceGroup](~~ListAppInstanceGroup~~) 获取，资源上已绑定的标签可通过 [ListTagResources](~~ListTagResources~~) 查询。  ## 参数说明  - 单次请求最多为 **50 个资源**解绑标签，重复传入的资源 ID 会自动去重。 - **`TagKey.N` 与 `All` 至少指定一个**：两者都不传，或未传 `TagKey.N` 且 `All` 为 `false` 时，返回错误码 `InvalidParameter.TagKeyListOrAll`。   - 传入 `TagKey.N`：仅解绑这些标签键对应的标签，单次最多 20 个；此时 `All` 参数被忽略。   - 未传 `TagKey.N` 且 `All=true`：解绑资源上的全部自定义标签，包括通过 [TagResources](~~TagResources~~) 绑定的 `System/` 开头的无影系统标签。 - 资源上不存在指定的标签键时，该标签键会被跳过，不会返回错误。 - `System/` 开头的标签键为无影系统标签，仅支持 `System/Scheduler/GRAYSCALE` 和 `System/Scheduler/STOP_NEW_USER_CONNECTION`；传入其他以 `System/` 开头的标签键时，返回错误码 `InvalidTagPolicy.KeyInvalid` 或 `InvalidTag.SystemKeyNotAllow`。  ## 执行结果  - **传入的任一交付组不存在或不属于当前账号时，整个请求失败**，返回错误码 `InvalidAppInstanceGroup.NotFound`，不会为任何资源解绑标签。 - 解绑成功时响应仅包含 `RequestId`，不返回标签明细。 - 当传入多个资源且仅部分资源解绑失败时，接口仍返回成功，且响应中不包含失败明细；请通过 [ListTagResources](~~ListTagResources~~) 核对解绑结果。仅传入一个资源且解绑失败时，接口直接返回对应错误码。  ## 调用顺序  1. 调用 [ListAppInstanceGroup](~~ListAppInstanceGroup~~) 获取交付组 ID；如需确认资源上已绑定的标签键，调用 [ListTagResources](~~ListTagResources~~)。 2. 调用本接口，传入 `ResourceType=APPINSTANCEGROUP`、`ResourceId.N`，并传入 `TagKey.N` 或 `All=true` 指定要解绑的标签。 3. 需要重新绑定标签时调用 [TagResources](~~TagResources~~)。  示例中的脱敏标识用于展示格式，调用时应替换为您的实际标识。
- 请求方式：POST
- 版本：2021-09-01
- 文档：https://api.aliyun.com/document/appstream-center/2021-09-01/UntagResources

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| RegionId | string | 是 | 地域 ID，必填。传入交付组所在地域的 ID，例如 `cn-hangzhou`。 |
| ResourceType | string | 是 | 资源类型，必填。**当前仅支持交付组**，取值不区分大小写，建议使用大写形式：  - `APPINSTANCEGROUP`：无影交付组。  传入其他取值时返回错误码 `InvalidResourceType.Invalid`。 |
| ResourceId | array | 是 | 需要解绑标签的资源 ID 列表，必填。传入交付组 ID，单次最多 50 个，重复的 ID 会自动去重。  **所有 ID 必须是当前阿里云账号下已存在的交付组。** 任一 ID 不存在或不属于当前账号时，整个请求失败并返回错误码 `InvalidAppInstanceGroup.NotFound`，不会为任何资源解绑标签。 |
| TagKey | array | 否 | 要解绑的标签键列表，单次最多 20 个。**`TagKey.N` 与 `All` 至少指定一个**，两者都不传时返回错误码 `InvalidParameter.TagKeyListOrAll`。  - 传入 `TagKey.N` 时，仅解绑这些标签键对应的标签，`All` 参数被忽略。 - 资源上不存在指定的标签键时，该标签键会被跳过，不会返回错误。 - 不传 `TagKey.N` 时，需要将 `All` 设置为 `true` 以解绑资源上的全部自定义标签。  以 `System/` 开头的标签键为无影系统标签，仅支持以下取值：  - `System/Scheduler/GRAYSCALE`： |
| All | boolean | 否 | 是否解绑资源上的全部自定义标签。**仅在未传入 `TagKey.N` 时生效**；传入了 `TagKey.N` 时该参数被忽略。取值：  - `true`：解绑资源上的全部自定义标签，包括通过 [TagResources](~~TagResources~~) 绑定的 `System/` 开头的无影系统标签。 - `false`（默认值）：不做全量解绑。此时若也未传入 `TagKey.N`，返回错误码 `InvalidParameter.TagKeyListOrAll`。 |

**返回字段**

- `RequestId`：请求 ID，可用于定位请求问题。

**错误码**

- `ServiceUnavailable`：Service unavailable. Please try again later.
