# 04.1 · 消息与响应结构

模型接口是一次 HTTP JSON 请求换来一次 JSON 响应；本节教你认识两边的字段结构，并从响应中取出模型的可见文本。

这像在政务大厅办证：你按固定格式填申请表（请求体），窗口按固定格式给回执（响应体）。回执上"办理结果"印在第几栏，取决于这家窗口的格式——换一家窗口，同样的内容可能印在别处。写程序读取结果前，先看清这家窗口的回执格式。

## 先把三个新词说清

- **HTTP**：程序之间收发消息的一套文本协议，模型接口几乎都跑在它上面。一次**请求**（request）是你发出去的那份带格式的文本，一次**响应**（response）是对方回来的那份；请求和响应各自有"头部"（描述这次通信的元信息，比如内容类型、密钥）和"主体"（真正装数据的部分）。
- **POST**：HTTP 里"我把一份数据交给对方处理"的动作类型。模型调用用 POST，因为请求体里装着要生成的内容；GET 只是"取一份现成的资源"。
- **端点（endpoint）**：接收请求的服务地址，比如 OpenAI 兼容风格的 `/chat/completions`。

**响应体（body）里装的是 JSON**——一种把对象、数组、字符串、数字、布尔值写成文本的数据格式；本节所有样本都以 JSON 呈现。

## 为什么先学字段结构

第 03 章教你把任务写成可检验的任务书；本节解决下一个问题：任务书怎样发给模型、结果怎样回来。提示写得再好，程序不知道从哪个字段取文本，后面的一切校验都无从谈起。角色的含义与写法在[第 03.2 节](../prompt-design/roles-and-few-shot.md)已经讲过，这里只关心**接口上的数据结构**。契约本身的最小摘要（四个字段、一句话依赖规则与演示工单的期望输出）写在[本章 README](./README.md)的"贯穿案例"一节，只读过 02 也能直接做本节示例。

## 一次请求里有什么

以 README 里那条 NoteFlow 工单为例（模型 ID 与文本全为虚构教学数据）。程序向 OpenAI 兼容风格的接口 POST 的请求体，完整长这样：

```json
{
  "model": "demo-model-x",
  "messages": [
    {
      "role": "system",
      "content": "你是 NoteFlow 客服台的分诊助手。读一条工单，只输出一个 JSON 对象，包含 category、urgency、summary、needs_human 四个字段，不要输出其他文本。判定规则与第 03 章任务书一致。"
    },
    {
      "role": "user",
      "content": "登录时一直提示验证码错误，账号进不去，已经试了半个小时。"
    }
  ],
  "temperature": 0.2
}
```

这份请求体与 [api_samples.py](./examples/api_samples.py) 的 `REQUEST_OPENAI_STYLE` 逐字段一致（后者还多带一个 `response_format`，那是 04.4 的主题）。

`messages` 是消息列表，每条消息有 `role`（角色）和 `content`（内容）。system 提示放在哪里各家不同：OpenAI 风格放在 `messages` 里；Anthropic Messages 接口用**顶层的 `system` 参数**，`messages` 里只有 `user` 和 `assistant`。[Anthropic Messages 参数说明](https://platform.claude.com/docs/en/api/messages/create)（核对日期 2026-11-13）

OpenAI 兼容风格把请求体 POST 到 `/chat/completions`；百炼也提供自己的原生接口，字段与地址都不同。[百炼 OpenAI 兼容 Chat 接口参考](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions/)、[百炼原生 Qwen API 参考](https://help.aliyun.com/zh/model-studio/qwen-api-reference)（核对日期 2026-11-13）

## 一次响应里有什么

同一次分诊，两种接口风格的响应结构完全不同，但**装可见文本的位置不一样**。OpenAI Chat Completions 风格（虚构样本，与 `RESPONSE_OPENAI_OK` 逐字一致）：

```json
{
  "id": "chatcmpl-demo-1",
  "object": "chat.completion",
  "model": "demo-model-x",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "{\"category\": \"bug\", \"urgency\": \"high\", \"summary\": \"无法登录，验证码持续报错\", \"needs_human\": true}"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {"prompt_tokens": 312, "completion_tokens": 41, "total_tokens": 353}
}
```

可见文本在 `choices[0].message.content`。**`finish_reason`** 说明生成为何结束：`stop` 是自然结束或命中停止条件，`length` 是达到输出上限被截断，还可能是 `tool_calls`、`content_filter` 等。**`usage`** 是本次请求的 token 用量，用于成本核算。[OpenAI Chat Completions 参考](https://developers.openai.com/api/reference/resources/chat)（核对日期 2026-11-13）

Anthropic Messages 风格（虚构样本，与 `RESPONSE_ANTHROPIC_OK` 逐字一致）：`content` 不是字符串，而是**块（block）数组**，文本在 `type: "text"` 的块里；结束原因叫 `stop_reason`（如 `end_turn`、`max_tokens`、`refusal`）；用量字段叫 `input_tokens` / `output_tokens`。

```json
{
  "id": "msg_demo_1",
  "type": "message",
  "role": "assistant",
  "model": "demo-model-y",
  "content": [
    {
      "type": "text",
      "text": "{\"category\": \"bug\", \"urgency\": \"high\", \"summary\": \"无法登录，验证码持续报错\", \"needs_human\": true}"
    }
  ],
  "stop_reason": "end_turn",
  "usage": {"input_tokens": 312, "output_tokens": 41}
}
```

| 要读的信息 | OpenAI 风格 | Anthropic 风格 |
|---|---|---|
| 可见文本 | `choices[0].message.content`（字符串，可为 null） | `content[]` 中 `type=="text"` 块的 `text`，可能有多块 |
| 结束原因 | `choices[0].finish_reason` | `stop_reason` |
| 用量 | `usage.prompt_tokens` 等 | `usage.input_tokens` 等 |
| 推理内容 | 部分服务另有字段（如百炼思考模式的 `reasoning_content`） | `type=="thinking"` 块 |

同一个信息，两家字段名不同、层级不同、类型也不同。**不存在各家统一的响应格式**；写解析代码前先查所用服务的当前字段表。

## 从响应到对象：中间值有三站

很多初学者以为"响应里就是一个对象"。实际走的路线有三站，每一站都可能出问题，所以 04.5 才要分层。以上面 OpenAI 样本为例，中间值逐字如下：

第 1 站，从 `choices[0].message.content` 取出的**是一段字符串**（注意它带引号、里面的引号被 `\"` 转义）：

```text
{"category": "bug", "urgency": "high", "summary": "无法登录，验证码持续报错", "needs_human": true}
```

第 2 站，把这段字符串交给 `json.loads`，才得到一个**真正的对象**：

```python
>>> data = json.loads(content)
>>> type(data), data
(<class 'dict'>, {'category': 'bug', 'urgency': 'high',
                  'summary': '无法登录，验证码持续报错', 'needs_human': True})
```

第 3 站才是字段级检查：`data["needs_human"]` 现在是布尔 `True`，而不是字符串 `"true"`——两者的区别在 04.4 与 04.5 里是两层不同的失败。Anthropic 样本走同样三站，只是第 1 站要从 `content[]` 里把 `type=="text"` 的块挑出来拼接（可能有多块）。

**如果模型输出被截断**，第 2 站就会直接抛异常：示例的截断样本（演示第 2 段）取出的字符串是 `{"category": "bug", "urgency": "hi`，`json.loads` 报错。这说明"取到文本"和"取到可用结果"是两件事。

## 响应里的四种内容要分开对待

一条响应可能同时携带四类性质不同的内容，程序不能混着读：

1. **可见回答文本**——本节的提取目标，进入后续校验（[04.4](./structured-output.md)、[04.5](./validation-and-errors.md)）。
2. **推理内容**——思考模式下单独返回的中间文字（`reasoning_content` 或 thinking 块）。它不是回答的一部分，提取文本时不要并入；能否看到、以什么字段返回，取决于接口约定，这在[第 02.5 节](../llm-foundations/reasoning-vs-visible-output.md)已有原则，本节只看字段位置。演示里 `RESPONSE_OPENAI_WITH_REASONING` 的 `reasoning_content` 与可见文本分开返回，`RESPONSE_ANTHROPIC_WITH_THINKING` 的 thinking 块单独计数（`thinking_blocks = 1`），两条路径拼出的可见文本与非思考样本逐字相同。
3. **工具请求**——`content` 为 null、另附 `tool_calls`（OpenAI 风格）或 `tool_use` 块（Anthropic 风格）。这不是"提取失败"，而是另一条协议分支，处理归[第 05 章](../tool-calling/request-vs-execution.md)。演示样本 `RESPONSE_OPENAI_TOOLCALLS` 的提取结果就是 `text = None`，`problems` 里写明"content 为 null 且携带工具请求"。
4. **元数据**——`finish_reason`/`stop_reason`、`usage`、请求 ID 等。它们描述这次生成过程，判断截断、计费与排障都靠它们。

配套示例用 [model_api_parsing.py](./examples/model_api_parsing.py) 的 `extract_openai_completion` 与 `extract_anthropic_message` 演示四类内容的分离提取；[api_samples.py](./examples/api_samples.py) 提供全部虚构样本。

## 常见误区与答辩追问

| 追问／攻击点 | 应如何回答 | 底层原则 |
|---|---|---|
| `content` 是 null，解析代码报错了，是接口坏了？ | 不一定；携带工具请求时 content 可以为 null，应先判断分支再取字段。 | 响应结构是有分支的协议，不是单一模板。 |
| 两家接口都叫"消息"，解析函数可以共用吗？ | 不能直接共用；字段名、层级、类型都不同，最多共享你自己的中间表示。 | 兼容是逐字段核对出来的，不是名字相同就成立。 |
| 拿到响应文本，任务就完成了？ | 还没有；文本是否可解析、是否合规、是否业务正确，是 04.4／04.5 的分层检查。 | 提取成功与结果正确是不同验证目标。 |
| `content` 里的 JSON 和响应本身是什么关系？ | 响应体是外层 JSON，模型输出是**字符串字段里再嵌一层 JSON 文本**，必须二次解析才能拿到对象。 | 嵌套两层就有两次失败可能：取不到字段、解不开文本。 |

## 练习与参考检查

**就地练习（先做这个）**：下面这份虚构响应的 `choices[0]` 只有一个候选，`finish_reason` 是 `"tool_calls"`，`message.content` 为 `null`，`message.tool_calls` 有 1 项。请判断：(a) 可见文本在哪一步取不到？(b) 这是接口故障吗？(c) 你的提取函数应该返回什么？

参考结果：(a) 第 1 站——`choices[0].message.content` 本身就是 `null`，不是字符串；(b) 不是故障，这是协议的另一条分支：模型请求调用工具（本例是 `get_paper_record`），处理归第 05 章；(c) 应返回"文本为空 + 结构化的工具请求列表 + 一条说明性 problem"，像示例里 `extract_openai_completion` 那样返回 `(None, info)` 且 `info["tool_calls"]` 非空。理由：把它当解析失败去重试，会重复计费，还把协议规定的正确行为判成了错误。

1. 打开[百炼 OpenAI 兼容 Chat 接口参考](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions/)与 [Anthropic Messages 参数说明](https://platform.claude.com/docs/en/api/messages/create)，逐项核对上面的对照表，记录你核对的日期；两家文档若已变化，以文档为准。（外站核对，属附加练习）
2. 运行 `python3 content/model-api-structured-output/examples/api_samples.py`，观察第 2 段输出：同一次虚构分诊在两种响应风格里的提取结果，以及 `content` 为 null、拒答、截断三种分支。
3. 思考题：如果把 `reasoning_content` 并入回答文本再交给 04.4 的 JSON 解析，会发生什么？

参考要点：拼进去的那段中文推理不是 JSON 的一部分。多数接口把推理放在 `content` 之外的独立字段（演示样本 `RESPONSE_OPENAI_WITH_REASONING` 就是这样，`reasoning` 与 `text` 分开返回、互不覆盖），你并不需要拼接；一旦拼接成 `reasoning_content + content`，得到的字符串以"工单说账号进不去……"开头，`json.loads` 立刻报错。按 04.5 的归层，这是**自己造的解析层故障**，不是模型输出坏了——归错层会让人花半天去调模型。

## 自检

1. OpenAI 风格与 Anthropic 风格分别从哪里读出可见文本、结束原因和用量？
2. `content` 为 null 有哪两种不同含义？各自应走什么分支？
3. 为什么说"推理内容单独返回"是接口约定问题，而不是模型能力问题？
4. 从响应到可检查的对象要走哪三站？本节演示的截断样本卡在哪一站？

下一节：[调用参数](./call-parameters.md)。
