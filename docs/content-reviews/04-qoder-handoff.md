# 第 04 章阶段 A 交付报告（Qoder）

任务：按 [docs/qoder-chapter04-next.md](../qoder-chapter04-next.md) 执行第 04 章《模型接口与结构化输出》阶段 A——六节正文与 README 草稿、离线示例与测试；按 [04-codex-review.md](./04-codex-review.md)（首轮判定：**修改后再发布**）完成 R1–R8 二轮修订；再按 [04-codex-review-round2.md](./04-codex-review-round2.md)（二轮判定：**修改后再发布**，只余 C1–C4）完成三轮修订。
交付位置：`docs/content-drafts/model-api-structured-output/`（7 个 Markdown + `examples/` 3 个 Python 文件）。
日期：初稿与二轮 2026-11-13，三轮修订 2026-11-17 落盘。状态：**三轮修订（C1–C4）完成，停在待 Codex 三轮复核**。未同步正式目录、未运行 `pnpm content`、未继续第 06 章。

**本报告的读法**：§4、§5 是初稿内容，其中被复核推翻的结论已就地改写并标注【更正】——初稿的错写在明面上更正，不保留误导表述，也不粉饰成"初稿从来正确"。修订后的实际证据链在 §6（二轮逐项 R1–R8）与 §6A（三轮逐项 C1–C4）：修复位置 → 实际命令 → 实际输出 → 来源 → 取舍。旧结论与计数残留扫描在 §7（含 §7.1 三轮计数与行号一致性），未验证项在 §8，复核重点在 §9。§6 起所有数字来自各步骤在项目根目录的重跑，不是转抄；**§6A 起的数字是本步骤（三轮）刚跑的实际输出**，§6.0 里被三轮改动的两个数字已就地标注取代关系。

## 1. 范围与约束遵守

- 本轮改动只落在 `docs/content-drafts/model-api-structured-output/`（10 个文件）与本报告。其中 A3（最终验证与本报告）自身只写了 2 个文件：本报告 + `structured-output.md` 的一处指引修正（§7 末行）；按 mtime 实测确认，`content/` 下无一个文件在本步骤时间窗内被写。与初稿快照（`.superpowers/sdd/2026-11-13-chapter04-review/draft-initial-sha256.json`）逐文件比 SHA-256：**10 个文件全部不同，0 个未变**——修订确实覆盖 7 份正文/README 与 3 个 Python 文件，没有只改文档不改代码（也没有反过来）。
- **三轮（C1–C4）的改动范围（本步骤只读确认）**：`find docs/content-drafts/model-api-structured-output -type f -newermt "2026-11-14"` 命中 **8 个文件**——5 份正文/README（`README.md`、`streaming-output.md`、`validation-and-errors.md`、`call-parameters.md`、`api-key-basics.md`，mtime 10:23–10:26）与 3 个 Python 文件（`model_api_parsing.py` 10:19、`test_model_api.py` 10:21、`api_samples.py` 10:22）；`messages-and-responses.md`（11-13 17:24）与 `structured-output.md`（11-13 17:41）本轮**未被触碰**，与"只修 C1–C4、不重写已通过部分"一致。`content/` 下无一个文件晚于 11-14（`find content -newermt "2026-11-14"` 零命中）。两份复核报告与两份反例脚本的 mtime 全部停在 11-13（`04-codex-review-round2.md` 18:39、`04-review-round2-regressions.py` 18:38、`04-codex-review.md` 16:36、`04-review-regressions.py` 16:33），本步骤未改动；本步骤唯一写入的文件是本报告。
- **未修改**：`04-codex-review.md`、`04-review-regressions.py`、`.superpowers/`、`content/`、`STATUS.md`、`outline.md`、`docs/qoder-chapter04-next.md`、其他章节。这些文件的 mtime 全部是 16:33–16:36（复核落盘时刻），早于 A1 示例修订（17:00–17:03）与 A2 正文修订（17:17–17:28）；`04-review-regressions.py` 的 12 项检查在**未做任何改动**的前提下从 11 项暴露问题变成 12/12 通过，也说明检查本身没被"改到通过"。
- **`git status --porcelain` 的判读限制（如实记录）**：本仓库只有一个提交（`93d2f9a docs: initialize … AgentAtlas knowledge outline`，2026-10-31），`docs/content-drafts/`、`docs/content-reviews/`、`content/`、`STATUS.md` 整体处于未跟踪状态（`??`）。因此 git 无法对未跟踪文件给出"本轮是否改动"的证据，上面的结论靠 SHA 快照 + mtime + 反例语义三重交叉得出，而不是靠 `git diff`。工作区里另有 4 个**早于本轮**的已跟踪文件改动（`.gitignore`、`README.md`、`docs/outline-review.md`、`outline.md`，共 +717/−41 行），属项目前几阶段的既有状态，本轮未触碰（`outline.md` mtime 2026-11-04）。
- `examples/__pycache__/` 有 3 个 `.cpython-311.pyc` 编译产物（17:00–17:03 运行留下），被 `.gitignore` 第 9 行 `__pycache__/` 忽略，所以不出现在 `git status` 里；未提交、未删除（删除不是本轮职责）。
- 未读取 `.env.local`、`.local/`、客户资料或任何密钥；未对本仓库真实文件运行凭据扫描（04.6 的演练只在 `mktemp -d` 出的临时虚构目录里跑，跑完 `rm -rf`，见 §6·R8）。
- 未发送任何真实模型/计费请求；所有请求、响应、SSE 片段、错误体均为虚构样本，正文与演示输出反复标注。
- 未提交、未推送、未重启预览、未改大纲/前置关系/点数/UI/评分配置/正式 `content/`。

## 2. 每节目标 → 实际小标题 → 练习

小标题按修订后的实际内容列出（初稿此表按修订前写的，已随之更新）。

| 节 | 大纲目标（任务单） | 修订后实际小标题 | 练习（就地优先） |
|---|---|---|---|
| 4.1 `messages-and-responses.md` | 具体请求/响应，从字段取文本；区分消息、响应、工具请求、推理内容；不重复 03 角色概论 | 先把三个新词说清 / 为什么先学字段结构 / 一次请求里有什么 / 一次响应里有什么 / 从响应到对象：中间值有三站 / 响应里的四种内容要分开对待 / 常见误区与答辩追问 / 练习与参考检查 / 自检 | **就地练习**：`content:null`＋`tool_calls` 的响应判三问（哪站取不到/是否故障/提取函数该返回什么）＋参考结果；完整请求与两种响应逐字对齐代码常量，附"抽取字符串 → `json.loads` 结果"三站中间值；外站字段表核对降级为附加练习 |
| 4.2 `call-parameters.md` | 四参数各控制什么；具体反例；按实际服务核对 | 先把两个新词说清 / 为什么参数不能凭印象写 / 四个常用参数分别控制什么 / 一个真实发生的参数消失案例 / 反例：参数写错的三种下场 / 常见误区与答辩追问 / 练习与参考检查 / 自检 | **就地练习**：三个参数组合判甲/乙/丙（Anthropic 2026-10-21 带 temperature、`enable_thinking=True`＋`stream=False`、上限 4096 vs 16）＋参考结果 |
| 4.3 `streaming-output.md` | 逐段到达；增量 vs 完成；字节块/文本/事件三分；中断与不完整 | 先把三个新词说清 / 为什么需要流式 / 三层结构 / 解析器的输入前提：任意切分的 UTF-8 字节块 / 完整案例 / 完成门槛：四条全过才接受这一次响应 / 还要注意的三条边界 / 常见误区与答辩追问 / 练习与参考检查 / 自检 | **就地练习**：12 事件、`[DONE]` 由空行终止但 `finish_reason="length"` 的流，判"四条门槛过几条、能不能入库"＋参考结果；中断分支的 3 条阻断依据来自演示实跑 |
| 4.4 `structured-output.md` | JSON vs Schema；约束清单；三层判定；支持范围以文档为准 | JSON 与 JSON Schema 是两种东西 / 各服务怎样声明结构化输出 / 三层对比 / 案例：请求里的 Schema 与检查器共用同一份规则源 / 常见误区与答辩追问 / 练习与参考检查 / 自检 | **就地练习 A/B/C/D**：四份 Schema 判"正常校验 vs 抛 `ValueError`"，参考结果含检查器实际报错原文（实跑核对，见 §6·R2） |
| 4.5 `validation-and-errors.md` | 失败区别可执行分支；重试结合原因与效果；不把超时当未执行 | 第一组：内容检查的三步 / 流式结果先过门槛，再进这三步 / 第二组：请求与传输错误 / 是否重试：原因 × 效果 / 解析失败的兜底 / 常见误区 / 练习与参考检查 / 自检 | **就地练习 A**：`raw="null"` 归哪层＋裸下标会怎样；**练习 B**：同一 429 **三个**错误体（限速 / OpenAI `insufficient_quota` / Anthropic 消费上限，判别字段在 `error.details.error_code`）分别给类别/是否重试/动作；两条参考结果都按实跑输出写（三轮 C2 扩了第三条） |
| 4.6 `api-key-basics.md` | 三方边界；环境变量与进程暴露；虚构配置与检查办法 | 三方的密钥边界 / 请求里密钥长什么样 / 环境变量怎样影响暴露 / 检查办法：在虚构目录里演示，只输出文件名与数量 / 本章立的三条基础规则 / 常见误区 / 练习与参考检查 / 自检 | **就地练习**：证据写明的两个情形（A 构建产物含完整可用的长期服务端密钥且公开；B 给无权用户返回他人私有对象的可用签名 URL）判"算不算泄露、处置有何不同"，答案先核实凭据类别与权限事实（三轮 C4 重写）；三步 grep 演练限定在临时虚构目录、跑完即删，并明确禁止扫描本仓库真实文件 |
| README | 学习顺序、可运行示例、正式路径命令、来源边界 | 贯穿案例（含**分诊契约最小摘要**）/ 学习结果与阅读顺序 / 实践入口 / 来源与验证边界 / 自检 | 4 字段契约表＋跨字段规则＋演示工单期望输出，让只读过 02 的读者能独立做示例 |

教学顺序遵循附录 B：一句用途 → 具体类比 → 为什么需要 → 术语逐步 → 完整案例 → 错误与追问 → 练习/参考检查 → 自检。类比：政务窗口回执（4.1）、租车说明书（4.2）、电台直播念信（4.3）、印刷表格（4.4）、快递分拣（4.5）、公寓门禁（4.6）。修订新增术语块：4.1 三个新词（HTTP 请求/响应、POST、端点/响应体）、4.2 两个新词、4.3 三个新词、4.6 的 CI 解释。

## 3. 与相邻章的边界处理

- **不重复 03**：角色语义只引用（4.1 链接 roles-and-few-shot）；分诊契约逐字沿用第 03.1 节任务书，未新增或改动任何分类规则；机械校验规则（needs_human 双向、invalid 固定输出、summary≤40）与 03 的 `contract_problems` 一致，注释中显式声明"与第 03 章规则一致"。
- **不重复 02.5**：推理内容可见性只引字段位置，原则指回 02.5；采样理论指回 02.1。
- **不抢占 05**：tool_calls/tool_use 一律标注"处理归第 05 章"；`input_json_delta` 只说明"部分 JSON 不能单独解析"，示例仅计数（`partial_tool_json_blocks`）；重试原则在 04.5 明确与 05.4 同源、只是层次不同。
- **共享概念所有权**：4.6 落实"密钥基础规则归 04"；轮换/威胁模型 → 24、部署配置与传输重连（含 `id:`/`retry:` 重连语义）→ 28、呈现 → 16、循环预算 → 06、可靠重试体系 → 27。
- **前置关系（R7 更正）**：README 的硬前置改为**仅第 02 章**，第 03 章降为推荐补读；未改图谱依赖。代价是给 03 契约补了最小摘要表（4 字段＋跨字段规则＋invalid 固定输出＋演示工单期望输出），使从 02 直接过来的读者能独立跑通全部示例。
- **草稿链接**按未来 `content/model-api-structured-output/` 布局设计；正文中的运行命令使用正式路径，写作阶段实际命令见 §5.2、§6.0。

## 4. 来源与核对日期（全部 2026-11-13）

### 4.1 阿里云百炼

| 页面 | 支撑论点 | 关键事实 |
|---|---|---|
| [OpenAI 兼容 Chat 接口参考](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions/)（**R5 新增，取代初稿的入口页结论**） | `response_format` 三取值、temperature/top_p 范围与默认值、MiniMax 固定值、`stop` 不生效、max_tokens 口径随模型 | 【更正】初稿据"兼容模式入参表未列出 `response_format`"下的结论**不成立**：该专门参考页明确列出 `{"type":"text"}`/`json_object`/`json_schema` 三种取值，原文同时写明 `json_object` 与 `json_schema` **支持的模型不同**。初稿错在拿抓取入口页的缺项当完整参考表；正文 04.4 已改为"列出＋按模型核对"，并把这条方法教训写成一段 |
| [Qwen API 参考（原生）](https://help.aliyun.com/zh/model-studio/qwen-api-reference) | `temperature` [0,2) 默认随模型、`top_p` (0,1]、`max_tokens` 弃用→`max_completion_tokens`、`stop`、`stream`/`incremental_output`、`enable_thinking`、`response_format` | 支撑 4.2 参数清单与 4.4 声明方式表；与兼容页同时引用，避免"只引一页" |
| [深度思考](https://help.aliyun.com/zh/model-studio/deep-thinking)（**R5 新增**） | "非流式必须关思考"的适用范围 | 【更正】该页"常见问题"同时给出 `enable_thinking=True` 且 `stream=False` 的可运行示例（注释要求换成支持非流式的思考模型），也给出仅流式模型传 `stream=False` 报 `parameter.enable_thinking only support stream call` 的反例——所以限制**因模型而异**，初稿把它写成通用规则是过度概括 |
| [错误码](https://help.aliyun.com/zh/model-studio/error-code) | 401 `InvalidApiKey`、403 `AccessDenied`/欠费、404 `ModelNotFound`、429 `Throttling.RateQuota`/`Throttling.AllocationQuota`/`insufficient_quota`、400 `InvalidParameter`、`DataInspectionFailed`、`request_id` | 支撑 4.2 反例表与 4.5 分类表；429 一行同时列限速与额度两类，是 R4 拆三行的直接依据 |
| [获取 API Key](https://help.aliyun.com/zh/model-studio/get-api-key) | 原文"请勿在客户端代码（如浏览器、移动应用）或不可信环境中配置或使用长期有效的 API Key"；临时 Key 最长 1800 秒；新版 Key 仅创建时完整显示一次 | 支撑 4.6；首句"服务端长期密钥"的限定即来自这条原文的措辞边界 |

### 4.2 OpenAI

| 页面 | 支撑论点 | 关键事实 |
|---|---|---|
| [Chat Completions 参考](https://developers.openai.com/api/reference/resources/chat) | `temperature` 默认 1 范围 0–2、`top_p` 默认 1、`stop` 最多 4 序列、`max_completion_tokens`、`finish_reason`、`content` 可为 null、`usage`、流式 delta＋`[DONE]` | platform.openai.com 原路径 curl 返回 403（反爬），引用重定向后的 developers 规范地址 |
| [结构化输出指南](https://developers.openai.com/api/docs/guides/structured-outputs) | "Your application still needs to handle refusals, incomplete responses, and API errors." | 支撑 4.4"不担保"边界 |
| [错误码](https://developers.openai.com/api/docs/guides/error-codes)（**R4 新增**） | 同一 429 下的多种原因 | `credit_balance_exhausted`（"Your organization has no prepaid credits remaining."→ 充值）、`organization_spend_limit_exceeded`、`project_spend_limit_exceeded`、`organization_usage_limit_exceeded` 与 `rate_limit`/`slow_down`（这两条才建议按 `Retry-After` 退避）并列——直接推翻"429 一律可重试"。【三轮 C2】四个额度码与 `slow_down` 已分别进 `_QUOTA_HINTS`/`_RATE_LIMIT_HINTS` 并各有测试；同页"缺 `Retry-After` 时改用带抖动的指数退避并限次"是 §8·5 的定性依据 |
| [API keys 指南](https://developers.openai.com/api/docs/guides/api-keys) | "Keep secret keys out of browser code, mobile apps, source control, logs, and customer-facing responses."；"The API returns the full value of a service-account key only when you create the key." | 支撑 4.6；`safety-best-practices` 页经查**不含** Key 保管条款，未引用 |

### 4.3 Anthropic

| 页面 | 支撑论点 | 关键事实 |
|---|---|---|
| [Messages 参数说明](https://platform.claude.com/docs/en/api/messages/create)（**R5 换用具体参数页**） | `max_tokens` 必填；当前参数表不含 temperature/top_p/top_k；`stop_reason` 取值；`usage`；思考 token 计入 `max_tokens`、`budget_tokens` ≥1024 且 < `max_tokens` | "Note that our models may stop *before* reaching this maximum"——上限是**额度**不是消耗；支撑 4.2 |
| [迁移指南 2026-10-21](https://platform.claude.com/docs/en/api/migration-2026-10-21) | "a request that sends `temperature`, `top_p`, or `top_k` returns a 400 error, even at the parameter's default value"；"No other setting replaces it"；可留 2023-06-01；SDK 改发 `Authorization: Bearer` | 支撑 4.2 消失案例与 4.6 头部说明。复核已确认这两条无需倒改，本轮保持原结论 |
| [结构化输出](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) | "guarantee schema-compliant responses"；拒答与截断两条 "might not match your schema"；Not supported 清单含递归 Schema、外部 `$ref`、数值/字符串约束、`additionalProperties` 非 false | 【R5 更正】同时区分**直接 HTTP 请求**（不受支持关键字 → 400）与 **SDK helper**（`client.messages.parse(output_format=…)` 先转换 Schema、再对响应原文校验、结果进 `parsed_output`）；初稿"Anthropic 不支持约束输出"的一概而论已删除 |
| [流式事件](https://platform.claude.com/docs/en/build-with-claude/streaming) | 事件序列 message_start→content_block_start→content_block_delta→content_block_stop→message_delta(stop_reason/usage)→message_stop；ping；error；`input_json_delta` | 支撑 4.3 门槛第 2 条（`message_stop` 才是结束依据） |
| [错误](https://platform.claude.com/docs/en/api/errors)（**R4 新增引用**） | 400/401/403/404/413/429/500/529 与 `error.type`；瞬时错误指数退避 | "A tier spend-cap 429 has no `retry-after` header and keeps failing until access resumes"；同页另一事实：组织/工作区消费上限有时以 **400** `invalid_request_error` 返回而非 429——支撑 4.5"分类必须读错误体"，也是 §8·4（非 429 不读错误体）这一边界的来源 |
| [限额与消费上限](https://platform.claude.com/docs/en/api/rate-limits#reaching-your-spend-cap)（**三轮 C2 新增引用**） | 消费上限 429 的**判别字段**与三类超限的边界 | 原文把超限分成"tier 月度消费上限 / 自设消费上限 / Claude Code 工作区上限"三种情形：Messages API 的到顶 429 与限速同用 `rate_limit_error`，靠 `error.details.error_code == "enforced_spend_limit_reached"` 区分（"Use it to tell this response apart from a rate limit"），且 `retry-after` 是 "Not every 429 carries it; the spend-cap 429 never does"；自设上限（`#setting-your-own-spend-limit`）返回 400，工作区超限可能返回带 `retry-after` 的 429。正文 04.5:43/:48 与代码 `:706–714` 注释按此改写，教学只取 Messages 一条。核对日期 2026-11-13（二轮记录；三轮未重核） |

### 4.4 其他

- [WHATWG SSE 事件流解析](https://html.spec.whatwg.org/multipage/server-sent-events.html#parsing-an-event-stream)（**R1 新增**）：行结束符 LF/CRLF/CR、只在空行派发、字段冒号后移除一个可选空格、多 `data:` 行以换行拼接。04.3 的四条规则逐条对应；示例只实现"还原完整事件"，`id:`/`retry:` 重连语义、`Last-Event-ID` 续传、UTF-8 BOM 去除声明为超出本章。
- [json-schema.org 入门](https://json-schema.org/learn/getting-started-step-by-step)、[类型关键字](https://json-schema.org/understanding-json-schema/reference/type)、[条件校验](https://json-schema.org/understanding-json-schema/reference/conditionals)（**R5 新增**，原文 "The `if`, `then` and `else` keywords allow the application of a subschema based on the outcome of another schema"）。
- [AWS S3 预签名 URL 说明](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)（**三轮 C4 新增引用**，正文落位 `api-key-basics.md:127`，标注核对日期 2026-11-13）：预签名 URL 的**正常用途**就是让授权客户端限时上传/下载，有效期到点自然失效——支撑 04.6 练习把"给了签名 URL"与"给了无权用户可用的他人私有对象链接"分开定性。本步骤按"不联网新核源"约束未重新抓取该页，链接与日期沿用修订正文（**主会话收尾校订已于 2026-11-17 重新访问该页并核对原句，见 §8·3**）；README:75 的来源清单已把它与 Anthropic 限额页一并列出。
- 正文实际引用 18 条官方/标准 URL（`grep -rhoE 'https?://…'` 去重统计，域名分布：platform.claude.com 5、developers.openai.com 4、help.aliyun.com 5、json-schema.org 3、html.spec.whatwg.org 1），均带 2026-11-13 核对日期；核源抓取在 A2 完成（8 组主题全部取到原文），本步骤（A3）未再联网，只复核正文中的链接与日期。

### 4.5 未核验与降级处理记录

1. **Anthropic 无独立 authentication 文档页**：`/docs/en/api/authentication.md` 404；4.6 的头部事实全部改引迁移指南原文，未凭印象。（本轮未被推翻，保留）
2. 【更正·初稿此条已失效】初稿写"百炼兼容模式入参表未列出 `response_format` 这一事实已核验，正文只写未列出＋使用前核对"。**该结论经复核指向的具体参考页核对后不成立**，兼容 Chat 参考列出 text/json_object/json_schema；正文 04.4 与本报告 §4.1 已按新证据改写（见上表）。
3. OpenAI 拒答的内部结构字段（refusal 具体字段形态）未展开核验，正文只引用官方总体句，未引用内部字段名。（保留）
4. `demo-model-x/y`、全部 id/usage 数字、错误消息文本为虚构，正文与演示输出均标注"（虚构）"。（保留）
5. 【三轮更正】上一轮这条写成"`classify_http_error` 只按状态码归类"——**该表述已不准确**：函数自二轮起就接受 `body`，429 走 `_classify_429(body)`，三轮只是补齐了 429 的官方判别字段。仍然成立的边界是：**非 429** 的状态码不读错误体，所以 Anthropic 用 **400** `invalid_request_error` 表达的自设消费上限会归为 `invalid_request`；动作侧保守且正确（400 不自动重试），按二轮复核 C2 的定性**保留为有限映射的边界、不扩建**，正文 04.5:52 就地写明，本报告 §8·4 同步。

## 5. 示例、测试与实际执行结果

### 5.1 文件与规则共享（针对 03 章"两处校验漂移"的教训）

【更正·初稿两处失实】初稿本节有两处与代码不符，本轮先讲清"初稿错在哪"，再写现在的状态：

1. **"请求体里的 `response_format.json_schema.schema` 直接由 `TRIAGE_SCHEMA` 同源字段构成"——初稿不成立。** 初稿实为在 `api_samples.py` 里**手抄的第二份 Schema**，值相同、测试比对也相同，但改一处不会同步另一处，正是"同一规则源"这句话被复核判为描述不真实的原因。本轮改为 `copy.deepcopy(TRIAGE_SCHEMA)`（`api_samples.py:56`），"同一规则源"这句**现在才成立**；深拷贝只解决"两边不互相改写"，同源靠的是常量引用本身。
2. **初稿对检查器能力的描述过高**：写"有限校验器，支持子集 object/string/boolean、properties、required、enum、additionalProperties=false；子集外关键字直接 `ValueError`"。承诺没错，实现没做到——嵌套对象里的 `required`、根层 `enum`、数据里没出现的那个字段上的 `minLength` 都会被**静默放过**（返回空问题列表），等于"声称检查了自己没检查的东西"。本轮按复核给的**优先方案**收窄：`_require_flat_object_schema`（`model_api_parsing.py:71`）与数据无关地先走查 Schema 形状，超出扁平分诊子集一律 `ValueError`；`validate_against_schema`（:124）第二步才碰数据。未实现递归子集，取舍见 §6·R2。

修订后的文件职责（行号与规模按**三轮落盘**实测，`wc -l` + `grep -n '^def\|^_QUOTA\|^TRIAGE'` 逐个定位；二轮记录被取代处在句中标出）：

- `examples/model_api_parsing.py`（**838 行**，二轮记录 804）：唯一规则源。`TRIAGE_SCHEMA`（:47）、`SUMMARY_MAX = 40`（:44）、`_require_flat_object_schema`（:71）＋`validate_against_schema`（:124）、`contract_problems`（:168，与第 03 章规则一致）、`classify_output`（:202，返回 `(layer, problems)`）、两个响应提取器（:240/:301）、`_split_sse_field`（:360）＋`parse_sse_stream`（:447）、`assemble_openai_stream`（:480）/`assemble_anthropic_stream`（:557，**终止后状态保护在事件入口 :581–:587**）、完成门槛 `openai_stream_ready`（:638）/`anthropic_stream_ready`（:667）〔二轮记为 :632/:661〕、`_QUOTA_HINTS`/`_RATE_LIMIT_HINTS`（:715/:719）＋`_error_body_strings`（:723）＋`_classify_429`（:752）＋`classify_http_error(status, body=None)`（:773）＋`should_retry(error_kind, side_effects=False)`（:801）〔二轮记为 :701/:703/:726/:743/:767，两轮之间只有插入导致的行号后移，签名未变〕。模块 docstring 白纸黑字列出支持子集与四条 SSE 超出范围项。
- `examples/api_samples.py`（**644 行**，二轮记录 618）：全部虚构样本与五段演示。`REQUEST_OPENAI_STYLE`（:44，Schema 见 :56 深拷贝）、`TRIAGE_JSON`（:61）、`RESPONSE_OPENAI_TRUNCATED` 的 `completion_tokens: 8`（:120）、四种 OpenAI 流式文本（:219/:233/:237/:249，含 NO_DONE/LENGTH/ERROR 分支）、Anthropic 两条流（正常流 :299、`max_tokens` 分支 :316 起）、**七个**错误 fixture（:346–:384，含**四个同为 429** 的不同原因；二轮记录"六个/三个"）——新增的 `ERROR_429_ANTHROPIC_SPEND_CAP` 在 :371–:380、门槛演示 `_stream_gate`（:437）、八分支演示（`demo_streaming` :459 起，⑦ :520–:526、**⑧ :528–:540**）、五段演示（:397/:404/:459/:549/:605）、`main`（:632，入口 `if __name__` 在 :643）。
- `examples/test_model_api.py`（**767 行**，二轮记录 682）：**82 项**测试，9 个 TestCase：TestSchemaValidator 12、TestSseParsing 12、**TestErrorBranches 16**、**TestStreamingAssembly 13**、TestExtractResponses 9、TestStreamReadinessGate 7、TestContractRules 5、TestDemoConsistency 5、TestClassifyOutput 3（合计 82，本步骤用 `unittest.TestLoader().discover()` 逐类计数核对；三轮新增 7 项即 TestStreamingAssembly 10→13 与 TestErrorBranches 12→16，见 §6A）。其中"复核反例"一节（文件头 :9 已写明对应"首轮 R1–R4、R6 与二轮 C1、C2"）逐条对应复核指出的输入，见 §6.0 与 §6A。覆盖面含：相邻合法输出、缺/多字段、类型错、枚举外、契约四类违规（invalid 白名单与 41 字 summary）、截断、字节分块切进多字节中文、分块大小 1/3/9/64/4096 结果不变（`test_model_api.py:301`，二轮记为 :299；Anthropic 演示另用 7 字节切块）、流中断 `incomplete=True`、脏数据行不崩溃、五类错误＋超时只读/副作用分支。
- 演示与测试**共用**同一解析/校验模块；正文数字与实际输出一致（本步骤逐项复算，见 §6.0 与 §6 各 R）。

### 5.2 写作阶段实际执行的命令与结果（草稿路径）

本步骤（A3）在项目根目录重跑，环境 Python 3.11.5，全程离线。完整命令与实测结果见 §6.0；此处保留初稿记录并注明其已被取代：初稿本节记的是"Ran 40 tests OK（首轮 1 失败：refund/medium 的 `needs_human` 误写为 true，按第 03 章双向规则改样本）"。【更正】**40 项这个数字已过期**——R1–R4/R6 要求把这些反例补进自有测试，二轮修订后为 **75 项**；【三轮更正】三轮（C1 三项 + C2 四项）后为 **82 项**，README:57 已同步为"82 项"，本报告当前测试数以 §6A.0 的实跑为准，不再在任何地方使用 40 或 75 作为现值。

### 5.3 正式发布后应执行的命令（写入 README 与正文，阶段 B 验证）

```sh
python3 content/model-api-structured-output/examples/api_samples.py
python3 -m unittest discover -s content/model-api-structured-output/examples -p 'test_*.py' -v
pnpm content
```

**两套路径的差异要说清**：正文与 README 里给读者的命令一律写 `content/model-api-structured-output/…`（任务简报要求：正文展示发布后的正式路径，不让读者去抄草稿路径）；本轮**实际执行**用的是草稿路径 `docs/content-drafts/model-api-structured-output/…`。两者只差目录前缀，文件名、参数、期望输出完全一致，阶段 B 同步后可原样执行。本步骤对草稿路径的四条命令实跑取到的输出，就是正文里那批数字的来源；`pnpm content` 与正式路径下的执行**本轮未做**（§8）。

## 6. 二轮修订（R1–R8）逐项交付

### 6.0 修订后全量验证（本步骤实跑，四条命令）

```sh
python3 docs/content-reviews/04-review-regressions.py -v
# → Ran 12 tests, OK；退出码 0。12 项全过，含初稿暴露问题的 11 项：
#   unterminated_done_is_not_dispatched / line_endings_across_byte_chunks / data_spaces_preserved
#   / nested_schema_is_checked_or_rejected / object_enum_is_checked_or_rejected
#   / unsupported_absent_nested_schema_rejected / nonobject_json_is_schema_mismatch
#   / openai|anthropic_nonobject_event_is_reported / openai_error_event_is_reported
#   / choices_are_not_concatenated / valid_triage_control

python3 -m unittest discover -s docs/content-drafts/model-api-structured-output/examples -p 'test_*.py' -v
# → Ran 75 tests, OK（0.003s）；退出码 0　【三轮取代：现为 Ran 82 tests OK，见 §6A.0】

python3 docs/content-drafts/model-api-structured-output/examples/api_samples.py
# → 五段演示正常输出（178 行）；退出码 0　【三轮取代：现为 188 行（第 3 段增 ⑧、第 5 段增一条 429），见 §6A.0】

python3 docs/content-drafts/model-api-structured-output/examples/model_api_parsing.py
# → 退出码 0、stdout 0 字节：该文件**无独立演示入口**（无 `if __name__ == "__main__"`，
#   演示入口只有 api_samples.py:643 与 test_model_api.py:766；二轮记为 :617/:681）。它是被 import 的规则源，
#   正文未把它写成可执行脚本，README 实践入口也只指 api_samples.py。
```

另做两项定向复算（不改代码，只调用模块）：

- 字节切分：`OPENAI_STREAM_TEXT.encode()` = **761 字节**，`chunk_bytes(…, 9)` = **85 块**，其中单独非法 UTF-8 的 **4 块**，还原 **10 事件**、`incomplete=False`、`done=True`、`finish_reason="stop"`、拼装文本 `== TRIAGE_JSON` 为 True、门槛 `accepted=True`（阻断 0 条）；Anthropic 每块 7 字节还原 **10 事件**。与 04.3:48-55 逐字一致。
- 中断分支：`chunk_bytes(...)[:14]` → **1 个**事件、拼装文本 `''`、`incomplete=True`、`finish_reason=None`、`done=False`、门槛 `accepted=False` 且**恰好 3 条阻断**（残片／未收到 `[DONE]`／结束原因不是 stop）。与 04.3 分支表 ③ 一致（该表三轮由七分支扩为**八分支**，`streaming-output.md:70`；本节数字三轮复算未变，见 §6A.5）。
- 演示第 4 段计数：15 条样本 → 3 条通过 / 2 条 `parse_error` / 6 条 `schema_mismatch` / 4 条 `contract_mismatch`，与 04.4:57、04.5:22 一致。

### R1 · 未结束的 SSE 事件被人为补齐；合法换行也解析错误（P1）

- **修复位置**：`examples/model_api_parsing.py` `_split_sse_field`（:360）与 `parse_sse_stream`（:447）整体重写；调用方 `assemble_*`（:480/:557）不再依赖残片补全；正文 `streaming-output.md:33-41`（输入前提＋四条规则＋不覆盖项）、`:115`（自检 2）。
- **实际命令与输出**（本步骤直接喂复核给的四个输入）：
  - `parse_sse_stream([b"data: [DONE]"])` → `events=[], incomplete=True`：不再伪造 `[DONE]`，下游不会报告 done。
  - 逐字节切块的 `data: one\r\n\r\ndata: two\r\r` → 2 个事件（`one`/`two`）、`incomplete=False`：CRLF 与独立 CR 都识别，跨块 CR 挂起等待下一个字节确认。
  - `[b"data:  hello  \n\n"]` → `data == ' hello  '`：冒号后只移除一个可选空格，未 `.strip()`。
  - 跨块切在值中间（`b"data: hel"` + `b"lo  \n\n"`）→ `'hello  '`：尾部空格保留。
- **新来源**：WHATWG SSE 事件流解析（核对日期 2026-11-13）；`id:`/`retry:` 重连语义、`Last-Event-ID`、UTF-8 BOM 去除在模块 docstring 与 04.3:43 双双声明为超范围（不是"不必实现"）。
- **取舍**：只实现"还原完整事件"这一层输入边界，不引入网络框架；宁可 `incomplete=True` 也不发明事件。测试保留原中文切块用例并新增 4 条 R1 反例（TestSseParsing 12 项）。

### R2 · 有限 Schema 检查器静默放过自己声称检查的规则（P1）

- **修复位置**：`model_api_parsing.py:60-64`（`_ROOT_SCHEMA_KEYWORDS`/`_PROPERTY_SCHEMA_KEYWORDS`/`_PROPERTY_TYPES`）、`:71` `_require_flat_object_schema`、`:124` `validate_against_schema` 改为"先无条件走查 Schema 形状，再碰数据"；`api_samples.py:56` 改 `copy.deepcopy(TRIAGE_SCHEMA)`；正文 `structured-output.md:76-90`（同一规则源＋检查器两步能力）、`:103-121`（就地练习 A/B/C/D）、README:55、README 实践入口 :66-69。
- **实际命令与输出**（四份 Schema 就地练习逐条重跑）：
  - A（string 属性＋required＋`additionalProperties:false`）→ 正常校验，契约内数据返回 `[]`；
  - B（属性带 `minLength`）→ `ValueError: 字段 note 的子 Schema 不支持关键字 'minLength'…`；
  - C（`meta` 为嵌套 object）→ `ValueError: 字段 meta 的子 Schema 不支持关键字 'properties'…`，**正文引用的这句报错文本与实际输出逐字一致**；
  - D（`additionalProperties: true`）→ `ValueError: additionalProperties 只支持 false：契约外字段必须报错`；
  - "无数据字段也不能跳过"这条验收：对**不含 `meta` 字段**的数据 `{"note":"ok"}` 送检 C，仍抛同一 `ValueError`——拒绝与数据无关。
  - 同源验收：`TestDemoConsistency` 5 项断言请求 Schema 与 `TRIAGE_SCHEMA` 值相等、非同一对象、改请求体不污染常量、且声明的 Schema 落在检查器支持范围内。
- **新来源**：无新增外部事实（本轮属实现与表述一致性）。
- **取舍**：复核给了两条路（明确收窄子集 vs 真正实现递归）。**选了收窄**：本章只需服务扁平分诊对象，递归求值会把教学重心推给验证器实现；代价是"嵌套 Schema 直接被拒"，因此 04.4:82-90 与 README 都明写"有限手写实现、不是通用 JSON Schema 验证器、工程上应用成熟库"，并保留 `ValueError` 而不是返回空列表——宁可报错，也不假装验证。测试期望同步：`test_unsupported_keyword_rejected_even_without_that_field`。

### R3 · 流式异常分支崩溃或静默丢失，多候选被拼成一个答案（P1）

- **修复位置**：`model_api_parsing.py:480` / `:557`（非对象 JSON 与 `{"error":…}` 进 `problems`、只取 `choices` 中 `index==0`、`[DONE]`/`message_stop` 之后的数据不追加并记 problem）、`:632` / `:661`（新增四条完成门槛；三轮后因插入分别为 :638/:667）、`api_samples.py:427` `_stream_gate`（三轮 :437）与分支演示（三轮由七分支扩为**八分支**，新增 ⑧ 见 §6A·C1）、正文 `streaming-output.md:57-64`（门槛表）、`:70-80`（分支表，三轮 `:70-81` 八分支）、`:84-86`（三条边界，三轮 `:85-89`）。
- **实际命令与输出**（演示第 3 段实跑，退出码 0）：①/② 两条正常流 `accepted=True` → 才进三层判定得 `layer=ok`；③ 前 14 块 → `accepted=False`＋3 条阻断；④ 文本与非流式**逐字相同**但缺 `[DONE]` → `accepted=False`，阻断理由一条；⑤ `[DONE]` 已到但 `finish_reason="length"` → 文本停在 `…summary": "无法登`，`accepted=False`；⑥ 流中 `error` 事件（文本仍完整、`done=True`）→ `accepted=False`，problems 记录该 error；⑦ Anthropic `stop_reason="max_tokens"` → `accepted=False`。`data: null` / `data: []` 与 `{"error":…}` 均**不再崩溃**（原两处 `AttributeError` 消失），多候选不再拼成 `AB`。
- **新来源**：无新增事实，门槛依据是既有页面（`[DONE]`、`finish_reason`/`stop_reason` 语义）＋教学闭环要求；`message_stop` 是结束依据一条引 Anthropic 流式文档（2026-11-13）。
- **取舍**：门槛只做"这串事件能不能当一次完整回答用"的四条布尔判断，不实现 SDK、不做续传、不管理并行候选（`n>1` 时**拒绝拼接**而不是支持）。迁移方式：调用方由"取 text 就解析"改为"先 `openai_stream_ready(...)`，accepted 才 `classify_output`"，README/正文按该顺序叙述。

### R4 · 只凭 429 判可重试，遗漏余额和额度不足（P1）

- **修复位置**：`model_api_parsing.py:701-703`（`_QUOTA_HINTS`/`_RATE_LIMIT_HINTS`；三轮 :715/:719）、`:726` `_classify_429`（三轮 :752）、`:743` `classify_http_error(status, body=None)`（三轮 :773；签名扩展，向后兼容：不传 body 时 429 → `unknown`）、`:767` `should_retry`（三轮 :801）；`api_samples.py:346-371` 六个错误 fixture（含三个同为 429 的不同原因）——**三轮已改为七个 fixture / 四个 429，见 §6A·C2**；正文 `validation-and-errors.md:29-46`（429 拆三行＋来源；三轮 `:36-48`）、`:54-62`（重试表；三轮 `:56-66`）、`:90-96`（练习 B；三轮 `:93-101`，并新增第三条错误体）。
- **实际命令与输出**（逐项调用模块）：

  | 输入（虚构错误体） | 类别 | 只读请求重试 |
  |---|---|---|
  | 401 `invalid_api_key` | `invalid_api_key` | **False**（明确拒绝） |
  | 400 `InvalidParameter` | `invalid_request` | **False** |
  | 429 `rate_limit_error` | `rate_limited` | **True**（已确认暂时限速，有限退避） |
  | 429 `insufficient_quota` | `quota_exceeded` | **False**（退避不能解决） |
  | 429 读不出 code/type | `unknown` | **False**（原因未定，保守） |
  | 500 `api_error` | `server_error` | **True**（只读） |
  | `timeout` / `network_error` | 同名 | 只读 **True** ／ 有副作用 **False** |
  | `classify_http_error(429)` 不带 body | `unknown` | False |

  演示第 5 段把这八条连理由一起打印，退出码 0；429 命中 `insufficient_quota`、`Throttling.AllocationQuota`、`Arrearage` 三类前缀均判 `quota_exceeded`。【三轮】该段现为**七个错误样本（四个 429）+ 两条超时**，逐条实测见 §6A·C2 的表。
- **新来源**：OpenAI [错误码](https://developers.openai.com/api/docs/guides/error-codes)、Anthropic [错误](https://platform.claude.com/docs/en/api/errors)、百炼 [错误码](https://help.aliyun.com/zh/model-studio/error-code)（均 2026-11-13）。
- **取舍**：状态码只做初分类，细分类**靠错误体字符串匹配**（教学用归一化，不是厂商 SDK 的错误对象）；未知 429 **默认不判限速**，把"不确定"显式化。代价是各家新错误码需要补 hint 表（§8·6）。正文思考题不再把"429 一律可以重试"当预设答案。

### R5 · 若干接口事实与 Schema 能力被过度概括（P2）

- **修复位置与逐条结论**：
  1. 百炼 `response_format`：`structured-output.md:36-39` 改为"兼容与原生参考**都列出** text/json_object/json_schema，支持模型不同"，并新增一段"方法教训：入口页缺项 ≠ 完整参考表；列出 ≠ 你这个模型 ID 支持"；报告 §4.1/§4.5 同步更正。
  2. "非流式必须关思考"：`call-parameters.md:60-63` 限定为**模型相关**，并给出两条原文反例（可运行的 `enable_thinking=True`＋`stream=False` 示例 vs 仅流式模型报 400）；正文其余处不再出现无范围限定的该说法。
  3. 跨字段规则：`structured-output.md:47-53` 改为"JSON Schema 可用 `if/then` **部分表达**；本章仍用程序检查，因为供应商子集与本检查器都不实现它；即使供应商支持 `if/then`，语义正确性也不由结构规则保证"。
  4. `max_tokens` 语义：`call-parameters.md:30-37` 写"额度不是必然消耗"（引 "may stop *before* reaching this maximum"）、思考 token 计入 `max_tokens`、`budget_tokens` ≥1024 且 < `max_tokens`；截断样本不再声称恰好 8 token（`:56` 明确"演示 fixture 填 `completion_tokens: 8`，不代表这段文本恰好等于 8 个 token，切断点对应多少 token 只有真实 tokenizer 才知道"——该 fixture 实际位置 `api_samples.py:120`）。
  5. Anthropic 约束支持拆两条路径：`structured-output.md:41` 区分直接 HTTP（不受支持关键字 → 400）与 SDK helper（转换 Schema ＋ 校验响应原文 → `parsed_output`）。
- **实际命令与输出**：本步骤以扫描方式验证表述落位——逐条 `grep -rn "未列出" / "五层" / "上一章" / "恰好 8" --include='*.md' .` 在 7 份正文中**各零命中**（§7 全表）；A/B/C/D 与参数组合练习的期望值逐条对代码复算（R2/R7 小节）。
- **新来源**：百炼 OpenAI 兼容 Chat 参考、百炼深度思考、Anthropic Messages 参数说明（`/api/messages/create`）、Anthropic 结构化输出、json-schema.org 条件校验（均 2026-11-13，A2 抓取核对）。
- **取舍**：参数支持仍写"按模型核对"，不把任何一家的当前清单当通用规范；对"列表里列出了"与"你手上模型支持"两层分开表述，宁可多写一句方法也不写得更短。

### R6 · 可解析与结构合规在代码中混淆（P2）

- **修复位置**：`model_api_parsing.py:202` `classify_output`——合法 JSON 的非对象交给 Schema 的顶层 `type` 判定，返回 `schema_mismatch`；`test_model_api.py` 中原 40 项里"`[]` → parse_error"的错误期望被纠正（`TestClassifyOutput.test_legal_json_nonobject_is_schema_layer`）；正文 `validation-and-errors.md:7-24`（三步表补 `[]`/`null`/`42`/`"hello"` 一行）、`:22`（口径说明）、`structured-output.md:55-68`（三层对比表同列）。
- **实际命令与输出**：`classify_output('null')` → `('schema_mismatch', ['顶层类型应为 object，实际为 NoneType'])`；`'[]'` → `…实际为 list`；`'42'` → `…int`；`'"hello"'` → `…str`；`'{"a":'`（真截断）→ `('parse_error', ['输出不是合法 JSON（可能被截断或混入其他文本）'])`。04.5 练习 A 引用的层名与理由与实际一致。
- **新来源**：无新增外部事实（属分层定义与代码/测试对齐）。
- **取舍**：删掉"五层"框架，改叫**内容检查三步 ＋ 请求/传输错误两组**，各给"谁说了算"的检测依据；`ok` 只表示机械检查通过这条边界继续保留，并在两步之间加"门槛先于内容"一节（`:25-28`），避免把超时硬塞进内容层。

### R7 · 正文完整案例与练习反馈不足，并增加了不存在的前置（P2）

- **修复位置**：README:49（硬前置仅 02、03 降为推荐补读）＋README:11-31（分诊契约最小摘要：4 字段表＋跨字段规则＋invalid 固定输出＋演示工单期望输出）；`messages-and-responses.md:19-98`（省略号 JSON 全部换成与 `api_samples.py` 常量逐字一致的完整请求与两种响应）＋`:99-120`（三站中间值）；六节各新增**就地练习＋参考结果**；`call-parameters.md:19` "上一章"→"下一章（第 05 章）"；README 把"分块解析叫 Schema 检查器"的错标改为 SSE 分块解析／Schema 检查器（有限子集）两条；README:57 测试数 75（三轮已同步为 82，见 §5.2/§6A.0）。
- **实际命令与输出**：三站第 1 站字符串与截断样本经代码核对——`extract_openai_completion(RESPONSE_OPENAI_TRUNCATED)` 返回 `'{"category": "bug", "urgency": "hi'`，与 04.1:120 写的**逐字相同**；`RESPONSE_OPENAI_TOOLCALLS` 返回 `(None, info)` 且 `info["tool_calls"]` 非空，与 04.1 练习参考结果一致。§7 的扫描确认"上一章"在正文中零命中、测试数旧值 40 在正文中零命中。
- **新来源**：无（本轮属教材反馈与前置关系，未引入外部事实；未改图谱依赖）。
- **取舍**：外站核对保留但降级为"附加练习"，每节至少一项就地可做并有参考结果；按验收要求"不按字数扩写、不向 UI 加开发注脚"。

### R8 · 密钥检查命令会打印疑似密钥，且不能证明没有泄露（P2）

- **修复位置**：`api-key-basics.md:3`（首句限定"服务端长期密钥"，与短期受限凭据例外一致）、`:19`（新增"浏览器不直连 ≠ 服务端响应没泄密"）、`:49-99`（原 `grep -rn "sk-"` 回显风险改为 5 步临时虚构目录演练：mktemp 建、跑完删；命令自带 `--exclude-dir=node_modules/.git/.local`；`-l`/`-c`/`-o` 三种不回显原文的输出形态；`-o` 配 `{3}` 只输出前缀掩码）、`:96-99`（"未命中只是有限线索"的模式表）、`:119`（截图练习；**三轮改为 `:120–131` 的 A/B 两情形，见 §6A·C4**）、`:124`（练习明确禁止扫描本仓库真实文件；三轮该行在 `:134`）。
- **实际命令与输出**（本步骤在 `mktemp -d` 临时目录内按正文五步重跑，随后 `rm -rf`；未触碰本仓库任何真实文件）：
  - 第 2 步 `-rlE` → 只列出 `<TMP>/src/client.js` 一个文件，`safe.py` 与两个被排除目录都不出现；
  - 第 3 步 `-rcE | grep -v ':0$'` → `<TMP>/src/client.js:1`（只有计数）；
  - 第 4 步 `-rnEo … 'sk-[A-Za-z0-9]{3}'` → `<TMP>/src/client.js:1:sk-dem`——**与正文写的实际输出一致**，控制台只见前缀，整行原文（含假密钥 `sk-demoFAKE01234567`）未回显；
  - 第 5 步删除后目录确认不存在。
- **新来源**：无新增外部链接（事实仍来自 §4.2 的 OpenAI API keys 指南与 §4.1 的百炼获取 API Key，2026-11-13）。
- **取舍**：不建密钥扫描产品，只演示"能定位假现场且不回显凭据"；把"证明没有密钥"降级为"一条有限线索"，把真正的兜底指向 CI 专项扫描与服务端可撤销/用量告警。

## 6A. 三轮修订（C1–C4）逐项交付

对象是 [04-codex-review-round2.md](./04-codex-review-round2.md)（判定**修改后再发布**，只余 C1/C2 两项 P1 与 C3/C4 两组正文纠错）。本轮按用户指示**只修 C1–C4**，二轮已判定通过的部分（§6 的 R1 核心、R2、R3 非对象/多候选/OpenAI 错误分支、R4 三分骨架、R5、R6、R7、R8）**一律未重写**。

编号说明：本节插在本报告 §6（二轮）与 §7（一致性扫描）之间，记作 **§6A** 而非新占 §7——§7–§12 已被正文与 §8/§9 多处交叉引用（"见 §7"、"§8·4"、"§9 第 4 条"），改号会让旧引用全部失效，语义自洽优先于连号。

### 6A.0 三轮复跑（本步骤在项目根目录实跑，Python 3.11.5，全程离线）

```sh
python3 docs/content-reviews/04-review-round2-regressions.py -v
# → Ran 6 tests in 0.001s，OK；退出码 0（stdout+stderr 共 11 行）
#   二轮该脚本报告 8 failures、0 errors、退出码 1；本轮未改动该文件，6 项全过：
#   test_normal_anthropic_stream_control / test_stop_reason_cannot_be_rewritten_after_message_stop
#   / test_usage_cannot_be_rewritten_after_message_stop / test_anthropic_spend_cap_is_not_retryable
#   / test_explicit_openai_quota_codes_are_classified / test_known_quota_and_transient_rate_controls

python3 docs/content-reviews/04-review-regressions.py -v
# → Ran 12 tests in 0.000s，OK；退出码 0（17 行回显）——首轮 12 项反例无回归

python3 -m unittest discover -s docs/content-drafts/model-api-structured-output/examples -p 'test_*.py' -v
# → Ran 82 tests in 0.004s，OK；退出码 0（87 行回显）

python3 docs/content-drafts/model-api-structured-output/examples/api_samples.py
# → 五段演示正常输出，188 行（`wc -l` 实测；二轮为 178 行），退出码 0

python3 docs/content-drafts/model-api-structured-output/examples/model_api_parsing.py
# → 退出码 0、stdout 0 字节（仍无独立演示入口，与 §6.0 一致）
```

复核要求的**四条命令退出码逐条为 `0 / 0 / 0 / 0`**（第五条是规则源的入口确认，同样 0）。**§6.0 里被取代的两个数字**：自有测试 75 → **82**，演示 178 行 → **188 行**；§6.0 的定向复算（761 字节 / 85 块 / 4 块非法 UTF-8 / 10 事件 / 前 14 块 = 126 字节 / 1 事件 / 3 条阻断 / 第 4 段 3+2+6+4 计数）本步骤重新复算，**全部未变**。

### C1 · P1：message_stop 之后仍能改写结束原因与用量

- **修复位置**：
  - `examples/model_api_parsing.py:581–587` —— 在**事件入口**统一判定 `info["stopped"]`：消息已结束后到达的任何事件一律忽略，并各记一条 problem（`"message_stop 之后仍有事件（…）：已忽略，不改变文本、结束原因与用量"`）。文本、`stop_reason`/`truncated`、`usage` 三类状态在终止后**都**不再变动。
  - 原先只挂在 `content_block_delta` 分支上的保护**已删除**：`:607–615` 现在只做 `text_delta` 拼接与 `input_json_delta` 计数，不再判 `stopped`——正是复核指出的"只给 text delta 单独加保护"这一结构问题。
  - `model_api_parsing.py:565–567` docstring 同步为"**message_stop 之后的任何事件都不再采信**：不追加文本，不改 stop_reason/truncated，也不覆盖 usage，并各记一条 problem"。
  - `examples/api_samples.py:528–540` 演示新增分支 **⑧**：复用 ⑦ 的事件流（`stop_reason=max_tokens`），在 `message_stop` 之后再追加一条 `message_delta{delta.stop_reason="end_turn", usage.output_tokens=9999}`。
  - `examples/test_model_api.py:505`（终止后改写 `stop_reason`，含 `max_tokens`/`refusal` 两个 `subTest`）、`:518`（终止后改写 `usage.output_tokens`）、`:529`（终止后再来 `message_start` 不回开状态，`input_tokens` 仍为 312）；正常流对照仍保留在同一类中并通过。
  - 正文：`streaming-output.md:70`（八个分支）、`:81`（⑧ 行）、`:83`（⑧ 与 ③ 分属两种情形）、`:89`（"保护写在**事件入口**而不是只写在文本增量分支上"）、`:99` 新增误区行"`message_stop` 之后又来一条 `message_delta`，要不要按最新值更新？"、`:108` 练习 1 改为"对照第 3 段输出的八个分支"。
- **实际命令与输出**（演示第 3 段 ⑦/⑧ 实跑，`api_samples.py` 输出第 106–118 行，逐字复制）：

  ```text
  ⑦ Anthropic stop_reason = max_tokens（truncated = True）
    门槛判定：
      拼装文本 = {"category": "bug", "urgency"
      完成门槛 accepted = False
        - stop_reason 为 'max_tokens'，不是 end_turn：不能判定分诊已完成（max_tokens=截断，refusal=拒答，tool_use=等工具结果）
      门槛未通过：本次响应不算完成，已收到的增量不进入分诊结果
  ⑧ message_stop 之后再发一条 message_delta（想改成 end_turn、并把用量写成 9999）：stop_reason = max_tokens | usage = {'input_tokens': 312, 'output_tokens': 8}
    门槛判定：
      拼装文本 = {"category": "bug", "urgency"
      完成门槛 accepted = False
        - stop_reason 为 'max_tokens'，不是 end_turn：不能判定分诊已完成（max_tokens=截断，refusal=拒答，tool_use=等工具结果）
        - message_stop 之后仍有事件（'message_delta'）：已忽略，不改变文本、结束原因与用量
      门槛未通过：本次响应不算完成，已收到的增量不进入分诊结果
  ```

  即复核要求的三点同时成立：`stop_reason` **仍是 `max_tokens`**、`usage` **仍是 `{'input_tokens': 312, 'output_tokens': 8}`（9999 未覆盖）**、门槛 **`accepted=False` 且恰好两条阻断**（结束原因不过 + 终止后仍有事件）。另复算正常流：`usage` 为 `{'input_tokens': 312, 'output_tokens': 41}`、`problems=[]`、`anthropic_stream_ready(info, False) = (True, [])`——正常流未被保护逻辑误伤，复核要求的"正常流仍须通过"成立。
- **从失败到通过**：二轮该脚本对本项报 2 个失败测试（`test_stop_reason_cannot_be_rewritten_after_message_stop` 的两个 `subTest` 计 2 failures、`test_usage_cannot_be_rewritten_after_message_stop` 1 failures）；本步骤同一脚本 **6/6 OK、退出码 0**，且该文件零改动（mtime 停在 11-13 18:38）。
- **本轮取舍**：只做"入口设防 + 记一条 problem"，靠门槛第 4 条把这条流拒掉；不校验事件顺序、不引入协议状态机、不新增错误类别，也不给 `message_start` 重开 `started`/`usage`（复核只要求"后续数据不能修改文本、结束原因或用量"）。终止后事件仍会逐条记 problem（一条也不静默丢弃），符合正文"终止标记后还有数据，本身就说明这条流不可信"。
- **来源与核对日期**：Anthropic [流式事件](https://platform.claude.com/docs/en/build-with-claude/streaming)（官方事件顺序以 `message_stop` 收尾），核对日期 **2026-11-13**（首轮/二轮已记录，本步骤按"不联网新核源"约束未重新抓取）。

### C2 · P1：官方消费上限错误被误判为可重试限流

- **修复位置**：
  - `model_api_parsing.py:715–718` `_QUOTA_HINTS` 补 `spend_limit`、`usage_limit`、`credit_balance_exhausted`、`balance_depleted`、`enforced_spend_limit_reached`；`:719–720` `_RATE_LIMIT_HINTS` 补 `slow_down`；`:706–714` 注释写明"判定顺序**先额度后限速**"与各码归属。
  - `model_api_parsing.py:723–749` `_error_body_strings` 增加读取 `error.details.error_code`（`:742–746`）——Anthropic 官方判别字段路径，此前只取顶层与 `error.code/type`。
  - `model_api_parsing.py:752–770` `_classify_429` 改为**先扫全部候选串判额度、再判限速**（`:763–769`）：具体额度原因优先于笼统的 `rate_limit_error` 类型名；读不出仍返回 `unknown`。
  - `model_api_parsing.py:773–798` `classify_http_error` docstring（`:780–790`）列出新码、`details.error_code` 路径与"额度类**优先于**限速类判定"。函数**签名未变**（复核明确"无需等待批准修改教学函数签名"）。
  - `api_samples.py:371–380` 新增 fixture `ERROR_429_ANTHROPIC_SPEND_CAP`（官方形状：`type:"error"` + `error.type:"rate_limit_error"` + `error.details.error_code:"enforced_spend_limit_reached"`，`message` 标注虚构）；`api_samples.py:605–621` 第 5 段演示由 6 个错误样本变为 **7 个（含 4 个 429）**（`:608–611`），小结句改为"同为 429 的动作不同…消费上限与限速共用 `rate_limit_error`，只能靠 `details.error_code` 分开"（`:619–621`）。
  - `test_model_api.py:639`（Anthropic 消费上限不可重试）、`:645`（OpenAI 四个明确额度码，4 个 `subTest`）、`:655`（百炼顶层 `code` 仍按原因二分）、`:664`（额度优先于笼统限速类型）；`:708` `test_same_429_different_actions` 由两样本扩为四样本，断言 `["rate_limited","quota_exceeded","quota_exceeded","unknown"]` 与 `[True, False, False, False]`。`:669 test_non_429_status_mapping_unchanged_by_body`（**二轮已有，本轮未计入新增**）把"非 429 不因 body 改变初分类"钉为契约测试。
  - 正文：`validation-and-errors.md:42`（限速行补 `slow_down` 与缺 `retry-after` 时的官方处置）、`:43`（额度行补四个 OpenAI 码 + Anthropic `details.error_code` 判别字段，删除"工作区消费上限"的笼统概括）、`:48`（改为官方原文引用 "Use it to tell this response apart from a rate limit" 与 "Not every 429 carries it; the spend-cap 429 never does"，并明确**不能反向推**；把 Messages 429 / 自设上限 400 / Claude Code 工作区 429 三种情形分开，声明教学只取 Messages 一条）、`:52` 新增"一条已知边界"段、`:82` 新增误区行、`:93–101` 就地练习 B 增加第三条错误体与判定、`:103` 样本数改为"七个错误样本（含四个 429）"；README `:56`（八个流式分支、四个 429 错误体）、`:57`（82 项测试）、`:75`（来源清单补 Anthropic 限额与消费上限页、AWS 预签名 URL 说明）。
- **实际命令与输出**（演示第 5 段实跑，退出码 0；下表给出四条 429 输入，演示回显把错误体截到前 72 字符加"……"，类别与重试判定为逐字输出）：

  | 429 输入（虚构错误体，演示逐字打印） | 类别 | 只读重试 |
  |---|---|---|
  | `{"type":"error","error":{"type":"rate_limit_error",…}}` | `rate_limited` | **True** |
  | `{"error":{…,"code":"insufficient_quota"}}`（OpenAI） | `quota_exceeded` | **False** |
  | `{"type":"error","error":{"type":"rate_limit_error","details":{"error_code":"enforced_spend_limit_reached"},…}}`（Anthropic 消费上限） | `quota_exceeded` | **False** |
  | `{"error":{"message":"…（未给出错误码）"}}` | `unknown` | **False** |

  定向复算（本步骤直接调模块）：`classify_http_error(429, ERROR_429_ANTHROPIC_SPEND_CAP[1])` → `quota_exceeded`，`should_retry(...) → (False, …)`；四个 OpenAI 额度码单独作为 `error.code` 输入均 → `quota_exceeded`（二轮报告"这组只安全地落到 unknown、没兑现正文承诺"这一点现已兑现）；`slow_down` → `rate_limited`；`{"error":{"type":"rate_limit_error","code":"insufficient_quota"}}` → `quota_exceeded`（额度优先）；`classify_http_error(429)` 不带 body 仍 → `unknown`；`classify_http_error(401, 额度错误体)` 仍 → `invalid_api_key`（非 429 不读 body）。
- **从失败到通过**：二轮本项 2 个失败测试（`test_anthropic_spend_cap_is_not_retryable` 1 failure、`test_explicit_openai_quota_codes_are_classified` 4 个 `subTest` 全 failure）；本步骤同一脚本 **6/6 OK**。`test_known_quota_and_transient_rate_controls`（百炼二分）二轮即为正常对照，本轮保持通过。
- **本轮取舍**：按复核给的"小范围、可测试的映射"执行——只补正文实际引用的明确字段/码，**不建供应商适配框架**、不做 SDK 错误对象建模、不改签名与类别集合。优先级用"两轮扫描"实现（先全表找额度、再找限速），代价是**同一错误体里若同时出现两类线索，一律按额度处理**（教学上取更保守的一侧，正文 `:48`/`:101` 已写明方向）。400 的账户类问题按复核意见**保留为边界**、不扩建映射（§8·4）。
- **来源与核对日期**：Anthropic [限额与消费上限](https://platform.claude.com/docs/en/api/rate-limits#reaching-your-spend-cap) 与 [#setting-your-own-spend-limit](https://platform.claude.com/docs/en/api/rate-limits#setting-your-own-spend-limit)、OpenAI [错误码](https://developers.openai.com/api/docs/guides/error-codes)、百炼 [错误码](https://help.aliyun.com/zh/model-studio/error-code)，核对日期均 **2026-11-13**（正文与 §4.2/§4.3 已记录；本步骤未联网重核，抓取由修订会话完成）。

### C3 · P2：04.2 练习答案与 04.3 互相矛盾、历史案例写错

- **修复位置与实况**：
  - `call-parameters.md:90`（思考题 3 参考要点）重写为"**别用上限数值去推结果，要看实际返回的结束原因和内容**"：截断文本**可能**残缺到连 JSON 都不成（本节反例 `{"category": "bug", "urgency": "hi` 就是切断点落在字符串内部那种），切断点若落在结构外面则残缺文本照样能 `json.loads` 通过、只是内容不完整；4096 **不保证**对任何具体输入够用，也**不排除**参数/凭据/传输等别层失败；顺序是先看结束原因、再谈内容检查。**收尾校订**：初稿这句曾把"碰巧合法的截断文本"举例指向"04.3 就地练习那条 `length` 分支"，而 04.3 的就地练习其实是**非法 JSON** 的截断文本（04.3 分支 ⑤）；已改为按判据陈述，并把"文本恰好合法、门槛仍因 `length` 拦下"这一情形锚回 04.3 就地练习所讲的**门槛次序**本身，不再暗示存在那样的演示样本。
  - `call-parameters.md:56`（反例表"教训"列）同步为"**结束原因才是截断的依据，能不能解析不是**"，并保留"演示样本的 `completion_tokens: 8` 只是虚构用量数字、不代表该段文本恰好 8 个 token"的免责。
  - `streaming-output.md:83` **删除**了"老写法会派发出一个 `[DONE]` 事件"这句错误历史叙述（复核指出：那 126 字节里**根本没有 `[DONE]`**，旧解析器只是把当时的残片补成事件），改为残片伪造的独立说明，并点明"⑧ 是同一条流被追加改写的情形，③ 是中断的情形，两回事"。
  - `streaming-output.md:98`（误区表"残片补个换行让解析器收尾"行）的伪造例子改为**末尾残片 `data: [DONE]` 未用空行终止**这一条**独立**反例——与 ③ 的中断情形不再混写。
- **实际命令与输出**：`grep -rn --include='*.md' "老写法" "派发出一个" "必然在解析层"` 在 7 份正文中**各 0 命中**（§7.1 扫描表）；支撑这两条改写的数字仍是 §6.0 的定向复算——`chunk_bytes(OPENAI_STREAM_TEXT, 9)[:14]` = **126 字节 → 1 个事件、`incomplete=True`、3 条阻断**（证明 126 字节里确实没有可派发的 `[DONE]`），`parse_sse_stream([b"data: [DONE]"])` → `events=[]`、`incomplete=True`（首轮反例 `test_unterminated_done_is_not_dispatched` 本步骤仍 12/12 覆盖）。**代码未改动**：C3 是表述问题，两条反例早已由 R1 的实现与测试保证。
- **本轮取舍**：按复核给的两种方式选了"**删掉旧实现历史**"这一半 + 独立反例说明另一半；修订过程本身（初稿如何写错、复核如何指出）**不写进教材**，只留在本报告。04.2 的答案不做"4096 就够了"这类数值承诺，改为给判读顺序。
- **来源与核对日期**：无新增外部事实（属正文内部一致性与历史叙述更正；引用的仍是 04.3 已有的 WHATWG SSE 与 Anthropic 流式页，2026-11-13）。

### C4 · P2：04.6 练习把"看见凭据样式"等同于泄露

- **修复位置与实况**：
  - `api-key-basics.md:120–131` 就地练习改为**证据充分**的两个情形：**A**（`:122`）构建产物 `dist/app.js` 含一条**完整可用的长期服务端密钥**且部署在公开站点；**B**（`:123`）`/api/triage/report` 响应里带一个签名下载 URL，指向**用户 4001 的私有报告**，实测**用户 4002 也能取到**，URL 有效期 15 分钟。参考结果（`:124–129`）**先核实凭据类别与权限事实**再判断：A → 撤销并轮换 + 修构建 + 查用量；B → 问题在**服务端签发前未做归属校验**，动作是修鉴权与审计，**不是**禁用预签名机制，URL 15 分钟自然失效、不必按长期密钥泄露那样全量轮换；`:129` 另给汇报方法（凭据类别 + 位置 + 是否完整可用 + 谁能拿到，不贴原文）。
  - `api-key-basics.md:131` 补"不要把普通用户**访问令牌**、**短期受限临时凭据**、给授权用户的**限时下载链接**与**长期服务端密钥**混为一谈"。
  - `api-key-basics.md:113` 新增误区行"响应里出现带签名参数的 URL 就是泄露？"（判据是**能给谁用、授权什么操作与多长时间**）；`:112` 原行改为"**不该给这个用户**的签名 URL"，不再把返回签名 URL 一律当泄露。
- **实际命令与输出**：`api_samples.py` 与本项无关，本项无可跑数字；验收方式为读取正文并核对判据与代码无关（04.6 不含代码分支）。`grep -rn "立即撤销" api-key-basics.md` → **0 命中**（旧的一律"必须立即撤销"结论已不存在）；`grep -rn --include='*.md' "预签名"` → 3 处：`api-key-basics.md:113`/`:127`（均带"正常用途"限定）与 `README.md:75`（来源清单）。§6·R8 的三步 grep 演练**本轮未重跑**（该节代码与命令未改动，且演练对象是临时虚构目录，重跑不产生新证据）。
- **本轮取舍**：按复核给的第一种方式（改成证据充分的两个例子）**并**采用"答案先核实再判断"的表述；不建密钥扫描工具（复核明确"不要求增加扫描工具"）。
- **来源与核对日期**：[AWS 预签名 URL 说明](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)，正文 `api-key-basics.md:127` 标注核对日期 **2026-11-13**，与本章其他条目一致（修订会话访问确认 200；本步骤按"不联网新核源"约束未重新抓取）。

### 6A.5 本轮实际改动与未改动清单（防止"顺手重写"）

| 项 | 改了哪些文件 | 明确未动 |
|---|---|---|
| C1 | `model_api_parsing.py`（入口保护 + docstring）、`api_samples.py`（⑧ 演示）、`test_model_api.py`（3 项）、`streaming-output.md`、`README.md:56`（八分支列表里加了"终止标记后想改写结束原因与用量"） | 门槛四条定义、OpenAI 分支、Schema 检查器、04.1/04.4 正文 |
| C2 | `model_api_parsing.py`（hints/body 路径/优先级/docstring）、`api_samples.py`（第 7 个 fixture + 第 5 段）、`test_model_api.py`（4 项 + 1 项扩样本）、`validation-and-errors.md`、README | `classify_http_error` 签名与类别集合、非 429 映射表、`should_retry` 规则 |
| C3 | `call-parameters.md`、`streaming-output.md` | 任何代码（两条反例已由 R1 实现与测试覆盖） |
| C4 | `api-key-basics.md` | 扫描命令与演练边界（R8 已通过）、`README` 实践入口 |
| 未触碰 | — | `messages-and-responses.md`、`structured-output.md`（mtime 仍为 11-13）、`content/`、`STATUS.md`、`outline.md`、两份复核报告、两份反例脚本、`.superpowers/` |

## 7. 一致性扫描（旧结论残留）

扫描范围：`docs/content-drafts/model-api-structured-output/` 下 7 份 `*.md`（不含 `examples/`，代码签名另核）。方法：逐条 `grep -rn "<旧结论关键词>" --include='*.md' .`，命中后人工判定是否属"正确的新语境"。

| 扫描模式 | 命中 | 判定 |
|---|---|---|
| `未列出`（response_format 旧错误结论） | 0 | 已彻底移除 |
| `五层` | 0 | R6 重构后无残留 |
| `上一章` | 0 | R7 改为"下一章（第 05 章）" |
| `恰好 8` | 0（`恰好` 4 处：`call-parameters.md:56`、`structured-output.md:87`、`streaming-output.md:104/106`） | 均属新语境：`call-parameters.md:56` 是"不代表这段文本恰好等于 8 个 token"的**免责声明**；`streaming-output.md:104/106` 是"恰好能解析"门槛练习；`structured-output.md:87` 是"数据恰好没触发那个字段 → 静默放过"的旧错误成因说明。允许（行号为三轮落盘位置，二轮记为 :102/104） |
| `必须关思考` | 1（`call-parameters.md:60`） | 属正确新语境："别把它记成'非流式必须关思考'"＋随后给两条原文反例。允许 |
| `完整 SSE 事件` | 2（`streaming-output.md:35`、`:117`） | 两处都是否定式（"**不是**'完整 SSE 事件文本'"；自检问"为什么不能写成…"）。允许（`:115`→`:117` 系三轮新增误区行导致的后移） |
| `grep -rn`（旧回显命令） | 3（`api-key-basics.md:51/89/115`） | `:51` 引用旧写法作为**反例并说明其回显风险**；`:89` 是修订后的 `-rnEo` 掩码命令；`:115` 是误区表里的"跑一次 `grep -rn "sk-"` 没命中不能结案"。允许（原记 `:114`，三轮新增 `:113` 一行导致后移） |
| `40 项` / `40项` / `Ran 40` / 正文裸 `40` | 0（已排除 40 字/400/401/…/4096） | 旧测试数无残留；README 现为"82 项"，实测 82 ✓（三轮计数见 §7.1） |
| `同一…规则源` / `深拷贝` / `deepcopy` | README:55、`structured-output.md:76/78/124` | 措辞已与代码一致（`copy.deepcopy(TRIAGE_SCHEMA)`），且 `:78` 明写"不是手抄的第二份规则"，未夸大深拷贝作用（只保证不互相改写） |
| `递归` | `structured-output.md:45/87`、`api-key-basics.md:51` | 前两处分别为 Anthropic 不支持清单、以及"另一条路是实现递归子集，本示例刻意不走到那里"的取舍说明；第三处指 `grep -r` 的递归范围。均准确，非"声称已实现递归" |
| 正文引用的函数名 vs 代码 `def` | 正文出现 `parse_sse_stream`/`openai_stream_ready`/`anthropic_stream_ready`/`classify_http_error`/`should_retry`/`classify_output`/`validate_against_schema`/`contract_problems`/`_require_flat_object_schema` 及 `json.loads`/`copy.deepcopy` | **全部存在于代码且签名一致**：`parse_sse_stream(byte_chunks)`、`openai_stream_ready(info, incomplete)`、`classify_http_error(status, body=None)`（正文"不传 body → unknown"与默认值一致）、`should_retry(error_kind, side_effects=False)`、`classify_output` 返回 `(layer, problems)` 二元组（正文按此表述）。正文出现的 `split("\n")`/`.strip()`（`streaming-output.md:39/41`）是"错误写法"对照，非本模块 API |
| 跨节指引 | 1 处**真实错误**，已就地修正 | `structured-output.md:50` 原写"本章的本地检查器（**下一节**）也没有实现条件求值"，但检查器能力说明在同文件 `:82` 的"本地检查器的真实能力"段，下一节（04.5）只回指"子集见 04.4"。已改为"（见本节下文"本地检查器的真实能力"）"。这是本轮唯一改动正文的一处，改动后重跑两套测试仍 12/12 与 75/75 通过〔二轮记录；三轮改动后为 12/12 与 82/82，见 §6A.0〕 |
| 链接网络 | 见下 | 跨目录链接 12 个去重目标（`../prompt-design/` 3、`../llm-foundations/` 3、`../tool-calling/` 5（其中 1 条带 `#live-call` 锚点）、`../../outline.md` 1）按未来 `content/model-api-structured-output/` 布局**全部可解析**：10 个目标文件在 `content/` 下逐一 `[ -f ]` 验证存在，锚点 `<a id="live-call">` 实测位于 `content/tool-calling/request-vs-execution.md:61`。草稿位置下 `../llm-foundations/`、`../tool-calling/`、`../../outline.md` 不可达（`../prompt-design/` 在 `docs/content-drafts/` 下恰好同名可达）——按任务简报"链接按将来 content/ 布局设计"属预期，列入 §8·8 |

### 7.1 三轮后的计数与残留扫描

扫描范围同 §7（`docs/content-drafts/model-api-structured-output/` 下 7 份 `*.md`，另把 `examples/*.py` 单独扫一遍计数类关键词）。方法：逐条 `grep -rnE "<模式>" --include='*.md' .`，命中后读上下文判定是否属"正确的新语境"。

**三项计数（本步骤实测 vs 正文声明）**

| 计数 | 正文/README 声明 | 实测 | 判定 |
|---|---|---|---|
| 自有测试数 | README:57 "**82 项**"、`test_model_api.py` 文件头与本报告 §5.1/§6A.0 | `Ran 82 tests … OK`；逐类 12/12/16/13/9/7/5/5/3 = 82 | 一致 |
| 流式分支数 | `streaming-output.md:70` "八个分支"、表体 `:74–:81`（①–⑧）、`:108` 练习 1、README:56 | 演示第 3 段实际打印 ①–⑧ 八条，退出码 0 | 一致 |
| 错误样本数 | `validation-and-errors.md:103` "七个错误样本（含四个 429）"、README:56 "四个同为 429" | fixture 共 7 个（`api_samples.py:346–:384`），其中 429 四个；演示第 5 段逐条打印 7 条 + 2 条超时 | 一致 |

**残留扫描（命中数与判定）**

| 扫描模式 | 命中 | 判定 |
|---|---|---|
| `\b75\b`（旧测试数） | 0 | 正文与 README 均无残留；报告内出现的 75 只在 §5.2/§6.0/§6A.0/§7 的"被取代记录"里，带【三轮取代】或"75 → 82"标注，不误导 |
| `三个 429` / `三个同为 429` | 0 | R4 旧表述已改为四个；§6·R4 的历史行内保留"六个 fixture/三个"并就地标注"三轮已改为七个/四个，见 §6A·C2" |
| `七个分支` / `七个流式分支` / `八条` | 0 | 04.3 已改口"八个分支"；§6·R3 的历史引用加了行号后移标注 |
| `只吃状态码` | 0 | 复核 C2 要求纠正的误导表述已从正文、代码与报告清除；报告改用"非 429 只按状态码初分类、不读错误体"（§4.5·5、§8·4） |
| `必然在解析层失败` | 0 | C3 已重写 04.2 思考题 3 的参考要点；正文现表述为"先看结束原因，再谈内容检查"（`call-parameters.md:90`） |
| `老写法.*DONE` / `派发出一个` | 0 | C3 删除的错误历史叙述无残留；`streaming-output.md:83`/`:98` 只保留"未用空行终止的末尾残片"这一独立反例 |
| `工作区消费上限`（旧笼统概括） | 0 | `validation-and-errors.md:48` 改为分开写 Messages 429 / 自设上限 400 / Claude Code 工作区 429 三种情形，并声明教学只取 Messages 一条 |
| `立即撤销` | 0 | C4 后不再出现"看到凭据样式就立即撤销"的结论；`api-key-basics.md:124–129` 改为先核实凭据类别与权限事实 |
| `七个错误样本` / `八个`（新计数） | 1 / 3 | 均为新语境：`validation-and-errors.md:103`、`README.md:56`、`streaming-output.md:70`、`streaming-output.md:108`。允许 |
| `details.error_code` / `enforced_spend_limit_reached` | 5（全在 `validation-and-errors.md:43/48/82/97/101`） | C2 落位与正文引用一致，且与代码 `:742–746`、fixture `api_samples.py:371–380` 逐字对得上 |
| `retry-after` / `Retry-After`（大小写不敏感） | 5（`validation-and-errors.md:42/43/48/61/101`） | 全部为"有它按它、没它不能反推、缺它按带抖动指数退避并限次"三句官方处置，无反推式表述残留 |
| 函数名与行号 | §5.1 全部锚点 | 逐个 `grep -n '^def\|^_QUOTA\|^TRIAGE'` 复核，正文引用的 `assemble_anthropic_stream` / `anthropic_stream_ready` / `classify_http_error(status, body=None)` / `should_retry(error_kind, side_effects=False)` 签名与实现一致；行号后移对照见下表 |

**行号后移对照**（三轮插入导致；§6 各 R 引用的旧行号按此读，未逐个改写以免破坏二轮记录的原样）

| 文件 | 旧（二轮） | 新（三轮落盘） |
|---|---|---|
| `model_api_parsing.py` | `openai_stream_ready :632` / `anthropic_stream_ready :661` / hints `:701/:703` / `_classify_429 :726` / `classify_http_error :743` / `should_retry :767` | `:638` / `:667` / `:715`/`:719`（另新增 `_error_body_strings :723`）/ `:752` / `:773` / `:801`；总行数 804 → **838** |
| `api_samples.py` | `_stream_gate :427`、Anthropic max_tokens 分支 `:275`、fixtures `:346–:371`、五段演示 `:387/:394/:449/:525/:581`、`main :606` | `:437`、`:316`、`:346–:384`、`:397/:404/:459/:549/:605`、`:632`（入口 `:643`）；总行数 618 → **644** |
| `test_model_api.py` | 分块大小测试 `:299`、入口 `:681` | `:301`、`:766`；总行数 682 → **767** |
| `streaming-output.md` | 门槛表 `:57-64`、分支表 `:70-80`、三条边界 `:84-86` | 门槛表 `:61-66`（说明 `:68`）、八分支表 `:70-81`、三条边界 `:85-89`、误区表新增行 `:99` |
| `validation-and-errors.md` | 传输错误表 `:29-46`、重试表 `:54-62`、练习 B `:90-96` | 传输错误表 `:35-46`＋拆三行说明 `:48`（新增已知边界段 `:52`）、重试表 `:56-66`、练习 B `:93-101`、误区表新增行 `:82` |
| `api-key-basics.md` | 误区表 `:107-114`、练习 `:119-121` | 误区表 `:109-116`（新增 `:113`）、练习 `:120-131`、"禁止扫描真实文件"落在 `:134` |

## 8. 未验证项与已知限制

**本步骤（三轮复跑）未执行的验证（不构成交付证明）**

1. **无任何真实模型调用**：全部请求/响应/SSE/错误体为虚构教学数据，示例数字（usage、id、模型名 `demo-model-x/y`）非实测。示例测试通过只说明"逻辑符合设计"，不构成任何模型或服务的真实行为评估。
2. `pnpm content`、正式 `content/model-api-structured-output/` 同步、浏览器/UI 验收、04 面试接入与 02→04、03+04→05 依赖验证、catalog 导出**均未在本轮执行**，属阶段 B／Codex 职责；第 06 章未开。
3. **核源时间线（如实分列）**：§4 的来源与核对日期沿用 A2 抓取记录（2026-11-13）。C2/C4 新增的两条引用在**主会话收尾校订时（2026-11-17）重新访问并复核了原文**：Anthropic [限额页](https://platform.claude.com/docs/en/api/rate-limits#reaching-your-spend-cap) 抓到的原句是 "On the Messages API, `error.details.error_code` is `enforced_spend_limit_reached`. Use it to tell this response apart from a rate limit."、"`retry-after` … Not every 429 carries it; the spend-cap 429 never does"、自设上限 "requests return HTTP 400 with error type `invalid_request_error`"、Claude Code 工作区 "can instead receive a 429 that carries a `retry-after` header"；OpenAI [错误码页](https://developers.openai.com/api/docs/guides/error-codes) 的四个额度码与 "If it's missing, use exponential backoff with jitter and limit the number of retries" 同页确认；AWS [预签名 URL 页](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)（200）确认 "You can also use presigned URLs to allow someone to upload a specific object"、"A presigned URL remains valid for the period of time specified when the URL is generated"，支撑 04.6 把"给了签名 URL"与"给了无权用户可用的他人私有对象链接"分开定性。**正文沿用本章统一的 2026-11-13 核对日期标注**，本轮额外访问只作二次确认，未刷新任何已写入的事实；三轮复跑步骤本身（§6A.0 的四条命令）仍全程离线，也没有发起任何模型调用。

**三轮后的边界与已知限制（按二轮复核 C2 的定性改写，不列成缺陷）**

4. **`classify_http_error` 对非 429 不读错误体**：这是**有意保留的有限映射边界**，不是"只吃状态码"——函数自二轮起就接受 `body`，429 全部走 `_classify_429(body)`，三轮只是补齐了 429 的官方判别字段（`error.details.error_code`）。因此 Anthropic 用 **400** `invalid_request_error` 表达的自设消费上限仍归 `invalid_request`；按复核 C2 的裁决，**动作侧保守且正确（400 不自动重试），不为此扩建映射或引入厂商适配框架**。正文 `validation-and-errors.md:52` 就地写明这条边界并提醒排障时要读 `message`；代码侧由 `test_model_api.py:669`（二轮已有）钉住"非 429 不因 body 改变初分类"。修法（扩类别 vs 厂商适配）留作生产适配层议题，本章不做。
5. **"缺 `Retry-After`"不作为缺陷信号**：复核意见成立——**不存在**"没有这个头就能判定不是暂时限流/就能判额度"的通用反推（官方原文是 "Not every 429 carries it; the spend-cap 429 never does"，方向只能单向）。OpenAI 对**缺该头**的暂时限速给出的处置是"改用带抖动的指数退避并限制重试次数"，本示例正文（`:42`/`:48`/`:61`/`:101`）已按官方文档**定性处理**：有头按头、没头按抖动指数退避限次、消费上限靠判别字段而非靠头判别。因此上一轮把这条列为"信号未利用"的写法已删除，**不再作为遗留项**。
6. **`_QUOTA_HINTS` 含裸 `"billing"`，仍无专属 fixture**：按复核 C2 结尾"这不是当前阻断，官方消费上限错误被放行才是"，保留为**已知限制**而非缺陷。行为侧本步骤定向复算 `classify_http_error(429, {"error": {"code": "billing"}})` → `quota_exceeded`（正确），但演示 fixture 与测试只覆盖 `insufficient_quota`、四个 OpenAI 明确额度码、`Throttling.AllocationQuota`、`Arrearage`、`enforced_spend_limit_reached`；裸 `billing` 分支靠代码走查而非测试证明。
7. **预签名 URL 的机制与轮换处置归第 24/28 章**：04.6 只给"凭据类别 + 权限事实"的判据（`api-key-basics.md:113`/`:127`/`:131`），不展开签名算法、有效期策略、对象级鉴权与轮换流程；复核 C4 也只要求把练习改成证据充分的两个例子，未要求增加扫描工具或机制讲解。
8. **草稿目录内的相对链接不可达**（`../prompt-design/` 仅部分可达、`../llm-foundations/`、`../tool-calling/`、`../../outline.md` 在草稿位置解析不到）：按任务简报"链接按将来 `content/` 布局设计"属预期，阶段 B 同步时自然闭合；本轮不改为 `../../content/…` 之类的草稿专用路径。

**内容边界（有意不覆盖）**

9. SSE 的 `id:`/`retry:`/`Last-Event-ID`/BOM、HTTP 客户端与退避计时、可靠重试体系、并发调度、轮换与部署配置分别归 28/27/24/06/05，正文各处显式指路。
10. `validate_against_schema` 仅服务本章扁平分诊对象；任何嵌套 Schema 一律 `ValueError`。工程实践应使用成熟验证库，正文与 README 均已声明。

## 9. 建议 Codex 三轮复核重点（C1–C4 之后）

**先说范围**：本轮只动 C1–C4，二轮判定**已通过**的部分一律未重写——R1 核心代码（不补派发残片、LF/CRLF/CR 与跨块、空格保留）、R2（收窄到扁平对象 + 先验 Schema 再查数据 + 深拷贝同源）、R3 的非对象事件/多候选/OpenAI 错误分支、R4 的 429 三分骨架、R5（接口事实更正）、R6（内容三层与传输分层）、R7（完整案例与就地练习、02 唯一硬前置）、R8（假数据演练与输出边界）。请优先只看下列四项与本轮报告事实的对应关系。

1. **C1 的保护层级**：入口判 `stopped` + 记一条 problem + 靠门槛第 4 条拒绝，是否就是复核要的"统一事件入口"？三点请确认：① 终止后事件**逐条**记 problem（不合并成一条）是否啰嗦或影响教学表述；② `message_start` 在终止后到达也不回开 `started`/`usage`（`test_model_api.py:529`）是否够严；③ 是否要求把"事件顺序非法"单列一个 problem 类别（本轮**没有**引入顺序校验，教学上仍属"协议细节超出本章"）。
2. **C2 的映射范围与优先级**：`_classify_429` 改为"先全表扫额度、再扫限速"，代价是**同一错误体里两类线索并存时一律按额度**（保守侧）——请确认这个方向；另请独立复核：四个 OpenAI 额度码 + `slow_down`、`error.details.error_code == "enforced_spend_limit_reached"` 在最新文档下是否仍成立（本轮未联网，链接与日期沿用正文 2026-11-13）。§8·4（非 429 不读 body）与 §8·5（缺 `Retry-After` 不反推）已按你 C2 的文案改写，请确认定性一致；§8·6（裸 `billing` 无专属 fixture）按你的"不是当前阻断"保留为已知限制。
3. **C3 的删改是否够**：04.3 删除旧实现历史后，`:83`（残片伪造的独立说明）与 `:98`（末尾残片 `data: [DONE]` 未用空行终止）是否会被读者重新混读；04.2 `:90` 的参考要点改成"先看结束原因、再谈内容"后，与 04.3 就地练习（`length` 分支碰巧能解析）是否完全同口径。
4. **C4 的举证是否充分**：`api-key-basics.md:122`（A：完整可用的长期服务端密钥 + 公开产物）与 `:123`（B：4002 实测可打开 4001 私有对象）两个前提是否足以支撑"A 撤销轮换 / B 修鉴权"的差异化处置；`:113` 新误区行与 `:131` "三类凭据不混为一谈"是否还与本章第一条规则（长期服务端密钥不进客户端）冲突。
5. **§6A 与本报告的数字**：82 项测试、八个流式分支、七个错误样本（四个 429）、演示 188 行是本步骤实跑；§5.1/§6.0/§6 各 R 里的旧行号未被逐个改写，只在 §7.1 给了"行号后移对照表"——请确认这种"保留二轮记录 + 集中对照"的写法可接受，而不是要求把历史小节逐行重标。
6. **沿用未决的两条**（与二轮相同，本轮无新证据）：§6·R1/R2 的两处判定（四条解析规则闭环、`additionalProperties: true` 直接拒绝）与 §6·R7 的"阶段 B 是否保留双份反例"；如二轮已有裁决请按裁决执行，本轮未触碰。

## 10. 候选面试考点（供接入 04 章 AI 面试参考，数值与题量不由本报告决定）

1. `content` 为 null 的两分支：工具请求 vs 异常，各读哪个字段判断。
2. temperature 调参在 Anthropic 新版本返回 400，即使传默认值——为什么"教程里见过"不构成支持证据。
3. 字节块/SSE 事件/文本增量三层，为什么 `json.loads` 只能发生在拼装之后。
4. 约束解码担保结构合规，但拒答与截断仍破坏担保——给出两家官方原文依据。
5. 三层判定：多一个 `confidence` 字段在哪层失败？complaint＋needs_human=false 在哪层？分类判错但全部通过怎么办？
6. 超时后只读与有副作用请求的重试差异；429 与 500 的差异。
7. 环境变量防的是源码/版本库泄露，防不了构建内联、子进程继承与日志——各举一例。
8. 为什么请求里声明的 Schema 与本地检查器必须同源；深拷贝只解决了哪一半问题。
9. 【新增】**SSE 残片为何不能补派发**：给未收尾的 `data: [DONE]` 补两个换行会 downstream 造成什么后果？（答向：伪造终止标记→把断线当完成→丢失文本永不追责；正确做法是 `incomplete=True`＋门槛拒绝）
10. 【新增】**429 为何不能一律重试**：同一状态码下 `rate_limit_error` 与 `insufficient_quota` 的动作差别，以及"缺 `retry-after`"这个信号说明什么？
11. 【新增】**"合法 JSON 但不是对象"归哪层**：`null`/`[]`/`42`/`"hello"` 为什么是结构层而不是解析层？归错层会往哪个方向浪费排查时间？
12. 【新增】**多候选为什么不能拼接**：同一事件里 `index 0` 的"A"与 `index 1` 的"B"拼成"AB"为何隐蔽？
13. 【新增】**参数"被接受但不生效" vs 400**：托管模型固定 temperature 与停止词不生效为什么比 400 更难发现？
14. 【新增】**扫描命令的回显风险**：为什么"跑一次 `grep -rn "sk-"` 没命中"不能结案，而命令本身还可能造成第二次泄露？（两个独立的失效面）
15. 【三轮新增】**终止后事件为何不"按最新值更新"**：`message_stop` 之后再来一条 `message_delta{stop_reason=end_turn}`，改状态与忽略各自的后果是什么？为什么保护要写在事件入口而不是文本增量分支？（答向：终止标记后还有数据本身说明这条流不可信；只在 `content_block_delta` 设防，尾随事件仍能洗掉 `max_tokens`/`refusal` 与用量）
16. 【三轮新增】**同为 `rate_limit_error` 的两种 429**：为什么"看到 `rate_limit` 字样就退避"不够？判别字段在哪一层？"没有 `retry-after`"能反推什么、不能反推什么？
17. 【三轮新增】**截断的判据是什么**：`finish_reason="length"` 但残缺文本碰巧是合法 JSON，算不算成功？上限设 4096 能否推定"失败只在契约或语义层"？
18. 【三轮新增】**签名 URL 是不是泄露**：判据是凭据类别还是 URL 长相？"给授权用户限时下载"与"给无权用户他人私有对象的链接"处置为何不同？

## 11. 本批未做的事

- 未同步 `content/model-api-structured-output/`，未运行 `pnpm content`，未做浏览器验证；
- 未发送真实模型调用，未创建/修改任何题库与评分配置（§10 只是候选清单）；
- 未继续第 06 章；未改 05 章"真实 Qwen 示例验证仍待完成"的状态记录；
- 未改动 `04-codex-review.md`、`04-codex-review-round2.md`、`04-review-regressions.py`、`04-review-round2-regressions.py`、`.superpowers/` 的初稿快照与二轮原始输出（复核记录与反例保持原样，不靠改检查来掩盖问题）；
- 三轮**未重跑** §6·R2 的四份 Schema 就地练习报错文本与 §6·R8 的临时目录五步演练（对应文件与代码本轮未被触碰，重跑不产生新证据）；这两项的现行结论仍以 §6·R2/§6·R8 的二轮实测为准；
- 三轮未联网重核任何外部页面（含 C2 的 Anthropic 限额页与 C4 的 AWS 预签名 URL 页），也未把 §6 各 R 的旧行号逐个改写为三轮位置（集中对照见 §7.1）；
- 交付报告与正文只声明"示例逻辑符合设计"，不构成任何模型/服务的真实行为评估。

## 12. 结论

**C1–C4 逐项已处理，三轮复跑全绿**：`04-review-round2-regressions.py -v` **6/6 OK**（退出码 0；二轮同一脚本为 8 failures、退出码 1，本轮未改该文件）；`04-review-regressions.py -v` **12/12 OK**（退出码 0，无回归）；自有测试 **82/82 OK**（退出码 0，`Ran 82 tests` in 0.004–0.005s）；五段演示正常退出（退出码 0，**188 行**）。关键实测事实：演示 ⑧ 终止后 `stop_reason` 仍为 `max_tokens`、`usage` 仍为 `{'input_tokens': 312, 'output_tokens': 8}`、门槛 `accepted=False` 且**两条阻断**（C1）；Anthropic 消费上限错误体判 `quota_exceeded`、`should_retry` 返回 **False**，四个 OpenAI 明确额度码不再落 `unknown`，第 5 段现为**七个错误样本 / 四个 429**（C2）；04.2 思考题与 04.3 的截断判据同口径、错误历史叙述已删除（C3）；04.6 练习改为证据充分的 A/B 两情形（C4）。正文引用的 761/85/4/10/126 字节/1 事件/3 条阻断、第 4 段 3+2+6+4 计数由本步骤重新复算，**与二轮一致未变**。§8 里被复核指为误导的三处报告事实（"只吃状态码"、"缺 `Retry-After` 未利用"、"裸 `billing` 写成缺陷"）已按其 C2 文案改写为边界/定性/已知限制，未保留误导表述。

**已通过部分未重写**：R1 核心、R2、R3 的非对象/多候选/OpenAI 错误分支、R4 三分骨架、R5、R6、R7、R8 一律保持原样，本轮改动只落在 5 份正文/README 与 3 个 Python 文件（mtime 证据见 §1）。§1 记录的二轮 SHA 证据（10 个草稿文件与初稿快照 `draft-initial-sha256.json` 全部不同）与初稿报告三处失实（百炼"未列出 `response_format`"、"同一规则源"实为手抄、检查器递归能力）的更正**继续有效**，本轮未回退。三轮未新增 SHA 基线（无 round2 快照可比），改动范围证据改用 mtime + 内容逐处核对。

**状态：三轮修订（C1–C4）完成，停在待 Codex 三轮复核**——不同步正式 `content/`、不运行 `pnpm content`、不开第 06 章；复核通过后再安排阶段 B 同步与 04 面试接入。


## 13. Codex 阶段 B 同步记录（2026-11-17）

本节由 Codex 追加。上文是写作方的阶段 A 交付历史，不将本次同步和集成记为 Qoder/Qwen 操作。用户复核通过后要求“开始下一步”，本次由 Codex 执行，未发送外部任务消息。

- 复制前逐个核对 `approved-sha256.json`，确认目标没有不同内容；复制 README、六节正文及三个 Python 文件，共十个。复制后以及构建后均再次核对 SHA256，与批准版本全部一致。
- `python3 content/model-api-structured-output/examples/api_samples.py` 正常退出，188 行；正式路径 unittest **82/82 通过**。
- `pnpm content` 成功，catalog 中 31 核心章、正文 **25/145 节**；第 04 章六节与三个示例下载均已导出。
- `pnpm test:content` **13/13 通过**（其中五项内容导出测试、八项 Gitee 命令测试）；`pnpm test` **59/59 通过**；`pnpm build` 通过，含类型检查。
- AI 面试配置、解锁回归与浏览器验收另见 [04 接入记录](./04-integration-verification.md)。测试日志在 `.superpowers/sdd/2026-11-17-chapter04-integration/`。
- 未重写批准教材，未读密钥、扫描数据库、调用计费模型、提交或推送。未开第 06 章，未生成或冒充 Qoder 开发证据。
