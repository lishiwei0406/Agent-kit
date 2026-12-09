# agy-kit

Antigravity CLI (`agy`) 增强工具箱：统一使用 Git 管理自定义 **StatusLine（底部状态栏）**、**Skills**、**Tools** 与安装同步脚本。

> Agent 协作规范请参阅 [AGENTS.md](./AGENTS.md)；完整的 Windows / Linux / macOS 跨平台部署指南请参阅 [DEPLOY.md](./DEPLOY.md)。

---

## 目录结构

```text
agy-kit/
├── AGENTS.md                   # AI Agent 协作规则与架构约定
├── README.md                   # 项目文档（本文件）
├── DEPLOY.md                   # Windows / Linux / macOS 跨平台部署与排错文档
├── .gitattributes              # 强制 .sh/.py 使用 LF 行尾，保证跨平台一致
├── statusline/
│   ├── statusline.py           # 自定义底部状态栏（模型/目录/Git/权限/Tokens/余额/动画）
│   └── config.json             # 布局、模块开关、缓存 TTL 配置
├── tools/
│   ├── refresh_usage.py        # 后台异步拉取 `agy usage --json` 写入本地缓存
│   └── dump_stdin.py           # 抓包工具：记录 CLI 实际传入 statusLine 的 stdin JSON
├── scripts/
│   ├── install_statusline.ps1  # Windows 一键安装/卸载 statusLine
│   ├── install_statusline.sh   # Linux/macOS 一键安装/卸载 statusLine
│   ├── sync_skills.ps1         # Windows 一键同步 skills/
│   └── sync_skills.sh          # Linux/macOS 一键同步 skills/（支持 --symlink）
└── skills/
    └── example-skill/SKILL.md  # 自定义 Skill 模板
```

---

## StatusLine 功能一览

`statusline/statusline.py` 默认采用双行仪表盘布局（可在 `statusline/config.json` 中切换为 `one_line`）：

- **第一行**：动态 Spinner 动画 · 当前模型与思考等级 · 当前目录（自动缩写） · Git 分支与未提交改动数 · 工作区权限状态（`Trusted`/`Ask` 及规则数）
- **第二行**：上下文窗口 10 格彩色进度条与 `in/out` Token 统计（超 200k 高亮提醒） · 5 小时余额与周余额（带重置倒计时）

> 为什么余额采用异步缓存？
> `agy usage --json` 单次查询耗时约 10~15 秒，而 `statusLine` 超时上限为 5 秒。因此脚本直接秒读 `statusline/.cache/usage_cache.json`，当缓存超过 `usage_cache_ttl_seconds`（默认 180 秒）时，自动在后台静默拉起 `tools/refresh_usage.py` 更新缓存，完全不阻塞 CLI 界面。

---

## 快速开始（Windows PowerShell）

### 1. 本地预览状态栏效果

```powershell
'{"model":{"display_name":"Gemini 4 Neon","effort":"medium"},"workspace":{"current_dir":"D:\\Project\\workspace\\jdcloud\\agy-kit"},"context_window":{"used_percentage":42,"total_input_tokens":12400,"total_output_tokens":3100}}' | python .\statusline\statusline.py
```

### 2. 启用自定义 StatusLine

```powershell
# 安装（自动备份原有 settings.json 为 settings.json.bak）
.\scripts\install_statusline.ps1

# 如需保留官方默认状态栏，并把自定义状态栏叠在下方：
.\scripts\install_statusline.ps1 -StackWithDefault

# 卸载/关闭自定义状态栏：
.\scripts\install_statusline.ps1 -Uninstall
```

安装完成后，在 Antigravity CLI 中重启或输入 `/statusline` 即可生效。

### 3. 手动预热一次额度缓存（可选）

```powershell
python .\tools\refresh_usage.py
```

### 4. 同步自定义 Skills 到全局目录

```powershell
# 先预览将同步哪些 skill
.\scripts\sync_skills.ps1 -DryRun

# 正式同步到 ~/.gemini/config/skills/
.\scripts\sync_skills.ps1
```

---

## 自定义配置（`statusline/config.json`）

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

---

## 常见问题

- **状态栏突然消失了？**
  Antigravity CLI 会在脚本连续失败 30 次后自动熔断，在 CLI 内执行 `/statusline enable` 即可恢复。
- **想看当前版本 `agy` 传给 `statusLine` 的完整字段？**
  将 `statusline/config.json` 中的 `debug_dump_stdin` 设为 `true`，在 CLI 中交互一次后查看 `statusline/.cache/last_stdin.json`。
