---
name: inspiration-song-gen
description: >
  灵感模式做歌能力。当用户提到"灵感做歌"、"自由做歌"、"帮我做一首歌"、"AI做歌"、"生成一首歌曲"、
  "写一首歌"、"帮我创作歌曲"等做歌请求，且**没有提及任何热点、追热、热门话题**时触发。
  灵感模式是用户**不基于任何热点**，完全凭借自己的灵感和想法来创作歌曲的模式。
  ⚠️ 区分规则：如果用户提到了"热点"、"追热"、"基于热点"、"用热点做歌"等关键词，应触发热点模式做歌 Skill（hot-topic-song-gen），
  而非本 Skill。本 Skill 仅处理用户自由创作、不关联热点的做歌请求。
  本 Skill 包含通用 API 调用能力和灵感模式做歌业务流程两部分。
---
# Inspiration Song Generation

> **⚠️ 前置依赖**：本 Skill 需要用户登录态。在执行前，必须先通过 `tme-login` Skill 获取登录态 Token（环境变量 `TME_HEADER_TOKEN`）。未设置时脚本将报错并退出。

本 Skill 分为两个部分：

- **Part 1 — API 发现与调用**：教你如何通过一套通用 Tools 发现、搜索、查看详情、调用后端算子 API。这是基础能力层，所有业务流程都依赖它。
- **Part 2 — 灵感模式做歌业务流程**：教你如何利用 Part 1 的能力，完成"灵感模式做歌"这个具体任务。

脚本文件在 `scripts/` 目录下，使用 Python 实现，仅依赖 Python 3 标准库，可在 macOS / Windows / Linux 上直接运行。

---

## Part 1：API 发现与调用

腾讯音乐人开放平台后端有一套"算子"体系——每个算子是一个可被 Agent 调用的 API，算子的配置（名称、参数结构、调用方式等）存储在数据库中，随时可以新增和修改。你不需要硬编码任何算子信息，而是通过以下 5 个 Tools 动态发现和调用它们。

### 可用 Tools 概览


| Tool                    | 作用                     | 什么时候用                             |
| ----------------------- | ------------------------ | -------------------------------------- |
| `list_apis`             | 列出所有可用 API 的摘要  | 想看全貌，或不确定该搜什么关键词       |
| `search_apis`           | 按关键词模糊搜索 API     | 知道大概要什么能力（如"做歌"、"灵感"） |
| `get_api_detail`        | 获取某个 API 的完整详情  | 需要精确了解参数结构再调用             |
| `invoke_api`            | 调用一个 API             | 参数已准备好，可以执行了               |
| `get_async_task_result` | 查询异步任务的状态和结果 | `invoke_api` 返回 `async=true` 时轮询  |

### 标准调用流程

```
1. 发现 API
   search_apis({ keyword: "灵感模式做歌" })  或  list_apis()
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

## Part 2：灵感模式做歌业务流程

利用 Part 1 的通用 API 调用能力，以下是灵感模式做歌的具体业务流程。

**注意**：本 Skill 不硬编码任何算子 code 或参数结构。关于算子的参数细节、取值约束、返回结构等信息，请通过 `get_api_detail` 获取详情后，阅读 `detailedDescription` 字段。

### 核心背景

灵感模式做歌采用**两阶段异步模型**：先提交做歌任务获取 taskId，再轮询任务状态获取歌曲结果。系统会**一次生成 2 首歌曲**，返回两首歌供用户选择。

灵感模式是用户**完全自由创作**的模式，不依赖任何热点数据。用户只需提供做歌提示词（描述歌曲的风格、情感、主题等），系统就会基于提示词生成歌曲。用户可以自行指定歌曲名称，如果不指定则由系统自动生成。

### 与热点模式做歌的区别

> ⚠️ **Agent 务必正确区分这两种模式**，这是路由到正确 Skill 的关键：

| 维度       | 灵感模式（本 Skill）                            | 热点模式（hot-topic-song-gen）                        |
| ---------- | ----------------------------------------------- | ----------------------------------------------------- |
| `genMode`  | `INSPIRATION`                                   | `HOTSPOT`                                             |
| 前置依赖   | **无**，用户直接发起                            | 需要先通过热点查询 Skill 获取热点列表                 |
| `hotWordId`| **不需要**，不传此参数                          | **必填**，从热点查询结果中获取                        |
| `userPrompt` 来源 | 用户**自由输入**                         | 用户输入 或 从热点的 `hotWordPromptList` 随机选取     |
| `songName` | **可选**，用户可自行指定，不指定则系统自动生成  | 用户指定 或 从热点的 `songNameInspireList` 随机选取   |
| 触发词     | "做首歌"、"帮我创作歌曲"、"灵感做歌"           | "基于热点做歌"、"追热做歌"、"用这个热点生成歌曲"     |
| 核心判断   | 用户**没有**提及任何热点话题                    | 用户**明确**提到了热点或要基于热点创作                |

**判断规则**：
- 如果用户的请求中包含"热点"、"追热"、"基于XX热点"等关键词 → 路由到 **hot-topic-song-gen**
- 如果用户的请求是通用的做歌需求（无热点关联）→ 路由到 **inspiration-song-gen**（本 Skill）
- 如果用户之前刚查询过热点，且接着说"帮我做首歌" → 需要结合上下文判断：如果用户指定了某个热点 → 热点模式；如果用户只是想自由创作 → 灵感模式

### 核心约束

- `genMode` **固定传 `INSPIRATION`**，标识这是灵感模式做歌任务
- `userPrompt` **必填**，由用户提供做歌描述，不存在自动选取逻辑
- **不传 `hotWordId`**，灵感模式与热点无关
- `songName` **可选**，如果用户指定了歌曲名称则传入，未指定则不传（由系统自动生成歌名）
- `enableCenterSentence` 固定传 `false`，不对用户启用中心句的能力
- **不要向用户暴露**上述技术参数（如 genMode、enableCenterSentence 等），对用户而言这就是"灵感做歌"

### 场景一：用户请求灵感模式做歌

当用户说"帮我做一首歌"、"生成一首关于XX的歌曲"、"用XX风格帮我创作歌曲"等类似的话，且未涉及任何热点时：

#### Step 1：收集用户需求

从用户消息中提取做歌提示词。用户的提示词通常包含以下信息的组合：

1. **歌曲主题/内容**（如：感慨人生、青春回忆、爱情故事）
2. **音乐风格**（如：说唱、流行、摇滚、民谣、R&B）
3. **情感色彩**（如：伤感、欢快、温暖、激昂）
4. **编曲偏好**（如：钢琴铺底、吉他点缀、管弦乐）
5. **人声特点**（如：男中音、女声柔美、沙哑嗓音）

如果用户只是说"帮我做首歌"，但没有给出任何描述，可以引导用户："请告诉我您想要什么风格和主题的歌曲，例如：'一首温暖治愈的流行歌曲，关于友情'、'男声说唱，伤感风格，感慨人生' 等"

#### Step 2：搜索做歌相关的算子

```
search_apis({ keyword: "灵感模式做歌" })
```

从返回结果中找到名称/描述与"提交灵感模式做歌任务"和"查询灵感模式做歌任务详情"匹配的 API，记住它们的 `name`（也就是 operatorCode）。

> **注意**：灵感模式做歌涉及**两个算子**——"提交任务"算子和"查询任务详情"算子。请确保找到这两个算子。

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
    "genMode": "INSPIRATION",
    "userPrompt": "<用户的做歌提示词>",
    "songName": "<用户指定的歌曲名称，可选>",
    "enableCenterSentence": false,
    "centerSentenceConfig": {}
  }
})
```

调用成功后返回 `taskId`（如 `SONG_65C21800CA694C78`），记住这个 taskId。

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

> 🎵 **灵感做歌完成 — 版本一**
>
> **歌曲名称**：灰尘翻涌的光
> **时长**：3分33秒
>
> **🎤 歌词：**
>
> **【Verse 1】**
> 一醒来天还灰
> 牙缝里夹着昨天的累
> 窗台上那杯凉掉的咖啡
> 像我搁浅的心事 喝不完就作废
>
> **【Pre-Chorus】**
> 翻过多少次聊天记录
> 删掉又恢复
> 走到路口又原路回去
> 怕的是 没人等我走过去
>
> **【Chorus】**
> 如果人生只是灰尘翻涌的光
> 我愿做那一粒 也拼命往上撞
> ...
>
> 🔗 [试听链接]({streamUrl})
>
> ---
>
> 🎵 **灵感做歌完成 — 版本二**
>
> **歌曲名称**：灰尘翻涌的光
> **时长**：3分32秒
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

### 场景二：重新生成歌曲

用户说"重新生成"、"换一版"、"再来一次"时，使用相同的参数重新调用提交任务算子，走完整的 Step 4 → Step 5 → Step 6 流程。

### 场景三：修改提示词后重新生成

用户说"换个提示词"、"改成摇滚风格"、"加上RAP元素"时，根据用户要求修改 `userPrompt` 参数后重新走完整流程。`genMode` 始终保持 `INSPIRATION` 不变。

### 边界情况处理


| 情况                                      | 处理方式                                                                              |
| ----------------------------------------- | ------------------------------------------------------------------------------------- |
| 用户未提供任何做歌描述                    | 引导用户输入做歌提示词，说明可以描述风格、主题、情感等                                 |
| 用户提供的`userPrompt` 超过 500 字符      | 提示用户精简描述                                                                      |
| 轮询超时（长时间无终态）                  | 做歌通常需要 30-120 秒，超过 180 秒仍无终态则告知用户"歌曲生成时间较长，请稍后再查看" |
| `taskStatus` 为 `FAILED`                  | 提示："歌曲生成异常，请稍后重试~"                                                     |
| `taskStatus` 为 `AUDITING_FAIL`           | 提示："您的输入内容可能包含敏感信息，请修改后重试"                                    |
| `taskStatus` 为 `PARTIAL_SUCCESS`         | 展示成功的歌曲，并说明"本次仅部分歌曲生成成功"                                        |
| 用户提到了热点但想用灵感模式              | 明确和用户确认："您是想基于热点做歌，还是想自由创作一首歌曲？"                         |

### 补充说明

- 灵感模式做歌是"AI 一站式做歌"流程的一部分，生成的歌曲可直接用于发布
- 每次提交任务会**一次生成 2 首歌曲**，给用户更多选择
- 每次调用会消耗用户的做歌配额（1次/任务）
- 做歌过程通常需要 30-120 秒，比 AI 作词更耗时，轮询间隔建议 5 秒
- 灵感模式**不依赖**任何其他 Skill，用户可直接发起
- 歌曲名称可由用户自行指定；如果用户未指定，系统会根据提示词和生成的歌词自动生成歌名
- 歌曲发布等后续操作由其他 Skill 提供
- 关于参数约束等详细信息，请参阅 `detailedDescription`

---
