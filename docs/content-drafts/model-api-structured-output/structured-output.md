# 04.4 · JSON Schema 与结构化输出

结构化输出让模型按约定格式返回数据；本节区分三个递进的层次——**可解析、结构合规、业务正确**——并说明约束解码能担保哪一层、担保不了哪一层，以及本章示例那个有限检查器**到底支持到哪一步**。

这像填一张印刷好的表格：字写得出来（可解析）；必填栏都填了、格式都对（结构合规）；填的内容属实（业务正确）。印刷厂能把栏目标死、甚至拒收缺栏的表格——这相当于约束解码；但没有任何印刷厂能担保你填的内容是真的。

## JSON 与 JSON Schema 是两种东西

**JSON** 是一种数据格式：对象、数组、字符串、数字、布尔、null 的书写规则。**JSON Schema** 是一种描述语言：用一份 JSON 文档声明"另一份 JSON 必须满足什么约束"——字段类型、必填项、允许的取值、是否允许多余字段。[JSON Schema 入门](https://json-schema.org/learn/getting-started-step-by-step)、[类型关键字](https://json-schema.org/understanding-json-schema/reference/type)（核对日期 2026-11-13）

分诊任务的 Schema（与第 03 章契约一致）：

```json
{
  "type": "object",
  "properties": {
    "category": {"type": "string", "enum": ["invalid", "complaint", "refund", "bug", "question", "other"]},
    "urgency": {"type": "string", "enum": ["high", "medium", "low"]},
    "summary": {"type": "string"},
    "needs_human": {"type": "boolean"}
  },
  "required": ["category", "needs_human", "summary", "urgency"],
  "additionalProperties": false
}
```

`enum` 限定取值，`required` 限定必填，`additionalProperties: false` 拒绝契约外字段（比如模型自作主张加的 `confidence`）。

## 各服务怎样声明结构化输出

支持范围以所选服务的**具体接口页**为准（核对日期 2026-11-13），不能假设各家相同，也不能拿某个入口页没列出就当作"不支持"：

| 服务 | 声明方式 | 官方担保的层次与限度 |
|---|---|---|
| OpenAI | `response_format`：`text` / `json_object` / `json_schema`（strict） | json_schema 模式保证输出匹配 Schema；官方同时明确："Your application still needs to handle refusals, incomplete responses, and API errors." [结构化输出指南](https://developers.openai.com/api/docs/guides/structured-outputs) |
| 百炼 | **OpenAI 兼容 Chat 接口**与原生接口都提供 `response_format`，可选值为 `{"type": "text"}` / `{"type": "json_object"}` / `{"type": "json_schema", "json_schema": {...}}` | 该参考原文写明"`json_object` 与 `json_schema` **支持的模型不同**"，具体支持清单指向结构化的模型列表页；用前按模型核对。[百炼 OpenAI 兼容 Chat 接口参考](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions/)、[原生 API 参考](https://help.aliyun.com/zh/model-studio/qwen-api-reference) |
| Anthropic | 直接 HTTP/CLI：在 `output_config.format` 里给 `{"type": "json_schema", "schema": …}`；官方 SDK helper（如 `client.messages.parse(output_format=PydanticModel)`）替你设置这个字段 | 官方称通过约束解码 "guarantee schema-compliant responses"；但拒答时 "The output might not match your schema because the refusal message takes precedence over schema constraints"，达到 `max_tokens` 时 "The output might be incomplete and not match your schema"。[结构化输出文档](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) |

**百炼那一行的方法教训要说在前头**：`response_format` 在这家**是列出的**——专门的 OpenAI 兼容 Chat 参考里三种取值都在，原生接口同样有。容易犯的错是抓错页面：拿一个入口页或概览页没列某字段，就断言"兼容模式不支持结构化输出"。**入口页的缺项 ≠ 完整参考表的缺项**；反过来，"参考表里列出了"也 ≠ "你手上这个模型 ID 支持"（该参考原文就把 `json_object` 与 `json_schema` 的支持范围指向另一份模型清单）。两层都要核对，结论才站得住。

**Anthropic 那一行还要区分调用方式**：直接发 HTTP 请求时，Schema 里出现不受支持的关键字会按官方说明返回 400（下面第 1 条）；用官方 SDK helper 时，helper 会先把你的 Pydantic 模型**转换**成 JSON Schema 再放进 `output_config.format`，并在响应回来后**对原始文本做校验**、把解析结果放进 `parsed_output`。所以"Anthropic 会拒绝约束输出"这种一句话概括是错的：被拒的是**具体不受支持的关键字**，而 helper 的转换/校验行为还会额外改变"谁在检查"这一层。写代码前先确认你走的是哪条路径。

**约束解码（constrained decoding）** 指生成时只允许采样出满足 Schema 的 token，因此结构合规是接口层面的担保，不是"模型尽量配合"。但它有明确边界：

1. **只支持 JSON Schema 的一个子集**。Anthropic 的[限制清单](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)（核对日期 2026-11-13）把递归 Schema、`enum` 里的复杂类型、外部 `$ref`、数值约束（`minimum`/`maximum`/`multipleOf`）、字符串约束（`minLength`/`maxLength`）、除 0/1 之外的数组 `minItems`、`additionalProperties` 非 `false` 都列在 Not supported，原文是"If you use an unsupported feature, you'll receive a 400 error with details."；OpenAI strict 模式另有自己的限制清单。
2. **担保不了拒答与截断**。拒答（`stop_reason: "refusal"`，HTTP 仍是 200 且照常计费）和达到输出上限（`finish_reason: "length"` / `stop_reason: "max_tokens"`）时，输出可能不完整或根本不匹配 Schema——两家官方文档都写明这一点。
3. **本章不用结构规则表达跨字段关系，但原因不是"JSON Schema 表达不了"**。这一点常被说过头：JSON Schema 有[条件校验](https://json-schema.org/understanding-json-schema/reference/conditionals)（核对日期 2026-11-13），官方原文 "The `if`, `then` and `else` keywords allow the application of a subschema based on the outcome of another schema"，另有 `dependentRequired`/`dependentSchemas`——"complaint 或 high 时 needs_human 必须为 true"这类关系**可以部分写成 `allOf` + `if/then`**。本章仍然用程序检查，理由要说准：

   - 本章依赖的是**各服务约束解码支持的子集**：条件关键字并不在各家承诺的范围内（Anthropic 的限制清单里就没有它），写进请求 Schema 可能直接被 400 拒掉；
   - 本章的本地检查器（见本节下文"本地检查器的真实能力"）也**没有实现**条件求值；
   - 结构规则只能表达"取值组合合法"，**语义上该不该转人工**仍要对照工单原文判断。

   所以正确表述是：**跨字段关系可以由条件规则部分表达，但本章采用的供应商子集与有限检查器都不实现它，因此改由程序检查**；即使哪天供应商支持了 `if/then`，语义正确性还是不能靠结构规则保证。

## 三层对比：可解析、结构合规、业务正确

同一段输出在三层里的判定各不相同（全部样本见 [api_samples.py](./examples/api_samples.py) 第 4 段，共 15 条，演示实际打印 3 条通过、2 条 `parse_error`、6 条 `schema_mismatch`、4 条 `contract_mismatch`）：

| 输出样本（虚构） | 可解析？ | 结构合规？ | 契约/业务层 |
|---|---|---|---|
| `{"category":"bug","urgency":"high","summary":"无法登录，验证码持续报错","needs_human":true}` | 是 | 是 | 通过 |
| 同上但 `category:"other", urgency:"low", needs_human:false`（相邻合法输出） | 是 | 是 | 通过 |
| `[]`、`null`、`42`、`"hello"` | **是**（它们都是合法 JSON） | **否**：违反顶层 `type: "object"` | — |
| 缺 `needs_human` 字段 | 是 | **否** | — |
| 多一个 `confidence: 0.9` | 是 | **否** | — |
| `needs_human:"true"`（字符串不是布尔） | 是 | **否** | — |
| `category:"urgent"`（枚举外取值） | 是 | **否** | — |
| `complaint` 但 `needs_human:false` | 是 | 是 | **契约不符** |
| `invalid` 但 summary 写"好像是一条广告" | 是 | 是 | **契约不符** |
| 被截断的 `{"category": "bug", "urgency": "hi` | **否** | — | — |

第四行是常被归错的一格：`[]` 和 `null` 能通过 `json.loads`，所以失败**不在解析层**，而在结构层的"顶层类型"上。把合法 JSON 的非对象判成"解析失败"，会让你在错误的那一层找 bug（以为是格式坏了，其实是模型压根没按契约给对象）。04.5 的分层与示例的 `classify_output` 都按这个口径实现。

还有一层连契约检查都覆盖不了：`{"category":"question","urgency":"low","summary":"咨询登录问题","needs_human":false}` 三层全过，但工单明明是"账号进不去"——**分类语义错了**。机械检查判不出来，只能靠第 03 章的固定样例与人工评审。

## 案例：请求里的 Schema 与检查器共用同一份规则源

[api_samples.py](./examples/api_samples.py) 的 `REQUEST_OPENAI_STYLE` 里，`response_format.json_schema.schema` 不是手抄的第二份规则，而是 `copy.deepcopy(TRIAGE_SCHEMA)`——**声明的约束与执行的约束来自同一份常量**（深拷贝只保证请求体和检查器常量不会互相改写）。测试 `TestDemoConsistency` 逐项断言：两者值相等、不是同一个对象、改请求体里的 Schema 不污染 `TRIAGE_SCHEMA`、且请求声明的 Schema 必须落在本地检查器的支持范围内。

为什么较真到这个程度？如果请求里手写一份、程序里再手写一份，两份就会漂移——改了一边、另一边照常"通过"，你会误以为约束已生效。这正是第 03 章曾出现过的"两处校验漂移"。

**本地检查器的真实能力**（`validate_against_schema`，[model_api_parsing.py](./examples/model_api_parsing.py)）：它是**有限的手写实现，不是通用 JSON Schema 验证器**，而且只服务本章的扁平分诊对象。它分两步走：

1. **先走查 Schema 本身的形状**（`_require_flat_object_schema`，与数据内容无关）：根层只允许 `type: "object"` + `properties` + `required` + `additionalProperties: false`；每个属性的子 Schema 只允许 `type: "string"`/`"boolean"` 加 `enum`。出现嵌套 object/array、根层 `enum`、`minLength` 等任何其他关键字，**一律抛 `ValueError`**——即使数据里根本没有那个字段。
2. 再用这份 Schema 碰数据，只报这五类问题：顶层不是对象、缺必填字段、出现契约外字段、字段类型不符、取值不在 `enum` 内。

第 1 步为什么必须"与数据无关"？因为否则会出现"Schema 声明了检查器没实现的约束、数据恰好没触发那个字段 → 返回空问题列表"的情形——检查器于是**声称检查了自己没检查的东西**，把未执行的约束当成已合规。这比直接报错危险得多。收窄到"只支持这一种形状，其余明确拒绝"是这里的选择；另一条路是真正实现递归子集，本示例刻意不走到那里。

工程上应当使用成熟验证库，并保留契约层与业务层检查。

## 常见误区与答辩追问

| 追问／攻击点 | 应如何回答 | 底层原则 |
|---|---|---|
| 用了 json_schema 约束，还需要自己校验吗？ | 需要：拒答、截断、接口错误都可能破坏担保；跨字段契约即便能用 `if/then` 部分表达，也不在你依赖的供应商子集里，语义正确性更不由结构规则保证。 | 接口担保的层次有限，程序检查覆盖其余层次。 |
| `json_object` 和 `json_schema` 一样吗？ | 不一样：前者只保证"是合法 JSON"，不保证字段、类型、取值；后者按你声明的 Schema 约束结构。 | 可解析与结构合规是两层。 |
| `[]` 返回来是解析失败吗？ | 不是，它能被 `json.loads` 解析；失败在结构层的顶层 `type` 约束。 | 分层要按检测依据划，不按"结果不能用"划。 |
| 手写检查器报了"没有问题"，能当合规？ | 先看它是否支持你声明的每一个关键字。本示例的做法是不支持就抛错，而不是返回空列表。 | 未执行的约束不能算作已验证。 |
| 三层都通过，能直接入库/触发工单流转吗？ | 结构上可以进入下一步，但语义正确性未经证明；高风险动作应按第 03 章样例评估结果与[第 05.5 节](../tool-calling/read-vs-write.md)的读写边界另行设防。 | 机械合规不等于业务正确。 |

## 练习与参考检查

**就地练习**：有下面四份 Schema。请判断本章的 `validate_against_schema` 会 (甲) 正常校验数据 (乙) 抛 `ValueError` 拒绝，并说一句理由。

```text
A  {"type":"object","properties":{"note":{"type":"string"}},"required":["note"],"additionalProperties":false}
B  {"type":"object","properties":{"note":{"type":"string","minLength":2}},"required":["note"],"additionalProperties":false}
C  {"type":"object","properties":{"meta":{"type":"object","properties":{"id":{"type":"string"}}}}}
D  {"type":"object","properties":{"note":{"type":"string"}},"required":["note"],"additionalProperties":true}
```

参考结果：A → 甲（根 `type: object` + 一个 string 属性，全在子集内）。B → 乙（`minLength` 是属性层的字符串约束，超出 `type`/`enum`）。C → 乙（`meta` 的子 Schema 里出现 `properties`/嵌套 object，超出扁平子集；检查器报错的实际文本是"字段 meta 的子 Schema 不支持关键字 'properties'"）。注意 C 的拒绝**与数据无关**：即使送检的数据里根本没有 `meta` 字段，也照样先报错——因为第 1 步走查的是规则本身。D → 乙（`additionalProperties` 只支持 `false`，否则契约外字段会被静默放过）。理由一句话：**先把规则本身筛干净，再谈数据合不合规**。

1. 打开 [OpenAI 结构化输出指南](https://developers.openai.com/api/docs/guides/structured-outputs)与 [Anthropic 结构化输出文档](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)，各找出至少两条"不担保"或"不支持"的原文，并顺手记下 Anthropic 文档里"SDK helper 会转换 Schema 并校验响应"的那句，分辨哪些限制针对直接请求、哪些针对 helper。记录核对日期。（外站核对，属附加练习）
2. 在 [json-schema.org 条件校验页](https://json-schema.org/understanding-json-schema/reference/conditionals) 读 `if`/`then`/`else` 与 `dependentSchemas`，试着把"complaint → needs_human=true"写成一个 `allOf` + `if/then` 片段；再对照本节第 3 条，说出它为什么仍不进入本章的请求 Schema。
3. 思考题：给分诊输出加一条"`summary` 不超过 40 字"的 Schema 约束，Anthropic 的约束解码支持吗？不支持的话这条规则应该放在哪一层？

参考要点：不支持——`minLength`/`maxLength` 被列在 Anthropic 结构化输出的"Not supported"清单里，直接请求会返回 400。所以"≤40 字"这条留在**契约层**，由程序检查（本章示例的 `contract_problems` 就是这么做的：`SUMMARY_MAX = 40`，第 4 段演示里那条 41 字的样本被判为 `contract_mismatch`，理由写"summary 超过 40 字（实际 41 字）"）。顺带说明长度口径：这里数的是字符数，真实业务里"字数"与 token 数不是一回事，规则要写成可执行的确定口径。

## 自检

1. 可解析、结构合规、业务正确分别由谁检查？各举一个只有该层能发现的错误。
2. 约束解码担保什么、不担保什么？两家官方文档对拒答和截断是怎么表述的？
3. 为什么请求里的 Schema 和本地检查器必须来自同一份定义？深拷贝解决的是哪一半问题？
4. 本章检查器遇到"没实现的约束"时为什么选择抛错而不是返回空列表？

下一节：[校验、解析失败与接口错误](./validation-and-errors.md)。
