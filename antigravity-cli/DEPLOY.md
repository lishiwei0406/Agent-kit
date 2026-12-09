# Antigravity CLI (`agy`) 跨平台部署文档

本文档说明如何在 **Linux / macOS** 与 **Windows** 上部署 `agent-kit/antigravity-cli`。核心脚本基于 Python 3 标准库，零外部依赖，跨平台完全通用。

---

## 一、环境要求

| 依赖 | 最低要求 | 检查命令 |
| :--- | :--- | :--- |
| Antigravity CLI | 已安装 `agy` 且已登录 | `agy --version` |
| Python | 3.10+（推荐 3.11+） | `python3 --version`（Windows 为 `python --version`） |
| Git | 2.20+ | `git --version` |
| 终端编码 | UTF-8 + ANSI 256 色 | Linux 检查 `echo $LANG`，推荐 `C.UTF-8` 或 `en_US.UTF-8` |

---

## 二、Linux / macOS 部署步骤

以下所有命令默认在仓库根目录 `~/agent-kit` 下执行：

### 1. 拉取仓库

```bash
git clone <你的仓库地址> ~/agent-kit
cd ~/agent-kit
```

> 若通过压缩包或 `scp` 复制到 Linux，补一次执行权限：
> ```bash
> chmod +x antigravity-cli/scripts/*.sh antigravity-cli/statusline/statusline.py antigravity-cli/tools/*.py
> ```

### 2. 本地测试 StatusLine 渲染

```bash
printf '%s' '{"model":{"display_name":"Gemini 4 Neon","effort":"medium"},"workspace":{"current_dir":"'"$PWD"'"},"context_window":{"used_percentage":42,"total_input_tokens":12400,"total_output_tokens":3100}}' \
  | python3 ./antigravity-cli/statusline/statusline.py
```

### 3. 一键安装 StatusLine

```bash
# 替换默认状态栏（自动备份 ~/.gemini/antigravity-cli/settings.json 为 .bak）
./antigravity-cli/scripts/install_statusline.sh

# 可选：保留官方默认状态栏，并将自定义状态栏叠在下方
./antigravity-cli/scripts/install_statusline.sh --stack-with-default
```

### 4. 预热额度缓存（可选，推荐）

```bash
python3 ./antigravity-cli/tools/refresh_usage.py
```

### 5. 同步 Skills 到全局目录

会同时同步仓库顶层共享 `skills/` 和本模块 `antigravity-cli/skills/`（如有）：

```bash
# 推荐：使用软链接（--symlink），后续 git pull 自动生效
./antigravity-cli/scripts/sync_skills.sh --symlink

# 或者直接复制
./antigravity-cli/scripts/sync_skills.sh
```

---

## 三、Windows 部署步骤（PowerShell）

以下所有命令默认在仓库根目录（如 `D:\Project\workspace\agent-kit`）下执行：

### 1. 本地测试 StatusLine 渲染

```powershell
'{"model":{"display_name":"Gemini 4 Neon","effort":"medium"},"workspace":{"current_dir":"D:\\Project\\workspace\\agent-kit"},"context_window":{"used_percentage":42,"total_input_tokens":12400,"total_output_tokens":3100}}' | python .\antigravity-cli\statusline\statusline.py
```

### 2. 一键安装 StatusLine

```powershell
# 替换默认状态栏（自动备份 settings.json.bak）
.\antigravity-cli\scripts\install_statusline.ps1

# 或叠加在官方默认状态栏下方
.\antigravity-cli\scripts\install_statusline.ps1 -StackWithDefault
```

> 若 PowerShell 提示执行策略受限，可临时使用：
> ```powershell
> powershell -ExecutionPolicy Bypass -File .\antigravity-cli\scripts\install_statusline.ps1
> ```

### 3. 预热额度缓存与同步 Skills

```powershell
python .\antigravity-cli\tools\refresh_usage.py
.\antigravity-cli\scripts\sync_skills.ps1
```

---

## 四、CLI 内快捷命令

启动 `agy` 后可在交互界面使用：

- `/statusline`：临时开/关自定义状态栏
- `/statusline enable`：触发熔断后重新启用
- `/statusline reset`：恢复官方默认状态栏

---

## 五、常见问题排查

1. **Linux 执行 `.sh` 报 `bad interpreter: /usr/bin/env: 'bash\r'`**：
   ```bash
   sed -i 's/\r$//' antigravity-cli/scripts/*.sh antigravity-cli/statusline/*.py antigravity-cli/tools/*.py
   ```
2. **Linux / SSH 终端图标或进度条显示乱码**：
   - 本地终端字体需支持 Unicode Braille / Emoji（如 Cascadia Mono、JetBrains Mono、Fira Code）。
   - 远程 Shell 确认 UTF-8 locale：`export LANG=C.UTF-8 LC_ALL=C.UTF-8`。
3. **额度一直显示 `5h:-- Wk:-- (syncing)`**：
   - 手动运行 `python3 ./antigravity-cli/tools/refresh_usage.py`（Windows 用 `python`）查看 `agy usage --json` 是否正常返回。
4. **查看 `agy` 实际传入的 `stdin` JSON**：
   - 将 `antigravity-cli/statusline/config.json` 中 `"debug_dump_stdin"` 改为 `true`，交互一次后查看 `antigravity-cli/statusline/.cache/last_stdin.json`。

---

## 六、卸载与回滚

- **Linux / macOS**：`./antigravity-cli/scripts/install_statusline.sh --uninstall`
- **Windows**：`.\antigravity-cli\scripts\install_statusline.ps1 -Uninstall`
- 如需完全还原，直接用 `~/.gemini/antigravity-cli/settings.json.bak` 覆盖 `settings.json`。
