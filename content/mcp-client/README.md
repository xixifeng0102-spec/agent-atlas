# 第 18 章 · MCP：连接工具与资源

MCP 给应用一套发现和使用外部工具、资料与模板的通信规则。想象图书馆总台用同一套查阅单联系多个档案室。档案室告诉总台有哪些目录和服务，总台仍决定应该查哪里、哪份资料能给读者。

用一份虚构的教学目录练习接入。完成后能画出主机、客户端与服务端的职责，实际发现并调用一个 MCP 工具，区分本地和远程连接，并能解释版本、能力和授权三个边界。直接前置为[第 05 章](../tool-calling/README.md)。[第 24 章](../security-permissions/README.md)可供深化，本章会解释用到的授权概念。

1. [MCP 是什么、为何需要](./what-is-mcp.md)
2. [主机、客户端与服务端](./host-client-server.md)
3. [工具、资源与提示](./tools-resources-prompts.md)
4. [能力发现与连接生命周期](./discovery-and-lifecycle.md)
5. [本地与远程连接、授权边界](./transports-and-auth.md)

## 版本与演示

正文按 `2026-07-28` 规范讲解，同时识别 `2025-11-25` 握手流程。本机用 Python 3.11.5、官方 MCP Python SDK `2.0.0` 实测两版 stdio 交互。将[客户端](./examples/catalog_client.py)与[教学目录服务](./examples/catalog_fixture.py)下载到同一目录即可运行。首次安装获取依赖，脚本运行阶段通过本地进程管道通信，使用虚构记录，无需密钥。 [协议版本](https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning) · [Python SDK 固定版本](https://pypi.org/project/mcp/2.0.0/)

```sh
uv run --no-project --python 3.11 --with 'mcp==2.0.0' python -B content/mcp-client/examples/catalog_client.py
```

[完整客户端](./examples/catalog_client.py)验证能力发现、工具成功与缺记录、资源读取、模板展开和旧版握手兼容。远程 HTTP、OAuth、模型调用和界面接入在本章用流程说明，未联调。服务实现和发布是[第 19 章](../mcp-server/README.md)的独立练习。
