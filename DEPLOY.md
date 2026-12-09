# agent-kit 跨平台部署总指南

`agent-kit` 支持 **Windows、Linux、macOS** 多机通过 Git 同步与一键部署。

## 1. 通用前置准备

- **Python 3.10+**（核心脚本零第三方依赖）
- **Git 2.20+**
- 终端支持 **UTF-8** 与 **ANSI 256 色**

克隆仓库：

```bash
# Linux / macOS
git clone <你的仓库地址> ~/agent-kit
cd ~/agent-kit
```

```powershell
# Windows (PowerShell)
git clone <你的仓库地址> D:\Project\workspace\agent-kit
cd D:\Project\workspace\agent-kit
```

## 2. 按 Agent 模块部署

- **Antigravity CLI (`agy`)**：详见 [antigravity-cli/DEPLOY.md](./antigravity-cli/DEPLOY.md)
- **Claude Code**：待扩展（见 [claude-code/README.md](./claude-code/README.md)）
- **Codex CLI**：待扩展（见 [codex/README.md](./codex/README.md)）

## 3. 多机同步更新

```bash
git pull
```

- 通过路径直接引用的脚本（如 `statusline.py`）和 Linux `--symlink` 软链接的 Skills 在 `git pull` 后**自动生效**；
- Windows 下的 Skills 同步为复制模式，更新后重新运行对应模块的 `sync_skills.ps1` 即可。
