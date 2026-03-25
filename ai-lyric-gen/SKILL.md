---
name: ai-lyric-gen
description: >
  AI智能作词能力。当用户提到"AI作词"、"帮我写歌词"、"生成歌词"、"AI写词"、"自动作词"、
  "智能写歌词"、"帮我作词"等歌词生成相关请求时触发。即使用户只是随口说"帮我写一首关于XX的歌词"
  或"我想要一首XX风格的歌词"，也应触发本 Skill。本 Skill 包含通用 API 调用能力和 AI 作词业务流程两部分。
---
# AI Lyric Generation

> **⚠️ 前置依赖**：本 Skill 需要用户登录态。在执行前，必须先通过 `tme-login` Skill 获取登录态 Token（环境变量 `TME_HEADER_TOKEN`）。未设置时脚本将报错并退出。

本 Skill 分为两个部分：

- **Part 1 — API 发现与调用**：教你如何通过一套通用 Tools 发现、搜索、查看详情、调用后端算子 API。这是基础能力层，所有业务流程都依赖它。
- **Part 2 — AI 作词业务流程**：教你如何利用 Part 1 的能力，完成"AI 智能作词"这个具体任务。

脚本文件在 `scripts/` 目录下，使用 Python 实现，仅依赖 Python 3 标准库，可在 macOS / Windows / Linux 上直接运行。

---

## Part 1：API 发现与调用

腾讯音乐人开放平台后端有一套"算子"体系——每个算子是一个可被 Agent 调用的 API，算子的配置（名称、参数结构、调用方式等）存储在数据库中，随时可以新增和修改。你不需要硬编码任何算子信息，而是通过以下 5 个 Tools 动态发现和调用它们。

### 可用 Tools 概览


| Tool                    | 作用                     | 什么时候用                             |
| ----------------------- | ------------------------ | -------------------------------------- |
| `list_apis`             | 列出所有可用 API 的摘要  | 想看全貌，或不确定该搜什么关键词       |
| `search_apis`           | 按关键词模糊搜索 API     | 知道大概要什么能力（如"作词"、"歌词"） |
| `get_api_detail`        | 获取某个 API 的完整详情  | 需要精确了解参数结构再调用             |
| `invoke_api`            | 调用一个 API             | 参数已准备好，可以执行了               |
| `get_async_task_result` | 查询异步任务的状态和结果 | `invoke_api` 返回 `async=true` 时轮询  |

### 标准调用流程

```
1. 发现 API
   search_apis({ keyword: "作词" })  或  list_apis()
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

## Part 2：AI 作词业务流程

利用 Part 1 的通用 API 调用能力，以下是 AI 智能作词的具体业务流程。

**注意**：本 Skill 不硬编码任何算子 code 或参数结构。关于算子的参数细节、取值约束、返回结构等信息，请通过 `get_api_detail` 获取详情后，阅读 `detailedDescription` 字段。

### 核心背景

AI 作词采用**两阶段异步模型**：先提交任务获取 taskId，再轮询任务状态获取歌词结果。系统会**同时调用两个模型**生成歌词，返回两份歌词供用户选择。

### 核心约束

- `genMode` **固定传 `AI_LYRIC`**，标识这是 AI 作词任务
- `lyricMode` **固定传 `AI_GEN`**，标识使用 AI 生成歌词
- **不要向用户暴露**上述技术参数，对用户而言这就是"AI 作词"
- `userPrompt` 和 `lyricStyle` 由用户提供

### 场景一：用户请求 AI 作词

当用户说"帮我写一首歌词"、"AI帮我作词"、"生成一首关于XX的歌词"等类似的话时：

#### Step 1：收集用户需求

向用户确认以下信息（如果用户消息中已包含则直接提取）：

1. **作词指令**（必填）：用户想要什么主题/情感/内容的歌词
2. **歌词风格**（必填）：如流行、古风、民谣、摇滚等

如果用户只说了主题没说风格，主动询问："请问您希望歌词是什么风格的呢？比如流行、古风、民谣、摇滚、R&B、说唱、电子等"

#### Step 2：搜索作词相关的算子

```
search_apis({ keyword: "作词" })
```

从返回结果中找到名称/描述与"AI 作词"或"歌词生成"匹配的 API，记住它的 `name`（也就是 operatorCode）。

> **注意**：AI 作词涉及**两个算子**——"提交任务"算子和"查询任务结果"算子。请确保找到这两个算子。

#### Step 3：获取算子详情（强烈建议）

**首次调用前，务必先获取详情**：

```
get_api_detail({ name: "<提交任务的 operatorCode>" })
get_api_detail({ name: "<查询结果的 operatorCode>" })
```

返回结果中的 `detailedDescription` 字段包含该算子的**完整使用指南**（Markdown 格式），涵盖参数详解、取值约束、返回结构、调用注意事项和常见错误处理。**请先仔细阅读后再组装参数调用**。

#### Step 4：提交作词任务

根据 `detailedDescription` 和 `inputSchema` 构造参数并调用**提交任务算子**：

```
invoke_api({
  name: "<提交任务 operatorCode>",
  arguments: {
    "genMode": "AI_LYRIC",
    "lyricMode": "AI_GEN",
    "userPrompt": "<用户的作词指令>",
    "lyricStyle": "<用户指定的歌词风格>"
  }
})
```

调用成功后返回 `taskId`（如 `SONG_24EDE286349845CD`），记住这个 taskId。

> 具体字段以 `get_api_detail` 返回的 inputSchema 和 `detailedDescription` 为准，上面仅为典型示例。

#### Step 5：轮询任务结果

使用 `taskId` 调用**查询任务结果算子**，轮询直到任务完成：

```
invoke_api({
  name: "<查询结果 operatorCode>",
  arguments: {
    "taskId": "<Step 4 返回的 taskId>"
  }
})
```

检查返回结果中的 `taskStatus`：


| taskStatus      | 含义     | 下一步操作                         |
| --------------- | -------- | ---------------------------------- |
| `PENDING`       | 待处理   | 等待 2-3 秒后继续轮询              |
| `GENERATING`    | 生成中   | 等待 2-3 秒后继续轮询              |
| `SUCCESS`       | 成功     | 提取歌词结果，进入 Step 6 展示     |
| `FAILED`        | 失败     | 读取`failReason`，告知用户         |
| `AUDITING_FAIL` | 审核失败 | 告知用户输入可能含敏感内容，请修改 |

#### Step 6：格式化展示歌词结果

当 `taskStatus` 为 `SUCCESS` 时，返回数据中包含**两份歌词**（两个模型各生成一份），字段均为 JSON 字符串，需解析后展示。

**展示格式示例**：

> 🎵 **AI 生成歌词 — 版本一**
>
> **【Verse】**
> 备忘录里还存着你的生日
> 天气预报却不再关心你城市
> 我练习过一万次偶遇的台词
> 最后都变成喉咙里的刺
>
> **【Pre-Chorus】**
> 原来念念不忘没有回响
> 原来真诚也不是必杀技
>
> **【Chorus】**
> 我为不合时宜的出现道歉
> 为不知深浅的喜欢说抱歉
> 那些不顾一切的纠缠
> 像大雨困在错误的季节
> 以前多有打扰啦
> 以后不会了
>
> ---
>
> 🎵 **AI 生成歌词 — 版本二**
>
> **【Verse】**
> 我带着一身笨拙的勇气
> 闯进你不设防领地
> ...
>
> 💡 **你可以：**
>
> - 输入「重新生成」换一版歌词
> - 输入「修改风格为XX」更换歌词风格后重新生成
> - 将此歌词用于做歌流程

### 场景二：重新生成歌词

用户说"重新生成"、"换一版"、"再来一次"时，使用相同的参数重新调用提交任务算子，走完整的 Step 4 → Step 5 → Step 6 流程。

### 场景三：修改参数后重新生成

用户说"改成古风风格"、"换个主题，写关于XX的"时，根据用户要求修改对应参数后重新走完整流程：

- 如果修改风格：更新 `lyricStyle` 参数
- 如果修改主题：更新 `userPrompt` 参数
- `genMode` 和 `lyricMode` 始终保持不变

### 边界情况处理


| 情况                          | 处理方式                                                              |
| ----------------------------- | --------------------------------------------------------------------- |
| 用户未提供作词指令            | 提示："请告诉我您想要什么主题的歌词，例如'青春回忆'、'夏日恋曲'等"    |
| 用户未提供歌词风格            | 提示："请选择歌词风格，如：流行、古风、民谣、摇滚、R&B、说唱、电子等" |
| 参数校验不通过（超长等）      | 根据`detailedDescription` 中的约束提示用户修正                        |
| 轮询超时（长时间无终态）      | 告知用户："歌词生成时间较长，请稍后再试"                              |
| `taskStatus` 为 FAILED        | 提示："歌词生成异常，请稍后重试~"                                     |
| `taskStatus` 为 AUDITING_FAIL | 提示："您的输入内容可能包含敏感信息，请修改后重试"                    |
| 返回歌词 JSON 解析失败        | 提示："歌词生成异常，请稍后重试~"                                     |

### 补充说明

- AI 作词是"高级模式做歌"流程的一部分，生成的歌词可直接用于后续歌曲生成
- 每次提交任务会**同时生成两份歌词**（两个模型各一份），给用户更多选择
- 每次调用会消耗用户的作词配额（2次/任务）
- 本 Skill 仅提供 AI 作词能力，做歌、发行等能力由其他 Skill 提供
- 关于歌词段落类型、参数约束等详细信息，请参阅 `detailedDescription`

---
