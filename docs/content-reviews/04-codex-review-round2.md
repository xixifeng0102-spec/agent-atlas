# 第 04 章二轮复核

日期：2026-11-13。复核人：Codex。对象：Qoder 修订后的六节正文、README、三份 Python 文件及交付报告。

**结论：修改后再发布（revise then ship）。仍有两项代码阻断与两组正文纠错，不进入阶段 B。** 本轮不要求重写整章；已修好的内容保留，仅处理下列 C1–C4。

## C1 · P1：message_stop 之后仍能改写结束原因，把截断或拒答变成成功

位置：`examples/model_api_parsing.py:591–618`，`streaming-output.md:67–91`。

`assemble_anthropic_stream` 仅在 `content_block_delta` 分支检查 stopped；`message_delta` 和 `message_start` 仍能在结束后改状态、改 usage。正文却承诺终止后的数据一律忽略并记问题。

复现：完整且可解析的分诊文本 → `message_delta(stop_reason=max_tokens)` → `message_stop` → 多余的 `message_delta(stop_reason=end_turn)`。

实际：`stop_reason=end_turn`、`truncated=False`、`problems=[]`，`anthropic_stream_ready(..., False)` 返回 True。把原原因换为 refusal，同样被放行。结束后额外发送 `usage.output_tokens=9999`，也会覆盖原来的 41。

**修正：** 在统一事件入口处理消息已结束状态，后续数据不能修改文本、结束原因或用量；按正文约定记录问题，使完成门槛拒绝。不要只给 text delta 单独加保护。正常流仍须通过，截断/拒答状态不能被后续事件洗掉。官方事件顺序以 `message_stop` 收尾，参见 [Anthropic 流式文档](https://platform.claude.com/docs/en/build-with-claude/streaming)，2026-11-13 核对。

这属于首轮 R3 的未完成部分，不是要求建设完整协议框架。

## C2 · P1：官方的消费上限错误仍被判为可重试限流

位置：`examples/model_api_parsing.py:701–740`，`validation-and-errors.md:42–50`；交付报告 §8、§9。

目前只读顶层与 `error.code/type`，随后做子串匹配。下面的官方错误判别字段无法正确处理：

```json
{"type":"error","error":{"type":"rate_limit_error","details":{"error_code":"enforced_spend_limit_reached"}}}
```

HTTP 429 加上述错误体，实际得到 `rate_limited`，`should_retry` 返回 True。这是达到消费上限，暂时退避不能解决。官方明确使用 `error.details.error_code` 区分，见 [Anthropic 消费上限](https://platform.claude.com/docs/en/api/rate-limits#reaching-your-spend-cap)，2026-11-13 核对。

另外，正文列出的 `credit_balance_exhausted`、`organization_spend_limit_exceeded`、`project_spend_limit_exceeded`、`organization_usage_limit_exceeded`，单独作为 `error.code` 输入时都返回 unknown。这组不会自动重试，安全结果保守，但没有兑现正文的具体分类与处理指引。[OpenAI 错误码](https://developers.openai.com/api/docs/guides/error-codes)明确区分这些原因。

**修正：** 补上本章实际引用的明确错误字段/码，具体额度原因优先于笼统 `rate_limit_error` 类型；未知仍保守处理。采用小范围、可测试的映射即可，不需要供应商适配框架，也无需等待 Codex 批准修改教学函数签名。

同步纠正文案：

- 不能由“消费上限 429 没有 Retry-After”反推“没有 Retry-After 就不是暂时限流”。[OpenAI 文档](https://developers.openai.com/api/docs/guides/error-codes)也给了暂时限流缺这个头时的处理方式。
- 不要把所有 Anthropic 工作区消费上限都概括为无该头：其[限额文档](https://platform.claude.com/docs/en/api/rate-limits#setting-your-own-spend-limit)区分 Messages 和 Claude Code 工作区行为。教学最简方案是仅讲 Messages 的明确案例，保持边界清楚。
- 交付报告“classify_http_error 只吃状态码”已经不准确：函数现在接受 body，只是非 429 仍按状态码初分类。400 的账户问题不自动重试，当前动作保守，可保留为有限映射的边界；无需为此扩建框架。

这属于首轮 R4 的未完成部分。裸 `billing` 分支有没有单独测试，不是当前阻断；官方消费上限错误被实际放行才是。

## C3 · P2：参数练习答案与流式章节互相矛盾，历史案例也写错了

位置：`call-parameters.md` 练习末尾“参考要点”，`streaming-output.md:82`。

- 04.2 写“上限不足必然在解析层失败”，但 04.3 的就地练习已经正确说明：被截断的文本仍可能碰巧是合法 JSON，应先看结束原因。04.2 又把上限 4096 写成“接口能正常结束，失败只在契约或语义层”，这个数值不保证足够，也不排除参数/网络/结构等失败。
- 04.3 把“仅喂前 14 块”的旧行为描述成派发 `[DONE]`。这段流开头 126 字节里没有 `[DONE]`，旧解析器只能把当时的残片补成事件；会伪造 DONE 的独立反例是末尾残片 `data: [DONE]` 未用空行终止。两个反例不能混写。

**修正：** 参数题按实际结束原因与内容分别判定，不从上限数值推定结果。用独立的未终止 DONE 反例说明问题，或者删掉旧实现历史。教材只保留读者需要的规则与案例，修订过程移到交付报告。

## C4 · P2：密钥练习把“看见凭据样式”直接等同于泄露

位置：`api-key-basics.md:119–121`。

题面只有脱敏的 `sk-ab……` 和带 `sig` 参数的 URL，答案却直接认定截图公开了完整凭据、必须立即撤销，并把向客户端返回签名 URL 一律当作泄露。题面未说明是否是服务端长期密钥、截图是否包含完整可用值、接收者是否有权访问对象、URL 的用途/权限/期限，无法推出这个确定结论。

预签名 URL 本来就可以给授权客户端提供限时上传或下载；仍要保护它、限制对象与操作、避免交给无权用户或写进公开日志。[AWS 官方预签名 URL 说明](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)，2026-11-13 核对。

**修正：** 把练习改成证据充分的两个例子：明确说明“完整的服务端长期密钥被打包/公开”，或“给无权用户返回了其他用户私有对象的可用签名 URL”。也可以把答案改为先核实权限与凭据类别，再判断。保留长期服务端密钥不进客户端的规则，不把普通用户访问令牌、短期受限凭据、授权下载链接混为一谈。

原 R8 的扫描命令回显问题已经解决：范围限定为临时假数据，只输出路径/计数/前缀，并正确说明未命中不是安全证明。这里修的是新加的练习答案，不要求增加扫描工具。

## 已通过与保留的修订

| 原意见 | 本轮判定 |
|---|---|
| R1 SSE 事件边界 | 核心代码通过：不补派发残片，LF/CRLF/CR 与跨块、空格保留均通过；正文历史案例按 C3 更正。 |
| R2 有限 Schema 与规则源 | 通过：明确收窄到扁平对象，先验证 Schema，再检查数据；请求使用共享常量的深拷贝。无需实现完整 JSON Schema。 |
| R3 异常/多候选/完成门槛 | 非对象事件、多候选与 OpenAI 错误分支通过；Anthropic 终止后状态保护按 C1 补齐。 |
| R4 429 分类 | 暂时限速/额度/未知的分支已有；官方消费上限输入仍错误，见 C2。 |
| R5 API 事实 | 上轮指出的百炼兼容字段、非流式思考的模型差异、上限不是实际消耗、Schema 条件规则与 helper 差异已改正。 |
| R6 分层 | 通过：合法 JSON 非对象进入 schema_mismatch；内容与传输错误分开。 |
| R7 教学与前置 | 通过：02 是唯一硬前置，03 推荐补读；完整响应与就地练习/参考答案已补。剩余具体答案按 C3/C4 纠正。 |
| R8 密钥检查 | 假数据演练与输出边界通过静态检查；新练习结论按 C4 修正。 |

## 本轮实际验证

- 五段离线演示：退出码 0。
- Qoder 自有测试：**75/75 通过**。
- 上轮独立反例：**12/12 通过**，本轮没有修改该文件。
- 新增 [二轮反例](./04-review-round2-regressions.py)：**6 项检查，2 项正常对照通过，4 项检查失败**；含子测试，unittest 合计报告 8 failures、0 errors，退出码 1。覆盖 C1/C2，不是 8 项独立缺陷。
- 原始输出、退出码及本次审核的十文件 SHA-256：`.superpowers/sdd/2026-11-13-chapter04-review/round2/`。没有改 Qoder 的十个草稿文件。
- 按未来正式目录布局检查 Markdown 本地文件链接，缺失目标为 0；这是文件目标检查，不等于浏览器锚点/UI 验收。
- 密钥演练本轮仅静态审查，没有扫描真实凭据，没有真实模型调用；没有运行 pnpm content、构建或 UI 验收，没有同步正式 content、改题库或用户状态。

复现命令：

```sh
python3 docs/content-reviews/04-review-round2-regressions.py -v
python3 docs/content-reviews/04-review-regressions.py -v
python3 -m unittest discover -s docs/content-drafts/model-api-structured-output/examples -p 'test_*.py' -v
python3 docs/content-drafts/model-api-structured-output/examples/api_samples.py
```

下一步：Qoder 只修 C1–C4，更新交付报告，再跑上述检查，停在待复核；不重写已经通过的部分，不开始 06，不同步正式目录。复核报告落盘不代表消息已发送。

**最终判定：修改后再发布。**
