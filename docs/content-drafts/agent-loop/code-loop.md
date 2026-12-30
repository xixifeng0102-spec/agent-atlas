# 06.3 · 从文本轨迹到代码循环

本节是本章核心：把 06.2 那条文本轨迹换成一段能跑、能测、能停的 Python 代码，并给出**一次真实运行的完整输入、执行记录和输出**。

类比是**机场值机柜台的值班规则**。柜员不是"想到什么办什么"，而是每办一步前都要过一遍固定检查：这个航班今天还开放吗（预算）？行李超重吗（参数校验）？这一批申请单是不是同一张票号（ID 对应）？广播说柜台关闭了吗（取消）？关键不在"柜员很聪明"，而在**检查点被写进了流程**——每一处都规定了"没通过时这条申请单怎么去、怎么办"。循环的可靠性全部来自这些检查点，而不是来自模型。

## 一个回合的七个阶段

[agent_loop.py](./examples/agent_loop.py) 里的 `run_loop()` 每次迭代就是一个**回合（step）**：一次模型调用，加上这一回合里所有工具请求的处理。

```mermaid
sequenceDiagram
    participant L as 循环 run_loop
    participant C as 取消令牌/预算
    participant M as 模型入口 chat()
    participant T as Toolkit（真实执行）
    L->>C: ① 检查点 1：本回合能不能开始
    L->>M: ② 发送消息表 + 工具声明
    M-->>L: ③ 返回：文本 / 工具请求 / 两者都有
    L->>L: ④ 判定分支 + 记账（次数与用量）
    L->>L: ⑤ 整批结构检查（ID 缺失/重复→整批停）
    L->>C: ⑥ 检查点 2：每条请求之前（取消、预算、单轮上限、重复）
    L->>T: ⑦ 通过检查才真正执行
    T-->>L: 结果或错误 → 写成 tool 消息
    L->>L: ⑧ 回合末尾：无进展？用量缺失？消息表超限？
```

| 阶段 | 由谁决定 | 不通过时的处理 |
|---|---|---|
| ① 回合能否开始 | 预算 + 取消令牌 + 时钟 | 停止，`stop_reason` 记原因；本轮不请求模型 |
| ② 发送什么 | 只有消息表和工具声明 | — |
| ③④ 这一回合算什么 | 模型返回的结构（有没有 `tool_calls`） | 既无文本又无请求 → `model_output_invalid` |
| ⑤ 整批能否对应 | 请求 ID 的唯一性 | `protocol_error`，**一条都不执行** |
| ⑥ 单条能否执行 | 取消 / 预算 / 单轮上限 / 重复检测 | 拒绝执行，但**仍回传一条结果消息**；被拒的请求不登记进 `attempted` |
| ⑦ 执行与结果 | 工具函数自己 ＋ `check_tool_result()` 契约 | 业务失败写错误码；内部异常**与坏回执**同样转成 `TOOL_FAILED`（不带堆栈，不进模型上下文） |
| ⑧ 是否继续 | 回合末尾的三条检查 | 停止并把原因写进运行记录 |

## 骨架：与实现同序的代码

下面是 `run_loop()` 的骨架。判断顺序、分支与**全部计数**与实现一致；省略的执行逻辑只有一类——运行记录写入（`record.add_step(...)` 与 `record.note(...)`，实现里每个分支都有；骨架只保留最终回答分支的 `note`，因为那行决定读者能不能看见"这条文本被拒绝接纳"的原因）。`...` 处是提示文字与说明性措辞。完整版见 [`run_loop()`](./examples/agent_loop.py)：

```python
# 进入循环之前：配置校验 + 时长起点绑定（06.5）
per_turn = LOOP_LIMITS["max_calls_per_turn"] if max_calls_per_turn is None else max_calls_per_turn
if not isinstance(per_turn, int) or isinstance(per_turn, bool) or per_turn < 1:
    raise ValueError(f"max_calls_per_turn 须为不小于 1 的整数，收到 {per_turn!r}。")
budget.bind_clock(clock)          # wall_clock_seconds 是**时长**，起点在这里钉死

while True:
    # ① 检查点 1：请求模型之前
    try:
        cancel.checkpoint(f"回合 {budget.steps + 1} 的模型调用之前")
    except Cancelled as exc:
        stopped, detail = "cancelled", str(exc); break
    reason = budget.check_model_call(clock)          # 次数 / 步数 / 截止 / token / 用量缺失
    if reason:
        stopped, detail = reason, f"预算检查在模型调用之前拒绝：{reason}"; break

    # ②③ 请求模型并取回这一回合。接口自己抛异常时（超时、5xx），这次尝试已经发生：
    #    先按"用量缺失"记上一次调用，再让异常继续向上传播（06.3 的边界，不许静默吞掉）。
    try:
        turn = chat(copy.deepcopy(messages), tool_definitions(toolkit.tool_specs()))
    except Exception:
        budget.charge_model_call(None, source=USAGE_MISSING)
        raise
    # ④ 调用已经发生：次数与用量先记账，无论返回是否可用
    budget.charge_model_call(turn.get("usage"), source=...)
    normalized = normalize_assistant_turn(turn)      # 结构不合法 → ModelOutputError

    calls = normalized["tool_calls"]
    if not calls:                                     # 最终回答分支：还要过一道接纳检查
        answer = normalized["content"]
        if cancel.cancelled():                        # 取消发生在模型调用期间
            stopped = "cancelled"
            detail = f"模型调用期间收到取消（原因 {cancel.reason}）：文本保留供检查，但不算正常完成"
        else:
            stopped = budget.check_final_answer(clock)  # 只看截止与用量，不看"还能不能再调"
            detail = {...}.get(stopped)               # 两种拒绝接纳各自的说明文字
        if stopped is None:                           # 注意：这里给 stopped 赋值，
            stopped, detail = ("final_answer", "模型给出文本回答且没有新的工具请求")
        else:                                         # 没赋值就会留下 stopped=None
            record.note(f"接纳策略拒绝这条最终回答：{stopped}")
        messages.append({"role": "assistant", "content": answer})   # 文本无论如何都入表
        budget.charge_step()                          # 最终回合也计一步（06.5 的回合数）
        break                                         # 被拒绝接纳时 completed=False

    check_call_batch(calls)                           # ⑤ ID 缺失/重复 → ProtocolError
    messages.append({"role": "assistant",
                     "content": normalized["content"], "tool_calls": calls})

    batch_stopped = None
    for position, call in enumerate(calls):           # ⑥ 逐条走检查点
        if batch_stopped is not None:                 # 批内已停：后面的请求只回传结果
            reason = batch_stopped
        elif len(calls) > per_turn and position >= per_turn:
            reason = "max_tool_calls"                 # 超出单轮上限
        else:
            reason = None
            try:
                cancel.checkpoint(f"工具 {name} 执行之前")   # 取消 → reason = "cancelled"
            except Cancelled:                         #      并且 batch_stopped = reason
                ...
            else:
                reason = budget.check_tool_call(clock)   # 次数/步数/截止/token/用量缺失
        if reason:
            messages.append(_tool_message(call["id"], error_result(
                _REFUSAL_CODES.get(reason, "BUDGET_EXCEEDED"),
                f"未执行（{reason}）：本条请求没有产生任何工具效果。")))
            continue                                  # 注意：被拒的请求**没有**登记进 attempted
        spec = specs.get(call["function"]["name"])
        if spec is None:                              # 名称不在允许表
            messages.append(_tool_message(call["id"], error_result("UNKNOWN_TOOL", ...))); continue
        try:
            args = validate_arguments(spec, call["function"]["arguments"])
        except ValueError as exc:                     # 参数不合规，未执行
            messages.append(_tool_message(call["id"], error_result("INVALID_ARGUMENTS", str(exc)))); continue
        key = canonical_call_key(call["function"]["name"], args)
        if key in attempted:                          # 同一请求已经发起过
            replayable = (spec["read_only"] and budget.max_repeated_calls
                          and budget.repeated_calls < budget.max_repeated_calls)
            if replayable:                            # 额度只放松**读**请求
                budget.note_repeated_call()
            else:
                ...  # 读→NOT_EXECUTED_NO_PROGRESS / 写→NOT_EXECUTED_DUPLICATE_WRITE
                batch_stopped = "repeated_no_progress"; continue
        attempted.add(key)
        if spec["side_effects"]:                      # 写操作：发起之前先记"结果未知"
            effects.append({"effect": ..., "status": EFFECT_UNKNOWN})
        try:                                          # ⑦ 到这一步才真的执行
            result = toolkit.invoke(call["function"]["name"], args)
            # invoke 内部：执行 → check_tool_result()（ok 布尔 + 成功须有 data + 能否安全编码）
        except Exception as exc:                      # 函数异常与坏回执归同一类
            print(f"工具内部错误类型：{type(exc).__name__}", file=sys.stderr)
            result = error_result("TOOL_FAILED", "工具执行失败，未取得有效结果。")
        budget.charge_tool_call()                     # 执行过就记一次，哪怕结果是失败
        if result.get("ok") and spec["side_effects"]:
            ...        # 拿到 ok 回执，才把那条作用改成"已确认"
        messages.append(_tool_message(call["id"], result))

    budget.charge_step()
    # ⑧ 回合末尾，三道追问按顺序：批内是否已停 → 用量缺失（严格策略）→ 消息表长度
    if batch_stopped:
        stopped, detail = batch_stopped, detail or f"回合内停止：{batch_stopped}"; break
    if budget.usage_unknown and budget.fail_on_usage_unknown:
        stopped, detail = "usage_unknown", "..."; break     # 不按 0 记账，示例选择停止
    if len(messages) > LOOP_LIMITS["max_messages"]:
        stopped, detail = "protocol_error", "..."; break    # 避免消息表无界增长
```

五处顺序是刻意安排的，改了就失去保证：

* **检查在 ①，记账在 ④**：调用一旦发出就要记次数，哪怕返回不可用——否则预算会被"失败的调用"绕过。`chat()` 自己抛异常时同样先记账再向上传播（06.5 末尾的边界）。
* **⑤ 在 ⑦ 之前**：整批结构没检查完，一条都不执行。第 05.3 节"先检查整批再执行"的原则在这里变成硬要求：两个请求共用一个 ID 时，我们已经在执行第一条之后才发现无法对应，那条结果就成了撤不掉的既成事实。
* **`attempted.add(key)` 在执行之前**：失败的请求也算"发过"。否则模型可以无限重复一个必然失败的调用，而每次都被判为"新信息"（06.6 详述）。反过来，**⑥ 处被拒的请求不登记**——它从未发起过，所以下一回合重新提出时不算重复。
* **契约检查在 `toolkit.invoke()` 之内**：执行、结构校验（`ok` 是布尔、成功必须有 `data` 字段、失败必须有登记过的错误码）、能否安全编码这三件事在同一道边界里过一遍。契约不合格的返回**不许**半路进消息表，而是与函数异常归为一类转成 `TOOL_FAILED`；这一次既然真的执行过，记账照记一次（06.6）。
* **最终回答走 `check_final_answer()`，不走 `check_model_call()`**：后者问的是"还能不能再发一次"，用它判完成会把"恰好用完次数的合法完成"误判成预算耗尽。前者的两条追问见 06.5 的接纳策略。

## 完整输入

一次运行的输入只有三样，全部在代码里可读。

**消息表起点**（`make_toolkit()` 里的 `initial_messages`）：

```python
{"role": "system", "content": "按工具结果回答，错误不能说成成功；只使用观察到的记录，"
                              "不编造编号或状态。全部数据为虚构教学记录。"},
{"role": "user", "content": "paper-001 引用了哪些论文？其中哪些现在处于“整理中”？"
                            "请列出编号与状态。"},
```

**工具声明**由 `build_tool_spec()` 生成，且**声明与校验读同一份字段规则**——`tool_definitions()` 把规则里的 `type`／`pattern` 交给模型侧，`validate_arguments()` 拿同一份规则（含只有执行端关心的 `max_length`）做检查。声明四个工具，`get_paper_record`、`list_citations` 只读，`mark_reviewed` 标记为写操作，`flaky_index` 用于演示异常。

**模型入口** `chat(messages, tools)` 是唯一可替换的位置。离线演示传进来的是 `CitationWalkModel`（规则写在文件里，见 [agent_loop_samples.py](./examples/agent_loop_samples.py)），真实项目里换成一个把消息表转成 HTTP 请求的适配函数即可——本章示例**不含任何网络代码**。

## 完整执行记录与输出

下面是 `python3 content/agent-loop/examples/agent_loop_samples.py` 演示①的**原样输出**（未经美化）：

```text
① 正常完成：两次模型调用之外的多步循环，单轮两个请求
停止原因 = final_answer | 完成 = True
说明：模型给出文本回答且没有新的工具请求
模型调用 3 次 | 工具执行 3 次 | 回合 3
token 记账来源分布 = {'provider': 1898, 'estimated': 0, 'missing': 0}
请求/结果对应：请求 3 条，回传 3 条，逐一对应 = True，悬空 = []
回合 1 | 决策=tool_calls | 时钟=0.0s | 剩余=回合 5/模型 5/工具 7
    1. call_s1_1 list_citations{"paper_id": "paper-001"} → ok
回合 2 | 决策=tool_calls | 时钟=0.0s | 剩余=回合 4/模型 4/工具 5
    1. call_s2_1 get_paper_record{"paper_id": "paper-002"} → ok
    2. call_s2_2 get_paper_record{"paper_id": "paper-007"} → NOT_FOUND
回合 3 | 决策=final_answer | 时钟=0.0s | 剩余=回合 4/模型 3/工具 5 | 停止=final_answer
  记录：回合 1 可见文本（说明，不是执行证据）：先查它引用了哪些编号。
  记录：回合 2 可见文本（说明，不是执行证据）：这些引用还没查到：paper-002、paper-007
最终回答：
[离线替身回答，仅依据上面的工具结果]
paper-001 的引用：paper-002、paper-007
paper-002：整理中
paper-007：未取得记录（NOT_FOUND）
处于“整理中”的编号：paper-002
```

注意最后一行：**答案里没有任何一个编号是没查过的**，`paper-007` 被明确说成"未取得记录"，而不是被略过或编个状态。这条证据属于哪一层要说准：`run_loop()` **不**校验答案内容与观察是否一致，它只管请求、执行、回传与停止。这个性质来自两处——`CitationWalkModel` 的作答规则只抄已经回传的观察（规则写在文件里），测试 `test_answer_only_mentions_observed_ids` 再把答案里出现的编号与 `role: "tool"` 消息里出现的编号做集合比较，多一个就失败。换成真实模型，"答案只提查过的东西"就变成一项需要评测的能力，而不是循环自带的保证（见 06.4 的分工表与第 30 章）。

## 消息表逐条增长

循环交给模型的"状态"就是消息表本身。演示①跑到结束，消息表（去掉 `system`）实际长这样：

```jsonc
[
 {"role": "user", "content": "paper-001 引用了哪些论文？…"},
 {"role": "assistant", "content": "先查它引用了哪些编号。",
  "tool_calls": [{"id": "call_s1_1", "type": "function", "function":
     {"name": "list_citations", "arguments": "{\"paper_id\": \"paper-001\"}"}}]},
 {"role": "tool", "tool_call_id": "call_s1_1",
  "content": "{\"ok\": true, \"data\": {\"paper_id\": \"paper-001\", \"citations\": [\"paper-002\", \"paper-007\"]}}"},
 {"role": "assistant", "content": "这些引用还没查到：paper-002、paper-007",
  "tool_calls": [ {"id": "call_s2_1", … "get_paper_record" "paper-002" …},
                  {"id": "call_s2_2", … "get_paper_record" "paper-007" …} ]},
 {"role": "tool", "tool_call_id": "call_s2_1",
  "content": "{\"ok\": true, \"data\": {\"paper_id\": \"paper-002\", \"title\": \"教学记录：上下文管理实验\", \"status\": \"整理中\"}}"},
 {"role": "tool", "tool_call_id": "call_s2_2",
  "content": "{\"ok\": false, \"error\": {\"code\": \"NOT_FOUND\", \"message\": \"样例库中没有该编号的记录。\"}}"},
 {"role": "assistant", "content": "[离线替身回答，仅依据上面的工具结果]\npaper-001 的引用：paper-002、paper-007…"}
]
```

（第 4 条 assistant 消息里的两个请求为省版面折叠；实际字段完整。）三条 `role: "assistant"` 里的 `content` 与 `tool_calls` 形状是**本章示例按第 05 章沿用的约定，不是任何厂商的实测响应**；`usage` 数字是替身造的合成值（06.5 讨论三种用量来源）。

关键读法：请求消息**先原样入表再追加结果**，结果用 `tool_call_id` 指回请求。文本轨迹里靠位置对齐（`Action 3` ↔ `Observation 3`），这里靠 ID 对齐——于是同一回合两个同名请求也不会混。`LoopResult.tool_call_ids()` 就是这个对应关系的自检：

```python
{"requested": 3, "returned": 3, "matched": True, "missing": []}
```

**循环无论因为什么停，`missing` 都必须是空**：一个请求一旦被写进消息表，就必须有一条结果消息跟着它。悬空的请求消息会让下一次模型请求在协议层就不合法（05.3 的对应关系），所以本例把"拒绝"也做成结果，而不是悄悄丢掉一条请求。

## 观察真的改变了下一步吗

只演示一条成功轨迹，等于什么都没证明——它可能只是被写死的剧本。对照实验只改**数据**，不改规则：把 `paper-001` 的 `citations` 改成空列表，再跑同一段循环。

```text
② 观察决定下一步：换成没有引用的根记录，轨迹更短
停止原因 = final_answer | 完成 = True
模型调用 2 次 | 工具执行 1 次 | 回合 2
    1. call_s1_1 list_citations{"paper_id": "paper-001"} → ok
回合 2 | 决策=final_answer …
最终回答：
paper-001 的引用：（没有引用）
处于“整理中”的编号：无
对照①：同一套规则，因为引用列表为空，不再发出 get_paper_record 请求。
```

`get_paper_record` 一次都没被调用（`toolkit.calls` 只有一条）。替身之所以少走一步，是因为它读取的是**回传的观察**，不是预先排好的队列。测试 `test_observation_changes_the_path` 断言的正是这个：换数据 → 换工具调用次数。

还有一类分支同样来自观察：如果根记录本身查不到（`list_citations` 返回 `NOT_FOUND`），替身不再往下猜，而是回一句"需要你确认编号"——它没有把缺证据的推测写成完成。

## 一轮多个请求，以及超过上限时

单轮多个请求是第 05.3 节已经建立的形状，本例支持，但加了**单轮上限** `LOOP_LIMITS["max_calls_per_turn"] = 4`（演示⑦把它压到 2 以便看清）。超出上限的请求不执行，但每条都有对应结果消息：

```text
[单轮上限 2 条] 停止原因=final_answer | 工具执行=6 次（其余被拒绝但有对应结果消息）
回合 2 | 决策=tool_calls | 时钟=0.0s | 剩余=回合 6/模型 4/工具 17
    1. call_s2_1 get_paper_record{"paper_id": "paper-002"} → ok
    2. call_s2_2 get_paper_record{"paper_id": "paper-003"} → ok
    3. call_s2_3 get_paper_record{"paper_id": "paper-004"} → BUDGET_EXCEEDED（拒绝：超出单轮上限）
    4. call_s2_4 get_paper_record{"paper_id": "paper-005"} → BUDGET_EXCEEDED（拒绝：超出单轮上限）
    5. call_s2_5 get_paper_record{"paper_id": "paper-006"} → BUDGET_EXCEEDED（拒绝：超出单轮上限）
回合 3 | 决策=tool_calls | 时钟=0.0s | 剩余=回合 5/模型 3/工具 15
    1. call_s3_1 get_paper_record{"paper_id": "paper-004"} → ok
    2. call_s3_2 get_paper_record{"paper_id": "paper-005"} → ok
    3. call_s3_3 get_paper_record{"paper_id": "paper-006"} → BUDGET_EXCEEDED（拒绝：超出单轮上限）
回合 4 | 决策=tool_calls …
    1. call_s4_1 get_paper_record{"paper_id": "paper-006"} → ok
  请求 10 / 回传 10 / 悬空 []
```

读这份记录要抓两件事：被拒的 `paper-004/005/006` 在下一回合被**重新提出并执行了**——不是因为"参数不同"，而是因为它们在上一回合**从未被真正发起**：拒绝发生在 `attempted.add(key)` 之前，所以压根没进过已发起清单（这条区别在 06.6 很重要）。最终六个编号都拿到了结果；同时"请求 10 / 回传 10 / 悬空 []"证明四条拒绝没有一条变成孤儿消息。这就是"明确拒绝并回传"和"静默丢弃"的区别——后者看起来也能跑完，但下一次模型请求会因为缺结果而在协议层失败，或者更糟：模型以为那三条查无结果。

## 状态存在哪里

| 载体 | 内容 | 模型看得见吗 |
|---|---|---|
| `messages` | 对话与工具结果 | **看得到**：每次请求都传全量副本 |
| `Budget` 计数 | 已用次数、token、剩余 | 看不到 |
| `RunRecord` | 回合表、拒绝原因、可见文本摘录 | 看不到 |
| `attempted` 集合 | 已发起过的 `(工具, 参数)` 键 | 看不到 |
| `effects` 清单 | 每次写操作的发起与状态（已确认／结果未知） | 看不到 |
| `toolkit.calls` | 实际执行的调用 | 看不到 |

这张表能解释一类常见困惑：**为什么循环停得比模型"想停"更早**。预算与无进展检测是执行端的私有状态，模型不会被告知"你还剩 2 次"（除非你显式写进提示）。想让模型配合预算，就得把剩余额度作为观察回注；那是第 08 章的任务级规划要讨论的取舍，本节只保证一件事：**执行端永远有权先停，且停下来说得清为什么。**

## 适用边界：这个循环没做的那些事

* **串行执行**。同一回合的多条请求按顺序跑完，没有并发；本例也不判断依赖关系。并发、限流、调度归第 27 章。
* **非流式**。一次调用等完整返回，因此 `chat()` 只有一个"返回或没返回"的状态。真实流式响应要先过完成门槛再进判定（第 04.3 节）。
* **不重试**。工具异常只回传 `TOOL_FAILED`，循环不自动再来一次（06.6 说明为什么这是本章的诚实边界）。
* **不持久化**。状态只在内存里；进程退出就没了。中断恢复、断点续跑归第 14 章。
* **没有权限与审批**。工具允许表就是全部授权；`mark_reviewed` 是写操作但只看"在不在表里"。按用户身份判断能不能写、要不要人签字，归第 16／24 章。
* **`chat()` 的异常直接向上传播**。模型接口超时、返回 5xx 时，`run_loop` 不捕获、不包装成结果消息——因为那不是某个工具的业务结果，而是这一回合根本无法判定（第 05.4 节的"协议／接口层失败"归层）。调用方要自己决定是终止还是交还用户，本例把这条边界写明白，而不是假装循环能扛住一切。**但传播之前先把这次尝试记账**（`charge_model_call(None, source=USAGE_MISSING)` 然后 `raise`）：请求已经发出，费用与次数都不因返回坏掉而消失；漏记的话，一个每次都崩的模型可以把预算检查整个绕开。测试 `ModelAttemptAccountingTests` 断言的就是"异常照抛、账上多一次、用量记为缺失"。
* **上下文会一直长**。消息表只增不删，`LOOP_LIMITS["max_messages"] = 200` 只是防止示例无界膨胀的保护，不是上下文管理方案。压缩、截断、检索式记忆归第 12／13 章。

## 常见误区与答辩追问

| 追问／攻击点 | 应如何回答 | 底层原则 |
|---|---|---|
| "你这不就是 `while True` 加几个 if 吗，框架不是早做好了？" | 框架做的正是这几段：检查点顺序、ID 对应、记账时机。出问题时要能判断是循环写错还是模型没答好——不理解这几段就只能猜。框架可以省代码，省不掉这些不变量。 | 不变量归执行端，不由调用方姿势决定。 |
| "模型返回既有文本又有 tool_calls，算不算回答完成？" | 不算。本例判定只看有没有请求，文本只登记为"说明，不是执行证据"。判"完成"要看结果是否齐备。 | 完成由结构判定，不由措辞判定。 |
| "两个请求 ID 相同，为什么整批停而不是一条成功一条报错？" | 一旦执行了第一条，结果就无法对应到唯一请求；此时任何"补一条错误"都是把结构损坏藏进业务错误。停止且**一条都不执行**才留得住可诊断性。 | 无法可靠对应时，宁可不产生作用。 |
| "为什么不自动重试失败的工具？" | 一次重试是"再产生一次作用"。参数可修的错和外部状态不明的错处理方式不同，本例不猜。重试策略需要预算与幂等设计（06.6、第 27 章）。 | 重试的前提是知道重复执行的后果。 |
| "`tool_calls: []` 和没有这个字段总该是一样的吧，都是没请求。" | 是同一件事，但不能因此免掉后半句检查：本例先把它归一成"没有请求"，再要求**非空白文本**才算完成。少了这步，`content: None, tool_calls: []` 会被判成成功并交回一个空答案。 | 完成是结构判定，也是内容判定。 |
| "用户点了停止，模型那条回答已经返回了，为什么不显示出来当结果？" | 文本会保留在消息表里供检查，但接纳检查把它判成 `cancelled`／`wall_clock_deadline`，`completed=False`。那次调用已经发生，本例不撤销它的记账；可"拿到了一条文本"和"任务按规则完成"是两件事。 | 停止之后不再假装成功。 |
| "工具返回什么形状是工具作者的事，循环为什么要管？" | 因为回执要原样进模型上下文并可能被序列化。契约检查（`ok` 是布尔、成功必须有 `data` 字段、错误码在登记表里、能安全编码）放在执行边界内，不合格就与异常同类转 `TOOL_FAILED`，否则一个 `{"ok": false}` 会让循环在写消息时崩在半路、留下一条悬空请求；一个 `{"ok": true}` 会被当成成功喂给下一步，消费它的代码在 `data` 上炸出 `TypeError`，反而绕开了受控失败路径。 | 外部返回都是不可信输入（05.4）。 |

## 练习与参考检查

1. 逐条对照 `run_loop()` 的骨架与你的理解，把阶段 ①～⑧ 标在代码注释里，然后回答：如果一次模型调用因为预算被拒（`max_model_calls`），账上会多出什么消耗？（看演示⑦"零模型调用预算"那段的三个数字。）
2. 在 `CitationWalkModel` 里把 `max_requests` 从 8 改成 1，重跑演示①。回合数怎么变？工具执行次数变不变？为什么？
3. 把 `make_toolkit()` 换成一个 `get_paper_record` 必定 `raise` 的实现，重跑并观察：`messages` 里有没有异常原文？`stderr` 上有什么？这算哪一层失败？再做两次：让它返回 `{"ok": False}`（没有 `error` 对象），再让它返回 `{"ok": True}`（没有 `data` 字段），观察三次的**工具执行次数**与**请求—结果对应**是否相同、结果码是否都是同一句 `TOOL_FAILED`。
4. 挑战题：给 `run_loop()` 增加"每个回合向模型回注剩余额度"的一句话提示。你的实现会不会让 `attempted` 去重失效？

参考要点：第 1 题答案是"什么都不多"——检查发生在请求之前，被挡下的回合既不记模型调用次数，也不产生任何工具调用（`工具实际调用记录=[]`）。第 2 题：回合变多、执行总次数不变，因为"一批几个"是**打包方式**，不是任务本身；这正好说明预算要同时约束回合与总次数，只约束其中一个都能被绕过。第 3 题：消息里只有 `TOOL_FAILED` 与固定措辞，异常类型名进 `stderr`（演示⑥的第一行 `工具内部错误类型：RuntimeError`），属工具执行层失败，回传后仍保持请求—结果对应。坏回执那一半的答案是"相同"：`{"ok": False}` 这种半成品回执过不了 `check_tool_result()`，与抛异常走同一条路，同样记一次执行、同样留下一条结果消息（演示⑥的 `[执行了，但回执不合格]` 那段）。

## 自检

1. 一个"回合"包含哪几件事？回合数和模型调用次数一定相等吗？
2. 为什么记账必须发生在调用之后，而检查必须发生在调用之前？这会让哪种预算出现"最多打超一格"的现象？
3. `messages` 和 `RunRecord` 都记录了轨迹，各自服务谁？
4. 循环因为预算停止时，消息表为什么仍然必须是"请求—结果成对"的？

下一节：[现代工具调用与 ReAct 的差异](./modern-tool-calling-diff.md)。
