# 04.3 · 流式输出

流式返回把一次响应拆成陆续到达的增量；本节用逐段到达的例子区分**字节块、SSE 事件、文本增量**三层，说明中断时"已收到的部分"为什么不能当完整结果，并给出**一次流式响应要过四条门槛才算完成**的判定。

这像听电台直播念一封信：句子一句一句播出来，你可以边听边记录；但在主持人说"信读完了"之前，你不知道信是否完整，也不能把半句"我要求退……"当成全文。非流式调用则是等整封信誊写好后一次性递给你。

## 先把三个新词说清

**流式（streaming）**：请求发出后服务端不憋到全部生成完，而是边生成边把小块数据推给你；接口上通常是一个长连接，HTTP 响应体一直在往里写。

**SSE（Server-Sent Events，服务端推送事件）**：一种跑在 HTTP 上的文本协议，服务端连续发回若干行，每行形如 `字段名: 值`，**一个空行表示一个事件结束**。OpenAI 兼容接口与 Anthropic 接口都用它承载流式输出。

**增量（delta）**：一个事件里携带的那一小段新增文本；它不是完整回答的切片，而是"再往后写这么几个字符"。

## 为什么需要流式

长回答按非流式等待，用户会盯着空白屏幕几十秒。流式让首段文字先到达，边生成边显示。本章只关心**形态与解析**：生产环境的断线重连、传输层选型归[第 28 章](../deployment/README.md)，界面上如何逐字呈现归[第 16 章](../human-collaboration-ux/README.md)；本节不实现一套网络框架。

## 三层结构：字节块、事件、文本增量

从网线到屏幕要穿过三层，每层的"块"互不对齐：

| 层 | 单位 | 关键点 |
|---|---|---|
| 字节块 | 网络分块 | 切分位置任意，**可能把一个 3 字节的中文字符切成两半**，也可能切在 CRLF 的中间；单块可能不是合法 UTF-8 |
| SSE 事件 | 若干 `字段名: 值` 行 + 一个空行 | 协议单位；每个事件的 data 通常是一段 JSON 或 `[DONE]` 标记 |
| 文本增量 | 事件里的 content 片段 | 内容单位；**单个增量可以切断 JSON、切断词语**，只有拼装完才是完整文本 |

OpenAI 兼容风格：增量在 `choices[0].delta.content`，结束块携带 `finish_reason`，最后以 `data: [DONE]` 收尾；开启 `stream_options: {"include_usage": true}` 时，用量在末尾单独的块里。[百炼 OpenAI 兼容 Chat 接口参考](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions/)、[OpenAI 参考](https://developers.openai.com/api/reference/resources/chat)（核对日期 2026-11-13）

Anthropic 风格：事件带显式名字，按固定顺序出现——`message_start`（含 `input_tokens`）→ `content_block_start` → 若干 `content_block_delta`（`text_delta` 携带文本增量）→ `content_block_stop` → `message_delta`（携带 `stop_reason` 与 `output_tokens`）→ `message_stop`；期间可能穿插 `ping`，出错则有 `error` 事件。**判断流是否完整，要看结束事件，不是看"没有更多数据"**。[Anthropic 流式文档](https://platform.claude.com/docs/en/build-with-claude/streaming)（核对日期 2026-11-13）

## 解析器的输入前提：任意切分的 UTF-8 字节块

本节的示例函数 `parse_sse_stream(byte_chunks)` 收的是**可迭代的 `bytes`**，切分位置完全任意——可以落在一句中文字符中间、JSON 字符串中间，甚至落在 CRLF 的两个字节之间。**不是"完整 SSE 事件文本"**：真实网络不会替你对齐事件边界，把输入前提写成"来一段完整事件"等于把最难的一部分假设掉了。

它按 [WHATWG SSE 规范](https://html.spec.whatwg.org/multipage/server-sent-events.html#parsing-an-event-stream)的解析算法实现（核对日期 2026-11-13），四条规则值得逐条看清，因为它们各自对应一种静默错误：

1. **行结束符可以是 LF、CRLF 或 CR**，且 CRLF 可能跨字节块出现。实现里读到 CR 时先挂起，等下一个字符确认：是 LF 就并成一个行结束符，是别的就按独立 CR 处理。只做 `split("\n")` 的写法会在 CRLF 流的每行尾部留一个 `\r`，把两条完整事件合成一条错数据。
2. **只有在空行处才派发事件**。流结束时仍挂在缓冲区里的内容**不伪造事件**，只把结果标记为 `incomplete=True`。收到 `data: [DONE]` 但没等到空行，不代表真的收到了终止标记——补两个换行让它"看起来收齐了"，就是把一次断线伪装成一次正常完成。
3. **字段冒号后只移除一个可选空格**，其余原样保留。所以 `data:  hello  ` 的值是 `" hello  "` 而不是 `"hello"`；数据里的空格可能是内容的一部分，`.strip()` 会吃掉它。
4. 同一事件的多个 `data:` 行按规范用换行拼接。

**明确超出本章范围**（不是"不必实现"，而是本示例刻意不管）：`id:`、`retry:` 字段的重连语义、`Last-Event-ID` 续传、UTF-8 BOM 去除、注释行的其他用途。注释行会被忽略，`id:`/`retry:` 只被当作"不影响事件内容"的字段跳过；把它们做成正确的重连逻辑属于第 28 章。

## 完整案例：把切碎的分诊输出还原回来

配套示例（[api_samples.py](./examples/api_samples.py) 第 3 段，解析在 [model_api_parsing.py](./examples/model_api_parsing.py)）把同一次虚构分诊响应编码成 SSE 文本（共 761 字节）后，**按每 9 个字节强行切碎**：

- 得到 **85 个字节块**，其中 **4 块单独不是合法 UTF-8**——切分点落在了"验""码"等多字节字符中间；
- 增量解码器把字节流还原为 **10 个事件**，`incomplete=False`，`[DONE]` 收到；拼装 `delta.content` 后的文本与非流式响应 `TRIAGE_JSON` **逐字一致**，`finish_reason="stop"`，`usage` 的 `total_tokens` 为 353；
- 把字节块大小改成 1、3、64、4096，事件序列与拼装结果都不变（测试 `test_chunk_size_does_not_change_events` 逐档断言）：解析正确性不应依赖网络怎么切；
- 每个增量片段（如 `{"categ`）单独都不是合法 JSON——测试里专门验证了 `json.loads('{"categ')` 必然抛错。**对增量逐个做 JSON 解析是错误的用法**。

Anthropic 风格同样演示一遍（每块 7 字节）：还原 **10 个事件**，`message_start` 与 `message_stop` 都收到，`stop_reason="end_turn"`，`usage` 为 `{"input_tokens": 312, "output_tokens": 41}`，拼装文本与非流式一致。

## 完成门槛：四条全过才接受这一次响应

"拼出来的文本能解析"不是完成标准。示例用 `openai_stream_ready(info, incomplete)` / `anthropic_stream_ready(info, incomplete)` 给出四条**缺一不可**的门槛：

| # | 条件 | OpenAI 风格依据 | Anthropic 风格依据 |
|---|---|---|---|
| 1 | 事件流无残片 | `incomplete is False`（没有被空行终止的悬挂内容） | 同左 |
| 2 | 收到终止标记 | 出现过 `data: [DONE]` | 出现过 `message_stop` |
| 3 | 结束原因允许完成 | `finish_reason == "stop"` | `stop_reason == "end_turn"` |
| 4 | 无解析/协议错误 | `info["problems"]` 为空（含 error 事件、多候选、终止后的数据） | 同左 |

四条全过，才把拼装文本交给 [04.5](./validation-and-errors.md) 的三层判定；任一不过，已收到的增量只用于展示进度或排障，**不进入分诊结果**。工具请求、拒答、截断都可能凑出一段碰巧能解析的文本，门槛就是拦这三种情况的。

演示里跑到的八个分支（数字来自 `api_samples.py` 第 3 段实际输出）：

| 分支 | 现象 | 门槛结果 |
|---|---|---|
| ① 正常流（OpenAI） | 10 事件、无残片、`[DONE]`、`stop`、无 problems | `accepted=True`，随后三层判定 `layer=ok` |
| ② 正常流（Anthropic） | 10 事件、无残片、`message_stop`、`end_turn` | `accepted=True`，随后 `layer=ok` |
| ③ 连接中断（只喂前 14 个字节块） | 只派发 **1 个**完整事件（开头的空 content 块），拼装文本为空，`incomplete=True`，`finish_reason=None` | `accepted=False`，**三条阻断**：残片／未收到 `[DONE]`／结束原因不是 `stop` |
| ④ 文本已完整但没收到 `[DONE]` | 拼装文本与非流式**逐字相等**、`json.loads` 能过，`done=False` | `accepted=False`，阻断理由只有一条："未收到 [DONE] 终止标记：流尚未结束" |
| ⑤ `[DONE]` 收到但 `finish_reason=length` | 文本停在 `{"category": "bug", "urgency": "high", "summary": "无法登` | `accepted=False`：结束原因为 `'length'` |
| ⑥ 流中出现 `error` 事件 | 文本仍然完整、`done=True` | `accepted=False`：problems 里记了这条 error 事件——只看 `[DONE]` 的调用方会把它当成功 |
| ⑦ Anthropic `stop_reason=max_tokens` | `message_stop` 收到，文本停在 `{"category": "bug", "urgency"` | `accepted=False`：`stop_reason` 不是 `end_turn` |
| ⑧ `message_stop` 之后又补一条 `message_delta`（想把 ⑦ 改成 `end_turn`、用量写成 9999） | `stop_reason` **仍是 `max_tokens`**，`usage` 仍是 `{"input_tokens": 312, "output_tokens": 8}` | `accepted=False`，**两条阻断**：结束原因不过 + problems 记了"message_stop 之后仍有事件" |

④ 与 ⑥ 说明门槛不能被"能解析"替代——两条分支的文本都完全正确，门槛仍各自拦下一条依据。③ 说明残片为什么必须保留 `incomplete=True`：那 126 字节里**根本没有 `[DONE]`**，能派发的只有开头那一个完整事件，剩下的悬挂内容一旦被补上换行"收尾"，就会变成一条从没收发过的事件（⑧ 是同一条流被追加改写的情形，③ 是中断的情形，两回事）。

## 还要注意的三条边界

- 工具请求的流式增量（OpenAI 的 `tool_calls` 分片、Anthropic 的 `input_json_delta`）携带的是**部分 JSON 字符串**，同样只能在块结束后整体解析；Anthropic 示例把这类片段只计数不解析（`partial_tool_json_blocks`）。请求与执行的分工归[第 05 章](../tool-calling/request-vs-execution.md)。
- 多候选：组装函数只处理 `choices` 里 `index==0` 的候选。同一事件里出现 index 1 说明请求是 `n>1`，那是**两个不同的答案**，不是同一段的续写——本示例不拼接，而是记一条 problem 并忽略其文本。把 index 0 的"A"和 index 1 的"B"拼成"AB"是隐蔽的错误：它看起来完全像一段正常增量。
- **终止标记之后的任何数据一律不采信**：不追加进文本，不改 `usage`，也不改结束原因（`finish_reason` / `stop_reason`），并记一条 problem。保护写在**事件入口**而不是只写在文本增量分支上——只在 `content_block_delta` 处设防，尾随的 `message_delta` 仍能把 `max_tokens` 改写成 `end_turn`、把用量覆盖成一个凭空的大数字，一条截断响应就这样"洗"成正常完成（演示 ⑧）。终止标记后还有数据，本身就说明这条流不可信。

## 常见误区与答辩追问

| 追问／攻击点 | 应如何回答 | 底层原则 |
|---|---|---|
| 每个 chunk 直接 `json.loads`，报错就跳过？ | 增量可以切断 JSON 和 UTF-8 字符；必须先按协议还原事件、拼装文本，再解析一次。 | 三层的"块"互不对齐，各层只做各层的事。 |
| 流停了就是结束了？ | 不是；要看 `[DONE]`／`message_stop` 与 `finish_reason`/`stop_reason`。连接中断和正常结束必须区分。 | 完成状态由协议的结束标记定义，不由"没数据了"定义。 |
| 拼好的文本能 `json.loads` 成功，就能当分诊结果？ | 不能。缺终止标记、`length`/`max_tokens`、`tool_calls`/`refusal` 都可能凑出可解析文本；先过四条门槛，再谈内容判定。 | 传输层的完成与内容层的正确是两个独立问题。 |
| 残片补个换行让解析器收尾，有什么后果？ | 会把断线伪装成完成：悬挂内容被"发明"成一个事件，末尾残片 `data: [DONE]` 补上换行后更直接报告收到终止标记，丢失的那段文本永远不会被追究。 | 宁可报告 incomplete，也不发明事件。 |
| `message_stop` 之后又来一条 `message_delta`，要不要按最新值更新？ | 不要。消息已经按协议结束，之后的事件一律不采信，只记 problem；否则一条尾随事件就能把 `max_tokens`/`refusal` 改成 `end_turn`。 | 完成状态由结束事件定义，不由最后到达的数据定义。 |
| 流式比非流式更快拿到正确结果？ | 首字更早，但总生成量与正确性不变；截断、拒答照样可能发生。 | 流式改变到达方式，不改变生成过程。 |

## 练习与参考检查

**就地练习**：某次 OpenAI 风格流式调用收到 12 个事件，最后一个是 `data: [DONE]` 且**由空行终止**，`incomplete=False`、`problems` 为空，但最后一个带 `choices` 的事件里 `finish_reason` 是 `"length"`，拼装文本恰好是一个合法 JSON 对象。请判断：(a) 四条门槛各有几条通过？(b) 该不该把这条结果写进工单系统？

参考结果：(a) 三条通过（无残片、收到终止标记、无协议问题），第 3 条不过——`finish_reason` 是 `length` 而不是 `stop`。(b) 不该。`length` 表示生成被输出上限切断，"恰好能解析"只说明切断点碰巧落在语法完整的位置（本演示的 ⑤ 分支就切在字符串中间，那是另一种情况）；正确动作是记录截断、按 04.2 调大上限或缩小任务后重新请求，而不是把残缺结果当成功入库。

1. 运行 `python3 content/model-api-structured-output/examples/api_samples.py`，对照第 3 段输出的八个分支，指出"字节块不完整"与"事件完整"分别由哪个函数的哪个返回值负责（提示：`parse_sse_stream` 的 `incomplete`，与门槛第一条依据）。
2. 打开 [WHATWG SSE 规范的事件流解析一节](https://html.spec.whatwg.org/multipage/server-sent-events.html#parsing-an-event-stream)，核对本节四条解析规则（行结束符、空行派发、冒号后单个可选空格、多 data 行拼接）；再看 [Anthropic 流式文档](https://platform.claude.com/docs/en/build-with-claude/streaming) 核对事件顺序与 `usage` 出现的位置，各记录核对日期。（外站核对，属附加练习）
3. 思考题：如果流中断发生在 `message_delta`（携带 `stop_reason`）之后、`message_stop` 之前，你会把这次输出当完整还是残缺？

参考要点：残缺。按 Anthropic 流式文档，`message_stop` 才是这条消息的结束事件；少了它，门槛第 2 条不过，哪怕 `stop_reason` 已经是 `end_turn`、文本也拼全了。此时已收到的增量可用于展示"生成中断"，但不能进入分诊结果分支——把它当完成，就等于用"看起来像"替代了协议规定的终止依据。

## 自检

1. 字节块、SSE 事件、文本增量分别是什么单位？哪一层可能出现半个中文字符？
2. `parse_sse_stream` 的输入前提是什么？为什么不能写成"完整 SSE 事件文本"？
3. 完成门槛四条分别是什么？工具请求、拒答、截断各会被哪一条拦住？
4. 为什么未收尾的残片必须保持 `incomplete=True` 而不许补全？

下一节：[JSON Schema 与结构化输出](./structured-output.md)。
