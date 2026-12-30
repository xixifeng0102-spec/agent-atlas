# 18.3 · 工具、资源与提示

MCP 用工具做操作，用资源提供可定位的资料，用提示提供可选的交互模板。就像到档案馆，可以请柜员查一个编号，读阅览规则，或领取统一的复核提纲。

| 类型 | 教学目录示例 | 发现／使用 | 应用如何使用结果 |
|---|---|---|---|
| 工具（tool） | `lookup_title(record_id)` | `tools/list`／`tools/call` | 校验工具参数，检查执行结果，按任务提取字段 |
| 资源（resource） | `catalog://policy/borrowing` | `resources/list`／`resources/read` | 按 URI（资料标识）读取规则，保留出处 |
| 提示（prompt） | `review_outline(record_id)` | `prompts/list`／`prompts/get` | 将展开后的消息呈现为可选模板，应用按信任边界决定如何使用 |

工具常由模型建议，资源通常由应用管理，提示设计为由用户选择。主机可以设计合适的交互方式。查询操作可以是只读工具，因为它按参数执行逻辑并返回结果。直接读取已知规则则用资源，免得让模型负责猜参数。 [MCP 官方原语说明](https://modelcontextprotocol.io/docs/2026-07-28/learn/architecture#primitives)

## 运行一次完整读取

运行[客户端](./examples/catalog_client.py)会先找到 `lookup_title`，查到 `paper-001` 的结构化标题。资源读取返回「借阅须另向教学柜台申请」的正文。模板展开后得到「为教学记录 paper-001 拟一份复核提纲……」，由调用者控制下一步。示例使用代码选定调用，没有模型决策环节。参照第 05 章的机制，由模型建议工具时，主机在执行前验证允许范围、工具名和参数，执行后检查回执，再整理进上下文。 [第 05 章](../tool-calling/README.md) · [Python SDK 客户端](https://py.sdk.modelcontextprotocol.io/client/)

故意查 `paper-007`，调用收到了响应，工具结果的 `is_error` 为真。Python SDK 的 `structured_content` 与 `is_error` 是 Python 字段名，线上的 JSON 字段分别是 `structuredContent` 与 `isError`。对于成功内容，主机还要校验字段和用途。提示模板、资源文本和工具描述均来自外部服务，进入上下文时保留来源和信任级别。 [MCP 工具结果](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)

## 自检

1. 已知规则的 URI 时，哪个操作可取到正文？按编号查询记录又走哪个操作？
2. 用户选择「复核提纲」后，`prompts/get` 返回的是哪类数据？谁决定如何使用？
3. `tools/call` 收到 `isError: true` 时，能否把它当成查到记录？
