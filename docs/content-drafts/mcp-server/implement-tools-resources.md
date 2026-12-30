# 19.1 · 工具与资源接口实现

接口让客户端知道可以向服务索取什么、该怎么填写参数、会拿到哪些数据。想象档案馆定了一张查档单。编号写错时退回改正，编号正确但没这条记录时登记「查无」。馆员自由换柜子也不影响表单用法。

<a id="mcp-server-contract"></a>

## 开放一项有边界的查询

[服务示例](./examples/catalog_server.py)用 SDK 的 `MCPServer` 声明三项接口。Python 的装饰器会将函数注册到对应的接口类别。

| 接口 | 输入契约 | 输出契约 |
|---|---|---|
| `@server.tool()` 注册 `lookup_title` | 必填字符串 `record_id`，匹配 `^paper-[0-9]{3}$` | JSON 结构化结果含 `record_id`、`title` |
| `@server.resource(...)` 注册借阅规则 | 固定 URI `catalog://policy/borrowing` | MIME 类型 `text/plain`，正文为借阅政策 |
| `@server.prompt()` 注册复核提纲 | 必填字符串 `record_id` | 返回填入编号的模板消息 |

输入约定由 SDK 按类型信息生成 JSON Schema（描述 JSON 允许结构的规范）。输出使用 `Entry` 模型描述字段。在 [进程内检查](./examples/check_catalog.py)中读取实际暴露的 `input_schema` 和 `output_schema`，再比较 `paper-002` 的返回对象。协议有文本内容和结构化数据两种载体。业务应用读取结构化字段，展示层则可选择适合用户的内容。 [工具规范](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) · [资源规范](https://modelcontextprotocol.io/specification/2026-07-28/server/resources)

### 从参数校验走到业务校验

`bad-id` 在输入校验阶段被拒。形状合格的 `paper-007` 进入处理函数，固定目录中查不到，函数给出 `NOT_FOUND`。服务只返回标题和编号。将来数据表增加联系人时，使用明确的输出模型可以避免把新字段自动暴露给客户端。

练习加一条规则资源 `catalog://policy/opening-hours`，返回一段营业时间。验证原有 URI 仍可读，再核对新旧资源的 MIME 类型和正文。若改成根据编号读取动态资源，应用要先把编号限定到已知目录，并在读取时复核权限。资源 URI 说明标识方法，任意用户输入不直接变成文件路径。

## 自检

1. `bad-id` 和 `paper-007` 分别在哪一层失败？
2. 目录标题和借阅规定，为什么采用两种接口形态？
3. 如果内部记录新增 `contact_email`，怎样让接口继续只暴露约定字段？
