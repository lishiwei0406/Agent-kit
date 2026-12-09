# 任务计划：项目治理规范升级与资产目录初始化

- **创建时间**：2026-12-09 16:20:02 +08:00
- **任务标识**：`2026-12-09_project-governance-and-structure`
- **状态**：已确认方案，执行中

## 1. 背景与目标

将 `agent-kit` 从“CLI 状态栏与零散工具仓库”升级为个人专属的 **AI Agent 工程资产库**，统一沉淀与管理：
- **Skills**（可复用技能）
- **MCP**（Model Context Protocol 服务配置与脱敏模板）
- **Agents**（角色定义、系统提示词、子智能体模板与协作规则）
- **CLI 模块**（`antigravity-cli/`、`claude-code/`、`codex/`）

并在 `AGENTS.md` 中固化资深架构师协作模式、复杂任务 `docs/` 文档化管理机制以及 Git 本地优先提交规范。

## 2. 方案对比与决策记录

| 决策项 | 备选方案 | 最终选定 |
| :--- | :--- | :--- |
| 顶层资产目录 | A. 顶层平铺 `skills/` + `mcp/` + `agents/` + `docs/`<br>B. 归入 `shared/{skills,mcp,agents}/` | **方案 A**（与现有 `skills/` 一致，脚本同步路径最直接） |
| 任务归档结构 | A. `docs/YYYY-MM-DD_<slug>/` 拆分为 `plan.md`、`implementation.md`、`test-report.md`<br>B. `docs/YYYYMMDD-HHMM_<slug>/` 三文件<br>C. 单文件 `record.md` | **方案 A**（结构清晰，便于按阶段追踪和检索；同日多任务可加序号或 `-HHMM` 后缀） |
| 本次落地范围 | A. 更新 `AGENTS.md` + `README.md` + 初始化骨架与模板 + 首份归档<br>B. 仅更新 `AGENTS.md` | **方案 A** |

## 3. 实施步骤

1. 更新 `AGENTS.md`：写入架构师角色准则、复杂任务判定与 `docs/` 归档流程、Skills/MCP/Agents 三类资产规范、安全脱敏红线、Git 本地优先提交策略与日常维护规范。
2. 初始化顶层资产与文档骨架：
   - `mcp/README.md`、`mcp/mcp_config.example.json`
   - `agents/README.md`、`agents/example-agent.md`
   - `docs/README.md`、`docs/_templates/{plan.md,implementation.md,test-report.md}`
3. 更新顶层 `README.md`，登记新目录与资产入口。
4. 补齐本次任务的 `implementation.md` 与 `test-report.md`，运行静态/格式检查，并**仅本地 `git commit`（不 `git push`）**。

## 4. 风险与约束

- **敏感信息红线**：`mcp/` 下仅允许提交 `.example.json` / 占位符模板（如 `${API_KEY}`），严禁提交真实 Token、密钥或内网地址。
- **Git 推送边界**：完成后必须停留在本地提交态，等待用户明确指令再推送远端。
