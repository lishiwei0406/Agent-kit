# Antigravity CLI (`agy`) 模块

本目录存放 **Antigravity CLI (`agy`)** 专属的自定义状态栏、工具脚本与安装脚本。

> 完整部署步骤（Windows / Linux / macOS）与故障排查请参阅 [DEPLOY.md](./DEPLOY.md)。

## 目录内容

- `statusline/statusline.py`：双行/单行 ANSI 状态栏渲染脚本（Spinner 动画、模型与思考等级、缩写目录、Git 分支与脏文件数、工作区权限状态、上下文进度条与 Tokens、5 小时与周余额倒计时）
- `statusline/config.json`：布局、模块开关、缓存 TTL 与调试抓包配置
- `tools/refresh_usage.py`：后台异步刷新 `agy usage --json` 写入本地缓存（避免触发 5 秒超时）
- `tools/dump_stdin.py`：抓包 `agy` 实际传给 `statusLine` 的 `stdin` JSON
- `scripts/install_statusline.ps1` / `scripts/install_statusline.sh`：一键安装/卸载状态栏到 `~/.gemini/antigravity-cli/settings.json`
- `scripts/sync_skills.ps1` / `scripts/sync_skills.sh`：将仓库共享 `skills/` 与本模块 `skills/` 同步到 `~/.gemini/config/skills/`

## 配置项（`statusline/config.json`）

| 字段 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `layout` | `"two_line"` | `"two_line"`（双行仪表盘）或 `"one_line"`（单行紧凑） |
| `show_animation` | `true` | 是否显示基于时间戳的 Braille 旋转动画 |
| `show_model` | `true` | 是否显示模型名与思考等级 |
| `show_dir` | `true` | 是否显示当前工作目录 |
| `show_git` | `true` | 是否显示 Git 分支与脏文件数量 |
| `show_permissions` | `true` | 是否显示当前目录信任状态与权限规则数 |
| `show_tokens` | `true` | 是否显示上下文进度条与输入/输出 Token 数 |
| `show_quota` | `true` | 是否显示 5 小时余额与周余额 |
| `usage_cache_ttl_seconds` | `180` | 余额缓存有效期（秒） |
| `git_timeout_seconds` | `0.4` | Git 状态查询超时（秒） |
| `debug_dump_stdin` | `false` | 设为 `true` 时将每次收到的 stdin JSON 保存到 `statusline/.cache/last_stdin.json` |
