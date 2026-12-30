# 04.5 · 校验、解析失败与接口错误

失败不是一类事，而是**两组不同的事**：一组作用在**响应内容**上，按"可解析 → 结构合规 → 契约/业务合规"三步走；另一组作用在**请求与传输**上（超时、连接失败、HTTP 错误状态）。混在一起谈"几层失败"，就会把超时塞进内容检查里、把内容问题当成网络问题重发一次。

这像快递分拣：地址看不清（解析层）、单子缺栏（结构层）、包裹和收件人对不上（契约/业务层）——这三样都要**先收到包裹**才谈得上；而运输车半路失联、分拣中心自己报错，属于另一组：你根本还没拿到可检查的东西（失联也不等于没送达）。

## 第一组：内容检查的三步

作用在**你已经拿到手的响应文本**上。配套示例的 `classify_output(raw)` 返回 `(层名, problems)`，三层的**检测依据各不相同**——分层是按"谁说了算"分的，不是给失败编号码：

| 步 | 层名 | 检测依据（谁说了算） | 典型样本 | 处理分支 |
|---|---|---|---|---|
| 1 | `parse_error` | `json.loads` 是否抛异常，**只看文本本身** | 被切断的 `{"category": "bug", "urgency": "hi`；混入解释文字的"这是分诊结果：{...}" | 先看 `finish_reason`/`stop_reason`：被上限切断 → 调大输出上限或缩小任务后**重新请求**；仍失败 → 走降级（记录原始输出、转人工），不静默吞掉 |
| 2 | `schema_mismatch` | Schema 检查器（`validate_against_schema`，子集见 04.4） | 缺 `needs_human`；多 `confidence`；`needs_human:"true"`；`category:"urgent"`；**以及 `[]`、`null`、`42`、`"hello"`** | 约束解码下少见，但拒答/旧接口仍会出现；可携带明确错误信息请求模型修正一次（是否允许重问属产品决策，循环预算归[第 06 章](../agent-loop/README.md)） |
| 3 | `contract_mismatch` | 程序里的跨字段规则（`contract_problems`） | `complaint` 但 `needs_human=false`；`invalid` 但 `urgency=high`；`summary` 41 字 | 按第 03 章契约拦截，不放行到业务流程 |
| — | `ok` | 以上三步都没报问题 | 演示工单的期望输出 | **只表示机械检查通过**，不表示分类语义正确 |

两个必须写清的口径：

- **`[]`、`null`、`42`、`"hello"` 都是合法 JSON**，它们违反的是顶层 `type: "object"`，所以落在第 2 步（结构），不是第 1 步（解析）。演示第 4 段实际打印 15 条样本：3 条通过、2 条 `parse_error`、6 条 `schema_mismatch`、4 条 `contract_mismatch`，其中 `[]` 报的是"顶层类型应为 object，实际为 list"、`null` 报的是"实际为 NoneType"。
- **`ok` 的边界要守住**：`{"category":"question","urgency":"low","summary":"咨询登录问题","needs_human":false}` 三步全过，但工单明明是"账号进不去"——**语义错误在机械检查之外**，只能靠第 03 章的固定样例与人工抽检发现。把"三层通过"讲成"结果正确"，是这一节最常见的越界承诺。

顺序也不能反：先解析、再结构、后契约。跳过前两步直接跑契约检查，会在 `data.get(...)` 上对非对象崩掉；反过来把结构问题报成解析问题，会让你去查一个根本没坏的 JSON 解析器。

## 流式结果先过门槛，再进这三步

内容检查的前提是"这次响应已经完成了"。流式调用必须先过 [04.3](./streaming-output.md) 的四条门槛（无残片、收到终止标记、结束原因允许完成、无解析/协议问题），门槛通过后才值得做三层判定。演示 ④ 分支就是这条顺序的价值：拼装文本与非流式**逐字相同**、`classify_output` 会给 `ok`，但门槛因"未收到 `[DONE]`"拒绝——如果直接进内容检查，你会把一次没结束的流当成分诊成功入库。

## 第二组：请求与传输错误

这一组发生在内容检查之前或之外：根本没拿到响应体，或拿到的是错误体。

**HTTP** 就是 04.1 讲过的那套请求/响应协议；这里要看的是 HTTP 响应的**状态码**（状态行里的三位数字，告诉你是成功、被拒、还是服务端出错）和随之返回的**错误体**。状态码只给**初步**分类，`classify_http_error(status, body)` 必须**连错误体一起读**才知道具体是哪一种：

| HTTP | 类别 | 百炼／OpenAI 示例（按标注区分） | Anthropic 示例 | 动作 |
|---|---|---|---|---|
| 400 | invalid_request | `InvalidParameter` | `invalid_request_error` | 修正请求：参数类型/范围/组合 |
| 401 | invalid_api_key | `InvalidApiKey` | `authentication_error` | 检查凭据与地域/地址是否匹配（[04.6](./api-key-basics.md)） |
| 403 | access_denied | `AccessDenied`；欠费见 `Arrearage` | `permission_error` | 检查权限/账户状态，重试无用 |
| 404 | not_found | `ModelNotFound` | `not_found_error` | 核对模型 ID 与端点 |
| 413 | request_too_large | 请求体/文件大小超限类条目 | `request_too_large`（"Request exceeds the maximum allowed number of bytes"） | 缩小输入或拆分 |
| **429** | **`rate_limited`** | `Throttling.RateQuota` | `rate_limit_error`（命中频率限流；有 `retry-after` 时按其等待，没有时带抖动地指数退避并限次）；OpenAI 另有 `code="slow_down"` | **已确认暂时限速**：按服务端建议退避后**有限**重试 |
| **429** | **`quota_exceeded`** | 百炼：`Throttling.AllocationQuota`、`insufficient_quota`、`Arrearage`；OpenAI：`credit_balance_exhausted`、`organization_spend_limit_exceeded`、`project_spend_limit_exceeded`、`organization_usage_limit_exceeded` | 同一 `rate_limit_error` 名下的**消费上限**：官方判别字段是 `error.details.error_code == "enforced_spend_limit_reached"`（Messages API，且**没有** `retry-after`） | **退避不能解决**：先修复余额/额度/提额，再请求 |
| **429** | **`unknown`** | 读不出 code/type | 同左 | **保守不重试**：先把错误体读明白 |
| 5xx | server_error | `InternalError`、`ServiceUnavailable` | `api_error`、529 过载 | 只读请求可有限重试；有副作用先确认状态 |
| 无响应 | timeout / network_error | — | — | 见下面"是否重试" |

**为什么 429 要拆成三行**：官方错误码页就是把 429 列成多种原因，而不是只有一种。[OpenAI 错误码](https://developers.openai.com/api/docs/guides/error-codes)（核对日期 2026-11-13）里，429 的条目包括 `credit_balance_exhausted`（"Your organization has no prepaid credits remaining."→ 解决方案是**充值**）、`organization_spend_limit_exceeded`、`project_spend_limit_exceeded`、`organization_usage_limit_exceeded`，与 `rate_limit` / `slow_down`（这两条才建议按 `Retry-After` 退避）并列。[百炼错误码](https://help.aliyun.com/zh/model-studio/error-code)同样是"429：触发限流**或额度限制** `Throttling.RateQuota`、`Throttling.AllocationQuota/insufficient_quota`……免费额度耗尽或资源数量达到上限时，按对应条目处理后再调用"。连 Anthropic 也只给一个 `rate_limit_error` 名字，但[错误文档](https://platform.claude.com/docs/en/api/errors)（核对日期 2026-11-13）把它解释成三件事："Your organization has hit a rate limit, reached its usage tier's monthly spend cap, or reached a spend limit on the Claude Code workspace"。**区分靠的是判别字段，不是靠头部猜**：[限额文档](https://platform.claude.com/docs/en/api/rate-limits#reaching-your-spend-cap)（核对日期 2026-11-13）写明组织月度消费上限到顶时返回 429、错误体与限速同用 `rate_limit_error`，但 Messages API 会带 `error.details.error_code == "enforced_spend_limit_reached"`，并要求 "Use it to tell this response apart from a rate limit"。同页另一条要读准方向：`retry-after` 是 "Not every 429 carries it; the spend-cap 429 never does"——**有它就是官方告诉你的等待时间；没有它却不能反推"这不是等一下就会好的限速"**，因为暂时限速本身也可能不带这个头（[OpenAI 错误码](https://developers.openai.com/api/docs/guides/error-codes)对 429 限速的处置正是"缺 `Retry-After` 时改用带抖动的指数退避并限制重试次数"）。还有一条边界：Anthropic 自设消费上限返回的是 **400** `invalid_request_error`，Claude Code 工作区的超限却可能返回**带 `retry-after` 的 429**——本节的映射只覆盖上面这些官方写明的明确案例（教学取 Messages API 一条），其余变体按你实际所用接口与产品形态的文档补充判别字段，任何"只看状态码写死的重试策略"都会在某一家的某个版本上失效。

所以"看到 429 就退避重试"是错的：余额耗尽时退避到明天也不会自己恢复，只会把失败拖到最慢。示例的做法是：`classify_http_error(429)` 不带错误体时返回 `unknown`，绝不默认 `rate_limited`。

**一条已知边界（本示例的映射范围到此为止）**：`classify_http_error` 对**非 429** 的状态码只按状态码初分类，不再读错误体；所以 Anthropic 用 400 `invalid_request_error` 表达的"自设消费上限到顶"会被归为 `invalid_request`。动作仍然是保守且正确的——400 不自动重试——但排障时要读 `message` 才知道那不是参数写错了。把 400/其他状态也按错误体细分属于生产适配层的工作，本章不扩建这套映射。

错误体里通常有可引用的排障标识（百炼的 `request_id`、Anthropic 的 `error.type` 与 request ID）；提工单时带上它，但**移除密钥与敏感业务数据**。不同服务的错误体结构不同——4.1 的"没有统一格式"同样适用于错误。

## 是否重试：原因 × 效果

`should_retry(error_kind, side_effects)` 是教学判定（演示见 [api_samples.py](./examples/api_samples.py) 第 5 段实际输出）：

- **明确拒绝类（400/401/403/404/413）→ 不重试**：请求没有被执行，重试不会改变结果，先修正参数或凭据。演示里 401 与 400 两条都返回 `False`。
- **`rate_limited`（已确认的暂时限速 429）→ 可有限重试**：请求未被处理，按服务端建议退避后**有限**重试——有 `Retry-After` 就照它等；没有时按 OpenAI 限速指南的做法改用带抖动的指数退避并限制次数，而不是无限重试。演示返回 `True`。
- **`quota_exceeded`（同为 429）→ 不重试**：余额/额度/欠费问题，退避不能解决，先修账号侧。演示返回 `False`，理由里明确写"退避不能解决"。
- **`unknown`（读不出原因的 429 或映射表外的状态码）→ 不重试**：保守处理，先把错误体的 code/type 读明白。演示返回 `False`。
- **5xx / 超时 / 网络错误 → 不能证明请求未执行**。模型调用即使"只读"也已可能计费；若请求还会触发下游动作，效果更不明。只读请求可有限次重试并记录每次尝试；有副作用的请求必须先确认状态或依赖幂等保障，不自动重试。演示里同是 `timeout`，`side_effects=False` 返回 `True`、`side_effects=True` 返回 `False`。

**"可重试"只指本次模型请求**。重试这一次调用 ≠ 整个流程可以重跑：如果这次调用之后已经写过工单、发过消息、扣过费，重跑整条流程会产生第二次副作用。下游副作用边界仍按[第 05.4 节](../tool-calling/unknown-tool-and-failure.md)处理——那里管本地工具执行，这里管模型接口调用，但同一条原则：**响应状态与业务效果不是同一件事**。指数退避、重试预算、熔断与恢复的完整可靠性设计归[第 27 章](../reliable-execution/README.md)；本节不实现任何计时与队列。

## 解析失败的兜底：不吞掉、不伪装

三条可执行的规则：

1. **失败要有明确产物**：`classify_output` 返回层名和问题列表，而不是抛一个裸异常或返回空字符串。空结果可能是合法业务输出（"查无记录"），失败伪装成空白成功会污染下游。
2. **保留原始输出**：被截断的 JSON、混入的解释文字都要记录（注意脱敏，规则见[第 05.4 节](../tool-calling/unknown-tool-and-failure.md)），否则无法区分"模型输出坏了"还是"解析代码坏了"。流式还要保留 `incomplete` 与门槛的阻断理由，否则你连"这次到底结束了没有"都无从判断。
3. **降级路径是设计出来的**：分诊失败时转人工，是产品决策；程序要保证的是失败**到达**这个决策点，而不是在中途崩溃或静默丢弃。

## 常见误区与答辩追问

| 追问／攻击点 | 应如何回答 | 底层原则 |
|---|---|---|
| 超时了就立刻重试，最多三次？ | 超时不能证明未执行；只读请求可有限重试，有副作用的请求先确认状态。 | 响应状态与业务效果分离。 |
| 429 一律退避重试就行？ | 不行。同一状态也可能是余额/消费上限/额度不足，官方要求读错误码、修复后再请求；读不出原因就保守不重试。 | 状态码是初步分类，原因是错误体给的。 |
| 错误体里出现 `rate_limit` 字样就算限速？ | 不够。Anthropic 的消费上限与限速**共用** `rate_limit_error` 这个类型名，判别字段是 `error.details.error_code=="enforced_spend_limit_reached"`；具体额度码要优先于笼统类型名判定。 | 按官方判别字段分类，不按字符串的第一次命中分类。 |
| `[]` 回来了，算解析失败吗？ | 不算。它能被 `json.loads` 解析，违反的是顶层 `type`，属结构层。 | 按检测依据分层，不按"结果不可用"分层。 |
| 解析失败把原文直接抛给用户？ | 可能泄露内部细节且不可读；给受控的错误类别与追踪标识，原文进日志。 | 可诊断性不需要无限披露。 |
| 有了约束解码，这些检查是不是过度设计？ | 不是。约束解码只覆盖结构合规一层，拒答/截断/接口错误/契约与语义都在它之外（见 04.4）；传输层错误更与 Schema 无关。 | 每组检查对应不同的失败来源。 |

## 练习与参考检查

**就地练习 A（内容分层）**：`raw = "null"`。请判断：`classify_output(raw)` 的层名是什么？如果有人在第 1 步用 `try: json.loads(raw)`、第 2 步直接 `data["category"]`，会发生什么？

参考结果：层名是 `schema_mismatch`（`null` 是合法 JSON，违反顶层 `type: "object"`，problems 里写"顶层类型应为 object，实际为 NoneType"）。按上面那种写法，第 1 步不会报错，第 2 步会抛 `TypeError`/`AttributeError` 之类的裸异常，把一条**本该被归类拦下**的输出变成程序崩溃——这正是示例把"顶层是不是对象"交给校验器、而不是直接下标取字段的原因。

**就地练习 B（同为 429）**：同一时间你的服务收到两个 429，状态码完全一样：

- 错误体 1：`{"error": {"type": "rate_limit_error", "message": "Rate limit exceeded"}}`
- 错误体 2：`{"error": {"code": "insufficient_quota", "message": "You exceeded your current quota"}}`
- 错误体 3（追加一条，判别字段藏在更深处）：`{"type": "error", "error": {"type": "rate_limit_error", "details": {"error_code": "enforced_spend_limit_reached"}}}`

请分别给出：类别、是否自动重试、下一步动作。

参考结果：1 → `rate_limited`，**可**有限退避重试（有 `Retry-After` 就按它，没有就带抖动地指数退避并限次），并记录尝试次数；2 → `quota_exceeded`，**不可**自动重试，动作是修复账号侧（充值/提额/调整消费上限）后再请求；3 → 同为 `quota_exceeded`、**不可**自动重试——它的 `error.type` 与 1 完全相同，只看类型名就会把"到顶之前一直失败"的请求当成等一下就好，唯一依据是 `error.details.error_code`（官方要求用这个字段区分）。若三条合并成一句"429 退避重试"，第 2、3 条会把故障拖到最长且账单问题依旧。示例的映射顺序也据此定为**先额度、后限速**。

1. 运行 `python3 content/model-api-structured-output/examples/api_samples.py`，对照第 4、5 段输出：第 4 段把每条内容样本归入三步之一，第 5 段把七个错误样本（含四个 429）归入类别并给出重试判定。把你原先的归类与打印结果对一遍，找出归错的那几条。
2. 打开[百炼错误码页](https://help.aliyun.com/zh/model-studio/error-code)与 [Anthropic 错误文档](https://platform.claude.com/docs/en/api/errors)，各找出两个本节表里没列出的错误码，判断它们该落进"明确拒绝 / 暂时限速 / 额度余额 / 状态不明"哪一类。记录核对日期。（外站核对，属附加练习）
3. 思考题：429 和 500 都可能"重试后成功"，为什么 500 对有副作用的请求仍不能自动重试？

参考要点：确认过的暂时限速意味着请求**未被处理**，重发不会造成第二次效果；500/超时则是**结果状态不明**——服务端可能已经处理完、已经计费、已经触发下游动作，只是回信丢了。对有副作用的请求，重试前先确认状态或依赖幂等键，否则你是在"补一次成功"和"做两次副作用"之间赌博。前提别忘了：重试的只是这次模型请求，整条含下游操作的业务流程能否重跑是另一个问题（05.4、27 章）。

## 自检

1. 内容检查的三步各自的**检测依据**是什么？传输错误为什么不能塞进这三步里？
2. 哪些错误类别重试无意义？哪些必须先确认状态？429 的三种情形分别怎么处置？
3. "返回空字符串"为什么是危险的失败处理？`ok` 这个词的边界在哪里？
4. 流式结果在进入三步之前要先过什么？举一条"文本能解析但门槛拒绝"的例子。

下一节：[密钥保护基础规则](./api-key-basics.md)。
