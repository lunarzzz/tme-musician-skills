name: tme-login
description: >
腾讯音乐人开放平台登录态获取。这是所有音乐人 Skill 的**前置依赖**——在调用任何音乐人 API 之前，
必须先通过本 Skill 获取登录态 Token。当用户提到"登录音乐人平台"、"获取登录态"、"登录腾讯音乐人"，
或当其他 Skill 检测到未登录（收到 UNAUTHORIZED 错误）时触发。本 Skill 通过浏览器引导用户登录
ypre.tencentmusic.com，从 localStorage 中获取 tmeHeaderToken 作为后续 API 调用的认证凭据。
---------------------------------------------------------------------------------------

# 腾讯音乐人开放平台登录

本 Skill 负责通过浏览器获取用户的登录态 Token，供其他所有音乐人相关 Skill 使用。

> **⚠️ 前置依赖**：所有其他音乐人 Skill（ai-lyric-gen、ai-song-publish、aigc-video-generation 等）在执行 API 调用前，都必须先确保已获取登录态。如果尚未获取，应先执行本 Skill。

---

## 认证方式说明


| 方式   | Header                      | 说明                                       |
| ------ | --------------------------- | ------------------------------------------ |
| 登录态 | `tme-header-token: <TOKEN>` | 通过浏览器登录获取 Token，代表真实用户身份 |

**本 Skill 使用「登录态」方式**，优势：

- 代表用户的真实身份，操作归属到用户本人
- Token 有效期较长，登录一次可持续使用
- 与音乐人 Web 平台的认证体系一致

---

## 登录流程

### 流程图

```
1. 打开浏览器，访问 https://ypre.tencentmusic.com
        ↓
2. 检查登录态
   - 读取 localStorage 中的 tmeHeaderToken
   - 调用 /v2/v2/account/userInfo 验证 Token 是否有效
        ↓
   ┌─── 已登录 ────────────────────────────────┐
   │  提取 tme-header-token                    │
   │  存储到环境变量 TME_HEADER_TOKEN           │
   │  后续 API 请求均携带此 Token               │
   └────────────────────────────────────────────┘
        ↓
   ┌─── 未登录 ────────────────────────────────┐
   │  提示用户：                               │
   │  "检测到您尚未登录腾讯音乐人平台，         │
   │   请在浏览器中完成登录后告诉我"            │
   │  等待用户回复"已登录" / "好了"             │
   │  → 重新检查登录态 → 进入已登录分支         │
   └────────────────────────────────────────────┘
```

### Step 1：打开浏览器并导航

使用终端命令打开浏览器，访问腾讯音乐人平台首页：

```bash
# macOS / Linux
open "https://ypre.tencentmusic.com"

# Windows (PowerShell)
Start-Process "https://ypre.tencentmusic.com"
```

> 推荐使用 `scripts/check_login.py` 脚本，它会自动根据操作系统选择正确的打开方式。

### Step 2：检查登录态

执行 `scripts/check_login.py` 脚本，该脚本会：

1. 通过 AppleScript（macOS）或 PowerShell（Windows）读取浏览器 localStorage 中的 `tmeHeaderToken`
2. 用该 Token 调用 `/v2/v2/account/userInfo` 接口验证有效性

```bash
python3 scripts/check_login.py
```

**如果手动执行**，也可以用 curl 验证 Token：

```bash
python3 scripts/verify_token.py "<tme-header-token-value>"
```

### Step 3：处理登录结果

#### 已登录

如果 Token 有效，脚本会输出 Token 值。将其存储为环境变量：

```bash
export TME_HEADER_TOKEN="<获取到的token值>"
```

后续所有 API 调用脚本会自动读取 `TME_HEADER_TOKEN` 环境变量。

#### 未登录

如果 Token 无效或不存在，提示用户：

> 🔑 检测到您尚未登录腾讯音乐人平台。
>
> 我已为您打开了浏览器，请在 [ypre.tencentmusic.com](https://ypre.tencentmusic.com) 完成登录。
> 登录完成后请告诉我一声，我会自动获取登录态 👋

等待用户确认后，重新执行 Step 2。

---

## 如何在其他 Skill 中使用登录态

### 脚本调用方式

所有音乐人 Skill 的 `scripts/` 下的脚本已支持登录态认证模式

**环境变量**：

`TME_HEADER_TOKEN` — 登录态 Token

### 在 Skill 执行流程中

在执行其他 Skill（如 ai-lyric-gen）之前，Agent 应：

1. 检查环境变量 `TME_HEADER_TOKEN` 是否已设置
2. 如果未设置，先执行 tme-login Skill 获取 Token
3. 获取成功后，再继续执行目标 Skill

---

## 脚本列表

| 功能                                    | 脚本                                    |
| --------------------------------------- | --------------------------------------- |
| 打开浏览器并获取登录态 Token         | `scripts/check_login.py`                |
| 验证指定 Token 是否有效              | `scripts/verify_token.py`               |
| 从浏览器 localStorage 读取 Token | `scripts/get_token_from_browser.py`     |

> 所有脚本仅依赖 Python 3 标准库，支持 macOS、Windows、Linux。macOS 上通过 AppleScript 自动获取 Token，Windows 上通过 PowerShell 读取浏览器 LevelDB 数据获取 Token。

---

## Token 获取的技术细节

### localStorage 中的 Token

腾讯音乐人 Web 平台在用户登录后，会将 Token 存储在 `localStorage` 中，key 为 `tmeHeaderToken`。

### 手动获取 Token（备用方案）

如果自动获取失败，可以引导用户手动操作：

1. 打开 Chrome/Edge/Safari，访问 https://ypre.tencentmusic.com
2. 确认已登录（能看到用户头像/昵称）
3. 打开开发者工具（macOS: `Cmd+Option+I` / Windows: `F12` 或 `Ctrl+Shift+I`）
4. 在 Console 中输入：`localStorage.getItem("tmeHeaderToken")`
5. 复制输出的 Token 值

### Token 有效期

- Token 通常有效期较长（数天到数周）
- 如果 API 返回 `UNAUTHORIZED` 错误，说明 Token 已过期，需要重新登录获取

---

## 错误处理


| 情况                         | 处理方式                                      |
| ---------------------------- | --------------------------------------------- |
| 浏览器无法打开               | 提示用户手动打开浏览器访问 ypre.tencentmusic.com |
| 无法读取 localStorage        | 提供手动获取 Token 的方法（开发者工具）       |
| Token 验证失败               | 提示用户重新登录                              |
| 用户多次登录失败             | 建议清除浏览器缓存后重试，或检查网络连接      |
| 其他 Skill 收到 UNAUTHORIZED | 自动触发本 Skill 重新获取 Token               |
