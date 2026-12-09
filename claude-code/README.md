# Claude Code 模块（预留）

本目录用于后续管理 **Claude Code** 专属配置与增强脚本，推荐结构与 `antigravity-cli/` 保持一致：

```text
claude-code/
├── README.md
├── DEPLOY.md
├── statusline/     # Claude Code statusLine 脚本与配置
├── hooks/          # PreToolUse / PostToolUse / Notification 等钩子脚本
├── tools/          # 辅助工具脚本
└── scripts/        # Windows (.ps1) & Linux/macOS (.sh) 安装与同步脚本
```

跨 Agent 通用 Skills 请统一维护在仓库根目录的 `../skills/` 下。
