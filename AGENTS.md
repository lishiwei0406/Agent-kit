# AGENTS.md

本文件为 AI Agent（Antigravity CLI / IDE 等）在本仓库 `agy-kit` 中协作时的核心规范与上下文说明。

## 项目定位

`agy-kit` 是个人/团队复用的 Antigravity 增强工具箱，统一以 Git 管理以下资产：

- `skills/`：自定义 Antigravity Skills（每个子目录包含 `SKILL.md`）
- `statusline/`：Antigravity CLI (`agy`) 底部自定义状态栏脚本与配置
- `tools/`：可独立运行或被其他模块调用的底层 Python/Node 工具脚本
- `scripts/`：面向本机环境的安装、同步与维护脚本（同时提供 Windows `.ps1` 与 Linux/macOS `.sh`）

## 目录与文件约定

```text
agy-kit/
├── AGENTS.md                   # Agent 协作规则（本文件）
├── README.md                   # 项目说明与使用指南
├── DEPLOY.md                   # Windows / Linux / macOS 跨平台部署文档
├── .gitattributes              # 行尾规范（.sh/.py 强制 LF）
├── .gitignore                  # 忽略缓存、日志与临时文件
├── skills/
│   └── <skill-name>/SKILL.md   # 标准 Skill（必须含 YAML frontmatter: name, description）
├── statusline/
│   ├── statusline.py           # 状态栏渲染入口（读 stdin JSON -> 输出 ANSI 文本）
│   ├── config.json             # 开关、布局与超时配置
│   └── .cache/                 # 运行期缓存与调试抓包（已 gitignore，禁止提交）
├── tools/
│   ├── refresh_usage.py        # 后台异步刷新 `agy usage --json` 缓存
│   └── dump_stdin.py           # 抓包 statusLine 实际收到的 stdin JSON
└── scripts/
    ├── install_statusline.ps1  # Windows 安装/卸载 statusLine
    ├── install_statusline.sh   # Linux/macOS 安装/卸载 statusLine
    ├── sync_skills.ps1         # Windows 同步 skills/
    └── sync_skills.sh          # Linux/macOS 同步 skills/
```

## 开发约束（修改代码时必须遵守）

1. **`statusline/` 硬性安全要求**：
   - Antigravity CLI 对 `statusLine` 有 **300ms 节流、5s 超时、连续 30 次失败熔断**机制。
   - `statusline.py` 必须保持快速启动与低耗时（常规 `<100ms`），**禁止在主流程中同步阻塞调用耗时命令**（如 `agy usage --json` 耗时 ~15s，必须通过 `tools/refresh_usage.py` 异步后台刷新 + 本地缓存读取）。
   - 任何异常都必须捕获并优雅降级，**永远以退出码 `0` 结束**。
   - Windows 环境下必须显式设置 `stdout`/`stdin` 为 UTF-8，避免 GBK 编码导致 Unicode/进度条字符报错。
2. **新增 Skill 规范**：
   - 放在 `skills/<kebab-case-name>/SKILL.md`。
   - 顶部必须包含有效的 YAML frontmatter（`name`、`description`），描述中需明确触发条件。
   - 若包含辅助脚本，放在该 skill 目录下的 `scripts/` 子目录内。
3. **新增 Tool / Script 规范**：
   - 可复用的核心逻辑放 `tools/`（优先 Python 3 标准库，零外部依赖）。
   - 修改本机全局配置的脚本放 `scripts/`，修改 `~/.gemini/antigravity-cli/settings.json` 前必须自动生成 `.bak` 备份，并支持幂等执行与卸载/回滚参数。
   - PowerShell 脚本需兼容 Windows PowerShell 5.1（勿使用 `&&`/`||` 链式语法）。
4. **敏感信息与运行产物**：
   - 禁止将 `.cache/`、个人密钥、会话日志或本机 `settings.json` 提交到 Git 仓库。

## 本地验证命令

修改 `statusline/` 后，使用模拟 JSON 验证渲染与退出码：

```powershell
'{"model":{"display_name":"Gemini 4 Neon","effort":"medium"},"workspace":{"current_dir":"D:\\Project\\workspace\\jdcloud\\agy-kit"},"context_window":{"used_percentage":42,"total_input_tokens":12400,"total_output_tokens":3100}}' | python statusline/statusline.py
```
