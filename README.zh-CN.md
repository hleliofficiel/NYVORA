<p align="center">
  <img src="assets/banner.png" alt="NYVORA Agent" width="100%">
</p>

# NYVORA Agent ☤

<p align="center">
  <a href="apps/docs/content/en/index.mdx"><img src="https://img.shields.io/badge/Docs-local-FFD700?style=for-the-badge" alt="Documentation"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-green?style=for-the-badge" alt="License: Apache-2.0"></a>
  <a href="README.md"><img src="https://img.shields.io/badge/Lang-English-lightgrey?style=for-the-badge" alt="English"></a>
  <a href="README.ur-pk.md"><img src="https://img.shields.io/badge/Lang-اردو-green?style=for-the-badge" alt="اردو"></a>
</p>

**由 NYVORA 构建的自进化 AI 代理。** 它是唯一内置学习闭环的智能代理——从经验中创建技能，在使用中改进技能，主动持久化知识，搜索过往对话，并在跨会话中逐步构建对你的深度理解。可以在 $5 的 VPS 上运行，也可以在 GPU 集群上运行，或者使用几乎零成本的 Serverless 基础设施。它不绑定你的笔记本——你可以在 Telegram 上与它对话，而它在云端 VM 上工作。

支持任意模型—— 、[OpenRouter](https://openrouter.ai)（200+ 模型）、[NVIDIA NIM](https://build.nvidia.com)（Nemotron）、[小米 MiMo](https://platform.xiaomimimo.com)、[z.ai/GLM](https://z.ai)、[Kimi/Moonshot](https://platform.moonshot.ai)、[MiniMax](https://www.minimax.io)、[Hugging Face](https://huggingface.co)、OpenAI，或自定义端点。使用 `nyvora model` 即可切换——无需改代码，无锁定。

<table>
<tr><td><b>真正的终端界面</b></td><td>完整的 TUI，支持多行编辑、斜杠命令自动补全、对话历史、中断重定向和流式工具输出。</td></tr>
<tr><td><b>随你所在</b></td><td>Telegram、Discord、Slack、WhatsApp、Signal 和 CLI——全部从单个网关进程运行。语音备忘录转写、跨平台对话连续性。</td></tr>
<tr><td><b>闭环学习</b></td><td>代理管理记忆并定期自我提醒。复杂任务后自动创建技能。技能在使用中自我改进。FTS5 会话搜索配合 LLM 摘要实现跨会话回溯。<a href="https://github.com/plastic-labs/honcho">Honcho</a> 辩证式用户建模。兼容 <a href="https://agentskills.io">agentskills.io</a> 开放标准。</td></tr>
<tr><td><b>定时自动化</b></td><td>内置 cron 调度器，支持向任何平台投递。日报、夜间备份、周审计——全部用自然语言描述，无人值守运行。</td></tr>
<tr><td><b>委派与并行</b></td><td>生成隔离子代理处理并行工作流。编写 Python 脚本通过 RPC 调用工具，将多步管道压缩为零上下文开销的轮次。</td></tr>
<tr><td><b>随处运行</b></td><td>六种终端后端——本地、Docker、SSH、Daytona、Singularity 和 Modal。Daytona 和 Modal 提供 Serverless 持久化——代理环境空闲时休眠、按需唤醒，空闲期间几乎零成本。$5 VPS 或 GPU 集群都能跑。</td></tr>
<tr><td><b>研究就绪</b></td><td>批量轨迹生成、轨迹压缩——用于训练下一代工具调用模型。</td></tr>
</table>

---

## 从本地源码开始

在项目本地副本中运行：

```bash
source ./activate
nyvora --help
```

在 PowerShell 中运行 `./activate.ps1`，然后运行 `nyvora --help`。

## 快速入门

```bash
nyvora              # 交互式 CLI — 开始对话
nyvora model        # 选择 LLM 提供商和模型
nyvora tools        # 配置启用的工具
nyvora config set   # 设置单个配置项
nyvora gateway      # 启动消息网关（Telegram、Discord 等）
nyvora setup        # 运行完整设置向导（一次性配置所有内容）
nyvora claw migrate # 从 OpenClaw 迁移（如果来自 OpenClaw）
nyvora update       # 更新到最新版本
nyvora doctor       # 诊断问题
```

📖 **[完整文档 →](apps/docs/content/en/index.mdx)**

---

## 模型服务商

NYVORA 支持用户配置的模型服务商和 endpoint。请仅在本地设置中配置你选择的服务；托管账户服务默认不启用。

---

## CLI 与消息平台 快速对照

NYVORA 有两种入口：用 `nyvora` 启动终端 UI，或运行网关从 Telegram、Discord、Slack、WhatsApp、Signal 或 Email 与之对话。进入对话后，许多斜杠命令在两种界面中通用。

| 操作 | CLI | 消息平台 |
|------|-----|----------|
| 开始对话 | `nyvora` | 运行 `nyvora gateway setup` + `nyvora gateway start`，然后给机器人发消息 |
| 开始新对话 | `/new` 或 `/reset` | `/new` 或 `/reset` |
| 更换模型 | `/model [provider:model]` | `/model [provider:model]` |
| 设置人格 | `/personality [name]` | `/personality [name]` |
| 重试或撤销上一轮 | `/retry`、`/undo` | `/retry`、`/undo` |
| 压缩上下文 / 查看用量 | `/compress`、`/usage`、`/insights [--days N]` | `/compress`、`/usage`、`/insights [days]` |
| 浏览技能 | `/skills` 或 `/<skill-name>` | `/skills` 或 `/<skill-name>` |
| 中断当前工作 | `Ctrl+C` 或发送新消息 | `/stop` 或发送新消息 |
| 平台特定状态 | `/platforms` | `/status`、`/sethome` |

完整命令列表请参阅 [CLI 指南](apps/docs/content/en/user-guide/cli.mdx) 和 [消息网关指南](apps/docs/content/en/user-guide/messaging/index.md)。

---

## 文档

所有文档位于 **[docs](apps/docs/content/en/index.mdx)**：

| 章节 | 内容 |
|------|------|
| [快速开始](apps/docs/content/en/getting-started/quickstart.mdx) | 安装 → 设置 → 2 分钟内开始首次对话 |
| [CLI 使用](apps/docs/content/en/user-guide/cli.mdx) | 命令、快捷键、人格、会话 |
| [配置](apps/docs/content/en/user-guide/configuration.mdx) | 配置文件、提供商、模型、所有选项 |
| [消息网关](apps/docs/content/en/user-guide/messaging/index.md) | Telegram、Discord、Slack、WhatsApp、Signal、Home Assistant |
| [安全](apps/docs/content/en/user-guide/security.md) | 命令审批、DM 配对、容器隔离 |
| [工具与工具集](apps/docs/content/en/user-guide/features/tools.md) | 40+ 工具、工具集系统、终端后端 |
| [技能系统](apps/docs/content/en/user-guide/features/skills.md) | 过程记忆、技能中心、创建技能 |
| [记忆](apps/docs/content/en/user-guide/features/memory.md) | 持久记忆、用户画像、最佳实践 |
| [MCP 集成](apps/docs/content/en/user-guide/features/mcp.md) | 连接任意 MCP 服务器扩展能力 |
| [定时调度](apps/docs/content/en/user-guide/features/cron.md) | 定时任务与平台投递 |
| [上下文文件](apps/docs/content/en/user-guide/features/context-files.md) | 影响每次对话的项目上下文 |
| [架构](apps/docs/content/en/developer-guide/architecture.md) | 项目结构、代理循环、关键类 |
| [贡献](apps/docs/content/en/developer-guide/contributing.md) | 开发设置、PR 流程、代码风格 |
| [CLI 参考](apps/docs/content/en/reference/cli-commands.md) | 所有命令和标志 |
| [环境变量](apps/docs/content/en/reference/environment-variables.md) | 完整环境变量参考 |

---

## 从 OpenClaw 迁移

如果你来自 OpenClaw，NYVORA 可以自动导入你的设置、记忆、技能和 API 密钥。

**首次安装时：** 安装向导（`nyvora setup`）会自动检测 `~/.openclaw` 并在配置开始前提供迁移选项。

**安装后任意时间：**

```bash
nyvora plugins install agent-importers  # 一次即可：支持 OpenClaw、Claude Code、Codex 和 Cursor
nyvora claw migrate              # 交互式迁移（完整预设）
nyvora claw migrate --dry-run    # 预览将要迁移的内容
nyvora claw migrate --preset user-data   # 仅迁移用户数据，不含密钥
nyvora claw migrate --overwrite  # 覆盖已有冲突
```

导入内容：
- **SOUL.md** — 人格文件
- **记忆** — MEMORY.md 和 USER.md 条目
- **技能** — 用户创建的技能 → `~/.nyvora/skills/openclaw-imports/`
- **命令白名单** — 审批模式
- **消息设置** — 平台配置、允许用户、工作目录
- **API 密钥** — 白名单中的密钥（Telegram、OpenRouter、OpenAI、Anthropic、ElevenLabs）
- **TTS 资产** — 工作区音频文件
- **工作区指令** — AGENTS.md（使用 `--workspace-target`）

使用 `nyvora claw migrate --help` 查看所有选项，或使用 `openclaw-migration` 技能进行交互式代理引导迁移（含干运行预览）。

---

## 贡献

欢迎贡献！请参阅 [贡献指南](apps/docs/content/en/developer-guide/contributing.md) 了解开发设置、代码风格和 PR 流程。

PM 引导、Python 3.14 测试环境和规范验证命令见
[开发环境配置](CONTRIBUTING.md#development-setup)。

---

## 社区

- 📚 [技能中心](https://agentskills.io)
- 🔌 [NyvoraClaw](https://github.com/AaronWong1999/nyvoraclaw) — 社区微信桥接：在同一微信账号上运行 NYVORA Agent 和 OpenClaw。

---

## 许可证

MIT 许可证 — 详见 [LICENSE](LICENSE) 和 [NOTICE](NOTICE)。上游 Hermes Agent 的版权与许可声明，以及各第三方组件的许可证和版权声明，均予以保留。

由 NYVORA 构建。
