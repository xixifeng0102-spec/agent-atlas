# 18.4 · 能力发现与连接生命周期

能力发现让应用查清服务会说哪版协议、提供哪些类别，再按类别找具体能力。想象到陌生档案馆先看总服务牌，知道馆里有目录查询，再取查询业务清单。总服务牌、业务清单和你的借阅证各解决不同问题。

<a id="mcp-version-discovery"></a>

## 两代协议怎样开始通信

| 环节 | `2026-07-28` | `2025-11-25` |
|---|---|---|
| 了解服务 | 服务实现 `server/discover`，客户端可先询问支持版本、能力与服务信息 | 客户端发 `initialize`，服务响应支持版本与能力，然后客户端发 `notifications/initialized` |
| 约定版本 | 每个请求在 `_meta` 声明版本，HTTP 还带 `MCP-Protocol-Version`。若无共同支持版本就结束并提示 | 连接初始化得到双方可用版本。客户端若不支持服务选出的版本，应断开 |
| 正常操作 | 查所需列表，再使用所需工具或资源。各请求独立处理 | 完成握手后，在该连接中执行正常操作 |
| 结束 | 客户端取消订阅并关闭自己的传输资源，业务数据有单独生命周期 | 按传输关闭连接，依实现处理旧版会话生命周期 |

现代请求在 `params._meta` 中携带版本、客户端信息和 `io.modelcontextprotocol/clientCapabilities`。没有能力可声明时仍传空对象。客户端可直接发送业务请求，收到 `UnsupportedProtocolVersionError` 后根据服务返回的支持列表选双方都支持的版本再试。实际教学 SDK 默认会探测版本，示例再显式走一次旧模式。每种模式分别建立一次 stdio 连接。 [现代版版本规则](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning) · [旧版生命周期](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) · [固定 SDK 实现](https://github.com/modelcontextprotocol/python-sdk/blob/v2.0.0/src/mcp/client/client.py)

## 让客户端在变化中工作

能力标记 `tools` 表明服务支持工具类别，具体 `lookup_title` 来自 `tools/list`。列表可能分页，先根据游标把当次所需列表翻完。支持变更通知时可订阅并刷新。即使允许缓存，也要绑定服务和当前授权范围，重新连接或收到变更信号后按应用策略更新。能力与列表仅说明服务声明和当时可发现的内容，真正调用需经过权限校验。 [MCP 官方架构与发现流程](https://modelcontextprotocol.io/docs/2026-07-28/learn/architecture)

本节脚本在 `async with` 退出时释放连接。假设调用等待超时，先按连接故障处理，提示该次结果未知。只读查询且预算充足可有限重试。带写入的工具需先查操作结果或使用可去重的业务标识。网络连接可失败于服务执行之后、回执到达之前。若服务进程退出、版本不兼容、类别不可用，分别登记原因，别给用户伪造一条「未找到记录」。

## 自检

1. `server/discover` 宣布支持工具，下一步怎样得知实际的工具名？
2. 在新版收到版本不支持的响应，以及在旧版收到版本不兼容的握手响应，分别如何处理？
3. 客户端断开时，如何确认某次带写入的工具是否生效？
