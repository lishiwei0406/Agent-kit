# 测试报告与参数记录：项目治理规范升级与资产目录初始化

- **测试时间**：2026-12-09 16:23:00 +08:00
- **测试环境**：Windows / PowerShell 5.1 / Python 3
- **对应实现**：[implementation.md](./implementation.md)

## 1. 测试参数与输入样例

- **MCP 模板校验目标**：`mcp/mcp_config.example.json`
- **Git 忽略规则校验目标**：`mcp/test.local.json`、`.env`
- **StatusLine 冒烟 Payload**：
```json
{"model":{"display_name":"Gemini 4 Neon","effort":"medium"},"workspace":{"current_dir":"D:\\Project\\workspace\\jdcloud\\agent-kit"},"context_window":{"used_percentage":42,"total_input_tokens":12400,"total_output_tokens":3100}}
```
- **Title 冒烟 Payload**：
```json
{"agent_state":"idle","workspace":{"current_dir":"D:\\Project\\workspace\\jdcloud\\agent-kit"}}
```

## 2. 执行命令与结果

| 用例编号 | 测试场景 | 执行命令 | 关键指标（退出码 / 输出） | 结果 |
| :--- | :--- | :--- | :--- | :--- |
| TC-01 | MCP JSON 模板语法校验 | `python -c "import json; ..."` | exit 0 / `[ok] mcp_config.example.json valid` | PASS |
| TC-02 | 本地敏感文件忽略规则 | `git check-ignore -v mcp/test.local.json .env` | exit 0 / 均命中 `.gitignore` 规则 | PASS |
| TC-03 | StatusLine 回归冒烟 | `... \| python .\antigravity-cli\statusline\statusline.py` | exit 0 / 双行正常渲染 | PASS |
| TC-04 | Title 回归冒烟 | `... \| python .\antigravity-cli\statusline\title.py` | exit 0 / `● IDLE │ agent-kit`（单行无 ANSI） | PASS |

## 3. 验收结论与遗留项

- **结论**：全部通过，已满足本地提交标准。
- **遗留项**：后续随着 `mcp/` 和 `agents/` 资产增多，可考虑补充跨 CLI 的自动同步脚本（类似 `sync_skills.ps1/.sh`）。
