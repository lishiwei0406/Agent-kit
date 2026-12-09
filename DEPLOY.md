# agy-kit 跨平台部署文档（Windows / Linux / macOS）

`agy-kit` 核心脚本全部基于 **Python 3 标准库（零第三方依赖）** 编写，**Windows、Linux、macOS 完全通用**。安装与同步脚本分别提供 PowerShell（`.ps1`）和 Bash（`.sh`）两个版本。

---

## 一、环境要求

| 依赖 | 最低要求 | 检查命令 |
| :--- | :--- | :--- |
| Antigravity CLI | 已安装 `agy` 且已登录 | `agy --version` |
| Python | 3.10+（推荐 3.11+） | `python3 --version`（Windows 为 `python --version`） |
| Git | 2.20+（用于分支与状态显示） | `git --version` |
| 终端编码 | UTF-8 + 支持 ANSI 256 色 | Linux 检查 `echo $LANG`，推荐 `en_US.UTF-8` 或 `C.UTF-8` |

---

## 二、Linux / macOS 部署步骤

### 1. 拉取仓库

```bash
git clone <你的仓库地址> ~/agy-kit
cd ~/agy-kit
```

> 若通过压缩包或 `scp` 复制到 Linux，建议补一次执行权限：
> ```bash
> chmod +x scripts/*.sh statusline/statusline.py tools/*.py
> ```

### 2. 本地测试 StatusLine 渲染

```bash
printf '%s' '{"model":{"display_name":"Gemini 4 Neon","effort":"medium"},"workspace":{"current_dir":"'"$PWD"'"},"context_window":{"used_percentage":42,"total_input_tokens":12400,"total_output_tokens":3100}}' \
  | python3 ./statusline/statusline.py
```

看到彩色两行状态栏（模型、目录、Git 分支、进度条等）即说明运行正常。

### 3. 一键安装 StatusLine

```bash
# 替换默认状态栏（自动备份 ~/.gemini/antigravity-cli/settings.json 为 .bak）
./scripts/install_statusline.sh

# 可选：保留官方默认状态栏，并将自定义状态栏叠在下方
./scripts/install_statusline.sh --stack-with-default
```

脚本会自动检测 `python3`，并在 `~/.gemini/antigravity-cli/settings.json` 中写入：

```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 \"/home/<user>/agy-kit/statusline/statusline.py\"",
    "enabled": true,
    "padding": 0,
    "stack_with_default": false
  }
}
```

### 4. 预热额度缓存（可选，推荐）

首次启动时状态栏会后台异步拉取额度（显示 `syncing`）。你也可以手动预热一次，启动 `agy` 时立即可见 5 小时与周余额：

```bash
python3 ./tools/refresh_usage.py
```

### 5. 同步自定义 Skills

```bash
# 推荐：使用软链接（--symlink），后续 git pull 自动生效无需重新同步
./scripts/sync_skills.sh --symlink

# 或者直接复制
./scripts/sync_skills.sh

# 预览模式（不做实际修改）
./scripts/sync_skills.sh --dry-run
```

### 6. 启动验证

运行 `agy` 进入交互界面，底部即可看到自定义状态栏。在 CLI 内可使用以下快捷命令：

- `/statusline`：临时开/关自定义状态栏
- `/statusline enable`：触发熔断后重新启用
- `/statusline reset`：恢复官方默认状态栏

---

## 三、Windows 部署步骤（PowerShell）

### 1. 拉取仓库

```powershell
git clone <你的仓库地址> D:\Project\workspace\agy-kit
cd D:\Project\workspace\agy-kit
```

### 2. 本地测试 StatusLine 渲染

```powershell
'{"model":{"display_name":"Gemini 4 Neon","effort":"medium"},"workspace":{"current_dir":"D:\\Project\\workspace\\agy-kit"},"context_window":{"used_percentage":42,"total_input_tokens":12400,"total_output_tokens":3100}}' | python .\statusline\statusline.py
```

### 3. 一键安装 StatusLine

```powershell
# 替换默认状态栏（自动备份 settings.json.bak）
.\scripts\install_statusline.ps1

# 或叠加在官方默认状态栏下方
.\scripts\install_statusline.ps1 -StackWithDefault
```

> 若 PowerShell 提示执行策略受限，可临时使用：
> ```powershell
> powershell -ExecutionPolicy Bypass -File .\scripts\install_statusline.ps1
> ```

### 4. 预热额度缓存与同步 Skills

```powershell
python .\tools\refresh_usage.py
.\scripts\sync_skills.ps1
```

---

## 四、多机同步与日常更新

1. 将本仓库推送到私有 Git 仓库（GitHub / Gitee / GitLab）：
   ```bash
   git remote add origin <你的远程地址>
   git push -u origin main
   ```
2. 在其他机器（Windows 或 Linux）更新时：
   ```bash
   cd ~/agy-kit   # 或你的本地目录
   git pull
   ```
   - `statusline` 直接指向仓库内的 `statusline.py`，`git pull` 后**自动生效**；
   - 若 Linux 使用了 `./scripts/sync_skills.sh --symlink`，Skills 同样**自动生效**；若为复制模式，重新运行一次 `sync_skills` 即可。

---

## 五、Linux / SSH 终端常见问题排查

1. **执行 `./scripts/install_statusline.sh` 报 `bad interpreter: /usr/bin/env: 'bash\r'`**：
   - 原因：文件行尾被转换成了 CRLF。仓库已配置 `.gitattributes` 强制 `.sh`/`.py` 使用 LF；若旧副本仍报错，执行：
     ```bash
     sed -i 's/\r$//' scripts/*.sh statusline/*.py tools/*.py
     ```
2. **Linux 终端下图标/进度条显示乱码或方块**：
   - 确认本地终端字体支持 Unicode Braille / Emoji（如 Cascadia Mono、JetBrains Mono、Fira Code 等）。
   - 确认远程 Linux locale 为 UTF-8：
     ```bash
     export LANG=C.UTF-8
     export LC_ALL=C.UTF-8
     ```
3. **额度一直显示 `5h:-- Wk:-- (syncing)`**：
   - 手动运行 `python3 ./tools/refresh_usage.py`，检查 `agy usage --json` 是否能正常返回（注意：若使用纯 Gemini API Key 认证，`agy usage` 不可用；若网络代理需配置，请确保 shell 环境中 `HTTP_PROXY`/`HTTPS_PROXY` 可用）。
4. **想确认当前版本 `agy` 传给 `statusLine` 的实际字段**：
   - 将 `statusline/config.json` 中 `"debug_dump_stdin"` 改为 `true`，在 `agy` 中发送一条消息后查看 `statusline/.cache/last_stdin.json`。

---

## 六、卸载与回滚

- **Linux / macOS**：
  ```bash
  ./scripts/install_statusline.sh --uninstall
  ```
- **Windows**：
  ```powershell
  .\scripts\install_statusline.ps1 -Uninstall
  ```
- 如需完全还原配置，直接将备份文件 `~/.gemini/antigravity-cli/settings.json.bak` 覆盖回 `settings.json` 即可。
