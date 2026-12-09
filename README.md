# agent-kit

多 AI Coding Agent 统一工程资产库与增强工具箱，使用 Git 集中管理跨平台的 **共享 Skills、MCP 配置模板、自定义 Agents 角色、复杂任务归档文档 (`docs/`)** 与各 CLI 工具（Antigravity CLI、Claude Code、Codex 等）的专属 **StatusLine、Title、Tools 与安装脚本**。

- Agent 协作与开发规范：[AGENTS.md](./AGENTS.md)
- 跨平台部署总入口：[DEPLOY.md](./DEPLOY.md)

---

## 仓库结构

```text
agent-kit/
├── AGENTS.md                   # 全仓库 AI Agent 协作规范
├── README.md                   # 项目总览（本文件）
├── DEPLOY.md                   # 跨平台总部署指南
├── .gitattributes              # 跨平台行尾规范（.sh/.py 强制 LF）
├── .gitignore
├── skills/                     # 跨 Agent 共享 Skills（标准 SKILL.md 格式）
│   └── example-skill/SKILL.md
├── mcp/                        # 跨 CLI 共享 MCP 配置模板与说明（严格脱敏）
│   ├── README.md
│   └── mcp_config.example.json
├── agents/                     # 自定义 Agent / Subagent 角色定义与协作规则
│   ├── README.md
│   └── example-agent.md
├── docs/                       # 复杂任务全生命周期归档（plan / implementation / test-report）
│   ├── README.md
│   ├── _templates/
│   └── YYYY-MM-DD_<task-slug>/
├── antigravity-cli/            # Antigravity CLI (agy) 专属模块
│   ├── README.md
│   ├── DEPLOY.md
│   ├── statusline/             # 底部自定义状态栏与配置
│   ├── tools/                  # 异步额度刷新、stdin 抓包等工具
│   └── scripts/                # Windows (.ps1) & Linux/macOS (.sh) 安装同步脚本
├── claude-code/                # 预留：Claude Code 专属配置与脚本
│   └── README.md
└── codex/                      # 预留：Codex CLI 专属配置与脚本
    └── README.md
```

---

## 已支持 / 规划中的 Agent 模块

| 模块 | 状态 | 文档入口 | 核心能力 |
| :--- | :--- | :--- | :--- |
| **Antigravity CLI (`agy`)** | 已就绪 | [antigravity-cli/README.md](./antigravity-cli/README.md) · [部署文档](./antigravity-cli/DEPLOY.md) | 跨平台 TrueColor HUD StatusLine（运行态/后台任务/审批告警/操作模式/模型/目录/Git/信任与沙盒/Tokens/开销/四级余额告警/动态特效，详见 [状态栏说明](./antigravity-cli/README.md#statusline-显示信息说明)）、异步额度缓存、Skills 同步 |
| **Claude Code** | 预留 | [claude-code/README.md](./claude-code/README.md) | 待扩展：hooks、statusline、settings 与 sync 脚本 |
| **Codex CLI** | 预留 | [codex/README.md](./codex/README.md) | 待扩展：config.toml、rules、tools 与 sync 脚本 |

---

## 快速开始（Antigravity CLI）

- **Linux / macOS**：
  ```bash
  ./antigravity-cli/scripts/install_statusline.sh
  ./antigravity-cli/scripts/sync_skills.sh --symlink
  ```
- **Windows (PowerShell)**：
  ```powershell
  .\antigravity-cli\scripts\install_statusline.ps1
  .\antigravity-cli\scripts\sync_skills.ps1
  ```

详细步骤、参数与排错请参阅 [DEPLOY.md](./DEPLOY.md) 或 [antigravity-cli/DEPLOY.md](./antigravity-cli/DEPLOY.md)。
