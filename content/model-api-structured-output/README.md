# 第 04 章 · 模型接口与结构化输出

本章教你安全地把任务书发出去、把结果收回来：认识请求与响应的字段结构，核对调用参数，解析流式增量，用 Schema 约束输出，并按失败层次决定处理动作。

可以把第 03 章的任务书想成写给外包助理的要求，本章则是**寄快递与收货验货**：填单（请求）、看回执（响应）、拆分批到达的包裹（流式）、开箱检查（校验），而仓库钥匙（API Key）绝不能随包裹寄出。

## 贯穿案例：NoteFlow 工单分诊

本章继续使用第 03 章的虚构案例：NoteFlow 客服台的工单分诊，输出契约不变——单个 JSON 对象，`category`、`urgency`、`summary`、`needs_human` 四个字段，跨字段规则（complaint 或 high 必须转人工、invalid 固定输出）与[第 03.1 节任务书](../prompt-design/task-specification.md)完全一致。本章不另造一套分类规则，只把这条契约搬到接口上：怎么发送、怎么收回、哪些失败在哪一层暴露。

### 分诊契约最小摘要（只读过 02 也能做示例）

学习本章示例需要知道的契约全在这里；更完整的规则写法和验收标准在[第 03.1 节](../prompt-design/task-specification.md)，推荐补读但不是本章的前置。

| 字段 | 类型 | 允许值与约束 |
|---|---|---|
| `category` | string | `invalid` / `complaint` / `refund` / `bug` / `question` / `other`，按此顺序判定、取第一个命中 |
| `urgency` | string | `high` / `medium` / `low`；`high` 要求问题**当前仍在发生** |
| `summary` | string | 不超过 40 字，只依据工单正文 |
| `needs_human` | boolean | 一句话规则：`category` 为 `complaint` **或** `urgency` 为 `high` 时必须为 `true`，其余情况必须为 `false` |

另有一条固定输出：输入为空或超长时 `category=invalid`、`urgency=low`、`needs_human=false`，`summary` 只能写"输入为空"或"输入超过长度上限"。

本章演示的工单与期望输出：

> 登录时一直提示验证码错误，账号进不去，已经试了半个小时。

```json
{"category": "bug", "urgency": "high", "summary": "无法登录，验证码持续报错", "needs_human": true}
```

`bug`（无法登录属功能故障）+ `high`（仍在发生）→ 依赖规则要求 `needs_human=true`。示例代码、测试与正文判定都围绕这一条契约，换字段名会让整章示例同时失效。

全部请求、响应、流式片段与错误体均为**虚构教学数据，不是任何真实模型的实测输出**；本章没有发送任何计费请求。

## 学习结果与阅读顺序

完成后，你应当能读懂一家模型服务的请求/响应字段表，核对参数名称、范围与版本兼容，正确拼装并判定流式响应是否完成，写出限定结构的 JSON Schema 并解释它担保到哪一层，把一次失败归入正确的层次，并说出密钥的三条边界规则。

| 顺序 | 小节 | 读完应能回答 |
|---|---|---|
| 1 | [消息与响应结构](./messages-and-responses.md) | 可见文本在哪个字段？两家接口的结构差异从哪读起？ |
| 2 | [调用参数](./call-parameters.md) | 温度、输出上限、停止条件各控制什么？参数支持情况怎么核对？ |
| 3 | [流式输出](./streaming-output.md) | 字节块、事件、文本增量是什么关系？一次流要过哪四条门槛才算完成？ |
| 4 | [JSON Schema 与结构化输出](./structured-output.md) | 可解析、结构合规、业务正确分别由谁保证？ |
| 5 | [校验、解析失败与接口错误](./validation-and-errors.md) | 内容检查的三步与请求/传输错误各走什么分支？同为 429 为什么动作不同？ |
| 6 | [密钥保护基础规则](./api-key-basics.md) | 密钥能出现在哪、不能出现在哪？环境变量防的是什么？ |

阅读准备：**硬前置只有[第 02 章模型基础](../llm-foundations/README.md)**（采样与推理可见性——04.1 区分推理内容与可见回答就靠它）。[第 03 章提示设计](../prompt-design/README.md)是**推荐补读**：它解释上面那张契约表怎么写出来，但做本章示例所需的最小摘要已经写在上面的"分诊契约最小摘要"，从 02 直接过来的读者照那张表就能跑通全部示例。本章是[第 05 章工具调用](../tool-calling/README.md)的前置：05 的消息结构、参数核对与错误分支都建立在本章之上。

## 实践入口

配套示例只用 Python 标准库，默认离线运行，不连接任何模型、不产生费用：

- [model_api_parsing.py](./examples/model_api_parsing.py)：全章共用的解析与校验装置——两种响应风格的文本提取、字节级 SSE 还原与增量拼装、**流式完成门槛**（`openai_stream_ready` / `anthropic_stream_ready`）、三层判定（可解析/结构合规/契约合规）、接口错误分类与重试判定。请求里声明的 Schema 与本地检查器取自同一份 `TRIAGE_SCHEMA`（`api_samples.py` 深拷贝），避免两处校验漂移。
- [api_samples.py](./examples/api_samples.py)：全部虚构样本与五段演示——请求体、两种响应、把中文字符切坏的字节分块、八个流式分支（两条正常流、连接中断、缺终止标记、被上限切断、含 error 事件、Anthropic max_tokens、终止标记后想改写结束原因与用量）、相邻合法与各类非法输出、四个同为 429 的错误体（限速 / OpenAI 额度 / Anthropic 消费上限 / 读不出原因）。
- [test_model_api.py](./examples/test_model_api.py)：**82 项**测试，覆盖缺字段/多字段/类型错/枚举外、截断、分块边界与流中断、非对象事件与多候选、完成门槛与终止后改写、同为 429 的不同原因与重试判定；下载运行时把三个 Python 文件放在同一目录。

在项目根目录执行（Python 基线 3.11）：

```sh
python3 content/model-api-structured-output/examples/api_samples.py
python3 -m unittest discover -s content/model-api-structured-output/examples -p 'test_*.py' -v
```

下面这几样装置的能力边界要在动手前看清，正文各节都按这个边界写：

- **SSE 分块解析**（`parse_sse_stream`）只负责"从任意切分的字节块里还原出完整事件"，不解析 JSON、不实现重连；
- **Schema 检查器**（`validate_against_schema`）是支持子集明确的有限手写实现，只服务本章的扁平分诊对象，**不是通用 JSON Schema 验证器**，子集外的 Schema 一律明确拒绝而不是静默放行（清单在该文件 docstring 与 04.4 节）。工程上应使用成熟验证库；
- `should_retry` 是规则演示，不含退避计时与重试预算；真实模型联调需要另行授权与验证，方法参照[第 05.2 节的在线模式](../tool-calling/request-vs-execution.md#live-call)。

## 来源与验证边界

- 核源日期：2026-11-13。动态 API 事实（参数表、响应字段、错误码、密钥规则）均在对应论点旁给出官方链接与核对日期；各服务文档若已变化，以文档为准。
- 主要来源：阿里云百炼的**OpenAI 兼容 Chat 接口参考**、原生 API 参考、深度思考、错误码、获取 API Key 页面；OpenAI Chat Completions 参考、结构化输出指南、**错误码页**与 API keys 指南；Anthropic Messages 参数说明、流式、错误、**限额与消费上限**、结构化输出与**迁移指南（2026-10-21 移除采样参数）**；[WHATWG SSE 规范](https://html.spec.whatwg.org/multipage/server-sent-events.html#parsing-an-event-stream)、json-schema.org 文档与 AWS 预签名 URL 说明。
- 本章没有发起任何真实模型调用；所有响应样本为人为构造。三层判定、完成门槛与重试规则的通过与否，说明的是示例逻辑符合设计，不构成任何模型或服务的真实行为评估。

## 自检

1. 同一次生成长度相同，为什么 OpenAI 风格看 `finish_reason`、Anthropic 风格看 `stop_reason`？
2. 约束解码担保到哪一层？拒答和截断时会发生什么？
3. 一个 Key 从环境变量出发，可能通过哪三条路径泄露到不该出现的地方？
4. 一段已经能 `json.loads` 成功的流式文本，为什么仍可能被完成门槛判为"这次响应没结束"？至少举两条门槛依据。
