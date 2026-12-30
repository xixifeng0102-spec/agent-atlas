# 第 06 章交付报告（Qoder · 第三轮修订）

任务：按 [docs/qwen-chapter06-next.md](../qwen-chapter06-next.md) 执行第 06 章《用代码构建 Agent 循环（含 ReAct）》阶段 A——导读 + 六节正文 + 可运行离线示例与测试；第二轮按 [06-codex-review.md](./06-codex-review.md) 的 **R1–R9** 修订，本轮（第三轮）按 [06-codex-review-round2.md](./06-codex-review-round2.md) 的 **N1–N3** 收尾。
交付位置：`docs/content-drafts/agent-loop/`（7 个 Markdown + `examples/` 3 个 Python 文件）。
日期：2026-11-17（三轮同日）。状态：**N1–N3 修订完成，交回 Codex 复核**。未同步正式 `content/agent-loop/`、未运行 `pnpm content`、未改 STATUS/大纲/前置图/点数/评分规则、未提交、未推送、未部署、未重启预览、未继续第 07 章。
本报告所有数字来自当天在项目根目录的实际执行，不是转抄；失败与开发期问题写在 §5.4，R1–R9 的"失败→修复后"对照写在 §2，N1–N3 的对照写在 §2.1，不做粉饰。

## 1. 实际新增／修改文件清单

首轮交付 10 个草稿文件 + 本报告；第二轮按 R1–R9 修订这 10 个文件；第三轮（本轮）按 [06-codex-review-round2.md](./06-codex-review-round2.md) 的 **N1–N3** 修订其中 **7 个**（`react-motivation.md`、`text-prompt-trajectory.md`、`examples/agent_loop_samples.py` 本轮零改动）。下表是**第三轮修订后的最终态**，行数与哈希在本轮最后一次全绿运行之后重算：

| 文件 | 行数 | SHA-256（前 12 位） | 本轮（N1–N3）是否改动 |
|---|---|---|---|
| `docs/content-drafts/agent-loop/README.md` | 71 | `16508e8c6fbd` | 是（测试数 103→106、`check_tool_result` 契约描述补 `data` 字段） |
| `docs/content-drafts/agent-loop/react-motivation.md` | 112 | `4679e148e74d` | 否（第二轮 R8 后未再动） |
| `docs/content-drafts/agent-loop/text-prompt-trajectory.md` | 137 | `aa2081c81a6c` | 否（第二轮 R9 后未再动） |
| `docs/content-drafts/agent-loop/code-loop.md` | 331 | `d677381edbe3` | 是（N2.1 骨架与实现对齐、契约两处措辞、练习 3 加缺 `data` 变体、"已经付掉"改为可核对措辞） |
| `docs/content-drafts/agent-loop/modern-tool-calling-diff.md` | 118 | `4ec3cf09a2cd` | 是（N2.3 练习 2 登记时序、N2.4 ③ 拆成两类保证 + 软上限界线） |
| `docs/content-drafts/agent-loop/termination-and-budget.md` | 285 | `589bd8db8a1a` | 是（接纳策略第 5 条的"已经付掉"改为"记账不撤销 + 用量是虚构数字"） |
| `docs/content-drafts/agent-loop/loop-failures.md` | 168 | `a9d6ccc1ca3f` | 是（N2.2 执行计数归因、N1 缺 `data` 一支 + 信封／数据两层后果、N3 stderr 措辞与执行次数证据） |
| `docs/content-drafts/agent-loop/examples/agent_loop.py` | 1026 | `de27277041c0` | 是（N1：`check_tool_result()` 成功分支要求 `data` 键；两处注释按 N3 收窄） |
| `docs/content-drafts/agent-loop/examples/agent_loop_samples.py` | 676 | `c994891f74d2` | 否（十段演示输出逐字未变，见 §5.1 第 1 行） |
| `docs/content-drafts/agent-loop/examples/test_agent_loop.py` | 1263 | `b3b67c207164` | 是（103→106 项，`ToolResultContractTests` 9→12） |

- 六节文件名与 `outline.md:118-125` 的表逐字一致。
- **未修改任何其他文件**。本轮写入范围只有 `docs/content-drafts/agent-loop/**` 与本报告；`content/`、`STATUS.md`、`outline.md`、`docs/unlock-rules.md`、`src/`、`package.json` 均只读。四份复核产物**一字未改**（本轮新增的两份在 §5.1 表末给出哈希）：[06-review-regressions.py](./06-review-regressions.py)、[06-codex-review.md](./06-codex-review.md)、[06-review-round2-regressions.py](./06-review-round2-regressions.py)、[06-codex-review-round2.md](./06-codex-review-round2.md)。本仓库仅一个提交，草稿目录整体未跟踪，因此 `git diff` 不能作为"本轮未越界"的证据，故给出上表哈希。
- 本轮没有为了让 N1 通过而改动独立反例：`06-review-round2-regressions.py` 的三个用例原样跑（修改前 1 通过／1 失败／1 错误，修改后 3/3 通过）。运行统一加 `python3 -B`，不生成 Python 缓存；前两轮遗留的 `examples/__pycache__/` 已在重算哈希前删除（`.gitignore` 第 10 行本就忽略它）。
- 未读取 `.env.local`、`.local/`、浏览器 Cookie、真实用户数据或任何密钥；未运行凭据扫描。示例文件里不含 `os.environ`、`urllib`、`socket`、`http`、`subprocess` 等符号——这条不是靠自觉，而是有测试 `test_examples_are_offline_by_construction` 用 AST 白名单（只允许 `copy/json/re/sys/time`）与禁用子串扫描三个文件来保证。

## 2. R1–R9 逐条修订：落点、做法与验证

每条给五项：**修复位置** → **采用的做法** → **实际执行结果**（命令见 §5.1）→ **独立回归状态** → **正文同步位置**。复核用的独立反例全部来自 [06-review-regressions.py](./06-review-regressions.py)（本轮一字未改）。

| # | 修复位置 | 采用的做法 | 验证结果 | 独立回归 | 正文同步 |
|---|---|---|---|---|---|
| **R1** 重复额度放行第二次写入 | `agent_loop.py:837`（`replayable = spec["read_only"] and …`） | 判定顺序改成**先分读写、再看额度**：额度只放松 `read_only` 工具；写请求带着 `max_repeated_calls>0` 也走 `NOT_EXECUTED_DUPLICATE_WRITE`，拒绝理由附"重复额度只放松读请求" | `RepeatAllowanceTests`：写用例断言真实 handler 计数=1、`工具执行=1`、`tool_call_ids().matched=True`、`side_effects` 恰 1 条 `confirmed`；读用例断言放行一次（`repeated_calls==1`）、第三次仍 `repeated_no_progress` | `test_repeat_allowance_never_replays_write` 由 fail → **ok** | 06.6"允许一次重复"整段重写（含代码片段、原缺陷、三个测试名）；06.6 练习 1 增加写请求变体 |
| **R2** `tool_calls=[]` 绕过有效回答检查 | `agent_loop.py:521` `normalize_assistant_turn()` | 先把 `None`（字段缺失）与 `[]` **归一**成 `[]`，再统一要求非空白文本；三种空内容（`None`／`""`／`"  \n"`）一律 `ModelOutputError` → 停止原因 `model_output_invalid` | `FinalAnswerAcceptanceTests` 前三条：空白文本 + `[]` 不完成；`None` 与 `[]` 归一；合法文本 + `[]` 仍正常完成 | `test_empty_call_list_requires_nonblank_answer` 由 fail → **ok** | 06.3 骨架与"五处顺序"；06.5 接纳策略第 1 条 |
| **R3** 最终回答分支跳过停止策略 | `agent_loop.py:322`（新 `Budget.check_final_answer()`）、`:715`（`if not calls:` 分支） | **采用的最终响应接纳策略**（完整五条写在 06.5）：① 取消优先 → `cancelled`；② 截止时刻已过 → `wall_clock_deadline`；③ 设了 token 上限且有用量缺失 → `usage_unknown`；④ **刻意不查**回合数／模型次数／工具次数（否则"恰好用完最后一次的合法完成"被误判）与已声明的 token 软上限（单次打超不追认成失败）；⑤ 文本无论接纳与否都写回消息表，被拒时在 `record.notes` 留一行 `接纳策略拒绝这条最终回答：<原因>`，`completed=False`。检查点用**新增**的 `check_final_answer`，不复用 `check_model_call` | `FinalAnswerAcceptanceTests` 10 条全绿，含"`Budget(max_model_calls=1, max_steps=1)` 的最终回答仍算完成"（防回归到复用检查）与"取消优先于截止"；演示⑨第三段与演示⑩最后一段原样输出 | `test_cancel_during_model_call_not_reported_as_success`、`test_deadline_during_model_call_not_reported_as_success`、`test_final_answer_respects_unknown_usage_policy` 三条由 fail → **ok** | 06.5 新增"## 最后一条响应的接纳策略"（五条策略 + 逐字演示摘录 + 反面写法）；06.5 停止原因表补"接纳检查"这一列时机 |
| **R4** 结果校验与序列化不在异常边界内 | `agent_loop.py:111`（`json_safe`）、`:120`（`check_tool_result`）、`:605`（`Toolkit.invoke`） | 执行、契约检查、安全编码收在**同一道边界**：`invoke()` 返回前过 `check_tool_result()`——必须是带布尔 `ok` 的对象；成功分支必须有 `data` 字段（**这一条是第二轮 N1 补上的遗漏分支**，见 §2.1）；失败分支必须有登记的 `error.code` 与非空 `message`；两种分支都必须 `json_safe`（`allow_nan=False`，捕获 `TypeError/ValueError/RecursionError`）。不合格 → `ToolContractError`，在 `run_loop` 里与函数异常同路 → `TOOL_FAILED`，`stderr` 只有异常**类型名** | `ToolResultContractTests` 12 条（第二轮 9 条覆盖七种形状，本轮加缺 `data`／五种显式空值／替身消费坏信封三种，共八种形状）逐一断言：消息表只出现 `TOOL_FAILED`、handler 恰调用 1 次、`tool_calls_executed==1`、ID 配对、`ToolContractError` 不在消息 JSON 里，`stderr` 只有类型名；另一条证明同批第二条不受影响（`["TOOL_FAILED","ok"]`） | `test_malformed_error_becomes_tool_failed`、`test_non_json_results_become_tool_failed` 由 error（`KeyError`/`TypeError`）→ **ok** | 06.6"六类失败"新增"执行了，但回执不合格"一行 + 该段三条保证；06.3 阶段表 ⑦ 与骨架注释；06.4 四个缺口表末行 |
| **R5** 确认成功 vs 已发起、结果未知 | `agent_loop.py:634-635`（`EFFECT_CONFIRMED/UNKNOWN`）、`:638`（`_effect_label`）、`:863` | 写请求在 `invoke()` **之前**登记为 `unknown`，只有拿到 `ok` 回执才升级为 `confirmed`；`LoopResult` 暴露 `confirmed_side_effects`／`unknown_side_effects`，给人看的 `pending_side_effects` 渲染成 `…已确认`／`…结果未知`，并带 `#<call_id>` 便于回到消息表 | `SideEffectStatusTests` 3 条：写后抛异常 → 复核表仍只有那一条、作用标 `unknown`、重发同一条得 `NOT_EXECUTED_DUPLICATE_WRITE`；正常写 → `confirmed`；只读工具失败 → 清单为空。演示⑨第二段输出改为三行可读清单 | `test_write_then_exception_preserves_effect_uncertainty` 由 fail → **ok** | 06.5 新增小节"但"失败"也证明不了"没写"：作用有两种状态"；06.6 运行记录表加 `side_effects` 行 |
| **R6** 模型调用异常前未记账 | `agent_loop.py:694`（`charge_model_call(None, source=USAGE_MISSING)` 后再 `raise`） | `try: chat(...) except: 记一次调用（用量记缺失）; raise` ——异常能证明的是**这次调用尝试发生了**，是否产生费用本例无从判断，所以记的是"一次尝试 + 用量未知"（第二轮 N3 把原先"钱已经花"的说法连同代码注释一起收窄，见 §2.1）；异常仍按边界向上传播（06.3"适用边界"不变） | `ModelAttemptAccountingTests` 2 条：异常传播但 `model_calls==1`、`usage_unknown is True`、`tokens_from["missing"]==1`、无工具调用；不可用回复同样记账 | `test_model_exception_still_counts_attempt_and_unknown_usage` 由 fail → **ok** | 06.3"适用边界"里 `chat()` 异常那条改为"先记一次调用再传播"；06.6"什么时候纠正/停/交还"表末行 |
| **R7** 时长语义与 `max_calls_per_turn=0` | `agent_loop.py:274`（`bind_clock`）、`:283`（`deadline_at`）、`:662`（严格校验） | `wall_clock_seconds` 是**时长**，起点在 `run_loop()` 进门时绑定（`bind_clock`），因此带一个已走到 100 秒的时钟进来，截止是 130 秒；`remaining()` 报绝对 `deadline_at`。`max_calls_per_turn` 必须是不小于 1 的整数，`0/-1/True/"2"/1.5` 全部 `ValueError`，且在**任何工作之前**抛 | `ClockSemanticsTests` 6 条：`ManualClock(start=100)`+30 秒 → `deadline==130.0` 且正常完成；推进 10 秒一档、上限 20 → 第 2 回合 `wall_clock_deadline`，第二条得 `NOT_EXECUTED_DEADLINE`；`0.0` → 一次模型调用都没发；非法上限 5 种取值 → `ValueError` 且工具 0 次 | `test_duration_starts_at_loop_entry`、`test_zero_per_turn_limit_cannot_fall_back_to_four` 由 fail → **ok** | 06.5 预算单位表（时长／只读／None-only 三类）+ 时钟时长段落；06.3 阶段表 ⑥ |
| **R8** 引文与事实 | 06.1 与 06.6 的论文引用段、本报告来源表 | **纠正错误引文**（按首轮复核记录如实描述，不是"补回被截断的引文"）：首轮正文把摘要里没有的 `alter aggressive policies` 当成原文引了出来，第二轮删除该引文、按原文重新核对，改为分片照抄 `"induce, track, and update action plans as well as handle exceptions"`；表 2 的 **47%／56% 分母**改为 3.3 节"每方法 50 条正确 + 50 条错误 = 200 条标注"；`500` 条样本明确归到**附录 A.1 的 GPT-3 设置**；官方仓库链接重新指向 README | 二次在线核对（2026-11-17，arxiv.org HTML v3 + GitHub README），逐字摘录写入正文并标核对日期；分片长度限制见 §4.1 第 5 项 | 不涉及代码 | 06.1"论文证据支持到哪里"、06.6 表 2 分母段 |
| **R9** 措辞与归因 | 06.2／06.3／06.6／README／本报告 | ① 单轮上限被拒的请求能再次执行，是因为**拒绝发生在 `attempted.add()` 之前、从未发起**，不是"参数不同"（06.3 与 06.6 原文那句错误解释已按实现改正，06.6 里还留了一句"这条区别在 06.6 很重要"）；② 06.6 练习 4 的参考要点补上"按请求判重同样会拒绝写后复读"，明说这是**静态样例上的保守策略**，不承诺通用进展检测器；③ "答案只提已观察编号"归因到规则替身 + 对应测试，`run_loop` 不校验任意模型回答的事实；④ 06.2 不再说纯文本"无法表达"多字段／ID／批量，改为**所展示的模板与解析器没有定义这些机制**；⑤ README"离线穷举正确性"改为"离线覆盖规定的行为与边界"，并加一句"测试全绿不能证明任意输入正确" | 见本报告 §5.2 定点验证表；README 与四节正文均已改 | 不涉及代码 | 上列五处 |
| R9.6 | 本报告 §7／§8 全部本地链接 | 18 处 `(./xxx.md)` 改为 `(../content-drafts/agent-loop/xxx.md)`；脚本复检本报告相对链接 | **18 处替换，缺失 0**（检查脚本按 `docs/content-reviews/` 解析每个非 `http(s)` 链接目标） | 不涉及代码 | — |

**接纳策略的选择说明**（复核要求"如选择'最后响应仍可接受'须写清产品语义"）：本例**没有**选择"最后响应仍可接受"。取消或截止越过之后返回的文本一律 `completed=False`，但**不丢弃**——它留在 `LoopResult.answer` 与消息表末尾，`record.notes` 有一行指出它被拒绝接纳的原因。理由是这三条语义各自独立：`stop_reason` 说"为什么不再干活"，`completed` 说"这算不算正常完成"，`answer` 说"拿到了什么文本"。把取消期间拿到的文本报成完成，等于让调用方只能靠读正文猜时序。

## 2.1 第二轮复核 N1–N3 逐条修订：落点、做法与验证

格式与 §2 相同：**修复位置** → **做法** → **实跑结果**（命令见 §5.1）→ **独立反例状态** → **正文同步位置**。本轮的独立反例全部来自 [06-review-round2-regressions.py](./06-review-round2-regressions.py)（44 行，一字未改）。

| # | 修复位置 | 采用的做法 | 验证结果 | 独立反例 | 正文同步 |
|---|---|---|---|---|---|
| **N1** 缺 `data` 的成功回执被放行 | `agent_loop.py:130-141`（`check_tool_result()` 成功分支） | 成功分支**先要求 `data` 键存在，再验证可序列化**；缺失抛 `ToolContractError("成功结果必须带 data 字段（值可以是 null、空串、空列表或空对象）。")`，由 `run_loop` 与函数异常同路转成 `TOOL_FAILED`。判据写成 `"data" not in result`，不是 `if not result.get("data")`——后者会把显式空值误判成坏回执。**信封层与每个工具自己的数据形状是两层**，本轮只补前者，没有实现通用输出 Schema 系统，也没新增错误码或停止原因 | `ToolResultContractTests` 9→12 条：`test_success_receipt_without_the_data_field`（`{"ok": True}` → 同一句 `TOOL_FAILED`、handler 1 次、ID 配对、`completed` 仍 True）、`test_explicit_empty_data_is_a_valid_success`（`None`／`""`／`[]`／`{}`／普通对象五种都放行）、`test_missing_data_receipt_never_reaches_the_model`（把本章 `list_citations` 换成 `{"ok": True}`，用**原替身**跑完整循环：首条回执 `TOOL_FAILED`、`stop=repeated_no_progress`、`count_of("list_citations")==1`、`tool_call_ids()["matched"]` 为 `True`，并遍历断言消息表里没有任何"成功但缺 data"的回执）。整批 **106 项全绿**，原 103 项一条未放宽 | 修订前 **1 通过／1 失败／1 错误**（退出 1，两个未通过项同一根因）→ 修订后 **3/3 通过**（退出 0，stderr 恰 1 行 `工具内部错误类型：ToolContractError`） | 06.6 失败表第 5 行的例子、该段新增一整段（为什么这条危险：坏回执被放行后**崩的位置变了**——从执行边界挪到模型入口，替身读 `o["data"]["paper_id"]` 抛 `TypeError`，刚补好的受控路径被绕开）；06.3 骨架注释、五处顺序第 4 条、答辩追问表、练习 3；README 机制层与测试条目 |
| **N2.1** 06.3 骨架与实现不符 | `code-loop.md` 骨架段 | 最终回答分支改成与 `run_loop()` 逐行对应的显式分支：取消／`check_final_answer()` 各自给 `stopped` 赋值，再 `if stopped is None:` → `("final_answer", …)`，`else:` → `record.note(…)`，末尾补 `budget.charge_step()`（原骨架只给 `detail` 赋值，正常回答会留下 `stopped=None`，还漏了最终回合计数）。⑥ 的 `reason = ...` 展开成"批内已停 → 单轮上限 → 取消检查点 → 预算"四问的顺序，⑧ 补上批内停止／用量缺失／消息表长度三条 break。骨架前的说明**不再写"只删掉记录和部分注释"**，改为"判断顺序、分支与全部计数与实现一致；省略的执行逻辑只有运行记录写入（保留最终回答分支那行 `note`，因为它决定读者能不能看见拒绝原因）" | 骨架每一行都能在原文件定位（人工逐行比对 `agent_loop.py:642-747`、`774-901`）；判断顺序未动，106 项行为测试无一条受影响；十段演示输出逐字未变 | 不涉及反例（纯文档项） | 06.3 |
| **N2.2** 06.6 把坏回执说成"没执行" | `loop-failures.md` 失败表与表后说明段 | 第 4、5 行按实现改正：**两者都真的执行过一次**，`工具执行` 各计 1（`ToolResultContractTests` 对两种形状都断言 `result.tool_calls_executed == 1`），区别只在失败地点（函数抛异常 vs 正常返回但不合格回执）；真正"根本没执行"的是允许表拒绝、参数校验拒绝、重复拒绝三类，`entry["executed"] = False`、计数不动 | 与 `agent_loop.py:809/818/828/853/879` 的 `executed` 赋值逐条对照；演示⑥两段的 `工具执行 = 1` 原样引用 | 不涉及反例 | 06.6 表格与说明段 |
| **N2.3** 06.4 练习 2 参考答案的登记时序 | `modern-tool-calling-diff.md` 参考要点第 2 题 | 删掉"成功后把该调用登记进 `pending_side_effects`"，改为**发起之前登记 `EFFECT_UNKNOWN`、拿到 `ok` 回执才升级 `EFFECT_CONFIRMED`**（代码 `agent_loop.py:859-874`，测试 `SideEffectStatusTests.test_write_then_exception_keeps_the_effect_unknown`），并写明说反的后果：失败写入会没人记账，而那正是最不确定的一次 | 与实现顺序逐行核对（`attempted.add` → `effects.append` → `invoke` → 升级）；该项在第二轮复核表 R5 已判通过，本轮只改文字 | 不涉及反例 | 06.4 练习 2 |
| **N2.4** 06.4 完成保证混层 | `modern-tool-calling-diff.md` ③ 段 | 拆成两条列表：**运行时保证**（`tool_call_ids()["matched"]`、停止原因取自 `STOP_REASONS`、`final_answer` 意味着接纳那一刻截止未到且严格策略下用量不缺）与**本例替身与特定测试的性质**（"答案里出现的编号都是观察过的"，凭据是 `CitationWalkModel` 的作答规则 + `test_answer_only_mentions_observed_ids`；`run_loop()` 不校验回答内容，真实模型没有这项保证）。另加一段划清"接纳检查**不审 token**"：`max_total_tokens` 是事前挡一次、事后记账的软上限，通过接纳检查**不等于**最终 token 未超额（演示⑧ `token -564`） | 与 06.5 接纳策略第 4 条、06.3 归因段（`test_answer_only_mentions_observed_ids`）保持一致；引用数字全部来自当天实跑 | 不涉及反例 | 06.4 ③、与 06.3 交叉引用 |
| **N3** 交付说明与残留旧措辞 | 本报告 5 处 + 06.6 3 处 + `agent_loop.py` 2 处注释 + 06.3／06.5 各 1 处 | ① 来源表"5 组 Thought/Action/Observation"改为 **5 条 Thought、5 条 Action、4 条 Observation**（第 5 个 Action 是 `Finish[...]`），与 06.2 练习已改的 4 条观察一致；② 06.6 第 3 点不再把"复核表最终只有一条"当"只写了一次"的证明，改为两半证据：`toolkit.count_of("mark_reviewed") == 1` 是注册表记录的**真实执行次数**，`toolkit.reviewed == {...}` 只证明**最终状态**（键数相同也可能是两次写同一键），只能当辅证；③ 统一 stderr 事实：代码只打印 `type(exc).__name__`（`agent_loop.py:868`），**异常原文与契约检查自己的说明文字既不进消息表也不打印**（06.6 表第 4 行、该段、本报告 §5.3／§7／R4／R6 行同步）；④ R8 与来源表按首轮复核记录改写为**纠正错误引文**（首轮正文引了摘要里不存在的 `alter aggressive policies`），不再说成"引文截断"；⑤ `agent_loop.py` 的"钱已经花"与 `check_final_answer` 文档串里的"已经付掉的花费"改为"调用尝试已发生、用量记缺失，是否产生费用本例无从判断"；同一措辞在 06.3 答辩行、06.5 接纳策略第 5 条、06.6 表末行一并收窄。**没有为此改动代码行为**，只改注释与文字 | `grep` 复查全章不再出现"钱已经花／已经付掉／异常原文只进 stderr"；106 项与两份反例仍全绿 | 不涉及反例 | 上列各处 |

本轮**没有扩大功能**：机制层新增的只有一个键存在性检查与两句注释；`STOP_REASONS` 仍 11 项、结果错误码仍 9 项、演示①～⑩输出逐字未变（§5.1 第 1 行做了 diff）。独立反例未改一行，通过与否只由草稿代码决定。

## 3. 六节目标 → 实际小标题 → 案例／练习对应（第三轮更新后）

| 节 | 任务单目标 | 实际小标题 | 案例／练习落点 |
|---|---|---|---|
| 06.1 `react-motivation.md` | ReAct 要解决的问题、原论文方法与证据边界；为什么只有生成文字不够 | 术语先落地 / 只用生成文字会卡在哪 / 论文怎么做：动作空间与回合上限 / 论文证据支持到哪里 / 本章把 ReAct 拆成三件事 / 错误与改进对照 / 常见误区与答辩追问 / 练习与参考检查 / 自检 | 案例：直接引用 `RECORDS["paper-001"]["citations"]` 说明"这条事实只存在于程序里"；证据边界用 34%/10%、6/3 examples、7/5 steps、表 2 的 56%/47% 四组原文数字，**本轮为表 2 补上分母（每方法 50 正确 + 50 错误 = 200 条人工标注）并把 500 条样本归回附录 A.1**；摘要引文按 R8.1 **纠正为原文存在的片段**（删掉首轮误引的 `alter aggressive policies`）。练习：删掉观察还能证明什么、上限从 7 改 50 会多出哪三类风险 |
| 06.2 `text-prompt-trajectory.md` | 经典 Thought/Action/Observation 轨迹；文本解析局限；标明来源性质 | 论文原样的一条轨迹 / 改编到本章案例 / 纯文本解析会在哪里断裂 / 文本轨迹仍然留下的三样东西 / 错误与改进对照 / 常见误区与答辩追问 / 练习与参考检查 / 自检 | 案例：**论文摘引**（附录 C.1 的 elevation-range 轨迹，逐行原样，本轮标明它是 4 个 Observation／5 个 Thought 的**节选换行重排**并给短引标记）+ **虚构改编**轨迹（paper-001→002/007）；断裂点用 8 行表逐条给具体故障，并按 R9.4 改写"纯文本无法表达"→"**所展示的模板与解析器没有定义**这些机制"。练习：删掉全部 Observation 判"还能证明什么"（4 个）；解析一行含两个动作的畸形文本（结论：结构问题，整批停） |
| 06.3 `code-loop.md` | 本章核心：完整实现请求模型→判定→检查分派→回传关联→更新状态→继续/终止 | 一个回合的七个阶段 / 骨架：与实现同序的代码 / 完整输入 / 完整执行记录与输出 / 消息表逐条增长 / 观察真的改变了下一步吗 / 一轮多个请求，以及超过上限时 / 状态存在哪里 / 适用边界：这个循环没做的那些事 / 常见误区与答辩追问 / 练习与参考检查 / 自检 | 案例：演示①的**原样 stdout**（含回合表、`请求 3/回传 3/悬空 []`、最终回答）+ 真实消息表 JSON（脚本导出，非手写）+ 演示②对照（只改数据 → `get_paper_record` 一次都没执行）+ 演示⑦单轮上限（4 条拒绝仍配齐结果，并改正为"被拒请求从未进入 `attempted`"这个理由）。骨架现在与 `run_loop()` 同序（含 `check_final_answer`、契约检查、作用登记三处新逻辑），"三处顺序"扩为**五处**；**第三轮 N2.1** 把最终回答分支改成显式赋值（`stopped` 两条来源 + `if stopped is None:` 才写 `final_answer`）并补 `budget.charge_step()`，⑥ 的四问顺序与 ⑧ 的三条 break 逐条写出，骨架前一句改为如实说明"省略的执行逻辑只有运行记录写入"。练习：练习 3 增加坏回执变体，本轮再加"成功信封缺 `data`"第三种；练习 2 的 `max_requests=1`（实跑核对：回合 4、执行 3） |
| 06.4 `modern-tool-calling-diff.md` | 文本 Action vs 结构化工具请求；分清请求/执行/回传；三重警示 | 一表对照 / 分工在官方文档里就写明了 / 官方循环缺的那三段 / 结构化了，仍然不担保的三件事 / 论文方法 ≠ 产品接口 / 常见误区与答辩追问 / 练习与参考检查 / 自检 | 案例：百炼文档五步原理 + 官方 `while assistant_output.tool_calls is not None:` 片段 + 四个缺口（上限／允许表分派／参数校验／异常与坏回执的回传）；演示④第一行 `delete_paper → UNKNOWN_TOOL` 作"协议合法但未执行"的实证。第③条"不担保任务完成"现在明确完成判定含接纳策略，**第三轮 N2.4 进一步把它拆成"运行时保证"与"替身＋特定测试的性质"两栏**，并单列"接纳检查不审 token，通过接纳 ≠ 最终用量未超额"。练习 2 的参考要点按 **N2.3** 改正作用登记的时序（发起前 `unknown`、有效成功回执后 `confirmed`）。追问"平台保证参数正确"要问哪三题 |
| 06.5 `termination-and-budget.md` | 区分正常完成／预算耗尽／超时／取消；检查在哪一步；停止后作用还在不在 | 先约定两个词 / 11 种停止原因 / 预算单位与检查时机 / **最后一条响应的接纳策略** / 三种边界：零预算、刚好用完、超出 / token 预算：三种来源，只有一种能记账 / 超时与取消：能做到什么，做不到什么 / 停止撤销不了已经发生的作用 / **但"失败"也证明不了"没写"：作用有两种状态** / 取消发生在什么时候，效果不一样 / 停止之后允许做什么 / 常见误区与答辩追问 / 练习与参考检查 / 自检 | 案例：演示⑦三段边界（`工具实际调用记录=[]`）；演示⑧"上限 900、账上 1464、工具执行 1"实证 token 只能事前挡；演示⑨慢写工具 40s 越过 30s 截止（`时钟当前 = 40.0s，截止 = 30s（时长从循环入口起算）`）＋"写入已提交、回执丢失"那段的三行可读作用清单＋`[模型调用期间越过截止]`；演示⑩取消的三个时刻（下一条前／执行期间／模型调用期间返回最终回答）。新增练习 5：接纳策略四条各对应哪条测试；`wall_clock_seconds=0.0`、上限 400 的三问仍实跑核对 |
| 06.6 `loop-failures.md` | 重复请求、无进展、未知工具、无效参数、结果不足；何时恢复／停止／交还用户；不建规划器与生产重试框架 | 六类失败，三种后果 / "无进展"的准确定义 / 允许一次重复：判据要能被显式放松 / 什么时候纠正、什么时候停、什么时候交还用户 / 最小可核验的运行记录 / 错误与改进对照 / 常见误区与答辩追问 / 练习与参考检查 / 自检 | 案例：演示⑤（`请求 4 条 / 工具执行 3 次`，第 4 条 `NOT_EXECUTED_NO_PROGRESS`）、演示⑥两半（抛异常与坏回执 `{"ok": false}` 得到逐字相同的回合表，`工具执行 = 1`）、演示⑨第二段（写后抛异常 → 作用"结果未知"，重发得 `NOT_EXECUTED_DUPLICATE_WRITE`）；`max_repeated_calls=1` 只放松读工具（实跑：回合 4、执行 4、notes 留痕"允许一次重复（读工具）"）。练习：练习 1 增加写请求变体；练习 3（`list_citations` 抛异常 → `repeated_no_progress`、工具 1 次）；练习 4 的参考要点现在同时给出"按结果判停"的误伤例与"按请求判停"自身的保守代价。**第三轮**另改三处：失败表第 4／5 行按 N2.2 说清"两者都执行过一次、真正没执行的是三类拒绝"；坏回执那段按 N1 补入"成功信封缺 `data`"一支与它为什么会绕开受控路径；第 3 点按 N3 把"只写了一次"的证据从"字典键数"换成 `toolkit.count_of(...)` 的真实执行次数 |
| README | 学习目标、顺序、案例、运行命令、文件依赖、来源、支持范围 | 贯穿案例 / 学习结果与阅读顺序 / 实践入口 / 版本、来源与验证边界 / 自检 | 语料表（`paper-007` 故意缺失）、四个工具、正式路径命令、"示例连网络模块都没导入"的说明、未验证项清单 |

教学顺序遵循任务单：一句用途 → 类比 → 为什么需要 → 术语 → 案例 → 错误与改进对照 → 边界 → 答辩攻击点 → 练习与参考检查 → 自检 → 下一节链接。七节类比分别是：图书馆顺藤摸瓜查档案（README）、记性好的朋友 vs 真的去查（06.1）、纸条传话（06.2）、值机柜台检查点（06.3）、挂号单与格子（06.4）、自驾仪表盘（06.5）、急诊分诊台（06.6）。

## 4. 原始来源、核对日期与未能核验的事实

全部在线核对日期为 **2026-11-17**，均直接引用原始来源，未使用二手博客。

| 来源 | 支撑正文论点 | 实际取到的关键事实 |
|---|---|---|
| [ReAct 论文摘要页](https://arxiv.org/abs/2210.03629) | 06.1 定义段 | 本轮按 R8.1 重新取全句："interleaved reasoning traces and task-specific actions"；推理帮助 "induce, track, and update action plans" **以及 "handle exceptions"**（**首轮这里是错误引文**：正文引了摘要里并不存在的 `alter aggressive policies`，复核判为"删除错误引文、按原文重新核对"，本轮照此纠正——不是原引文被截断）；行动让它 "interface with external sources, such as knowledge bases or environments"；ReAct 通过对接外部知识缓解 "hallucination and error propagation" |
| [ReAct 论文 HTML v3](https://arxiv.org/html/2210.03629v3) | 06.1 证据与边界、06.2 轨迹、06.5 步数预算、06.6 重复故障 | 动作空间 "search[entity] / lookup[string] / finish[answer]"；"We randomly select 6 and 3 cases … for HotpotQA and Fever"；"We set 7 and 5 steps for HotpotQA and FEVER respectively."；"34% and 10% respectively"、"one or two in-context examples"；"the best prompting method on HotpotQA and Fever are ReAct → CoT-SC and CoT-SC → ReAct respectively"；3.3 节表 2 "Hallucinated reasoning trace or facts … 56%"、"Wrong reasoning trace (including failing to recover from repetitive steps) … 47%"，**以及本轮按 R8.2 补上的分母来源**："50 correct and 50 incorrect examples"为每个方法各抽一批（每方法 100 条、两方法合计 200 条人工标注）；正文描述 "repetitively generate the previous thoughts and actions"；**附录 C.1 完整轨迹原文**（问题句 + 5 条 Thought、5 条 Action、4 条 Observation——第 5 个 Action 是 `Finish[...]`，不再带回外部信息；06.2 逐行照抄并按本轮注明行数与换行重排） |
| [ReAct 项目页](https://react-lm.github.io/) 与 [官方仓库 README](https://github.com/ysymyth/ReAct) | 06.1 证据边界、答辩"为什么不直接用研究代码" | MIT 许可；需要 OpenAI API Key；仓库使用当年 `davinci-002`；**"500 条随机样本"这条按 R8.2 归回论文附录 A.1 的 GPT-3 设置**，README 只说明分析所用样本来源，不再当作 3.3 节表 2 的分母 |
| [Python `threading` 文档](https://docs.python.org/3/library/threading.html) | 06.5"停止只能发生在检查点" | "there are no priorities, no thread groups, and threads cannot be destroyed, stopped, suspended, resumed, or interrupted."；守护线程 "are abruptly stopped at shutdown"、资源 "may not be released properly"、要优雅停止应使用 `Event` 之类的 signalling mechanism |
| [Python `concurrent.futures` 文档](https://docs.python.org/3/library/concurrent.futures.html) | 06.5 练习 4（线程池也抢占不了运行中任务） | `Future.cancel()`："If the call is currently being executed or finished running and cannot be cancelled then the method will return `False`"；`Future.running()`："Return `True` if the call is currently being executed and cannot be cancelled"；`shutdown(cancel_futures=True)`："Any futures that are completed or running won't be cancelled" |
| [Python `socket` 文档](https://docs.python.org/3/library/socket.html) | 06.5"单次超时 ≠ 任务总时限" | `settimeout`："subsequent socket operations will raise a `timeout` exception if the timeout period *value* has elapsed before the operation has completed"；`sendall` 例外："The socket timeout is now the maximum total duration to send all data."（Changed in 3.5） |
| [百炼 Function Calling 文档](https://help.aliyun.com/zh/model-studio/qwen-function-calling) | 06.4 主体论证 | 五步"工作原理"；"运行工具函数的过程由您的计算环境而非大模型来完成。"；"Function Calling 返回的入参为 JSON 字符串，使用工具将其解析为 JSON 对象，提取入参信息。"；官方 `while assistant_output.tool_calls is not None:` 片段（含注释"遍历本轮返回的全部工具调用，避免只处理第一个而遗漏其余工具的返回结果"）；**该页未提及回合/次数/token 上限、超时与取消**（这条"缺失"本身就是 06.4 的论据） |
| [Anthropic Tool use 总览](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview) | 06.4 另一家形状；批量与回传义务 | "Claude responds with `stop_reason: "tool_use"` and one or more `tool_use` blocks"；必须回传 `tool_result` 才能继续；计费按输入/输出 token 两项 |

### 4.1 未能核验／已降级处理（5 项）

1. **Anthropic"处理 stop_reason"子页本日 404**（`.../tool-use/handle-stop-reasons`）。因此 06.4 只引用总览页已写明的内容，并在正文括号里注明该子页未能核对。**未写成"已验证"。**
2. **OpenAI `stream_options.include_usage` 本日取不到**（403/被拦截）。本章正文不依赖该字段；06.5 谈用量时只引用 Anthropic 总览页的"输入/输出 token 两项"与百炼文档，并明确真实计费口径归第 29 章。第 04 章 2026-11-13 的核对结论未被本章重复引用，避免把旧日期当今天。
3. **附录 C.1 轨迹"是否同时在图 1"**：抓取工具答复"appears in Appendix C.1 … and is also referenced as Figure 1(1d)"。前半句按其原文写进 06.2；后半句（图 1 交叉引用）来自检索摘要、**未逐字复核**，正文里只弱化成"正文图 1 也引用了同一条"。**建议 Codex 优先复核这一句的定位描述**，必要时删去半句。
4. **"ReAct 幻觉率 0%"这个具体数字本日未复现**（早前会话提到过，本次核验只取到表 2 里 CoT 56% 与 ReAct 47% 两条）。正文已改为只依赖这两条被逐字确认的引文，答辩表里原先"降到 0%"的表述已删除。
5. **单条引文的长度受抓取工具限制**：本轮为取回 R8.1 那半句（"…update action plans as well as handle exceptions…"）改用 arxiv.org 规范地址重取，但抓取器对**逐字摘录**有长度限制，所以正文里的英文引文是**分片照抄**、用中文连接词拼成一句，而不是整段原样复读。每一片都单独在原文里逐字对过；**整句连起来的标点与顺序**未按整句复核。若 Codex 需要整句原样引用，建议人工打开摘要页比对一次。另外 06.1 里对 "handle exceptions" 的释义已收窄为"摘要未给出机制细节，本章把它落成执行端的问题"，避免把解读当成论文原话。

另：论文其余表格（HotpotQA/FEVER 逐模型准确率、各基准原始分数）未逐项复核，正文只引用上面摘到的句子；"提升可解释性"仅按摘要措辞解释为"可见文本更易读"，未引申。

## 5. 实际执行的命令、退出码与结果

Python 基线 3.11，本机 `python3 -V` → **Python 3.11.5**。工作目录均为仓库根 `/Users/plonguo/Git/agent-atlas`。README 与各节写的是**未来正式路径**命令，本表记录的是**实际草稿路径**命令。

### 5.1 交付验收命令（最终态：草稿测试 + 两份独立反例全绿）

| # | 命令 | 退出码 | 实际输出摘要 |
|---|---|---|---|
| 1 | `python3 -B docs/content-drafts/agent-loop/examples/agent_loop_samples.py` | **0** | 分开重定向：stdout **265** 行（十段演示全部输出，末行 `全部演示结束：没有发送任何网络请求，没有调用任何模型。`）、stderr 恰 **3** 行 `工具内部错误类型：…`（演示⑥的 `RuntimeError` 与 `ToolContractError`、演示⑨"写入后抛异常"的 `RuntimeError`），见 §5.3。**本轮 N1 改完后再跑一次，并与修订前的 stdout 逐行 diff：完全一致**——信封检查没有改变任何一段演示 |
| 2 | `python3 -B -m unittest discover -s docs/content-drafts/agent-loop/examples -p 'test_*.py'` | **0** | `Ran 106 tests in 0.041s` / `OK`（第二轮 103 项 + 本轮 N1 三条） |
| 3 | `python3 -B -m unittest discover -s docs/content-drafts/agent-loop/examples -p 'test_*.py' -v` | **0** | `Ran 106 tests` / `OK`；逐条 `... ok` 共 **106** 行，0 fail、0 error、0 skip（结果行里没有 `FAIL:` 与 `ERROR:`） |
| 4 | `python3 -B docs/content-reviews/06-review-regressions.py -v` | **0** | `Ran 15 tests in 0.001s` / `OK` —— 4 个正常对照 + **11 个边界方法全部由 fail/error 转 ok**；该脚本另向 stderr 打 4 行 `工具内部错误类型：…`（它自己触发的坏回执与写后异常） |
| 5 | `python3 -B docs/content-reviews/06-review-round2-regressions.py -v` | **0** | `Ran 3 tests in 0.001s` / `OK`，stderr 恰 1 行 `工具内部错误类型：ToolContractError`。**修订前这份反例是 1 通过／1 失败（缺 `data` 没被拒）／1 错误（替身 `TypeError`），退出 1**（复核记录如此；本轮没有回退草稿去重跑它，而是用一次性脚本把模块级 `check_tool_result` 临时赋值成第二轮的实现，复现了同一个 `TypeError`，见 §5.2 的 N1 两行）——两个未通过项同一根因，就是 N1 |

测试按类分布（106 项）：`FailureBranchTests` 11、`BudgetBoundaryTests` 11、`HappyPathTests` 9、`FinalAnswerAcceptanceTests` 10、`ToolResultContractTests` **12**、`SchemaSubsetTests` 8、`ClockAndCancelTests` 8、`ClockSemanticsTests` 6、`ModelOutputJudgementTests` 6、`ArgumentValidationTests` 6、`DemoScenarioTests` 7、`SideEffectStatusTests` 3、`RepeatAllowanceTests` 2、`ModelAttemptAccountingTests` 2、`RunRecordTests` 5。本轮只增加 3 项，全部落在 `ToolResultContractTests`（缺 `data` 拒绝、五种显式空值放行、原替身消费坏信封的端到端）；**原有 103 项一条未删、断言方向未放宽**，`agent_loop_samples.py` 与演示输出未改。数量仍按风险分配：回执契约现在有 12 项，是因为它连续两轮都有遗漏分支（R4 判掉"半成品进消息表"，N1 判掉"半成品被当成成功"）。

复核产物本轮未改（SHA-256 前 16 位）：`06-review-regressions.py` 171 行 / `29c6c5cb8828451d…`，`06-codex-review.md` 115 行 / `b704db63338c323b…`，`06-review-round2-regressions.py` 44 行 / `5d3a55d21a13a832…`，`06-codex-review-round2.md` 66 行 / `64bfb7ad75033ff6…`。本轮所有运行统一加 `python3 -B`，不生成 `__pycache__`（收尾时 `find docs -name '__pycache__'` 计数为 **0**）。

§1 的哈希重算之后，上表四条命令又完整复跑一次，全部退出 0：`Ran 106 tests`（`-v` 下逐条 `... ok` 106 行、0 fail／0 error／0 skip）、`Ran 15 tests`（stderr 仍 4 行类型名）、`Ran 3 tests`（stderr 仍 1 行 `ToolContractError`）、演示 stdout 265 行／stderr 3 行。两次运行的差异只有 unittest 的耗时小数（0.038→0.041／0.042 秒），其余数字一致；四个复核产物的前 16 位哈希在复跑后重算仍与上列一致。

### 5.2 为正文结论做的定点验证（写进练习参考要点的数字都实跑过）

| 目的 | 配置 | 实际结果 |
|---|---|---|
| "打包方式不是任务本身"（06.3 练习 2） | `CitationWalkModel(max_requests=1)` | `stop=final_answer 回合=4 模型=4 工具=3`，`calls` 三条、`matched=True` |
| 上限低于第一次用量（06.5 练习 1） | `max_total_tokens=400` | `max_tokens 回合=1 工具=0 账上=490` |
| 对照：中等上限会打超一格 | `max_total_tokens=900` | `max_tokens 回合=2 工具=1 账上=1464` |
| 截止为 0（06.5 练习 2） | `Budget(wall_clock_seconds=0.0)` | `wall_clock_deadline`，`模型调用=0 工具执行=0`，detail=`预算检查在模型调用之前拒绝：wall_clock_deadline` |
| 零模型调用预算的 detail | `Budget(max_model_calls=0)` | `max_model_calls`，同样 0 调用 0 执行 |
| 重复额度可显式放松（06.6 练习 1） | `repeat_stuck=True` + `max_repeated_calls=1` | `repeated_no_progress 回合=4 模型=4 工具=4`，notes 含 `允许一次重复（读工具）：get_paper_record({"paper_id": "paper-007"})`，`请求 5 / 回传 5 / 悬空 []` |
| 失败也登记为"发起过"（06.6 练习 3） | `list_citations` 改为抛异常 | `repeated_no_progress 回合=2 模型=2 工具=1`；结果码依次 `TOOL_FAILED(executed=True)`／`NOT_EXECUTED_NO_PROGRESS(executed=False)`，`broken.calls` 只有那一次失败调用；异常原文与 `RuntimeError` 都不在 `messages` 里，stderr 打类型名 |
| 接纳策略三条分支（本轮新增，06.5） | 模型调用期间取消／时钟 0→40 且上限 30／设 token 上限但最后一条无 usage | 分别得 `cancelled`／`wall_clock_deadline`／`usage_unknown`，三者 `completed=False`、`answer` 保留、`record.notes` 有 `接纳策略拒绝这条最终回答：<原因>`；`Budget(max_model_calls=1, max_steps=1)` 的正常完成仍是 `final_answer`（证明接纳检查没有吞掉"恰好用完次数"） |
| 坏回执与异常同归一类（R4） | `flaky_index` 返回 `{"ok": false}`／返回 `ok_result({1, 2})` | 演示⑥两段回合表**逐字相同**，`工具执行 = 1`、`请求 2 / 回传 2 / 悬空 []`；模型侧只见 `TOOL_FAILED` |
| 反例组数（06.6 表格"15 组"） | 统计 `test_rejected_payloads` 子用例 | **15** |
| **N1 修复前复现**（本轮新增，脚本 `/tmp/n1_before_after.py`） | 把 `check_tool_result` 临时退回第二轮实现（只查 `ok` 布尔 + 可序列化），其余不动，用**原替身**跑 `list_citations → {"ok": True}` | **`TypeError: 'NoneType' object is not subscriptable`** ——与复核描述一致：坏信封被当成功写进消息表，替身规则 2 读 `o["data"]["paper_id"]`（`agent_loop_samples.py:289-290`）时崩在模型入口，绕开受控失败路径 |
| **N1 修复后同一配置** | 真实 `check_tool_result`（成功分支先要求 `data` 键） | `stop=repeated_no_progress`｜首条回执 `TOOL_FAILED`｜`count_of("list_citations") == 1`｜`tool_call_ids()["matched"] == True`｜"成功但缺 `data`"的回执 **0 条**｜stderr 恰 1 行 `工具内部错误类型：ToolContractError` |
| 信封层与数据层是两层（N1 的判据方向） | 直接调 `check_tool_result(ok_result(v))`，`v` 取 `None`／`""`／`[]`／`{}`／普通对象 | 五种**显式空值全部原样放行**（所以 `"data" not in result` 这个键存在性判据没有误伤空值）；`{"ok": True}` 抛 `ToolContractError`。写成 `if not result.get("data")` 会把前四种误判成坏回执 |
| 消息表实际内容（06.3 JSON） | 脚本 dump 演示①的 `result.messages` | 已按原样写入正文；顺带发现并修复"最终回答未回写消息表"（见 §5.4-C1） |
| 草稿链接完整性 | 内联脚本按未来 `content/agent-loop/` 布局解析 21 个相对链接 | 跨章链接（`../tool-calling/*`、`../model-api-structured-output/*`、`../../outline.md`）**全部命中真实文件**；21 条"missing"全部是本章内部 `./xxx.md` 与 `./examples/*.py`（正式目录阶段 B 才建立，符合预期）；2 条 ANCHOR 警告是脚本不识别 `<a id="live-call">` 造成的假阳性（已手工确认该锚点在 `content/tool-calling/request-vs-execution.md:104` 附近存在） |
| 本报告链接完整性（R9.6） | 脚本按 `docs/content-reviews/` 解析每个非 `http(s)` 链接 | **18 处**指向草稿的链接已改为 `../content-drafts/agent-loop/…`，复检**缺失 0** |

### 5.3 已知的外观问题（不影响判定，如实记录）

- 演示⑥与演示⑨写入 stderr 的三行 `工具内部错误类型：…`（`RuntimeError`／`ToolContractError`／`RuntimeError`）在 **stdout+stderr 合并捕获**时会按刷新顺序穿插到整个输出里（stdout 是块缓冲、stderr 无缓冲）。分开重定向后 stderr 恰为这三行。若要消除，需要 `functools.partial(print, flush=True)` 之类改动；本例保留现状，因为"异常原文与不合格回执不进模型上下文"这条脱敏行为本身就是被测对象（`test_tool_exception_does_not_disclose_text`、`ToolResultContractTests`）。**本轮按 N3 把这条事实在正文里统一到"只打类型名"**：实现是 `print(f"工具内部错误类型：{type(exc).__name__}", file=sys.stderr)`（`agent_loop.py:868`），所以 stderr 上只有类型名，异常原文与契约检查自己的说明文字既不写进消息表也不打印。两份独立反例脚本自己触发的坏回执同样只有这一行（首轮 4 行、本轮 1 行）。
- 演示⑧里 `剩余=…token -564` 是负数。这是有意的：`remaining()` 报告的是绝对差值，用来证明"账已经打超、但工具一条没跑"。正文在 06.5 用 `deadline_at` 同类例子解释过（`remaining()` 现在也报绝对 `deadline_at`）。

### 5.4 开发期失败与已修复缺陷（不隐藏）

前两轮运行**是失败的**，第三轮才全绿：

| 轮次 | 结果 | 原因与修复 |
|---|---|---|
| 首轮 | `Ran 93 tests → failures=8, errors=23` | `from unittest import mock` 漏导入；`run()` 未返回替身；两处断言的中文错误片段与实际不符；单轮上限用例期望值算错（实际执行 5→6）；`run_loop(..., token)` 位置参数错位（应为 `cancel=token`）；离线扫描用 `"requests"` 子串误命中 `max_requests` |
| 次轮 | `Ran 70 tests → failures=3` | ①② 两条断言方向写反：`assertFalse(model.replies)`，而 `FixedModel.chat()` 用 `pop(0)` 消费队列，剩余元素恰是"没走到的那一步"的证据 → 改为 `self.assertEqual(model.calls, 1/2, …)`；③ 离线扫描禁用子串表已改为 `("urllib","socket","http","environ","api_key","subprocess")` + AST 导入白名单 |
| 末轮 | `Ran 71 tests → OK` | 新增 `test_transcript_ends_with_the_final_answer`（对应 C1） |

代码侧修掉的真实缺陷（都在正文里被当作讲解点）：

- **C1**：`run_loop()` 的正常完成分支只设置了 `answer`，没把最终 assistant 消息写回 `messages`——读者拿这份消息表继续对话会缺尾。已修复（`agent_loop.py` 正常完成分支追加 `{"role": "assistant", "content": answer}`），并加测试；副作用是演示⑧第二段"本地粗估合计"由 181 变 **233**（最终回答进了消息表），正文引用的就是新值。
- **C2**：取消分支的拒绝消息只进了 `record`，没进 `messages`（悬空请求）→ 已改为必然回传，并删除死代码 `RunRecord.add_message`。
- **C3**：`executed` 集合只在成功后登记 → 改为 `attempted` 在 invoke 之前登记（失败也算发起过）。
- **C4**：重复写请求被拒后不中断回合 → 现在设置 `batch_stopped = "repeated_no_progress"`。
- **C5**：没有 `usage_unknown` 门槛（缺用量会被当 0 记账）→ 在 `check_model_call`／`check_tool_call`／回合末三处补齐，并做成 `fail_on_usage_unknown` 开关。
- **C6**：`remaining()` 里把绝对截止时刻错标成"剩余秒数" → 字段改名 `deadline_at`，正文与 `_brief` 同步。
- **C7**：演示⑦"只够一个回合"同时设了 `max_model_calls=1`，导致停止原因是 `max_model_calls` 而非 `max_steps` → 改配置，让每个边界演示的原因与名称一致。
- **C8**：演示⑩第一版在闭包里新建替身导致 ID 冲突、表格混乱 → 改用 `make_toolkit(midflight_cancel=token)`，让取消真的发生在工具执行期间。

#### 本轮（R1–R9 修订）的开发期失败

顺序是先改机制层、再补测试、最后回改正文，中间**三次运行是红的**，如实记录：

| 阶段 | 结果 | 原因与修复 |
|---|---|---|
| 改完 `LoopResult` 引入 `side_effects` 之后跑全套 | `Ran 71 tests → errors=58`，`TypeError: LoopResult.__init__() got an unexpected keyword argument 'side_effects'` | 先改了 `run_loop()` 的调用点、后改类定义 → 补写 `LoopResult.__init__(…, side_effects=())` 与三个属性后归零 |
| 新增 6 个回归测试类首跑 | `Ran 102 tests → failures=8`，全是 `AssertionError: Lists differ: ['TOOL_FAILED'] != ['TOOL_FAILED', '已完成']` | 断言写错，不是实现错：`codes_of(result)` 收集的是消息表里的结果码，而**最终回答那一回合不产生 tool 消息**。改为只断言这一批的 `["TOOL_FAILED"]`，并在同一用例里另行断言 `completed` |
| 同批用例二跑 | 通过，但有一条断言是 `self.assertIn("call_s" if False else "#c1", …)`，另有一个不带任何测试的空基类 `ReviewRegressionFixtures` | 都是写作残留（前者恒假分支、后者会平白多出 0 个测试的类）。删空基类、把六个类改回直接继承 `unittest.TestCase`，断言改为 `assertIn("#c1", …)` |
| 演示输出核对 | `作用清单 = ({'effect': …, 'status': 'unknown'},)` 与 `说明：` 后的双空格 | 结构化 dict 直接 print 给人看是失败的排版 → `_report()` 改为 `确认成功的作用 / 结果未知的活动 / 一行式清单` 三行；`f"  说明： {…}"` 改掉多余空格。改完后重新抓取全部正文摘录，用脚本逐行比对演示输出（正文 ```text``` 块里除演示⑧那句 `注意：…` 为版面折行外，全部逐字命中） |

另外两条是**改实现时自己踩的**：`max_calls_per_turn` 的严格校验第一版没排除 `bool`（`isinstance(True, int)` 为真），`ClockSemanticsTests` 的参数化用例把它逼了出来，现在 `not isinstance(int) or isinstance(bool) or < 1` 三条件齐全；`check_final_answer()` 第一版顺手调 `check_model_call()`，于是 `Budget(max_model_calls=1, max_steps=1)` 的正常完成被判成 `max_model_calls`——这正是复核 R3 提醒"不要用能否再发请求来判定答案"的那条，现在由 `test_exhausted_model_calls_do_not_reject_a_final_answer` 钉住。

#### 本轮（N1–N3 修订）的开发期失败与自纠

本轮**唯一一次实现改动**（`check_tool_result()` 成功分支）一次跑绿，没有红过：先按 N1 改判据（`"data" not in result`），三条新测试直接通过，106 项与两份反例同时全绿。三条如实记录的过程问题：

| 阶段 | 结果 | 原因与处理 |
|---|---|---|
| 写 06.6 那段契约说明的第一版 | 我把它写成"`ToolContractError` 的说明文字只出现在 `stderr` 的类型名那一行里" | **自相矛盾**：既然打印的是 `type(exc).__name__`，`ToolContractError` 自己的 `str(exc)`（例如"失败结果必须带 error 对象。"）根本不会出现在任何输出里。回读 `agent_loop.py:868` 后改成"`stderr` 只有一行 `工具内部错误类型：ToolContractError`，连契约检查自己的说明文字都不外泄"。这条正是 N3 第③点要求统一的那类措辞，我没有留到下一轮 |
| 用脚本复现"修复前" | 第一版脚本我直接 print 了一个占位字符串冒充"崩溃前最后一条 tool 消息" | 那不是我观察到的东西，删掉。保留的两行是真实观测：修复前 `TypeError: 'NoneType' object is not subscriptable`，修复后 `stop=repeated_no_progress`／首条回执 `TOOL_FAILED`／`count_of==1`／`matched=True`／"成功但缺 `data`"回执 0 条（一次性脚本 `/tmp/n1_before_after.py`：把模块级 `check_tool_result` 临时赋值成第二轮的实现再跑同一配置，草稿文件一字未改，脚本本身不交付） |
| 报告里的代码行号 | N1 使 `agent_loop.py` 由 1018 行增至 **1026** 行，§2 表里 R1–R7 的定位全部失效 | 本轮用 `grep` 逐个重取当前行号并回改（`bind_clock` 274、`deadline_at` 283、`check_final_answer` 322、`normalize_assistant_turn` 521、`Toolkit.invoke` 605、`EFFECT_*` 634-635、`_effect_label` 638、`run_loop` 642、`max_calls_per_turn` 校验 662、异常记账 694、`if not calls:` 715、`replayable` 837、`attempted.add` 859、作用登记 863、`executed` 赋值 809/818/828/853/879、stderr 打印 868）。顺带发现上一轮 §2 R3 行的 `:717` 本身就偏了 2 行，一并改正——**文档给行号就得对行号负责**，本轮这处属于我自己在上一轮留下的错 |
| §1 的文件哈希 | 先按"最后一次全绿运行"重算了十个文件的哈希，之后又给 06.6 补了一段（N1 的信封／数据两层后果），表里的 `loop-failures.md` 哈希当场作废（`04cef27159d2` → `a9d6ccc1ca3f`，行数仍 168） | 重跑四条验收命令（全绿，见 §5.1 末段）后对十个文件连同两份复核产物一起重算，其余九个哈希与 §1 一致、四个复核产物前 16 位与 §5.1 一致。**凡是"哈希在最后一次运行之后重算"这类承诺，改一个字就得重算**——否则报告里那行等于没写 |

### 5.5 仍未解决的问题

1. **`chat()` 抛出的异常仍由调用方处理**，本轮只补了 R6（异常传播前先记一次调用、用量记为 `missing`），没有新增 `interface_error` 停止原因：接口层故障意味着"这一回合无法判定"，把它塞进 `STOP_REASONS` 会混淆"循环停了"与"循环外的事炸了"。06.3"适用边界"与 06.6 表末行都按这个口径写明。若 Codex 认为需要统一成返回值，需要同时改 `STOP_REASONS`、06.5 表与 05.4 的归层说法。
2. **无进展判定只看"完全相同的请求"**，不判断语义等价（`paper-007` 换大小写就是两个键），也不看中间是否插入过写操作——所以"写后复读确认"会被拒。本轮按 R9.2 把这条保守性写进 06.6 正文与练习 4 的参考要点（并说明为什么本例接受这个代价），**没有**实现通用进展检测器。
3. **`max_messages=200` 只是防膨胀**，不是上下文管理；超限时返回的是 `protocol_error`，语义上更接近"保护性中止"。命名可能让人误解为上下文策略，若复核认为不妥可新增独立原因。
4. **token 上限仍是软上限**：单次模型调用可以把账打超（演示⑧的 `token -564`），接纳策略刻意不追认这种超量为失败（06.5 已写原因与代价）。硬上限需要预估与预留，不在本章。
5. **未做学习者试读**，也没有第二遍朗读校对；六节篇幅不均（06.3 最长 331 行，06.1 最短 112 行），是否需要在 06.1 补一段"完整轨迹阅读法"由复核定夺。
6. **示例与真实模型接口没有对拍**：06.4 引用的是文档原文，示例字段形状沿用第 05 章约定，因此"某家今天的响应里 `usage` 到底有哪些键"在本章属于未验证项。
7. **回执契约只到信封层**（N1 之后仍然如此）：`check_tool_result()` 判"是不是对象、`ok` 是不是布尔、成功有没有 `data` 键、失败有没有登记的错误码、内容能不能安全编码"，**不判** `data` 里该有哪些字段、字段是什么类型。本轮实跑过这条界线：把 `list_citations` 换成返回 `ok_result({"paper_id": …, "citations": "paper-002"})`（`citations` 本该是列表），信封检查**放行**（首条回执原样进消息表），替身不崩，但整条轨迹走偏——`stop=max_model_calls`、`list_citations` 执行 1 次、`tool_call_ids()["matched"]` 仍为 `True`。也就是说形状错误在这里表现为**预算耗尽而不是崩溃**，结构自检看不出问题。把它补成"每个工具一份输出 Schema"是两层里的第二层，本章刻意不做（06.6 已写明这条界线）；若复核定为必做，影响的文件是 `build_specs()`（输出声明）、`check_tool_result()`（按声明校验）与 06.4 的"声明用于约束生成，校验用于保护执行"那一行。

## 6. 能力边界：哪些被证明、哪些只是模拟

**离线代码真实证明的**（有 106 项测试、有演示输出）：回合判定三分支；整批 ID 缺失/重复时**一条都不执行**；被预算挡下的请求既不消耗额度也不产生 `toolkit.calls`；零预算／刚好用完／超出三档边界的计数；单轮超限请求"拒绝但仍回传"，`tool_call_ids()` 恒为 `matched=True / missing=[]`；`UNKNOWN_TOOL`／`INVALID_ARGUMENTS` 永不触达 handler；工具异常文本与不合格回执都不进消息表（同一句 `TOOL_FAILED`，`stderr` 只有类型名）；**回执信封的四项检查**——非对象／`ok` 非布尔／失败缺 `error`／**成功缺 `data`** 都归入同一句 `TOOL_FAILED`，而 `data` 为 `null`、空串、空列表、空对象时**不**算坏回执；重复读/写各自的错误码、**重复额度不放行写**、失败过的请求也算发起过；`None` 与 `[]` 两种"没有请求"归一后仍要求非空白文本；最后一条响应的接纳策略（取消／截止／缺用量三种情况 `completed=False` 且文本保留，恰好用完次数的合法完成仍算完成）；写作用有 `confirmed`／`unknown` 两种状态且异常不抹掉清单；`wall_clock_seconds` 是时长、起点在循环入口绑定（带已走过 100 秒的时钟进来，截止是 130 秒）；`max_calls_per_turn` 非法值在任何工作之前报错；token 三种来源分开统计且估算不参与记账；模型调用抛异常仍记一次尝试（**记的是尝试与用量缺失，不是"已经产生费用"**）；慢写工具的副作用在停止后依然存在（`pending_side_effects` + 复核表实际内容）。

**明确属于模拟、不可当结论的**：

- **模型行为全部是替身**。`CitationWalkModel` 的 6 条规则写在文件 docstring 里，只读取已回传的观察。它证明"观察能改变路径"（演示①/②对照），**不证明**真实模型会选对工具、参数正确率、也不会证明模型会尊重预算。正文四处重复了这条边界。
- **`usage` 数字是合成的**（`_usage()` 按字符长度造数），只用于演示记账与"事前挡不住事后花费"的机制，不是任何厂商的计费口径。
- **时钟是 `ManualClock`，测试与演示里没有任何 `sleep`**；"慢工具"用 `clock.advance(40.0)` 表示。因此"截止时刻恰好卡在哪一次调用"是确定的，但真实 `time.monotonic()` 下的抖动未被测试。
- **写操作只进 `make_toolkit()` 内部的隔离字典**，每个演示新建实例；没有文件、网络、数据库、子进程，也没有真实用户数据。
- **取消与截止不提供抢占**：标准库明文（线程不可强杀、`Future.cancel()` 对运行中任务返回 `False`、socket 超时按单次操作计）已在 06.5 逐句引用，本例实现与之一致——**只承诺不再开始新工作，不承诺打断已开始的工作，更不承诺撤销已完成的作用**。
- **10 段演示是开发样本，不是独立评测集**：`DemoScenarioTests` 断言的是"这些演示按文档所述停下"，属于自检性质。
- 未运行 `pnpm`、未启动预览、未做浏览器验证；`__pycache__` 产物已清理（§1）。

## 7. 候选面试考点（供 Codex 配置，未改产品题库）

| 候选考点 | 期望回答要点 | 正文位置 |
|---|---|---|
| "模型输出工具名就算执行了吗？" | 请求/执行分离；执行在应用进程；`content` 里的说明不是证据 | [06.1 本章把 ReAct 拆成三件事](../content-drafts/agent-loop/react-motivation.md)、[06.4 分工在官方文档里就写明了](../content-drafts/agent-loop/modern-tool-calling-diff.md)、[06.3 执行记录](../content-drafts/agent-loop/code-loop.md) |
| "ReAct 相比纯推理解决了什么、代价是什么？" | 压住幻觉类错误，但推理错误占比升到 47%，且新增"从重复步骤恢复不出来" | [06.1 论文证据支持到哪里](../content-drafts/agent-loop/react-motivation.md) |
| "循环一共有哪几种停止原因？哪一种算完成？" | 11 种、只有 `final_answer` 算完成；`model_output_invalid` 也要记账 | [06.5 11 种停止原因](../content-drafts/agent-loop/termination-and-budget.md) |
| "预算检查应该放在调用之前还是之后？为什么记账在之后？" | 检查在前（挡住的请求不消耗）；记账在后（发生过的花费不能抹掉）→ 推论：token 预算最多打超一格 | [06.5 预算单位与检查时机](../content-drafts/agent-loop/termination-and-budget.md)、[token 预算一节](../content-drafts/agent-loop/termination-and-budget.md) |
| "设了 30 秒超时为什么 40 秒才返回，而且数据库里还多了一条记录？" | 停止是协作式的：只挡下一个检查点；已产生的作用不被标志撤销，要显式上报并补偿 | [06.5 超时与取消](../content-drafts/agent-loop/termination-and-budget.md)、[演示⑨](../content-drafts/agent-loop/termination-and-budget.md) |
| "没有 usage 字段时 token 预算怎么处理？" | 不能按 0 记账；要么停（`usage_unknown`），要么显式降级为估算并留痕 | [06.5 token 三种来源](../content-drafts/agent-loop/termination-and-budget.md) |
| "模型重复发同一个查询，你怎么办？" | 按 `(名称, 规范化参数)` 判停，失败也算发起过；写操作用不同错误码且**任何重复额度都不放行**；放松要买额度、只放松读工具并留痕 | [06.6 "无进展"的准确定义](../content-drafts/agent-loop/loop-failures.md)、[允许一次重复](../content-drafts/agent-loop/loop-failures.md) |
| "工具没抛异常，但返回 `{"ok": false}`／返回一个带集合的对象／返回 `{"ok": true}` 却没有 `data`，你的循环会怎样？" | 三者同一归宿：契约检查与序列化在 `invoke()` 同一道边界内完成，不合格 → 该请求的 `TOOL_FAILED`，仍记一次执行、仍有对应结果。`stderr` 只有异常**类型名**（`type(exc).__name__`），异常原文与检查自己的说明文字都不出现。放任半成品：要么同批后续请求一起没结果，要么它被当成成功喂给下一步、在消费处崩成 `TypeError` | [06.6 六类失败](../content-drafts/agent-loop/loop-failures.md)、[06.3 阶段 ⑦](../content-drafts/agent-loop/code-loop.md) |
| "回执里有 `ok` 就够了吗？契约该查到哪一层？" | 两层：**信封层**（是不是对象、`ok` 是不是布尔、成功有没有 `data` 键、失败有没有登记的错误码、能否安全编码）本章实现；**数据层**（`data` 里该有什么字段、类型对不对）本章不做。判据是键存在性而不是真值，否则显式空值会被误判。实跑证据：把 `citations` 换成字符串，信封放行、不崩，但轨迹走偏成 `max_model_calls` 而 `matched` 仍为 `True`——形状错误的表现是**烧光预算**，要靠输出 Schema 与评测 | [06.6 无进展定义第 1 点后的契约段](../content-drafts/agent-loop/loop-failures.md)、[06.4 声明与校验的分工](../content-drafts/agent-loop/modern-tool-calling-diff.md) |
| "用户按了停止，模型正好把答案返回来，这算完成吗？" | 不算。停止原因与完成判定分开：接纳策略先查取消、再查截止与缺用量，`completed=False` 但文本保留供检查；不能用"还能不能再发一次请求"的检查来判这条回答 | [06.5 最后一条响应的接纳策略](../content-drafts/agent-loop/termination-and-budget.md) |
| "设了 `wall_clock_seconds=30`，为什么带一个已经走了 100 秒的时钟进来不是立刻超时？" | 那是**时长**，起点在循环入口绑定，截止是 130 秒；把它当绝对时刻的实现会在续跑场景里莫名秒停。`remaining()` 报的是绝对 `deadline_at` | [06.5 预算单位与检查时机](../content-drafts/agent-loop/termination-and-budget.md) |
| "一轮返回 5 个请求，其中 2 个 ID 相同，你执行几个？" | 整批不执行、`protocol_error`；理由是无法可靠对应就先别产生作用 | [06.3 骨架与五处顺序](../content-drafts/agent-loop/code-loop.md)、[06.6 表末行](../content-drafts/agent-loop/loop-failures.md) |
| "工具抛异常，模型应该看到什么？" | `TOOL_FAILED` + 固定措辞；异常原文既不进消息表也不打印，`stderr` 只有类型名；区分业务失败/协议失败/接口失败。模型入口自己抛异常时记一次**调用尝试**、用量记 `missing`——本章不声称知道是否产生了费用 | [06.6 最小可核验的运行记录](../content-drafts/agent-loop/loop-failures.md)、[06.4 四个缺口](../content-drafts/agent-loop/modern-tool-calling-diff.md) |
| "结构化调用能保证参数正确／任务完成吗？" | 三条不担保（正确性/授权/完成），并各举实证 | [06.4 结构化了仍不担保的三件事](../content-drafts/agent-loop/modern-tool-calling-diff.md) |
| "文本轨迹换成结构化工具调用，解决了哪三个硬问题？" | 批量、ID 对应、来源边界（`role`）——顺带指出仍不解决注入与授权 | [06.2 纯文本解析会在哪里断裂](../content-drafts/agent-loop/text-prompt-trajectory.md) |
| "你要不要给循环加自动重试／反思？" | 本章拒绝：重试需要幂等键＋瞬时性判断＋重试预算（27）；反思是任务级能力（08），且自身也要终止条件 | [06.6 何时纠正/停/交还](../content-drafts/agent-loop/loop-failures.md) |

## 8. 遗留跨章文案问题（只记录，未修改）

1. **章名不一致**：`docs/unlock-rules.md:32` 写 "06 ReAct 与代码循环"，`outline.md:114` 写 "06 · 用代码构建 Agent 循环（含 ReAct）"。本章正文与草稿目录一律采用大纲名。**建议在阶段 B 前置统一 unlock-rules 的标签。**
2. **第 05 章 README 的出版状态说明已过时**：`content/tool-calling/README.md:21` 仍写"02 已有第一版正文，03／04 暂未完成正文"，与 STATUS 记录的 01–05 已出版不一致。本章 README 因此**没有引用那句话**，自行说明"硬前置只有 01＋05，04 已出版"。
3. **"取消"的归属口径需要一句话澄清**：`content/tool-calling/validation-and-results.md` 末段写"真正的异步、并发、限流和取消交给第 27 章"，而 `outline.md:124` 把"超时与取消"列进 06.5，本章也在 06.5 实现了**循环级协作式取消**。两者不矛盾（05 说的是并发调度），但字面上会让读者以为本章不该讲取消。本章的处理：06.5 明写"任务级取消与并发归 27"，不重讲。**建议阶段 B 把 05 那句改为"并发、限流与任务级取消归 27；循环级取消见 06.5"。**
4. **STATUS 待更新**：`STATUS.md:115` 仍是"06 … 阶段 A 任务已准备，尚未发送"；本次已执行完阶段 A，但按任务约束未改 STATUS，交由 Codex 处理。
5. **第 05 章承诺已被本章兑现，无需回改**：`tool_calling.py:156` 的注释"本章只执行一批工具请求；后续章节再实现通用循环"与 `request-vs-execution.md:57`"需要第 06 章的循环机制"，正对应本章 06.3 的循环与 06.6 的批内策略；`unknown-tool-and-failure.md:48`"须进入第 06／27 章的循环预算、重试与恢复设计"中，本章覆盖的是**预算与无进展**，重试体系仍归 27（06.6 已明写不自动重试的理由）。
6. **本章示例刻意无 live 模式**：与 05 的 `--live` 不同，本章三个文件不含任何请求代码，README 把真实联调指回 `05.2#live-call`。若产品希望"第 06 章也能一键真跑"，那是新增能力，建议另开任务而不是在本章塞进网络代码。

---

**停止点：N1–N3 修订完成，交回 Codex 复核。** 未自评通过，未同步正式教材（`content/agent-loop/` 未建立、`pnpm content` 未运行、网页与考核未接入），未提交、未推送、未部署，未继续第 07 章。

本轮改动 7 个草稿文件 + 本报告（§1 表列出未改动的 3 个），行数与哈希在最后一次全绿运行（§5.1：106／15／3 三项、演示 diff 为空）之后复算，复核时可直接复跑比对——四份复核产物均未改动，其哈希也列在 §5.1 表末。
