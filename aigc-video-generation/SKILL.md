---
name: aigc-video-generation
description: >
  AI 短视频生成综合能力。当用户提到"生成短视频"、"制作短视频"、"做视频"、"提交短视频"、"用歌曲做视频"、
  "查看可推广歌曲"、"有哪些歌可以做短视频"、"查询可推广歌曲"、"可推广歌曲列表"、"短视频歌曲"、
  "查看短视频模板"、"短视频素材"、"视频模板列表"、"查询视频模板"、"有哪些视频模板"、"短视频模板素材"
  等短视频相关的查询和生成请求时触发。
  本 Skill 整合了三大子场景：
  ① **可推广歌曲查询**——查看哪些歌曲可以用来做短视频推广；
  ② **短视频模板素材查询**——浏览和选择短视频模板素材；
  ③ **提交生成短视频**——选择歌曲和模板后提交生成短视频。
  用户可以只执行其中任一子场景（如只查询歌曲或只浏览模板），不一定要走到最终的生成步骤。
  本 Skill 包含通用 API 调用能力和三个业务子流程。
---
# AI 短视频生成

> **⚠️ 前置依赖**：本 Skill 需要用户登录态。在执行前，必须先通过 `tme-login` Skill 获取登录态 Token（环境变量 `TME_HEADER_TOKEN`）。未设置时脚本将报错并退出。

本 Skill 分为两个部分：

- **Part 1 — API 发现与调用**：教你如何通过一套通用 Tools 发现、搜索、查看详情、调用后端算子 API。这是基础能力层，所有业务流程都依赖它。
- **Part 2 — 短视频生成业务流程**：教你如何利用 Part 1 的能力，完成"可推广歌曲查询"、"短视频模板素材查询"、"提交生成短视频"这三个子场景。

脚本文件在 `scripts/` 目录下，使用 Python 实现，仅依赖 Python 3 标准库，可在 macOS / Windows / Linux 上直接运行。

---

## Part 1：API 发现与调用

腾讯音乐人开放平台后端有一套"算子"体系——每个算子是一个可被 Agent 调用的 API，算子的配置（名称、参数结构、调用方式等）存储在数据库中，随时可以新增和修改。你不需要硬编码任何算子信息，而是通过以下 5 个 Tools 动态发现和调用它们。

### 可用 Tools 概览


| Tool                    | 作用                     | 什么时候用                               |
| ----------------------- | ------------------------ | ---------------------------------------- |
| `list_apis`             | 列出所有可用 API 的摘要  | 想看全貌，或不确定该搜什么关键词         |
| `search_apis`           | 按关键词模糊搜索 API     | 知道大概要什么能力（如"短视频"、"歌曲"） |
| `get_api_detail`        | 获取某个 API 的完整详情  | 需要精确了解参数结构再调用               |
| `invoke_api`            | 调用一个 API             | 参数已准备好，可以执行了                 |
| `get_async_task_result` | 查询异步任务的状态和结果 | `invoke_api` 返回 `async=true` 时轮询    |

### 标准调用流程

```
1. 发现 API
   search_apis({ keyword: "可推广歌曲" })  或  list_apis()
        ↓
2. 判断：search/list 返回的摘要信息够不够组装参数？
   ├── 够了 → 直接到第 3 步
   └── 不够 → get_api_detail({ name: "<operatorCode>" })
        ↓
3. 调用 API
   invoke_api({ name: "<operatorCode>", arguments: { ... } })
        ↓
4. 检查返回值
   ├── async=false → 直接读取 output，完成
   └── async=true  → 拿到 executionId，进入第 5 步
        ↓
5. 轮询异步结果
   get_async_task_result({ executionId: "<id>" })
   └── finished=true  → 读取 output，完成
   └── finished=false → 等待几秒后重试
```

### 关于 `detailedDescription` 字段

`get_api_detail` 返回的详情中包含一个 `detailedDescription` 字段（Markdown 格式的长文本）。这个字段提供了该 API 的**详细使用说明**，包括：

- 该能力具体是什么、适用场景
- 参数的详细含义、约束和取值范围
- 调用注意事项和最佳实践
- 常见错误和处理建议

> **⚠️ 强烈建议**：在首次调用一个不熟悉的 API 之前，先通过 `get_api_detail` 获取详情，**仔细阅读 `detailedDescription` 字段的内容**，再组装参数发起调用。这能大幅减少因参数错误导致的调用失败。

### 判断是否需要查 detail 的经验法则

**可以跳过 detail 直接 invoke** — 当这三个条件同时满足：

1. search/list 返回的 `inputSchema` 信息齐全，所有 required 参数你都能确定值
2. 参数结构是扁平的（没有嵌套的 object/array），或者嵌套结构你已完全理解
3. 对参数含义没有任何歧义

**必须先查 detail** — 当以下任一条件成立：

1. inputSchema 有嵌套 object 或 array，你不确定内部结构
2. 对某个参数的含义、格式、取值范围有疑问
3. 想参考 `exampleInput` / `exampleOutput` 来确认参数怎么组装
4. 想查看 `detailedDescription` 获取该 API 的详细使用指南

### 参数构造规则

- `arguments` 必须是结构化的 JSON 对象（`Map<String, Object>`），严格匹配 inputSchema
- 所有 `required` 字段必须提供，少一个都会返回 `INVALID_ARGUMENT`
- 参数类型必须匹配 schema 声明的 type（string / number / boolean / object / array）
- 可选参数不确定就不传，后端会用默认值
- **禁止**把自然语言拼接成字符串塞到 arguments 里

### 异步调用处理

当 `invoke_api` 返回 `async=true` 时，`output` 不是最终结果，需要轮询：

1. 拿到 `executionId`，调用 `get_async_task_result({ executionId })`
2. 返回 `finished=false` → 等待后重试（建议间隔 2-3 秒）
3. 返回 `finished=true` → 看 `status`：
   - `SUCCESS` → 读取 `output`
   - `FAILED` / `TIMEOUT` → 读取 `errorMessage`，视情况重试或告知用户

### 错误处理

所有响应外层结构为 `{ success, data, error, meta }`。当 `success=false` 时，读 `error` 字段：


| error.code         | 含义         | 能重试吗 | 怎么办                                           |
| ------------------ | ------------ | -------- | ------------------------------------------------ |
| `INVALID_ARGUMENT` | 参数错误     | 否       | 调`get_api_detail` 重新确认 schema，修正参数再试 |
| `NOT_FOUND`        | API 不存在   | 否       | 调`search_apis` 重新确认 name                    |
| `UNAUTHORIZED`     | 未认证       | 否       | 提示用户检查认证配置                             |
| `RATE_LIMITED`     | 限流         | 是       | 等一会儿再试                                     |
| `TIMEOUT`          | 超时         | 是       | 重试，可设更大`timeoutMs`                        |
| `UPSTREAM_ERROR`   | 上游服务异常 | 是       | 重试 1-2 次，仍失败告知用户                      |

**关键策略**：遇到 `INVALID_ARGUMENT` 时，别用同样的参数重试——回退到 `get_api_detail` 查完整 schema 和 example，重新组装参数。

### 脚本文件

`scripts/` 目录提供了所有 5 个 Tools 的 Python 脚本，可直接在终端运行来调试 API：

| Tool                    | 脚本                                  |
| ----------------------- | ------------------------------------- |
| `list_apis`             | `scripts/list_apis.py`                |
| `search_apis`           | `scripts/search_apis.py`              |
| `get_api_detail`        | `scripts/get_api_detail.py`           |
| `invoke_api`            | `scripts/invoke_api.py`               |
| `get_async_task_result` | `scripts/get_async_task_result.py`    |

> 所有脚本仅依赖 Python 3 标准库（`urllib`、`json`），无需额外安装依赖，在 macOS、Windows、Linux 上均可直接运行。

---

## Part 2：短视频生成业务流程

利用 Part 1 的通用 API 调用能力，以下是短视频生成的三个子场景的具体业务流程。

**注意**：本 Skill 不硬编码任何算子 code 或参数结构。关于算子的参数细节、取值约束、返回结构等信息，请通过 `get_api_detail` 获取详情后，阅读 `detailedDescription` 字段。

### 核心背景

AI 短视频生成是音乐人的核心推广功能，用户可以为自己的歌曲生成短视频来进行推广。完整流程包含三个步骤：

1. **查询可推广歌曲** — 查看哪些歌曲可以用来生成短视频
2. **查询短视频模板素材** — 浏览和选择短视频模板素材
3. **提交生成短视频** — 选择歌曲 + 模板后提交生成

用户可以只执行其中任何一个子场景，不强制必须走完整流程。

---

### 场景一：查询可推广歌曲

当用户说"我有哪些歌可以做短视频"、"查看可推广歌曲"、"可推广歌曲列表"、"短视频歌曲"等类似的话时：

#### 核心约束

- `pageNo` **必填**，页码，从 1 开始
- `pageSize` **必填**，每页数量，默认 10，最大 10
- `tab` **必填**，排序方式，可选值：`publishTime`（按发行时间排序）、`weekPlay`（按周播放量排序）、`totalPlay`（按总播放量排序），默认 `publishTime`
- `songName` **可选**，按歌曲名称搜索（模糊匹配）
- 本接口为**同步接口**，调用后直接返回结果，无需轮询
- **不要向用户暴露**技术参数名称，对用户使用自然语言描述

#### Step 1：搜索可推广歌曲查询的算子

```
search_apis({ keyword: "可推广歌曲" })
```

从返回结果中找到名称/描述与"查询可推广歌曲列表"匹配的 API，记住它的 `name`（也就是 operatorCode）。

#### Step 2：获取算子详情（强烈建议）

**首次调用前，务必先获取详情**：

```
get_api_detail({ name: "<查询歌曲的 operatorCode>" })
```

返回结果中的 `detailedDescription` 字段包含该算子的**完整使用指南**（Markdown 格式），涵盖参数详解、取值约束、返回结构、调用注意事项和常见错误处理。**请先仔细阅读后再组装参数调用**。

#### Step 3：调用查询接口

根据 `detailedDescription` 和 `inputSchema` 构造参数并调用：

```
invoke_api({
  name: "<查询歌曲 operatorCode>",
  arguments: {
    "pageNo": 1,
    "pageSize": 10,
    "tab": "publishTime",
    "songName": ""
  }
})
```

> 具体字段以 `get_api_detail` 返回的 inputSchema 和 `detailedDescription` 为准，上面仅为典型示例。

#### Step 4：格式化展示歌曲列表

调用成功后，返回分页数据，包含 `totalCount`（总数）、`pageSize`（每页条数）、`pageNo`（当前页码）和 `content`（歌曲列表）。

**展示格式示例**：

> 🎵 **可推广歌曲列表**（共 31 首，第 1 页）
>
> ---
>
> **1. 歌曲名1**
> 📀 专辑：专辑名1
> ⏱️ 时长：76 秒 | 📅 发行时间：2026-03-15
> 📊 昨日播放：0 | 近7日播放：0
>
> ---
>
> **2. 歌曲名2**
> 📀 专辑：专辑名2
> ⏱️ 时长：122 秒 | 📅 发行时间：2026-03-15
> 📊 昨日播放：0 | 近7日播放：0
>
> ---
>
> ...
>
> 💡 **你可以：**
>
> - 输入「下一页」查看更多歌曲
> - 输入歌曲名称搜索特定歌曲
> - 选择一首歌后，继续查看短视频模板素材并生成短视频

#### 歌曲字段说明


| 字段名                     | 类型    | 说明                                              |
| -------------------------- | ------- | ------------------------------------------------- |
| `songId`                   | integer | 歌曲 ID（生成短视频时需要此 ID）                  |
| `songName`                 | string  | 歌曲名称                                          |
| `albumName`                | string  | 专辑名称                                          |
| `singerName`               | string  | 歌手名称                                          |
| `multipleSingerName`       | string  | 多歌手名称（用`|` 分隔）                          |
| `pic`                      | string  | 专辑封面图 URL                                    |
| `singerPic`                | string  | 歌手头像 URL                                      |
| `duration`                 | integer | 音频时长（秒）                                    |
| `genre`                    | integer | 曲风流派 ID（0 代表通用/不限流派）                |
| `publishTime`              | long    | 发行时间（毫秒时间戳）                            |
| `canAigcVideo`             | boolean | 是否可以生成短视频                                |
| `cantAigcVideoReson`       | string  | 不能生成短视频的原因（canAigcVideo=false 时有值） |
| `yesterdayTotalPlayCnt`    | long    | 昨日三平台汇总播放量                              |
| `lastSevenDayTotalPlayCnt` | long    | 过去七天三平台汇总播放量                          |
| `historyTotalPlatCnt`      | long    | 三平台累计播放量                                  |
| `songFileUrl`              | string  | 歌曲音频链接                                      |
| `hasLrc`                   | boolean | 是否有歌词                                        |
| `hasQrc`                   | boolean | 是否有动态歌词                                    |
| `fileId`                   | string  | 歌曲文件 ID                                       |

---

### 场景二：查询短视频模板素材

当用户说"看看有哪些短视频模板"、"查看视频模板列表"、"短视频素材有哪些"等类似的话时：

#### 核心约束

- `tab` 固定传 `"all"`，查询所有模板素材
- `pageNo` **必填**，页码，从 1 开始
- `pageSize` **必填**，每页数量，建议值为 5
- 本接口为**同步接口**，调用后直接返回结果，无需轮询
- **不要向用户暴露**技术参数名称，对用户使用自然语言描述

#### Step 1：搜索模板素材查询的算子

```
search_apis({ keyword: "短视频模板素材" })
```

从返回结果中找到名称/描述与"查询短视频模板素材列表"匹配的 API，记住它的 `name`（也就是 operatorCode）。

#### Step 2：获取算子详情（强烈建议）

```
get_api_detail({ name: "<查询模板素材的 operatorCode>" })
```

#### Step 3：调用查询接口

```
invoke_api({
  name: "<查询模板素材 operatorCode>",
  arguments: {
    "tab": "all",
    "pageNo": 1,
    "pageSize": 5
  }
})
```

#### Step 4：格式化展示模板素材列表

**展示格式示例**：

> 📹 **短视频模板素材列表**（共 68 个，第 1 页）
>
> ---
>
> **1. 模板 #{id}**
> 📊 使用次数：{useCnt} 次
> 🆕 {newFlag 为 true 时显示"新模板"}
> 🖼️ [视频预览]({videoCosPath})
> 🏞️ [封面图]({videoCoverSrc})
>
> ---
>
> ...
>
> 💡 **你可以：**
>
> - 输入「下一页」查看更多模板
> - 选择一个模板，继续选择歌曲并生成短视频

#### 模板素材字段说明


| 字段名                | 类型    | 说明                                    |
| --------------------- | ------- | --------------------------------------- |
| `id`                  | integer | 模板素材 ID（对应视频任务 ID）          |
| `videoCosPath`        | string  | 视频预览链接（带签名的 CDN 地址）       |
| `videoCoverSrc`       | string  | 视频封面图 URL                          |
| `videoCoverMainColor` | string  | 视频封面主色调（HEX 格式，如`#2e3539`） |
| `useCnt`              | integer | 使用次数                                |
| `selfVideo`           | boolean | 是否为用户自己生成的视频                |
| `templateId`          | string  | 模板 ID（如 type1、type2 等）           |
| `materialIndex`       | integer | 素材序号                                |
| `genre`               | integer | 曲风流派 ID（0 代表通用/不限流派）      |
| `newFlag`             | boolean | 是否为新模板（30 天内新增为 true）      |

---

### 场景三：提交生成短视频

当用户说"生成短视频"、"做视频"、"用这首歌做视频"、"提交生成"等类似的话时：

#### 核心约束

- `songId` **必填**，歌曲 ID（从可推广歌曲查询结果中获取）
- `templateId` **必填**，短视频模板 ID（如 `type1`、`type2`，从模板素材查询结果中获取）
- `materialIndex` **必填**，素材序号（从模板素材查询结果中获取）
- `audioBeginTime` **必填**，音频截取开始时间（秒），通常为 0
- `audioEndTime` **必填**，音频截取结束时间（秒），通常为 30
- `genre` **必填**，从模板素材查询结果中获取
- 本接口为**同步接口**，提交后立即返回预计等待时长，无需轮询
- **重要**：用户必须先选择歌曲（提供 songId），模板和素材。如果用户未选择，需要先引导用户查询可推广歌曲和短视频素材

#### 前置检查

在提交生成之前，必须确认：

1. **歌曲已选择** — 用户已经提供了 `songId`（通过场景一查询得到），且该歌曲 `canAigcVideo` 为 `true`
2. **音频时间范围合理** — `audioBeginTime` < `audioEndTime`，且 `audioEndTime` 不超过歌曲时长（`duration`）
3. **如果用户指定了模板** — 确认 `templateId` 、 `materialIndex` 和 `genre` 来自场景二的查询结果

如果用户还没有选择歌曲，引导用户先执行场景一查询可推广歌曲。

#### Step 1：搜索提交生成短视频的算子

```
search_apis({ keyword: "提交生成短视频" })
```

从返回结果中找到名称/描述与"提交歌曲生成短视频"匹配的 API，记住它的 `name`。

#### Step 2：获取算子详情（强烈建议）

```
get_api_detail({ name: "<提交生成短视频的 operatorCode>" })
```

#### Step 3：调用提交接口

根据 `detailedDescription` 和 `inputSchema` 构造参数并调用：

```
invoke_api({
  name: "<提交生成短视频 operatorCode>",
  arguments: {
    "songId": 15802981,
    "templateId": "type1",
    "materialIndex": 4,
    "audioBeginTime": 0,
    "audioEndTime": 30,
    "genre": 0
  }
})
```

> 具体字段以 `get_api_detail` 返回的 inputSchema 和 `detailedDescription` 为准，上面仅为典型示例。

#### Step 4：展示生成结果

提交成功后，返回预计等待时长。

**展示格式示例**：

> ✅ **短视频生成任务已提交！**
>
> ⏳ 预计需要等待 **{waitMins} 分钟**
>
> 系统正在为你生成短视频，完成后可在腾讯音乐人开放平台"我的视频"中查看。

---

### 完整流程示例

用户想"用我的歌做一个短视频"时，推荐的引导流程：

```
1. 查询可推广歌曲 → 用户选择一首歌（获得 songId、duration）
        ↓
2. 查询短视频模板素材 → 用户选择一个模板（获得 templateId、materialIndex、genre）
        ↓
3. 确认音频时间范围 → 默认 0~30秒，用户可自定义
        ↓
4. 提交生成短视频 → 返回预计等待时长
```

但用户也可以：

- 只查询歌曲 → 不生成
- 只查询模板 → 不生成

---

### 翻页处理

用户说"下一页"、"第3页"、"看更多"时：

- 根据上下文判断是歌曲翻页还是模板翻页
- "下一页" → `pageNo` + 1
- "上一页" → `pageNo` - 1（最小为 1）
- "第 X 页" → `pageNo` = X

### 搜索歌曲

用户说"搜索 XXX 歌曲"时，将 `songName` 参数设为用户输入的歌曲名称（模糊匹配）。

### 排序切换

用户说"按播放量排序"、"按发行时间排序"等时：

- "按发行时间排序" → `tab` = `publishTime`
- "按周播放量排序" → `tab` = `weekPlay`
- "按总播放量排序" → `tab` = `totalPlay`

---

### 边界情况处理


| 情况                           | 处理方式                                       |
| ------------------------------ | ---------------------------------------------- |
| 用户未指定页码                 | 默认从第 1 页开始                              |
| 查询结果为空                   | 提示"暂无可推广歌曲"或"暂无可用模板素材"       |
| 页码超出范围                   | 提示"已经是最后一页了"                         |
| 歌曲 canAigcVideo 为 false     | 告知用户该歌曲不能生成短视频，并展示原因       |
| 用户要生成但没选歌或短视频模板 | 引导用户先查询可推广歌曲或短视频模板素材并选择 |
| audioEndTime 超过歌曲时长      | 自动调整为歌曲时长，或提示用户                 |
| 提交失败                       | 根据错误码提示用户，参考 Part 1 错误处理       |

### 补充说明

- 可推广歌曲查询和短视频模板素材查询都是**同步接口**，响应速度快
- 提交生成短视频也是**同步接口**，立即返回预计等待时长，后台异步生成
- 视频预览链接和歌曲音频链接都带签名，有时效性
- 音频截取范围 `audioBeginTime` 和 `audioEndTime` 单位为秒
- 默认音频截取 0~30 秒，用户可根据需要自定义
- 关于各接口的参数约束等详细信息，请参阅各自的 `detailedDescription`
