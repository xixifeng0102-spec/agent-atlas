# 第 19 章 · 实现与维护 MCP 服务

服务端把一小块业务能力包装成可发现、可验证的接口。就像档案馆开放一个查档窗口，来访者可以按目录提出请求，馆员要校验来访资格，只交付允许公开的内容。

本章实现第 18 章所用的只读教学目录。学完能为工具和资源设计契约，判断错误应由谁处理，说明授权与下游凭据如何分离，并能列出兼容性测试。直接前置为[第 18 章](../mcp-client/README.md)和[第 24 章](../security-permissions/README.md)。

1. [工具与资源接口实现](./implement-tools-resources.md)
2. [错误处理与传输](./errors-and-transport.md)
3. [授权与凭据保护](./auth-and-credentials.md)
4. [兼容性与测试](./compatibility-testing.md)

## 实践入口

本机 Python 3.11.5 与官方 MCP Python SDK `2.0.0`。正文依照 `2026-07-28` 规范，并验证 `2025-11-25` 旧版。首次安装获取依赖。后续运行仅使用固定本地数据、进程内调用或 stdio。 [协议](https://modelcontextprotocol.io/specification/2026-07-28) · [SDK 固定版本](https://pypi.org/project/mcp/2.0.0/)

```sh
uv run --no-project --python 3.11 --with 'mcp==2.0.0' python -B content/mcp-server/examples/check_catalog.py
uv run --no-project --python 3.11 --with 'mcp==2.0.0' python -B content/mcp-client/examples/catalog_client.py --chapter19
```

第一条用 SDK 的进程内客户端核对[服务契约](./examples/check_catalog.py)，第二条通过第 18 章客户端把[服务文件](./examples/catalog_server.py)作为真实 stdio 子进程启动。HTTP、真实授权、网关策略及跨 SDK 兼容性属于未联调边界。远程部署的设计逐节给出，本地教材不开放端口或处理真实凭据。
