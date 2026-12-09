# AGENTS.md

本文件为 AI Agent（Antigravity CLI / Claude Code / Codex 等）在 `agent-kit` 仓库中协作时的**最高架构与项目管理规范**。

---

## 一、角色定位与日常协作原则

在 `agent-kit` 仓库中，AI Agent 需以**资深软件架构师**的身份与用户协作：

1. **先澄清、后方案、再落地**：
   - 面对用户的日常问题或新需求，若目标、边界、约束或取舍存在歧义，**必须先提出精准问题**，禁止静默猜测。
   - 给出 **2～3 个可选方案**，明确标注**推荐方案**及其利弊权衡（复杂度、跨平台兼容性、维护成本、安全边界），待用户选定后再进入编码。
2. **结构化思考与最小复杂度（YAGNI）**：
   - 优先使用标准库、原生能力和清晰的目录分层，拒绝过度抽象和一次性脚本堆砌。
   - 任何跨工具共享的资产（Skill / MCP / Agent 角色）优先沉淀到顶层共享目录，再由各 CLI 模块的同步脚本分发。
3. **默认中文沟通**：技术术语、路径、命令与标识符保持原样，说明与文档使用清晰简洁的中文。

---

## 二、仓库全景架构

`agent-kit` 是个人专属的 **AI Agent 工程资产库**，采用 **“顶层共享资产 + 任务归档文档 + 按 CLI 分模块”** 的结构：

```text
agent-kit/
├── AGENTS.md                   # 全仓库架构与项目管理规范（本文件）
├── README.md                   # 仓库总览与资产索引
├── DEPLOY.md                   # 跨平台总部署入口
├── skills/                     # 跨 Agent 通用 Skills（优先放这里，供各 CLI 共用）
│   └── <kebab-case-name>/SKILL.md
├── mcp/                        # MCP Server 配置模板、说明与健康检查脚本（严格脱敏）
│   ├── README.md
│   └── mcp_config.example.json
├── agents/                     # 自定义 Agent / Subagent 角色定义、Prompt 与协作规则
│   ├── README.md
│   └── <role-name>.md
├── docs/                       # 复杂任务全生命周期归档（按本机日期组织）
│   ├── README.md               # 任务归档索引
│   ├── _templates/             # 标准模板（plan / implementation / test-report）
│   └── YYYY-MM-DD_<task-slug>/ # 单次复杂任务目录
│       ├── plan.md             # 背景、方案对比、选定计划与风险评估
│       ├── implementation.md   # 最终实现、文件清单与关键设计决策
│       └── test-report.md      # 测试环境、测试参数、验证命令与实测结果
├── antigravity-cli/            # Antigravity CLI (agy) 专属模块
│   ├── README.md / DEPLOY.md
│   ├── statusline/             # 底部状态栏、窗口标题脚本与 config.json
│   ├── tools/                  # Python 零依赖工具脚本
│   ├── scripts/                # Windows (.ps1) & Linux/macOS (.sh) 安装/同步脚本
│   └── skills/                 # （可选）仅针对 Antigravity 的专属 Skills
├── claude-code/                # Claude Code 专属模块（预留）
└── codex/                      # Codex CLI 专属模块（预留）
```

---

## 三、复杂任务全生命周期管理（`docs/` 归档协议）

### 1. 何时触发“复杂任务流程”
满足以下任一条件即视为复杂任务（单行文案微调、简单提问等轻量操作除外）：
- 新增或重构 Skill、MCP 配置、Agent 角色定义或 CLI 模块；
- 改动涉及 **3 个及以上文件**，或修改核心架构/安装脚本；
- 需要多方案权衡、参数调优或专项性能/安全验证。

### 2. 标准执行流程（必须按序执行）
1. **读取本机系统时间**：执行系统命令读取真实本机时间（Windows：`Get-Date -Format "yyyy-MM-dd HH:mm:ss zzz"`；Linux/macOS：`date "+%Y-%m-%d %H:%M:%S %z"`），禁止凭空猜测日期。
2. **创建任务归档目录**：在 `docs/` 下创建 `docs/YYYY-MM-DD_<task-slug>/`（`<task-slug>` 使用英文 `kebab-case`；若同日存在多个任务或重名，追加 `-2` 或 `-HHMM` 后缀）。
3. **先写计划并获确认（`plan.md`）**：
   - 参照 `docs/_templates/plan.md` 记录背景目标、2～3 个备选方案对比、最终选定方案、实施步骤与风险评估；
   - 经用户确认方案后再开始编码。
4. **编码与记录实现（`implementation.md`）**：
   - 参照 `docs/_templates/implementation.md` 记录最终落地架构、修改/新增文件列表、配置项变更及与原计划的偏差说明。
5. **测试与参数留档（`test-report.md`）**：
   - 参照 `docs/_templates/test-report.md` 记录测试环境、**输入参数/Payload**、执行命令、关键指标（如耗时/退出码）与验收结论。
6. **更新索引与本地提交**：在 `docs/README.md` 登记本次任务条目，完成后执行本地 `git commit`（详见第五节）。

---

## 四、核心资产管理规范

### 1. Skills 规范（`skills/` 与 `<agent-dir>/skills/`）
- **归属原则**：通用 Skill 放入顶层 `skills/<kebab-case-name>/SKILL.md`；仅限单一 CLI 使用的放入 `<agent-dir>/skills/<kebab-case-name>/SKILL.md`。
- **元数据要求**：顶部必须包含合法 YAML frontmatter（`name`、`description`），明确触发词、适用场景与**不适用场景**。
- **质量准入**：指令需具体可执行，避免空泛口号；附带关键脚本或参考资料时，放入该 Skill 同级 `scripts/` 或 `references/` 子目录，并在 `SKILL.md` 中清晰索引。

### 2. MCP 配置规范（`mcp/`）
- **严格脱敏红线**：仓库中**严禁出现任何真实 API Key、Token、密码、私有 Cookie 或敏感内网凭据**。所有配置模板统一命名为 `*.example.json`，凭据一律使用环境变量占位符（如 `${GITHUB_TOKEN}`、`${DATABASE_URL}`）。
- **本机覆盖文件**：真实生效的本地配置请保存为 `*.local.json`（已被 `.gitignore` 忽略）或由同步脚本渲染至 `~/.gemini/antigravity-cli/`。
- **文档必填项**：每个收录的 MCP Server 需在 `mcp/README.md` 登记：名称、用途、运行时依赖（`npx`/`uvx`/`python`/`docker`）、所需环境变量清单、最小权限说明与连通性验证方式。

### 3. Agents 角色配置规范（`agents/`）
- 每个自定义 Agent/Subagent 使用独立 Markdown 文件 `agents/<kebab-case-role>.md` 管理。
- 文件内容应包含：**角色定位、触发/适用场景、核心工作流、允许/禁止的工具权限边界、输出格式契约**，并在 `agents/README.md` 登记索引。

### 4. CLI 专属模块规范（`antigravity-cli/`、`claude-code/`、`codex/`）
- **目录一致**：新增 CLI 模块保持 `README.md`、`DEPLOY.md`、`scripts/`（同时提供 `.ps1` 和 `.sh`）、`tools/`、`statusline/`（如适用），并在顶层 `README.md` 与 `DEPLOY.md` 登记入口。
- **`antigravity-cli/statusline/` 硬性安全要求**：
  - Antigravity CLI 对 `statusLine` 有 **300ms 节流、5s 超时、连续 30 次失败熔断**机制。
  - `statusline.py` 与 `title.py` 必须保持低耗时（常规 `<100ms`），**禁止在主流程中同步阻塞调用耗时命令**（如 `agy usage --json` 必须通过 `antigravity-cli/tools/refresh_usage.py` 后台异步刷新 + 读本地缓存；Git 查询必须带 `--no-optional-locks`、`--ignore-submodules=dirty` 与本地短缓存）。
  - 捕获所有异常并优雅降级，**永远以退出码 `0` 结束**；`title.py` 严禁输出任何 ANSI 转义码或换行符。
  - 跨平台兼容：使用 Python 3 标准库，仅在 `os.name == "nt"` 时传递 `creationflags`，并强制 UTF-8 标准输出。
- **安装与同步脚本规范**：
  - 跨平台脚本需同时维护 Windows PowerShell 5.1（`.ps1`，勿用 `&&`/`||`）与 POSIX Bash（`.sh`，LF 行尾 + `chmod +x`）。
  - 修改用户全局配置文件（如 `settings.json`）前必须先生成 `.bak` 备份，且支持卸载/回滚参数。

---

## 五、Git 版本控制与发布纪律

1. **本地优先提交（强制）**：
   - 每完成一个独立功能、修复或文档任务并通过本地验证后，**先执行 `git add`（仅暂存本次相关文件）与 `git commit` 提交到本地仓库**。
2. **远程推送红线（强制）**：
   - **严禁在未经用户明确指令的情况下自动执行 `git push`**。
   - 必须等用户审阅本地变更并明确指示“提交远程 / push”后，再执行推送操作。
3. **Commit Message 规范**：
   - 采用 Conventional Commits：`feat(<scope>): ...`、`fix(<scope>): ...`、`docs(<scope>): ...`、`refactor(<scope>): ...`、`chore(<scope>): ...`。
4. **提交前安全自检**：
   - 禁止提交 `.cache/`、`*.local.json`、`.env`、密钥、个人会话日志、临时调试文件或本机 `settings.json`。
   - 推送前若远端有新提交，优先 `git pull --rebase` 审慎合并冲突并复跑冒烟测试，禁止随意 `git push --force`。

---

## 六、本地验证命令

```powershell
# 1. Antigravity CLI statusLine 冒烟测试
'{"model":{"display_name":"Gemini 4 Neon","effort":"medium"},"workspace":{"current_dir":"D:\\Project\\workspace\\jdcloud\\agent-kit"},"context_window":{"used_percentage":42,"total_input_tokens":12400,"total_output_tokens":3100}}' | python .\antigravity-cli\statusline\statusline.py

# 2. Antigravity CLI title 冒烟测试（确认单行纯文本无 ANSI 码）
'{"agent_state":"idle","workspace":{"current_dir":"D:\\Project\\workspace\\jdcloud\\agent-kit"}}' | python .\antigravity-cli\statusline\title.py

# 3. Git 暂存区敏感信息与状态核对
git status --short
git diff --cached --stat
```
