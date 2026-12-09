# MCP 配置库 (`mcp/`)

本目录统一沉淀跨 CLI 可复用的 **Model Context Protocol (MCP)** 服务配置模板、依赖说明与健康检查方法。

## 安全红线

- **严禁提交真实密钥**：本目录所有配置均命名为 `*.example.json`，凭据一律使用 `${ENV_VAR}` 占位符。
- **本地生效文件**：复制模板为 `*.local.json`（已被 `.gitignore` 忽略）或渲染到目标 CLI 的配置目录后填写真实环境变量。

## 已收录 MCP Server 索引

| Server 名称 | 用途说明 | 运行时依赖 | 所需环境变量 | 模板文件 |
| :--- | :--- | :--- | :--- | :--- |
| `filesystem` *(示例)* | 限制在指定工作区内的安全文件读写 | `npx` (Node.js) | 无 | [mcp_config.example.json](./mcp_config.example.json) |

## 新增 MCP 登记清单

新增一个 MCP Server 时，请确认完成以下 4 项：
1. 在模板 JSON 中补充脱敏后的配置块（可设置 `"disabled": true` 作为默认关闭项）。
2. 在上表登记用途、运行时依赖与所需环境变量。
3. 注明最小权限范围（例如限制可访问目录、只读模式等）。
4. 记录至少一条本地连通性或工具列表验证命令。
