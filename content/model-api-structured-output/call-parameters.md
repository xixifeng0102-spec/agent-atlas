# 04.2 · 调用参数

请求体里除消息之外的参数控制"用哪个模型、输出多随机、最多生成多少、遇到什么停下"；每个参数的名称、范围和支持情况必须按实际使用的服务与版本核对。

这像租车：不同厂商、不同年款的车都有"定速巡航"拨杆，但操作方式和限速逻辑各不相同。上车前翻这辆车的说明书，比背熟任何一款车的操作都可靠。

## 先把两个新词说清

**SDK（software development kit，软件开发工具包）** 是官方提供的编程库，比如 OpenAI、Anthropic、百炼的 Python 包。它替你拼好 HTTP 请求、带上密钥头部、解析响应。**SDK 不改变接口本身**：库里的参数最终仍要落到服务端支持的字段上，版本不同、封装不同，行为可能和直接发 HTTP 请求不一样（04.4 讲 Anthropic 结构化输出时就会遇到这个差别）。

**API 版本**是接口行为的开关，通常写在请求头里（如 `anthropic-version: 2026-10-21`）。同一套参数名在不同版本下含义可能不同——这是本节反复强调"按版本核对"的原因。

## 为什么参数不能凭印象写

温度对输出的影响、采样的原理在[第 02.1 节](../llm-foundations/tokens-and-sampling.md)已经讲过；本节只关心接口事实：**同一个参数名在不同服务、甚至同一服务的不同版本里，含义、范围、默认值都可能不同，有的干脆被移除**。凭印象写参数，轻则 400 报错，重则静默用了与你预期不同的行为。

## 四个常用参数分别控制什么

**model（模型 ID）** 指定这次请求用哪个模型。它是具体的计费与行为单位：同一服务下不同模型 ID 支持的参数、上下文长度、能力都不同。下一章"记录实际模型 ID 和日期"的要求（见[第 05.2 节的在线模式](../tool-calling/request-vs-execution.md#live-call)）同样适用于本章。

**temperature / top_p（采样参数）** 控制输出随机性，原理见 02.1。接口事实（核对日期 2026-11-13）：

- OpenAI Chat Completions：`temperature` 默认 1，范围 0–2；`top_p` 默认 1。[OpenAI 参考](https://developers.openai.com/api/reference/resources/chat)
- 百炼：`temperature` 范围 [0, 2)，`top_p` 范围 (0, 1.0]，**默认值随模型与思考模式不同**（同一页给出一长串默认值清单）。该参考还写明：个别第三方托管模型固定使用某个值——"MiniMax/MiniMax-M3.1-Flash 和 MiniMax/MiniMax-M3 固定使用 1.0，不支持自定义；传入其他值时不会生效"。**"参数被接受但不生效"比 400 更难发现**：请求成功、账单照付，只是行为不是你写的那个。[百炼 OpenAI 兼容 Chat 接口参考](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions/)、[百炼原生 API 参考](https://help.aliyun.com/zh/model-studio/qwen-api-reference)
- Anthropic：**当前 Messages 参数说明页已不列出 temperature/top_p/top_k**。API 版本 `2026-10-21` 移除了这三个采样参数：请求携带它们会返回 400，**即使传的是默认值**；不传则按默认采样（temperature 1.0）。需要旧行为只能把该请求固定在旧版本 `2023-06-01`。官方原文："a request that sends `temperature`, `top_p`, or `top_k` returns a 400 error, even at the parameter's default value." [迁移指南](https://platform.claude.com/docs/en/api/migration-2026-10-21)

**输出上限** 规定这次生成**最多**允许产出多少 token——是额度上限，不是配额承诺：

- OpenAI：`max_completion_tokens` 是上限（含推理 token），模型可能提前结束。[OpenAI Chat Completions 参考](https://developers.openai.com/api/reference/resources/chat)（核对日期 2026-11-13）
- 百炼：`max_tokens` 已标注"**即将废弃**，新接入请使用 `max_completion_tokens`"，而且**该参数的含义随模型不同**——兼容参考逐模型说明它是"回答与思维链内容之和"的最大值还是别的口径。也就是说，同一个参数名在同一家、不同模型 ID 上都能换含义。[百炼 OpenAI 兼容 Chat 接口参考](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions/)、[百炼原生 API 参考](https://help.aliyun.com/zh/model-studio/qwen-api-reference)（核对日期 2026-11-13）
- Anthropic：`max_tokens` 是**必填**参数（该页参数名不带 optional 前缀的即必填，`max_tokens`/`messages`/`model` 三个如此）。官方原文："Note that our models may stop *before* reaching this maximum. This parameter only specifies the absolute maximum number of tokens to generate."——模型可能在到达上限之前就停下，它只规定绝对上限。另两条：思考模式下 "Thinking tokens count toward your `max_tokens` limit"，且 `budget_tokens` 必须 ≥1024 并**小于** `max_tokens`；达到上限时 `stop_reason` 为 `max_tokens`。[Anthropic Messages 参数说明](https://platform.claude.com/docs/en/api/messages/create)（核对日期 2026-11-13）

由此推出三条常被说反的结论：

1. **上限不等于必定消耗的 token，也不等于必定增加延迟。** 把上限从 512 调到 4096，如果模型 40 token 就说完了，你付的还是 40 token；上限只规定"最坏能到多少"，因此它的意义是给成本设一个天花板，而不是"设多大就用多少"。
2. **真正挤占回答余量的是实际发生的思考消耗，不是上限数值本身。** 在**总预算固定**的前提下，思考实际用掉的 token 越多，留给可见回答的部分越少；上限只是给这个总盘子封口。所以调大上限本身不会"抢走"回答的空间，调大而思考也真的变多才会。
3. 各家、各模型是否支持这些参数、参数叫什么，仍要**按模型核对**：上面第 2 条里思考 token 计入总上限是 Anthropic 该版本的行为，百炼原生接口用的是另一个参数名与另一个总量口径。

**停止条件** 让生成在命中指定文本时提前结束：OpenAI 与百炼叫 `stop`（OpenAI 最多 4 个序列），Anthropic 叫 `stop_sequences`。它同样有"传了不生效"的坑——百炼兼容参考对 MiniMax 托管模型写明："不支持此参数。传入后不会按指定停止词截断输出；请求可能仍成功且返回 `finish_reason: "stop"`，但这不表示指定停止词已生效。"（核对日期 2026-11-13）对分诊这类"输出一个 JSON 对象"的任务，停止条件不是主要工具——结构约束归 [04.4](./structured-output.md)。

## 一个真实发生的参数消失案例

Anthropic 的采样参数移除是"动态 API 事实"的教科书样本：参数存在多年、大量教程仍在教 `temperature=0.1`，但按核对日期（2026-11-13）的官方迁移指南，新版本发送即 400。官方对替代方案的表述也很直白：没有其他设置能替代调低 temperature 的效果，要改输出风格就改提示。

这给你两条可执行的纪律：

1. 写调用代码前，查**当前**官方参考页的参数表，不查博客存档；
2. 真实联调时记录模型 ID、API 版本和日期——半年后参数变了，你能定位"当时为什么能跑"。

## 反例：参数写错的三种下场

沿用分诊案例，全部为虚构演示数据（见 [api_samples.py](./examples/api_samples.py) 第 2 段截断样本）：

| 反例 | 实际发生什么 | 教训 |
|---|---|---|
| 输出上限设得比完整 JSON 还小 | 回答被切断在 `{"category": "bug", "urgency": "hi`，`finish_reason="length"`；演示样本记录 `completion_tokens: 8`，但**这只是该虚构样本里填的用量数字，不代表这段文本恰好等于 8 个 token**——切断点对应多少 token 只有真实 tokenizer 才知道 | 这个样本的切断点落在字符串**内部**，所以连 JSON 都不成、在解析层就失败；切断点若落在结构外面，残缺文本仍可能碰巧解析通过——**结束原因才是截断的依据，能不能解析不是**（[04.3](./streaming-output.md)、[04.5](./validation-and-errors.md)）；上限要按"最坏情况输出"估算，而不是按"平均情况" |
| `temperature` 传字符串 `"0.2"` | 400 InvalidParameter；百炼错误码页的示例正是 `temperature should be in [0.0, 2.0)` | 参数类型和范围也是契约的一部分。[百炼错误码](https://help.aliyun.com/zh/model-studio/error-code) |
| 对**只支持流式**的思考模型发起非流式调用 | 百炼返回 400：`parameter.enable_thinking only support stream call`，提示改用流式 | 参数之间有组合约束，而且**约束随模型不同**：见下面这条限定 |

上一条要特别小心，别把它记成"非流式必须关思考"。百炼[深度思考说明](https://help.aliyun.com/zh/model-studio/deep-thinking)（核对日期 2026-11-13）在"常见问题"里同时给出两种事实：

- 一段 **`enable_thinking=True` 且 `stream=False` 的可运行示例**（注释写着"请替换为支持非流式输出的深度思考模型"，如 `qwen3.8-max` 这类商业模型）——所以"开了思考就不能非流式"不是通用规则；
- 一段限定："部分模型（如 qwen3.5-122b-a10b、qwen3.5-27b 等开源版）**仅支持流式输出**，非流式调用会报错 `parameter.enable_thinking only support stream call`，此类模型请使用流式调用。"

正确的记忆方式是：**这是"某些模型的能力限制"，不是"思考模式的通用限制"**。同一份代码换模型 ID 就可能一边能跑一边报 400；而 `stream=False` 时不能设置 `stream_options`（该页同样写明）是另一条独立约束。把前者泛化到所有思考模型，会让你在商业模型上多做一次没必要的"关掉思考"改动，也会让你在报错时找错原因。

## 常见误区与答辩追问

| 追问／攻击点 | 应如何回答 | 底层原则 |
|---|---|---|
| temperature 设 0 就能保证输出可复现？ | 不能这样承诺；是否支持 0、默认值多少都随服务与模型变化，有的接口已移除该参数。 | 确定性是服务实现属性，不是参数名的字面含义。 |
| 参数报错，换个值多试几次？ | 400 是明确拒绝：先按错误信息修正类型/范围/组合，重试不会变成功（见 04.5）。 | 拒绝类错误靠修正，不靠重试。 |
| 输出上限设大点总没坏处？ | 它不自动多花钱或多花时间，但它是你最坏情况花费的上界，也是思考/回答之间的总额度；在总预算固定、思考真的变多时，回答余量才会被挤占。 | 上限管的是"最多"，不是"实际"。 |
| 用了 SDK 就不用查接口文档？ | 仍要查。SDK 只是拼请求，参数支持范围、版本行为由服务端决定；个别 helper 还会替你改写请求内容（04.4 有实例）。 | 封装不改变服务端的契约。 |

## 练习与参考检查

**就地练习**：下面三个参数组合，请判断各自最可能的结果——(甲) 明确报错 (乙) 取决于具体模型 (丙) 请求合法但行为与你的预期不同。写一句理由。

1. Anthropic Messages，API 版本 `2026-10-21`，请求体带 `"temperature": 0`；
2. 百炼混合思考模型，`"enable_thinking": true, "stream": false`；
3. 分诊任务把输出上限从 512 改成 4096，你预期"账单一定涨到 4096 token"。

参考结果：1 → 甲。迁移指南原文是发送这三个参数之一即 400，"even at the parameter's default value"，传默认值也拦；想要稳定输出应改提示而不是改参数。2 → 乙。支持非流式思考的商业模型能正常返回；仅支持流式的开源版本返回 400 `parameter.enable_thinking only support stream call`——差别在模型，不在"是否开思考"。3 → 丙的一半：改大上限本身不会让账单变成 4096，模型可能提前结束，`usage` 里的实际用量才算数；但它抬高了最坏情况的花费上界，这个预期才是错的（依据：Anthropic 对 `max_tokens` 的 "absolute maximum" 表述）。

1. 分别打开 [OpenAI 参考](https://developers.openai.com/api/reference/resources/chat)、[百炼 OpenAI 兼容 Chat 接口参考](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions/)与[原生参考](https://help.aliyun.com/zh/model-studio/qwen-api-reference)、[Anthropic Messages 参数说明](https://platform.claude.com/docs/en/api/messages/create)，核对四组参数的当前名称与范围，记录核对日期。（外站核对，属附加练习）
2. 阅读 [Anthropic 迁移指南](https://platform.claude.com/docs/en/api/migration-2026-10-21)的破坏性变更清单，找出除采样参数外还有哪些改动会让旧请求返回 400。
3. 思考题：分诊任务把输出上限设为一个明显不够大的值和设为 4096，失败模式分别出现在哪一层？

参考要点：**别用上限数值去推结果，要看实际返回的结束原因和内容**。上限不够时结果是 `finish_reason="length"` / `stop_reason="max_tokens"`，但这只说明"被切断"这一件事；被切断的文本**可能**残缺到连 JSON 都不成——本节的反例 `{"category": "bug", "urgency": "hi` 就是切断点落在字符串内部那种（04.5 的解析层）；切断点若落在结构外面，残缺文本照样能 `json.loads` 通过，只是内容不完整。所以顺序是：先看结束原因，再谈内容检查——04.3 的就地练习讲的就是这条次序：那里拼出的文本恰好是个合法 JSON，门槛仍因 `finish_reason="length"` 拦下。设成 4096 也推不出"接口一定能正常结束、失败只会在契约或语义层"——4096 不保证对任何具体输入都够用，同样可能是 `length`，也可能是参数错误、凭据错误、传输中断这些别层的问题（04.2 只负责参数管什么，判定归 04.3/04.5）。正确的读法是：上限管"最多能生成多少"，实际结果由返回体说。

## 自检

1. temperature、输出上限、停止条件分别改变生成过程的什么？
2. 为什么"别的教程里有这个参数"不能作为你的接口支持它的证据？
3. `finish_reason="length"` 和 `stop_reason="max_tokens"` 分别属于哪家接口？它们共同告诉你什么？
4. "上限设大 = 一定更贵更慢"这句话错在哪里？

下一节：[流式输出](./streaming-output.md)。
