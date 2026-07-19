# 🎮 网易云游戏自动签到

> 基于 GitHub Actions 的网易云游戏（[cg.163.com](https://cg.163.com)）每日自动签到脚本，每天白嫖游戏时长和云电脑时间！

[![AutoCheckin](https://github.com/zmchibubao/wyycg-autocheckin/actions/workflows/AutoSignin.yml/badge.svg)](../../actions/workflows/AutoSignin.yml)
[![KeepAlive](https://github.com/zmchibubao/wyycg-autocheckin/actions/workflows/KeepAlive.yml/badge.svg)](../../actions/workflows/KeepAlive.yml)

---

## ✨ 功能特点

- ✅ **每日自动签到**：北京时间 10:05 自动触发
- 👥 **多账号支持**：用 `#` 分隔多个 Cookie 即可
- 📱 **多种推送通知**（均可选）：
  - 📢 **ServerChan**（微信推送）
  - 📣 **PushPlus**（微信推送）
  - ✈️ **Telegram Bot**
  - 🍎 **Bark**（iOS 设备）
  - 🔔 **钉钉机器人**
- 🛡️ **安全**：Cookie 存于 GitHub Secrets，不暴露在代码中
- 🔄 **保活**：每月自动提交，防止 Actions 因60天无推送被暂停

---

## 🚀 快速开始

### 第一步：Fork 本仓库

点击右上角 **Fork** 按钮，将本仓库 Fork 到你的账号下。

### 第二步：获取 Cookie

1. 打开浏览器，访问 [cg.163.com](https://cg.163.com) 并**登录**
2. 按 <kbd>F12</kbd> 打开开发者工具 → 切换到 **Network（网络）** 标签页
3. 按 <kbd>Ctrl</kbd>+<kbd>F5</kbd> 强制刷新
4. 在请求列表中找到 `@me` 这个请求
5. 点击该请求 → 右侧查看 **Request Headers（请求标头）**
6. 找到 `Authorization` 字段，**复制冒号后面的全部内容**（含 `Bearer ` 前缀）

   ```
   Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
   ↑ 复制这整段（从 Bearer 开始到末尾）
   ```

> **多账号**：多个 Cookie 之间用 `#` 分隔，例如：`Bearer token1#Bearer token2`

### 第三步：配置 Secrets

1. 进入你 Fork 的仓库 → **Settings → Secrets and variables → Actions**
2. 点击 **New repository secret**，添加以下密钥：

| Secret 名称 | 必填 | 说明 |
|-------------|------|------|
| `COOKIE` | ✅ **必填** | 第二步获取的 Cookie，多账号用 `#` 分隔 |
| `SCKEY` | ⬜ 可选 | ServerChan 推送 Key |
| `PPKEY` | ⬜ 可选 | PushPlus Token |
| `TELEID` | ⬜ 可选 | Telegram 用户 Chat ID |
| `TELETOKEN` | ⬜ 可选 | Telegram Bot Token（与 TELEID 配套使用） |
| `BARKKEY` | ⬜ 可选 | Bark 设备 Key（iOS） |
| `DINGKEY` | ⬜ 可选 | 钉钉机器人 WebHook 完整 URL |

### 第四步：启用 Actions

1. 进入你 Fork 的仓库 → **Actions** 标签页
2. 点击 **"I understand my workflows, go ahead and enable them"**（绿色按钮）
3. 选择左侧 **"网易云游戏每日签到"** → 点击 **"Run workflow"** 手动触发一次测试

---

## 📋 推送通知配置

### ServerChan（微信推送）

访问 [ServerChan Turbo](https://sct.ftqq.com/)，微信扫码登录后获取 **SendKey**，填入 `SCKEY`。

### PushPlus（微信推送）

访问 [PushPlus](https://www.pushplus.plus/)，微信扫码登录后在首页复制 **Token**，填入 `PPKEY`。

### Telegram Bot

1. 向 [@BotFather](https://t.me/BotFather) 发送 `/newbot` 创建机器人，获取 **Bot Token** → 填入 `TELETOKEN`
2. 向 [@userinfobot](https://t.me/userinfobot) 发送任意消息，获取你的 **Chat ID** → 填入 `TELEID`
3. 先向你的 Bot 发送一条 `/start` 消息，否则 Bot 无法主动联系你

### Bark（iOS 推送）

在 App Store 搜索安装 **Bark** 应用，打开后复制设备 Key（URL 中最后一段），填入 `BARKKEY`。

### 钉钉机器人

在钉钉群 → 群设置 → 机器人 → 添加"自定义"机器人，选择"自定义关键词"，关键词填 `签到`，复制 WebHook 完整 URL 填入 `DINGKEY`。

---

## ⏰ 定时说明

默认签到时间为北京时间每天 **10:05**（GitHub Actions 存在约 ±5 分钟的调度延迟，属正常现象）。

如需修改，编辑 `.github/workflows/AutoSignin.yml` 中的 cron 表达式：

```yaml
schedule:
  - cron: '5 2 * * *'   # UTC 时间，对应北京时间 10:05
```

> 注意：GitHub Actions 使用 **UTC 时间**，北京时间需 **减 8 小时**。

---

## ❓ 常见问题

### Q：签到返回 400，附带一串乱码？

**A**：通常是当天已经手动签到过了。等到第二天再运行即可，脚本会正常签到。

### Q：Cookie 怎么知道过期了？

**A**：脚本日志会显示 `Cookie 无效或已过期（401）`，这时候需要重新登录网易云游戏官网，按照教程重新获取 Cookie 并更新 Secret。

### Q：Actions 被暂停了怎么办？

**A**：进入 Actions 页面，手动启用工作流即可。KeepAlive 工作流每月自动提交，可防止此问题。

### Q：多账号如何配置？

**A**：在 `COOKIE` Secret 中，将多个 Cookie 用 `#` 连接，例如：
```
Bearer eyJxxx...#Bearer eyJyyy...
```

---

## ⚠️ 免责声明

使用本脚本造成的封号或任何违反相关法律法规产生的任何责任，由使用者自行承担，开发者不担负任何责任。请勿用于商业用途。

---

## 📄 License

基于 Apache-2.0 协议开源。禁止上传至 CSDN 等内容平台盈利，禁止在任何电商平台贩卖。
