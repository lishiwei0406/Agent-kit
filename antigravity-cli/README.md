# Antigravity CLI (`agy`) 模块

本目录存放 **Antigravity CLI (`agy`)** 专属的自定义状态栏、工具脚本与安装脚本。

> 完整部署步骤（Windows / Linux / macOS）与故障排查请参阅 [DEPLOY.md](./DEPLOY.md)。

## 目录内容

- `statusline/statusline.py`：双行/单行 TrueColor HUD 状态栏渲染脚本（Tokyo Night 霓虹主题、执行任务动态波浪/扫光/流光特效、子智能体并发进度、`transcript_path` 实时工具/MCP 抓取、产物待审与排队提醒、Monorepo 子目录漂移感知、单轮耗时计时器、配额 Burn-Rate 染色预警、Git Diff 变更规模与提交提醒、OSC 8 可点击超链接、虚拟环境与 MCP 挂载指示）
- `statusline/title.py`：终端窗口/标签页标题联动脚本（纯文本无 ANSI 码，将 `CONFIRM` / `ERROR` / `REVIEW` / 实时工具名与仓库名推送到窗口标题栏）
- `statusline/config.json`：布局、动画特效样式、余额告警阈值、模块开关、缓存 TTL 与调试抓包配置
- `tools/refresh_usage.py`：后台异步刷新 `agy usage --json` 写入本地缓存（避免触发 5 秒超时）
- `tools/dump_stdin.py`：抓包 `agy` 实际传给 `statusLine` 的 `stdin` JSON
- `scripts/install_statusline.ps1` / `scripts/install_statusline.sh`：一键安装/卸载 `statusLine` 与 `title` 到 `~/.gemini/antigravity-cli/settings.json`（支持 `-NoTitle` / `--no-title`）
- `scripts/sync_skills.ps1` / `scripts/sync_skills.sh`：将仓库共享 `skills/` 与本模块 `skills/` 同步到 `~/.gemini/config/skills/`

## StatusLine 显示信息说明

状态栏默认采用双行 HUD 仪表盘布局（也可通过 `layout: "one_line"` 切换为单行紧凑模式）：

```text
╭─ ⠦ ▁▂▆█ TOOL  ⚙ 2 tasks  ⚠ CONFIRM  PLAN  ✦ Gemini 4 Neon HIGH │ ▸ D:/…/agent-kit │ ⎇ main *5 │ ✓ Trusted +2  🛡 SBX
╰─ CTX ████████▊─ 88% 245.0k↓/19.5k↑ !>200K │ $1.38 │ ⚠ 5h ▰▱▱▱▱ 8% 30m  ▼ Wk ▰▱▱▱▱ 22% 1d9h │ #57c0e4f0
```

### 第一行：运行态、模式、模型、工作区与安全边界

| 显示样式 | 含义说明 | 数据来源 |
| :--- | :--- | :--- |
| `╭─` / `╰─` | **动态状态轨道**：颜色随全局最高优先级状态自动变化——审批阻塞（黄红脉冲）> 报错/余额告急（绯红脉冲）> 执行中（霓虹流光）> 待评审（紫色）> 余额不足（橙色）> 空闲（沉稳蓝灰） | 综合计算 |
| `● IDLE` / `⠴ ▇█▅▁` / `⠦ ⚙ tool:bash (01m42s)` / `👁 REVIEW 📄 2 artifacts` / `✗ ERROR` | **Agent 运行态、实时工具与单轮计时**：`tool_use` 时自动 tail-seek `transcript_path`（<2ms）抓取具体工具或 MCP Server 名；活跃态记录本地快照展示当前回合耗时（超时橙色警示）；`reviewing` 联动产物数高亮并支持 OSC 8 点击直达产物目录 | `agent_state`、`transcript_path`、`artifact_count`、本地快照 |
| `🤖 Sub 1/2 [code-explorer]` | **子智能体并发进度**：存在运行中子 Agent 时实时展示活跃数/总数与首个角色名 | `subagents`、`agent.name` |
| `📥 +2 queued` | **排队指令提醒**：Agent 运行期间追加的缓冲指令数 | `pending_input_count` |
| `⚙ 2 tasks` | **后台任务数**：当前运行中的后台任务/子进程数量（为 `0` 时自动隐藏） | `task_count` |
| `⚠ CONFIRM` | **审批阻塞告警**：Agent 正在等待你确认工具授权时脉冲闪烁，防止终端滚屏漏看 | `tool_confirmation_pending` |
| `PLAN` / `EDITS` / `AUTO` | **操作模式**：区分只读规划（`PLAN`）、自动接受编辑（`EDITS`）与全自动模式（`AUTO`）；默认模式不显示 | `cycle_mode` |
| `✦ Gemini 4 Neon HIGH` | **当前模型与思考等级**：展示模型名称与推理强度（`LOW` 青绿 / `MEDIUM` 紫色 / `HIGH` 品红）；任务执行时模型名附带流光扫过特效 | `model.display_name`、`model.effort` |
| `▸ agent-kit/antigravity-cli` | **工作目录与 Monorepo 漂移感知**：当 `current_dir` 位于 `project_dir` 子目录时自动高亮相对子路径，防止误在子模块下执行全局操作 | `workspace.project_dir`、`workspace.current_dir` |
| `⎇ feat/osd *4 +186/-42` / `⎇ main ✓` | **Git 分支、脏状态与 Diff 规模**：`*N` 表示未提交修改文件数，`+ins/-del` 为变更行数（节流缓存 2.5s）；超过阈值显示 `⚠ *N` 督促提交；`main` / `master` 等主分支橙色加粗警示 | `vcs` + `git rev-parse` / `status` / `diff HEAD --shortstat` 缓存 |
| `✓ Trusted +2` / `⚠ Ask` | **工作区信任与权限规则**：标记当前目录是否在信任列表，`+N`/`-M` 为自定义允许/拒绝规则数 | `~/.gemini/antigravity-cli/settings.json` |
| `🛡 SBX` / `🔓 NO-SBX` | **终端沙盒隔离状态**：`🛡 SBX` 表示已开启沙盒隔离，`🔓 NO-SBX` 表示未开启（可直接访问系统环境/网络） | `sandbox.enabled` |

### 第二行：上下文、开销、额度与会话标识

| 显示样式 | 含义说明 | 数据来源 |
| :--- | :--- | :--- |
| `CTX █████▍──── 54% 125.4k↓/9.8k↑` | **上下文窗口占用与 Token 统计**：亚字符精度渐变进度条（绿→青→黄→橙→红）+ 占用百分比 + 累计输入（`↓`）/ 输出（`↑`）Token 数；执行任务时轨道附带霓虹扫描光点 | `context_window` |
| `!>200K` | **长上下文预警**：当前会话超过 200k Token 时显示绯红告警胶囊，提示延迟与成本上升 | `exceeds_200k_tokens` |
| `$0.42` | **会话预估开销**：当前会话累计美元花费（无数据或为 0 时隐藏） | `cost.total_usd` |
| `🐍 py311 🔌 MCP:3` | **工具链与 MCP 挂载徽章**：零阻塞探测激活的 Conda/venv 虚拟环境及 `.agents/mcp_config.json` 中启用的 MCP Server 数量（窄终端自动隐藏） | 环境变量、`mcp_config.json` |
| `🔥 5h ▰▰▰▰▱ 78%(3h12m)`<br>`Wk ▰▰▰▱▱ 64%(4d19h)` | **5 小时与周额度余量、重置倒计时与 Burn-Rate 预警**：自动匹配当前模型所属额度组，按剩余比例分 **4 级色标**；若按近期消耗斜率推算将在重置前提前耗尽，自动触发 `🔥` 与 24-bit 真彩色琥珀→红色渐变预警 | 优先 `stdin.quota`，无数据时回退 `agy usage --json` 缓存 + 本地历史斜率 |
| `[57c0e4f0]` | **会话短 ID（OSC 8 超链接）**：`conversation_id` 前 8 位；存在 `transcript_path` 时包装为 OSC 8 链接，在支持终端中 `Ctrl + 单击` 直接打开原始会话日志 | `conversation_id`、`transcript_path` |

### 模型思考等级分级特效（Effort Tier）

切换模型或调整思考等级时，状态栏会触发约 2.5 秒的切换闪耀特效，并按等级呈现逐级华丽的视觉样式与动态效果：

| 思考等级 | 徽章样式 | 视觉与动态特效 |
| :--- | :--- | :--- |
| **`minimal` / 未设置** | `◇ Model` | 极简沉稳青色胶囊，无额外光效与星光背景 |
| **`low`** | `◇ Model LOW` | 清爽青绿胶囊、柔和呼吸菱形图标、工作时单色轻扫光；**微光星尘背景**（稀疏闪烁 `·`/`⋅`） |
| **`medium`** | `✦ Model MEDIUM` | 深靛蓝霓虹胶囊、青→蓝→紫流动渐变字、旋转星芒（`✦`/`✧`）、4 柱霓虹声波；**霓虹星海背景**（青紫星点呼吸闪烁 `·`/`⋆`/`✧`） |
| **`high`** | `⟨ ★ Model ⚡HIGH ⟩` | 暗紫极光脉冲胶囊 + 发光能量括号 `⟨ ⟩`、紫→品红→橙→金极光耀焰流光、星芒跃动（`★`/`✦`/`✴`）、5 柱极光声波；**极光星河背景**（渐变星云底色 + 璀璨星点 + **流星划过 `─✦`**） |
| **`max` / `xhigh` / `ultra`** | `⟪ ❖ Model ⚡MAX ⟫` | 超新星全息脉冲胶囊 + 双层能量括号 `⟪ ⟫`、全光谱幻彩彩虹波浪、闪耀棱星（`❖`/`✴`/`★`）、6 柱幻彩声波；**超新星银河背景**（高密度幻彩星辰 + **双行流星雨 `·─═★`**） |

### 余额四级色标说明

| 剩余额度 | 视觉样式 | 说明 |
| :--- | :--- | :--- |
| **> 50%（充裕）** | 翡翠绿文字 + 5 格胶囊条 | 额度充足 |
| **≤ 50%（偏低）** | 琥珀黄胶囊 + `◈` | 提醒关注消耗 |
| **≤ 25%（不足）** | 亮橙色胶囊 + `▼` | 额度偏紧，左侧轨道同步变橙 |
| **≤ 10%（告急）** | 脉冲绯红胶囊 + `⚠` | 即将耗尽，左侧轨道同步绯红脉冲告警 |

## 配置项（`statusline/config.json`）

| 字段 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `layout` | `"two_line"` | `"two_line"`（双行仪表盘）或 `"one_line"`（单行紧凑） |
| `show_animation` | `true` | 是否开启动态效果（空闲呼吸微光、执行任务动态特效、审批/余额告急脉冲警示） |
| `animation_speed` | `2.0` | 动画速度倍率（默认 `2.0`，支持 `0.2`~`10.0`，调高无额外资源开销） |
| `show_starlight` | `true` | 是否在状态栏尾部渲染动态星光/星云背景特效（随模型思考等级从微光星尘逐级升级到极光流星与超新星银河） |
| `working_effect` | `"wave"` | 执行任务时的动态特效样式：`"wave"`（霓虹声波均衡器）、`"scanner"`（霓虹扫光）、`"dots"`（流光进度点） |
| `show_model` | `true` | 是否显示模型名与思考等级 |
| `show_mode` | `true` | 是否显示操作模式（`PLAN` / `EDITS` / `AUTO`）与审批阻塞告警（`⚠ CONFIRM`） |
| `show_subagents` | `true` | 是否显示运行中的子智能体并发进度（`🤖 Sub 1/2 [role]`） |
| `show_active_tool` | `true` | 是否在 `tool_use` 状态下 tail-seek `transcript_path` 抓取具体工具/MCP 名称 |
| `show_artifacts` | `true` | 是否显示产物数量（与 `REVIEW` 联动高亮） |
| `show_queue` | `true` | 是否显示待处理排队指令数（`📥 +N queued`） |
| `show_dir` | `true` | 是否显示当前工作目录 |
| `show_dir_drift` | `true` | 是否开启 Monorepo 子目录漂移感知（对比 `project_dir` 与 `current_dir`） |
| `show_git` | `true` | 是否显示 Git 分支（主分支橙色警示）与脏文件数（`*N`，带本地短缓存加速） |
| `show_git_diff_stat` | `true` | 是否在脏文件数旁显示 `+ins/-del` 变更行数统计 |
| `git_diff_warn_lines` | `400` | 未提交变更总行数超过该值时高亮 `⚠ *N` 提醒提交 |
| `git_diff_warn_files` | `10` | 未提交修改文件数超过该值时高亮 `⚠ *N` 提醒提交 |
| `show_permissions` | `true` | 是否显示当前目录信任状态与权限规则数 |
| `show_sandbox` | `true` | 是否显示终端沙盒隔离状态（`🛡 SBX` / `🔓 NO-SBX`） |
| `show_turn_timer` | `true` | 是否显示单轮活跃耗时计时器（`01m42s`） |
| `turn_timer_warn_seconds` | `300` | 单轮执行耗时超过该秒数时高亮橙色提醒 |
| `show_tokens` | `true` | 是否显示上下文进度条、输入/输出 Token 数与 `!>200K` 长上下文预警 |
| `show_cost` | `true` | 是否显示会话预估美元开销（`$0.42`，仅在 `cost.total_usd > 0` 时展示） |
| `show_env_badges` | `true` | 是否显示 Python 虚拟环境（`🐍`）与 MCP 挂载数量（`🔌 MCP:N`） |
| `show_quota` | `true` | 是否显示 5 小时余额与周余额（优先读取 `stdin` 实时额度，无数据时回退本地缓存） |
| `show_quota_bar` | `true` | 是否在 5h / Wk 额度旁显示紧凑 5 格胶囊进度条（窄终端自动隐藏） |
| `show_burn_rate` | `true` | 是否开启 5h 配额消耗速率（Burn-Rate）追踪与提前耗尽预警染色（`🔥`） |
| `show_session_id` | `true` | 是否在行尾显示 `[conversation_id[:8]]`（窄终端自动隐藏） |
| `enable_osc8_links` | `true` | 是否为会话 ID（直达 `transcript_path`）与产物徽章（直达产物目录）启用 OSC 8 可点击超链接 |
| `quota_warn_pct` | `50` | 余额偏低阈值（≤ 该值显示琥珀黄胶囊） |
| `quota_low_pct` | `25` | 余额不足阈值（≤ 该值显示橙色警示胶囊 `▼`） |
| `quota_critical_pct` | `10` | 余额告急阈值（≤ 该值显示脉冲绯红告警胶囊 `⚠` 并联动左侧霓虹边框告警） |
| `usage_cache_ttl_seconds` | `180` | 余额缓存有效期（秒） |
| `git_cache_ttl_seconds` | `2.5` | Git 分支与脏文件状态本地缓存有效期（秒），大幅降低动画刷新时的子进程开销 |
| `git_timeout_seconds` | `0.4` | Git 状态查询超时（秒） |
| `debug_dump_stdin` | `false` | 设为 `true` 时将每次收到的 stdin JSON 保存到 `statusline/.cache/last_stdin.json` |
