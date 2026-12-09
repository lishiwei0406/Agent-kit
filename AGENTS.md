# AGENTS.md

本文件为 AI Agent（Antigravity CLI / Claude Code / Codex 等）在 `agent-kit` 仓库中协作时的统一规范。

## 仓库架构

`agent-kit` 采用 **“顶层共享 + 按 Agent 分模块”** 的目录结构：

```text
agent-kit/
├── AGENTS.md                   # 全仓库 Agent 协作规范（本文件）
├── README.md                   # 仓库总览
├── DEPLOY.md                   # 跨平台总部署入口
├── skills/                     # 跨 Agent 通用 Skills（优先放这里，供各 CLI 共用）
├── antigravity-cli/            # Antigravity CLI (agy) 专属模块
│   ├── README.md / DEPLOY.md
│   ├── statusline/             # 底部状态栏脚本与 config.json
│   ├── tools/                  # Python 零依赖工具脚本
│   ├── scripts/                # Windows (.ps1) & Linux/macOS (.sh) 安装/同步脚本
│   └── skills/                 # （可选）仅针对 Antigravity 的专属 Skills
├── claude-code/                # Claude Code 专属模块（预留）
└── codex/                      # Codex CLI 专属模块（预留）
```

## 新增与修改规范

1. **新增一个 Agent 模块**（如 `claude-code/`、`codex/`）：
   - 保持一致的子目录约定：`README.md`、`DEPLOY.md`、`scripts/`（同时提供 `.ps1` 和 `.sh`）、`tools/`、`statusline/`（如适用）。
   - 在顶层 `README.md` 与 `DEPLOY.md` 中登记入口链接。
2. **新增 Skill**：
   - 通用 Skill 放入顶层 `skills/<kebab-case-name>/SKILL.md`；仅限单一 CLI 使用的 Skill 放入 `<agent-dir>/skills/<kebab-case-name>/SKILL.md`。
   - 顶部必须含有效 YAML frontmatter（`name`、`description`），明确触发场景。
3. **`antigravity-cli/statusline/` 硬性安全要求**：
   - Antigravity CLI 对 `statusLine` 有 **300ms 节流、5s 超时、连续 30 次失败熔断**机制。
   - `statusline.py` 必须保持低耗时（常规 `<100ms`），**禁止在主流程中同步阻塞调用耗时命令**（如 `agy usage --json` 必须通过 `antigravity-cli/tools/refresh_usage.py` 后台异步刷新 + 读本地缓存）。
   - 捕获所有异常并优雅降级，**永远以退出码 `0` 结束**。
   - 跨平台兼容：使用 Python 3 标准库，仅在 `os.name == "nt"` 时传递 `creationflags`，并强制 UTF-8 标准输出。
4. **安装与维护脚本规范**：
   - 跨平台脚本需同时维护 Windows PowerShell 5.1（`.ps1`，勿用 `&&`/`||`）与 POSIX Bash（`.sh`，LF 行尾 + `chmod +x`）。
   - 修改用户全局配置文件（如 `settings.json`）前必须先生成 `.bak` 备份，且支持卸载/回滚参数。
5. **敏感信息与缓存**：
   - 禁止提交 `.cache/`、密钥、个人会话日志或本机 `settings.json`。

## 本地验证命令

```powershell
# Antigravity CLI statusLine 冒烟测试
'{"model":{"display_name":"Gemini 4 Neon","effort":"medium"},"workspace":{"current_dir":"D:\\Project\\workspace\\jdcloud\\agent-kit"},"context_window":{"used_percentage":42,"total_input_tokens":12400,"total_output_tokens":3100}}' | python .\antigravity-cli\statusline\statusline.py
```
