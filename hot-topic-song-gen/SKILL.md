---
name: hot-topic-song-gen
description: >
  热点模式做歌综合能力。当用户提到"基于热点做歌"、"追热做歌"、"用这个热点生成歌曲"、"帮我根据热点写首歌"、
  "热点模式做歌"、"查看热点"、"今日热点"、"有什么热点"、"热门话题"、"热点推荐"、"最近有什么火的"、
  "帮我看看有什么可以追的热点"等热点相关的查询或做歌请求时触发。
  本 Skill 整合了两大子场景：
  ① **热点信息查询**——查看今日热点话题列表；
  ② **热点模式做歌**——基于某个热点生成歌曲。
  用户可以只执行热点查询（如只浏览热点），不一定要走到做歌步骤。
  ⚠️ 区分规则：本 Skill 仅处理**明确关联热点**的查询或做歌请求。如果用户只是泛泛地说"帮我做首歌"、"生成一首歌曲"
  而没有提及任何热点，应触发灵感模式做歌 Skill（inspiration-song-gen），而非本 Skill。
  本 Skill 包含通用 API 调用能力和热点模式做歌业务流程两部分。
---
# Hot Topic Song Generation

> **⚠️ 前置依赖**：本 Skill 需要用户登录态。在执行前，必须先通过 `tme-login` Skill 获取登录态 Token（环境变量 `TME_HEADER_TOKEN`）。未设置时脚本将报错并退出。

本 Skill 分为两个部分：

- **Part 1 — API 发现与调用**：教你如何通过一套通用 Tools 发现、搜索、查看详情、调用后端算子 API。这是基础能力层，所有业务流程都依赖它。
- **Part 2 — 热点模式做歌业务流程**：教你如何利用 Part 1 的能力，完成"热点信息查询"和"热点模式做歌"这两个子场景。

脚本文件在 `scripts/` 目录下，使用 Python 实现，仅依赖 Python 3 标准库，可在 macOS / Windows / Linux 上直接运行。

---

## Part 1：API 发现与调用

腾讯音乐人开放平台后端有一套"算子"体系——每个算子是一个可被 Agent 调用的 API，算子的配置（名称、参数结构、调用方式等）存储在数据库中，随时可以新增和修改。你不需要硬编码任何算子信息，而是通过以下 5 个 Tools 动态发现和调用它们。

### 可用 Tools 概览


| Tool                    | 作用                     | 什么时候用                             |
| ----------------------- | ------------------------ | -------------------------------------- |
| `list_apis`             | 列出所有可用 API 的摘要  | 想看全貌，或不确定该搜什么关键词       |
| `search_apis`           | 按关键词模糊搜索 API     | 知道大概要什么能力（如"做歌"、"热点"） |
| `get_api_detail`        | 获取某个 API 的完整详情  | 需要精确了解参数结构再调用             |
| `invoke_api`            | 调用一个 API             | 参数已准备好，可以执行了               |
| `get_async_task_result` | 查询异步任务的状态和结果 | `invoke_api` 返回 `async=true` 时轮询  |

### 标准调用流程

```
1. 发现 API
   search_apis({ keyword: "热点模式做歌" })  或  list_apis()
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

## Part 2：热点模式做歌业务流程

利用 Part 1 的通用 API 调用能力，以下是热点信息查询和热点模式做歌的具体业务流程。

**注意**：本 Skill 不硬编码任何算子 code 或参数结构。关于算子的参数细节、取值约束、返回结构等信息，请通过 `get_api_detail` 获取详情后，阅读 `detailedDescription` 字段。

### 核心背景

热点模式做歌是音乐人的核心创作功能之一，完整流程包含两个步骤：

1. **查询热点信息** — 浏览今日热点话题列表，获取热搜词、概述、歌名灵感和做歌提示词
2. **热点模式做歌** — 基于某个热点提交做歌任务，生成歌曲

用户可以只执行热点查询（如只浏览热点），不强制必须走到做歌步骤。

做歌采用**两阶段异步模型**：先提交做歌任务获取 taskId，再轮询任务状态获取歌曲结果。系统会**一次生成 2 首歌曲**，返回两首歌供用户选择。

热点查询结果中的关键字段会作为做歌流程的输入：

- `id`：热点主键 ID，作为 `hotWordId` 传入
- `hotWordPromptList`：做歌提示词列表，可作为 `userPrompt` 的候选
- `songNameInspireList`：歌名灵感列表，可作为 `songName` 的候选

---

### 场景一：查询热点信息

当用户说"查看今日热点"、"有什么热点"、"今天有什么热门话题"、"最近有什么火的"、"帮我看看有什么可以追的热点"等类似的话时：

#### 核心约束

- `pageNo` **可选**，页码，从 1 开始，默认 1
- `pageSize` **可选**，每页数量，默认 10，最大 10，建议传 8
- `skipIncompletePages` **可选**，建议传 `true`——当数据不满一页时自动回退到第一页，避免展示空页
- 本接口为**同步接口**，调用后直接返回结果，无需轮询
- **不要向用户暴露**技术参数名称，对用户使用自然语言描述

#### Step 1：搜索热点相关的算子

```
search_apis({ keyword: "热点" })
```

从返回结果中找到名称/描述与"获取热点"匹配的 API，记住它的 `name`（也就是 operatorCode）。

#### Step 2：获取算子详情（强烈建议）

**首次调用前，务必先获取详情**：

```
get_api_detail({ name: "<上一步找到的 operatorCode>" })
```

返回结果中的 `detailedDescription` 字段包含该算子的**完整使用指南**（Markdown 格式），涵盖参数详解、取值约束、返回结构、调用注意事项和常见错误处理。**请先仔细阅读后再组装参数调用**。

#### Step 3：调用热点查询算子

根据 `detailedDescription` 和 `inputSchema` 构造参数并调用：

```
invoke_api({
  name: "<operatorCode>",
  arguments: {
    "pageSize": 8,
    "pageNo": 1,
    "skipIncompletePages": true
  }
})
```

> 具体字段以 `get_api_detail` 返回的 inputSchema 和 `detailedDescription` 为准，上面仅为典型示例。

#### Step 4：格式化展示热点列表

从返回结果中提取热点信息。返回的每条热点包含以下字段：

- `id`：主键
- `hotWord`：热搜词/热点标题
- `summary`：热点概述
- `outerTag`：宣推标签
- `songNameInspireList`：歌名灵感列表（`List<String>`）
- `hotWordPromptList`：热词提示词列表（`List<String>`）

**展示格式示例**：

> 🔥 **今日热点**
>
> **1. {hotWord}**
> 摘要：{summary}
> 🏷️ {outerTag}
> 🎵 歌名灵感：{songNameInspireList 逐个列出，用顿号分隔}
>
> **2. {hotWord}**
> 摘要：{summary}
> 🏷️ {outerTag}
> 🎵 歌名灵感：{songNameInspireList 逐个列出，用顿号分隔}
>
> ...（展示全部返回的热点）
>
> 📊 共 {totalCount} 个热点，当前展示第 {pageNo} 页
>
> 💡 **你可以：**
>
> - 输入「查看更多热点」查看下一页
> - 输入「第X个热点详情」查看完整信息
> - 选择某个热点开始追热做歌

#### 热点字段说明


| 字段名                | 类型           | 说明                                     |
| --------------------- | -------------- | ---------------------------------------- |
| `id`                  | number         | 热点主键 ID（做歌时需要此 ID）           |
| `hotWord`             | string         | 热搜词/热点标题                          |
| `summary`             | string         | 热点概述，简要描述该热点话题的内容       |
| `outerTag`            | string         | 宣推标签，用于标识该热点的宣推标签       |
| `songNameInspireList` | List\<string\> | 歌名灵感列表，多个推荐歌名组成的数组     |
| `hotWordPromptList`   | List\<string\> | 热词提示词列表，多个做歌提示词组成的数组 |

#### 查看更多热点（翻页）

用户说"查看更多热点"、"下一页"时，将 `pageNo` 加 1 后重新调用，展示格式同上。

#### 查看某个热点的详细信息

用户说"第X个热点详情"时，从之前获取的列表中找到对应的热点，展示完整信息：

> 🔥 **热点详情：{hotWord}**
>
> 📝 **摘要**
> {summary}
>
> 🎵 **歌名灵感**
> {songNameInspireList 逐条展示，每条一行}
>
> 🎤 **做歌提示词**
> {hotWordPromptList 逐条展示，每条一行}
>
> 🏷️ **标签**
>
> - 宣推标签：{outerTag}

#### 热点查询边界情况


| 情况                                                  | 处理方式                                 |
| ----------------------------------------------------- | ---------------------------------------- |
| 返回数据列表为空                                      | 提示："今日暂无热点，请稍后再来查看~"    |
| 部分热点缺少非必填字段                                | 展示时跳过空字段，不展示空白行           |
| 热点列表已到最后一页                                  | 提示："已经是最后一页了，没有更多热点了" |
| `songNameInspireList` 或 `hotWordPromptList` 为空列表 | 跳过该字段展示                           |

#### 热点数据补充说明

- 热点词条由运营团队**每日人工筛选**发布
- 若当天无更新，接口返回最近更新日的热点
- 当 `skipIncompletePages` 为 `true` 时，如果请求的页码超出范围或数据不满一页，接口会自动回退到第一页返回数据

---

### 场景二：用户请求基于某个热点做歌

当用户说"基于第X个热点帮我做首歌"、"用XX热点生成歌曲"、"追这个热点做歌"等类似的话时：

#### 做歌核心约束

### 核心约束

- `genMode` **固定传 `HOTSPOT`**，标识这是热点模式做歌任务
- `hotWordId` **必填**，必须从热点查询结果中获取对应热点的 `id`
- `userPrompt` **必填**，如果用户没有提供自定义 prompt，则从该热点的 `hotWordPromptList` 中**随机挑选一个**作为 prompt
- `songName` **可选**，如果用户没有指定歌曲名称，则从该热点的 `songNameInspireList` 中**随机挑选一个**作为歌名
- `enableCenterSentence` 固定传 `false`，不对用户启用中心句的能力
- **不要向用户暴露**上述技术参数（如 genMode、enableCenterSentence 等），对用户而言这就是"基于热点做歌"

#### Step 1：确认热点信息和做歌参数

从上下文中获取用户选择的热点信息（需要来自之前的热点查询结果，即场景一），需要提取：

1. **热点 ID**（必填）：对应热点的 `id` 字段，作为 `hotWordId`
2. **做歌提示词**（必填）：
   - 如果用户**提供了自定义 prompt**（如"用温暖治愈的风格"），直接使用用户的 prompt
   - 如果用户**没有提供 prompt**，从该热点的 `hotWordPromptList` 中**随机挑选一个**
3. **歌曲名称**（可选）：
   - 如果用户**指定了歌曲名称**，直接使用
   - 如果用户**没有指定**，从该热点的 `songNameInspireList` 中**随机挑选一个**

如果上下文中没有热点信息（用户直接请求做歌但没有先查过热点），引导用户先执行场景一查询热点列表。

#### Step 2：搜索做歌相关的算子

```
search_apis({ keyword: "热点模式做歌" })
```

从返回结果中找到名称/描述与"提交热点模式做歌任务"和"查询热点模式做歌任务详情"匹配的 API，记住它们的 `name`（也就是 operatorCode）。

> **注意**：热点模式做歌涉及**两个算子**——"提交任务"算子和"查询任务详情"算子。请确保找到这两个算子。

#### Step 3：获取算子详情（强烈建议）

**首次调用前，务必先获取详情**：

```
get_api_detail({ name: "<提交任务的 operatorCode>" })
get_api_detail({ name: "<查询任务详情的 operatorCode>" })
```

返回结果中的 `detailedDescription` 字段包含该算子的**完整使用指南**（Markdown 格式），涵盖参数详解、取值约束、返回结构、调用注意事项和常见错误处理。**请先仔细阅读后再组装参数调用**。

#### Step 4：提交做歌任务

根据 `detailedDescription` 和 `inputSchema` 构造参数并调用**提交任务算子**：

```
invoke_api({
  name: "<提交任务 operatorCode>",
  arguments: {
    "genMode": "HOTSPOT",
    "hotWordId": <热点ID>,
    "userPrompt": "<用户的 prompt 或从 hotWordPromptList 随机选取>",
    "songName": "<用户指定的歌名 或从 songNameInspireList 随机选取>",
    "enableCenterSentence": false,
    "centerSentenceConfig": {}
  }
})
```

调用成功后返回 `taskId`（如 `SONG_5F365A1B63694C63`），记住这个 taskId。

> 具体字段以 `get_api_detail` 返回的 inputSchema 和 `detailedDescription` 为准，上面仅为典型示例。

#### Step 5：轮询任务详情

使用 `taskId` 调用**查询任务详情算子**，轮询直到任务完成：

```
invoke_api({
  name: "<查询任务详情 operatorCode>",
  arguments: {
    "taskId": "<Step 4 返回的 taskId>"
  }
})
```

检查返回结果中的 `taskStatus`：


| taskStatus        | 含义     | 下一步操作                           |
| ----------------- | -------- | ------------------------------------ |
| `PENDING`         | 待处理   | 等待 3-5 秒后继续轮询                |
| `GENERATING`      | 生成中   | 等待 3-5 秒后继续轮询                |
| `AUDITING`        | 审核中   | 等待 3-5 秒后继续轮询                |
| `SUCCESS`         | 全部成功 | 提取歌曲结果，进入 Step 6 展示       |
| `PARTIAL_SUCCESS` | 部分成功 | 提取成功的歌曲结果，进入 Step 6 展示 |
| `FAILED`          | 失败     | 读取`failReason`，告知用户           |
| `AUDITING_FAIL`   | 审核失败 | 告知用户输入可能含敏感内容，请修改   |

#### Step 6：格式化展示歌曲结果

当 `taskStatus` 为 `SUCCESS` 或 `PARTIAL_SUCCESS` 时，返回数据中包含 `songs` 数组（最多 2 首歌），每首歌包含完整的歌曲信息。

**展示格式示例**：

> 🎵 **热点做歌完成 — 版本一**
>
> **歌曲名称**：守在你身边
> **时长**：3分36秒
> 🏷️ 宣推标签：哥哥看见受伤的妹妹心疼大哭
>
> **🎤 歌词：**
>
> **【Verse 1】**
> 那天你说
> "哥 我又梦见"
> 梦里自己
> 跌进黑暗里面
>
> **【Chorus】**
> 就让我守在你身边
> 像小时候挡在你前面
> ...
>
> 🔗 [试听链接]({streamUrl})
>
> ---
>
> 🎵 **热点做歌完成 — 版本二**
>
> **歌曲名称**：守在你身边
> **时长**：3分19秒
> 🏷️ 宣推标签：哥哥看见受伤的妹妹心疼大哭
>
> **🎤 歌词：**
> ...
>
> 🔗 [试听链接]({streamUrl})
>
> 💡 **你可以：**
>
> - 输入「重新生成」换一版歌曲
> - 输入「换个提示词重新做歌」更换做歌 prompt 后重新生成
> - 选择满意的歌曲进行发布

### 场景三：重新生成歌曲

用户说"重新生成"、"换一版"、"再来一次"时，使用相同的参数重新调用提交任务算子，走完整的 Step 4 → Step 5 → Step 6 流程。

### 场景四：修改参数后重新生成

用户说"换个提示词"、"用另一个 prompt"、"换个歌名"时，根据用户要求修改对应参数后重新走完整流程：

- 如果修改提示词：更新 `userPrompt` 参数
- 如果修改歌名：更新 `songName` 参数
- 如果换一个热点：更新 `hotWordId` 和对应的 `userPrompt`、`songName`
- `genMode` 始终保持 `HOTSPOT` 不变

### 边界情况处理


| 情况                                 | 处理方式                                                                              |
| ------------------------------------ | ------------------------------------------------------------------------------------- |
| 用户未先查询热点，直接要求热点做歌   | 自动先执行场景一查询热点列表，展示后引导用户选择                                      |
| 热点的`hotWordPromptList` 为空       | 提示用户自行输入做歌提示词                                                            |
| 热点的`songNameInspireList` 为空     | 不传`songName` 参数，由系统自动生成歌名                                               |
| 用户提供的`userPrompt` 超过 500 字符 | 提示用户精简描述                                                                      |
| 用户提供的`songName` 超过 50 字符    | 提示用户缩短歌名                                                                      |
| 轮询超时（长时间无终态）             | 做歌通常需要 30-120 秒，超过 180 秒仍无终态则告知用户"歌曲生成时间较长，请稍后再查看" |
| `taskStatus` 为 `FAILED`             | 提示："歌曲生成异常，请稍后重试~"                                                     |
| `taskStatus` 为 `AUDITING_FAIL`      | 提示："您的输入内容可能包含敏感信息，请修改后重试"                                    |
| `taskStatus` 为 `PARTIAL_SUCCESS`    | 展示成功的歌曲，并说明"本次仅部分歌曲生成成功"                                        |

### 关于 userPrompt 和 songName 的自动选取规则

当需要从列表中自动选取时，请遵循以下规则：

1. **`userPrompt` 自动选取**：从热点的 `hotWordPromptList` 中**随机选取一个**。选取后告知用户使用了哪个 prompt
2. **`songName` 自动选取**：从热点的 `songNameInspireList` 中**随机选取一个**。选取后告知用户使用了哪个歌名
3. 如果列表为空，`userPrompt` 需要提示用户手动输入（因为是必填项），`songName` 可以不传（系统会自动生成）

### 补充说明

- 热点模式做歌是"AI 一站式做歌"流程的一部分，生成的歌曲可直接用于发布
- 每次提交任务会**一次生成 2 首歌曲**，给用户更多选择
- 每次调用会消耗用户的做歌配额（1次/任务）
- 做歌过程通常需要 30-120 秒，比 AI 作词更耗时，轮询间隔建议 5 秒
- 歌曲发布等后续操作由其他 Skill 提供
- 关于参数约束等详细信息，请参阅 `detailedDescription`

---

### 完整流程示例

用户想"追热做歌"时，推荐的引导流程：

```
1. 查询热点信息 → 用户浏览热点列表，选择一个感兴趣的热点（获得 id、hotWordPromptList、songNameInspireList）
        ↓
2. 确认做歌参数 → 自动或手动选取 userPrompt 和 songName
        ↓
3. 提交做歌任务 → 获取 taskId
        ↓
4. 轮询任务结果 → 获取生成的 2 首歌曲
```

但用户也可以只执行热点查询，不做歌：

- 只查询热点 → 浏览热点信息 → 不做歌
- 查看热点详情 → 了解做歌提示词和歌名灵感 → 不做歌

---
