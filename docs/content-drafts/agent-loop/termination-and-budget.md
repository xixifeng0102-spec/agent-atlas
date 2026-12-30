# 06.5 · 终止条件与资源预算

本节回答两个问题：**循环一共可能因为哪几种原因停下**，以及**每一种检查发生在哪一步**。这两个问题合起来决定了一件很实际的事——你说"停"的时候，事情到底停到了哪里。

类比是**自驾长途**。你的仪表盘上有油量、里程表、发动机温度、还有一个你自己在地图上画的当日截止时间。这些量各自独立，且**都只能在你下一次看表时发挥作用**：油箱见底不会让已经踩下去的那脚油门收回。想清楚"停"这件事，关键在于理解油表读数改变不了已经发生的路程。

## 先约定两个词

**回合（step）**＝一次模型调用 ＋ 这一回合里所有工具请求的处理。它是 06.2 里 `Thought 1…5` 的代码形态。

**预算（budget）**＝执行端持有的、单位明确的资源上限。"单位明确"是重点：把"步数"和"token"混成一个数字，就没法解释为什么"还剩 3 步"但"预算已耗尽"。

## 11 种停止原因

`STOP_REASONS` 是本章唯一的停止原因清单，代码、演示、测试都引用它（[`agent_loop.py` 顶部](./examples/agent_loop.py)）：

| `stop_reason` | 触发条件 | 检查发生在 | 任务完成了吗 | 账上表现 |
|---|---|---|---|---|
| `final_answer` | 有**非空白**文本、无工具请求，且通过下面的接纳检查 | ④ 判定 ＋ 接纳检查 | **是**（唯一算完成的） | 记 1 次模型调用 |
| `max_steps` | 回合数达到上限 | ① 模型调用之前 | 否 | 不产生新消耗 |
| `max_model_calls` | 模型调用次数达到上限 | ① 模型调用之前 | 否 | 不产生新消耗 |
| `max_tool_calls` | 工具执行次数达到上限 | ⑥ 每条请求之前 | 否 | 被拒的请求**不计数** |
| `max_tokens` | 已记 token ≥ 上限 | ①⑥ 两处 | 否 | 用量在调用之后才知道，可能打超一格 |
| `wall_clock_deadline` | 单调时钟 ≥ 截止时刻 | ①⑥ ＋ 接纳检查 | 否 | 同上：只挡后面的，不撤销前面的 |
| `cancelled` | 取消令牌已置位 | ①⑥ ＋ 接纳检查 | 否 | 批内剩余请求全部拒绝但都回传 |
| `repeated_no_progress` | 同一 `(工具, 参数)` 再次出现且无新证据 | ⑥ 逐条 | 否 | 第二条不执行，回传 `NOT_EXECUTED_*` |
| `model_output_invalid` | 既无非空白文本又无请求，或结构不对 | ④ 判定阶段 | 否 | 这次调用**已经记账**（钱确实花了） |
| `usage_unknown` | 设了 token 上限，但某次响应没有用量 | ①⑥ ＋ ⑧ 回合末 ＋ 接纳检查 | 否 | 缺失次数计入 `missing`，不按 0 处理 |
| `protocol_error` | 整批 ID 缺失／重复，或消息表超过长度上限 | ⑤ 批检查 / ⑧ 回合末 | 否 | 整批不执行 |

三点必须说透：

1. **只有 `final_answer` 表示"模型给答案了"**，其余 10 种都是"没做完就停了"。UI 层把 `completed=False` 的结果渲染成正常回答，就是把失败伪装成成功——这正是 `system` 提示里"错误不能说成成功"在执行端的对应物。
2. **`max_*` 系列只挡后面，不撤销前面**。停止时已经产生的写作用会出现在 `pending_side_effects` 里，并且带着"已确认"或"结果未知"的状态（下面第 5 节）。
3. **`model_output_invalid` 也要记账**。调用已经发出去了，返回不可用不能把这次花费抹掉；如果按"失败不计次"实现，坏掉的模型会把预算绕过去，无限重试。`chat()` 自己抛异常时同理——传播之前先记一次（06.3 的边界）。

## 预算单位与检查时机

`Budget` 有六个独立上限，加两个循环级保护：

| 数字 | 单位 | 挡住什么 | 为什么单独存在 |
|---|---|---|---|
| `max_steps` | 回合 | 整个循环的回合数 | 一次回合里可能发 4 个请求，只限回合挡不住 |
| `max_model_calls` | 次 | 模型调用总次数（费用主项之一） | 与回合数不同：判定失败的调用也计 |
| `max_tool_calls` | 次 | 工具执行总次数 | 挡住"每回合都批量查询"的放大 |
| `max_total_tokens` | token | 账上累计用量 | 唯一按内容规模而非次数计的单位 |
| `wall_clock_seconds` | 秒（单调时钟） | **时长**：在循环入口把当时的时钟读数当起点，换算成一个截止时刻 | 慢工具与慢模型都消耗它；起点晚绑定会把"循环开始前已经跑了 100 秒"当成超时 |
| `max_repeated_calls` | 次 | 允许几次"重复且无新证据"的**读**请求 | 默认 0；有些任务确实需要重读一次。写请求无论有没有额度都不重放 |
| `LOOP_LIMITS["max_calls_per_turn"]` | 条／回合 | 单轮请求数（本例 4） | 防一批请求把整轮预算一次吃掉；只有传 `None` 才落到默认值，传 `0` 直接报错 |
| `LOOP_LIMITS["max_messages"]` | 条 | 消息表长度（本例 200） | 只是防无界增长的保护，不是上下文管理 |

检查顺序是本节的重点，写成一句话：**先检查，后执行；执行过才记账。**

```python
reason = budget.check_model_call(clock)   # ① 只读检查，不改任何计数
if reason:
    stopped, detail = reason, f"预算检查在模型调用之前拒绝：{reason}"
    break
turn = chat(...)                          # 真的发出去了
budget.charge_model_call(usage, ...)      # ④ 事后记账，无论返回是否可用
```

`check_model_call()` 与 `check_tool_call()` 都是**纯读取**：返回原因字符串或 `None`，绝不增加计数。这条设计让"被预算挡下的请求不消耗预算"成为可测试的事实，而不是靠措辞承诺。

## 最后一条响应的接纳策略

上面三个 `check_*` 回答的都是"**还要不要继续干活**"。循环里还有第四个问题，它的判据不一样：**已经拿到的这条响应能不能算完成**。本例把它做成一条写死的策略，而不是顺手复用预算检查——这是本节唯一"看起来重复但其实必须分开"的代码。

采用的最终接纳策略（`run_loop()` 的 `if not calls:` 分支 ＋ [`check_final_answer()`](./examples/agent_loop.py)）：

1. **先归一，再要求内容**。"没有工具请求"有两种写法（字段缺失／`None` 与空列表 `[]`），`normalize_assistant_turn()` 先把它们归成 `[]`，再统一要求**非空白文本**。少了归一这一步，`content: None, tool_calls: []` 会绕过内容检查，把空回答判成成功。
2. **取消优先**。若取消令牌在模型调用期间被置位，停止原因是 `cancelled`，不是 `final_answer`——即使返回的那条文本看起来完整。
3. **然后只检查两件事**：截止时刻是否已到（`wall_clock_deadline`）、设了 token 上限时是否有一次调用没有用量（`usage_unknown`）。
4. **刻意不检查的三件事**：回合数与模型调用次数上限（否则"恰好用完最后一次的合法完成"会被误判成耗尽）、`max_tool_calls`（这一回合已经没有请求了）、以及**已声明的 token 软上限**（一次调用打超不在这里追认成失败，理由见下一节）。
5. **文本无论如何都写回消息表**，被拒绝接纳时在运行记录里留一行 `接纳策略拒绝这条最终回答：<原因>`，`completed=False`。那一次调用已经发生，本例不撤销它的记账（示例里的用量全是虚构数字，不据此谈真实费用）；文本也留着，读者还能看到它说了什么。

演示⑨第三段与演示⑩最后一段各跑一种（原样输出）：

```text
[模型调用期间越过截止] 停止原因 = wall_clock_deadline | 完成 = False
  时钟 = 40.0s，截止@30.0s
  保留下来供检查的文本 = '[离线替身回答，仅依据上面的工具结果]\npaper-001 的引用：（没有引用）\n处于“整理中”的编号：无'
  → 已经拿到的回答不会因此消失，但它不算"正常完成"（06.5 的接纳策略）。

[模型调用期间点停止，返回的是最终回答] 停止原因 = cancelled | 完成 = False
  说明：模型调用期间收到取消（原因 替身在第 3 次响应后标记取消）：文本保留供检查，但不算正常完成
  保留下来供检查的文本首行 = [离线替身回答，仅依据上面的工具结果]
```

反面写法是"`not calls` 直接等于 `final_answer`"——那是本节最初版本的实现，也是复核里 R3 那条：三种情况下（取消发生在调用期间、截止发生在调用期间、设了上限却没有用量）它都会把没接纳的东西报成完成。测试类 `FinalAnswerAcceptanceTests` 把上面五条逐一钉住，其中"恰好用完次数的合法完成必须仍然算完成"这条是防止有人把接纳检查再合并回 `check_model_call()`。

## 三种边界：零预算、刚好用完、超出

`python3 content/agent-loop/examples/agent_loop_samples.py` 的演示⑦，原样输出：

```text
[零模型调用预算] 停止原因=max_model_calls | 模型调用=0 | 工具执行=0 | 回合=0
  剩余=回合 6 | 模型 0 | 工具 8
  工具实际调用记录=[]
  请求 0 / 回传 0 / 悬空 []

[只够一个回合] 停止原因=max_steps | 模型调用=1 | 工具执行=1 | 回合=1
  剩余=回合 0 | 模型 7 | 工具 7
  工具实际调用记录=[('list_citations', '{"paper_id": "paper-001"}')]
  请求 1 / 回传 1 / 悬空 []

[只够一次工具执行] 停止原因=max_tool_calls | 模型调用=2 | 工具执行=1 | 回合=2
  剩余=回合 6 | 模型 4 | 工具 0
  工具实际调用记录=[('list_citations', '{"paper_id": "paper-001"}')]
  请求 3 / 回传 3 / 悬空 []
```

三段各自证明一件事：

* **零预算什么都不做**：`工具实际调用记录=[]`，一次模型调用都没发出。反面实现是"先进循环再检查"，那样零预算也会烧掉一次调用。
* **刚好用完就到此为止**：`max_tool_calls=1` 时第一条执行、第二条被拒；`请求 3 / 回传 3`，没有悬空请求。
* **超出边界不会偷偷多跑**：注意"只够一次工具执行"那段的 `模型调用=2`。第 2 次调用发生在预算还够的时候，随后工具额度用尽，程序立刻停止，**没有第三次调用**。要证明这一点得断言替身被调了几次——测试 `test_counts_never_exceed_their_caps` 与 `BudgetBoundaryTests` 里那组"零／刚好／超出"用例就是这么写的（断言 `toolkit.count_of(...)` 和 `model.calls`，而不是断言打印了什么）。

`remaining()` 返回的是**剩余量**，其中 `deadline_at` 是绝对时刻而不是"还剩几秒"——因为时钟可能已经被某个慢工具推过去了，剩余量会是负数。演示⑧那行 `token -564` 就是同一件事的 token 版本。

## token 预算：三种来源，只有一种能记账

token 是本章唯一"事前看不见"的单位：**用量只有在模型返回之后才拿得到**。所以它必然呈现"事前可挡、事后才记"的形状，也就必然可能被一次大调用打超。演示⑧第一段：

```text
停止原因 = max_tokens | 完成 = False
说明：回合内停止：max_tokens
模型调用 2 次 | 工具执行 1 次 | 回合 2
token 记账来源分布 = {'provider': 1464, 'estimated': 0, 'missing': 0}
请求/结果对应：请求 3 条，回传 3 条，逐一对应 = True，悬空 = []
回合 1 | 决策=tool_calls | 时钟=0.0s | 剩余=回合 7/模型 5/工具 7/token 410
    1. call_s1_1 list_citations{"paper_id": "paper-001"} → ok
回合 2 | 决策=tool_calls | 时钟=0.0s | 剩余=回合 6/模型 4/工具 7/token -564 | 停止=max_tokens
    1. call_s2_1 get_paper_record{"paper_id": "paper-002"} → BUDGET_EXCEEDED（拒绝：max_tokens）
    2. call_s2_2 get_paper_record{"paper_id": "paper-007"} → BUDGET_EXCEEDED
  账上 token（来自替身响应里的合成 usage）= 1464，上限 900；本地粗估合计 = 196（只是量级，不是账单）
  注意：用量只有在模型返回之后才拿得到，所以 token 预算是**事前可挡、事后才记**——第二次模型调用把账打超，
        该回合里的工具请求就全部不再执行。
```

**上限 900、账上 1464**，看起来"违反"了预算——这正是本节想让你亲眼看到的：第二次模型调用出发时账上只有 490（<900，检查通过），回来加了 974。真正被守住的是后半句：那一回合的**两条工具请求一条都没执行**（`工具执行 1 次` 只属于第一回合）。任何声称"设了 token 上限就绝不可能超出"的实现，要么在撒谎，要么是在用估算冒充账单。

三种来源在 `tokens_from` 里分开统计：

| 来源 | 谁产生 | 能用来记账吗 | 本例的处理 |
|---|---|---|---|
| `provider` | 响应里的 `usage`（**演示里是替身造的合成数字，不是任何真实计费**） | 可以，作为账目 | `charge_model_call()` 累加 |
| `estimated` | `estimate_tokens()`：UTF-8 字节数 ÷ 4 向上取整 | **不能**。它不是任何供应商的分词结果 | 只用于打印量级趋势，从不进入 `tokens_total`（测试 `test_estimate_is_not_used_for_accounting` 锁死这一点） |
| `missing` | 响应没有 `usage`，或值不是非负整数 | 不能，而且是"不知道"不是"0" | 计数进 `missing`；设了上限时触发 `usage_unknown` 停止 |

后两条分支的真实输出：

```text
[缺用量 + 有 token 上限] 停止原因=usage_unknown | 用量缺失调用数=1
  → 没有用量就无法证明没超预算；示例选择停止，而不是按 0 记账。
[缺用量 + 无 token 上限] 停止原因=final_answer | 用量缺失调用数=3 | 本地粗估合计=233
  → 粗估只能看量级趋势，不能当账单；正文 06.5 给出三种来源的区分表。
```

`charge_model_call()` 里那一串判断（不是 dict、不是 int、是 bool、负数）都归入 `missing`：**把"读不到用量"当成 0 记账，是最省事也最危险的默认值**。另外，本例把 `usage_unknown` 做成了策略开关（`fail_on_usage_unknown`）而不是硬编码——有的产品宁可用粗估继续跑，有的宁可停；本章只保证**这条取舍存在，并且两种选择都留了痕迹**。

真实计费的口径归第 29 章；接口文档里 `usage` 字段的确切含义与各家差异见[第 04.1 节](../model-api-structured-output/messages-and-responses.md)。

## 超时与取消：能做到什么，做不到什么

必须先说做不到什么。这是 Python 标准库的明文事实：

* 线程无法被强杀。`threading` 文档："Python's `Thread` class supports a subset of the behavior of Java's Thread class; currently, there are no priorities, no thread groups, **and threads cannot be destroyed, stopped, suspended, resumed, or interrupted.**"（[Python threading 文档](https://docs.python.org/3/library/threading.html)，核对日期 2026-11-17）同一页还写着守护线程 "are abruptly stopped at shutdown"，资源 "may not be released properly"，要优雅停止得 "use a suitable signalling mechanism such as an `Event`"——所谓 signalling mechanism，就是**协作式检查**。
* 线程池也取消不了正在跑的任务。`Future.cancel()`："If the call is currently being executed or finished running and cannot be cancelled then the method will return `False`"；`Future.running()`："Return `True` if the call is currently being executed and cannot be cancelled"；`Executor.shutdown(cancel_futures=True)`："Any futures that are completed or running won't be cancelled, regardless of the value of *cancel_futures*."（[concurrent.futures 文档](https://docs.python.org/3/library/concurrent.futures.html)，核对日期 2026-11-17）
* 网络超时按**单次阻塞操作**计时，不是任务总时限。`socket.settimeout`："subsequent socket operations will raise a `timeout` exception if the timeout period *value* has elapsed before the operation has completed."（[socket 文档](https://docs.python.org/3/library/socket.html)，核对日期 2026-11-17）一次响应由 N 次 `recv` 组成的过程，最坏可以是 N × timeout。（`sendall` 是文档明确列出的例外："The socket timeout is now the maximum total duration to send all data."，自 3.5 起。）

结论直接决定本例的实现形态：

> **停止只能发生在检查点（checkpoint）上。** `CancelToken.checkpoint(where)` 在①和⑥两处被调用；已经开始执行的函数不会被一个布尔量打断，能被打断的只有"下一条还没开始的工作"。

这也是为什么本例的时钟是 `ManualClock`：演示与测试里**没有任何 `sleep`**。慢工具用 `clock.advance(40.0)` 表示"这次跑了 40 秒"，于是"哪一次调用越过了截止线"是确定的、可断言的，而不是靠等待碰运气。真实运行换成 `SystemClock`（`time.monotonic()` 减去起点），语义不变，只是不能加速。

`wall_clock_seconds` 是**时长**，不是绝对时刻：`run_loop()` 一进门就调用 `budget.bind_clock(clock)`，用当时的时钟读数加上时长算出截止时刻。这条区别在一个不起眼的地方会咬人——如果调用方已经带着一个跑了一段时间的时钟进来（`ManualClock(start=100)`，或者真实场景里"这段任务已经处理过三条消息"），把 30 秒当成"从 0 开始的第 30 秒"会让循环一进门就超时。测试 `ClockSemanticsTests` 用 `start=100` 的时钟跑一遍，断言截止是 `130.0` 而不是 `30.0`。

### 停止撤销不了已经发生的作用

演示⑨：截止设 30 秒，`mark_reviewed` 这个"慢写工具"自己跑了 40 秒。

```text
停止原因 = wall_clock_deadline | 完成 = False
说明：预算检查在模型调用之前拒绝：wall_clock_deadline
模型调用 3 次 | 工具执行 4 次 | 回合 3
停止时已产生的作用（不能被停止标志撤销）：('mark_reviewed({"paper_id": "paper-002"})#call_s3_1 已确认',)
回合 3 | 决策=tool_calls | 时钟=40.0s | 剩余=回合 5/模型 3/工具 4/截止@30.0s
    1. call_s3_1 mark_reviewed{"paper_id": "paper-002"} → ok
  隔离复核表实际内容 = {'paper-002': 'reviewed'}
  时钟当前 = 40.0s，截止 = 30s（时长从循环入口起算）；复核表里已经写入的编号 = ['paper-002']
```

读这份记录的正确结论是：**超时没有失效**。它在 40 秒这一刻确实停止了循环（第 4 回合的模型调用被拒绝，没有第 4 回合），但它管不到第 3 回合里已经完成的那次写入。复核表里 `paper-002` 就是变成了 `reviewed`。

### 但"失败"也证明不了"没写"：作用有两种状态

上面那条清单结尾写着 `已确认`，因为它拿到了 `ok` 回执。另一半情况更棘手：**写入真的发生了，回执却没能回来**——函数在提交之后抛异常、网络在返回途中断、回执内容损坏到无法解析。这时程序手上只有"我发起过"这个事实。

本例的做法是：写请求在**发起之前**就登记一条状态为 `unknown` 的作用记录，只有拿到 `ok` 回执才改成 `confirmed`。演示⑨第二段（`mark_reviewed` 写进复核表**之后**才抛异常）：

```text
[写入已提交，回执丢失] 停止原因 = repeated_no_progress | 复核表实际内容 = {'paper-002': 'reviewed'}
  确认成功的作用 = ()
  结果未知的活动 = ('mark_reviewed({"paper_id": "paper-002"})#call_s3_1',)
  一行式清单 = ('mark_reviewed({"paper_id": "paper-002"})#call_s3_1 结果未知',)
  请求 5 / 回传 5 / 悬空 []
回合 3 | 决策=tool_calls | 时钟=0.0s | 剩余=回合 5/模型 3/工具 4
    1. call_s3_1 mark_reviewed{"paper_id": "paper-002"} → TOOL_FAILED
回合 4 | 决策=tool_calls | 时钟=0.0s | 剩余=回合 4/模型 2/工具 4 | 停止=repeated_no_progress
    1. call_s4_1 mark_reviewed{"paper_id": "paper-002"} → NOT_EXECUTED_DUPLICATE_WRITE
```

三个要点：复核表里确实有 `paper-002`（**所以 `TOOL_FAILED` 不等于没写**）；这条作用没有消失，而是标成 `结果未知`；替身原样重发同一条写请求时仍然被 `NOT_EXECUTED_DUPLICATE_WRITE` 拒绝（06.6）。反面实现有两种，都错：把异常当作"没执行"（于是清空清单），或者干脆所有失败都算"可能已写"（于是每次 `TOOL_FAILED` 都要人工核对）。区分点只有一个——**有没有看到 `ok` 回执**。测试 `SideEffectStatusTests` 三条各钉一种。

把这几件事分开，才不会设计出骗人的"取消"。真实的取消语义还是三句话：**停止后续工作；如实报告已经产生的作用，并说清每条是确认还是未知；把清单交给上层决定怎么补偿。**补偿（撤销、冲正、人工确认）是业务设计，不在本章循环里，长任务的事务与恢复归第 14 章，跨步骤的可靠性归第 27 章。

### 取消发生在什么时候，效果不一样

演示⑩给出三个时刻，前两个的差别很实在（第三个——取消落在模型生成最后一条回答的那段时间里——就是上面那条接纳策略管的事）：

```text
停止原因 = cancelled | 完成 = False
说明：工具 get_paper_record 执行之前 检查点：已取消（原因 替身在第 2 次响应后标记取消）
回合 2 | 决策=tool_calls | 时钟=0.0s | 剩余=回合 6/模型 4/工具 7 | 停止=cancelled
    1. call_s2_1 get_paper_record{"paper_id": "paper-002"} → NOT_EXECUTED_CANCELLED（拒绝：取消）
    2. call_s2_2 get_paper_record{"paper_id": "paper-007"} → NOT_EXECUTED_CANCELLED

[工具执行期间点停止] 停止原因 = cancelled
回合 2 | 决策=tool_calls | 时钟=0.0s | 剩余=回合 6/模型 4/工具 6 | 停止=cancelled
    1. call_s2_1 get_paper_record{"paper_id": "paper-002"} → ok
    2. call_s2_2 get_paper_record{"paper_id": "paper-007"} → NOT_EXECUTED_CANCELLED（拒绝：取消）
  请求 3 / 回传 3 / 悬空 []
  工具实际执行 = [('list_citations', '{"paper_id": "paper-001"}'), ('get_paper_record', '{"paper_id": "paper-002"}')]
```

第一段是"取消在下一条工具请求之前"，第二段是"取消在第一条工具执行期间"——两块都是演示⑩的原样输出，只是第一段的那次运行没有单独加方括号标签。

第二段里，取消令牌是在 `get_paper_record` **正在执行期间**被置位的（演示用一个工具自己 `cancel()` 来制造这个时序）。结果不是"这条调用被打断"，而是它照常跑完并返回 `ok`，只有第二条在下一个检查点被拒。这正是标准库那几句"cannot be destroyed, stopped, … interrupted"在循环层面的表现。

两个场景共同的底线是 `请求 3 / 回传 3 / 悬空 []`：**取消不产生孤儿请求**。用户随后追问"刚才那两条查到了吗"，答案在消息表里是可数的。

## 停止之后允许做什么

| 想做的事 | 现在能做吗 | 前提 |
|---|---|---|
| 把已观察到的结果总结给用户 | 能 | 消息表里每条请求都有结果，再请求一次模型是合法状态（本例不自动做，避免"停止后又烧一次钱"） |
| 直接继续下一个回合 | **不能** | 必须由调用方显式放宽预算或重建循环；否则停止形同虚设 |
| 假设"已经执行的那条没执行" | **不能** | 看 `pending_side_effects` 里的状态：`已确认` 是拿到 `ok` 回执，`结果未知` 是发起过但回执不可信——两种都不许推断成"没跑"。`NOT_EXECUTED_*` 才是"确实没执行"的标记 |
| 把 `completed=False` 显示成任务完成 | 不该 | 这是产品层的诚实问题，不是代码跑不跑的问题。接纳策略被拒绝时 `result.answer` 仍然有内容，那是给你检查的，不是给用户当答案的 |

## 常见误区与答辩追问

| 追问／攻击点 | 应如何回答 | 底层原则 |
|---|---|---|
| "设了 30 秒超时，30 秒后程序一定停下来。" | 只能保证**下一个检查点**不再开始新工作。正在跑的函数、单次网络超时之内的等待都超不过去。要真正抢占得换进程／线程隔离，而且仍然撤销不了已完成的作用。 | 停止是协作式的。 |
| "检查一次时钟不就行了，何必每条请求都查。" | 一个回合可能有 4 条请求、每条耗时不同。只在回合开始查，等于允许一个回合把剩余额度全花掉。本例把检查同时放在模型调用前和每条工具请求前。 | 检查粒度决定超支幅度。 |
| "token 上限设 900，账上怎么会是 1464？" | 用量是响应之后才知道的，第 2 次调用出发时还没超。上限挡住的是**之后的工具执行**，不是已经发生的花费。要么接受打超一格，要么改用估算提前挡——那就要承认估算不是账单。 | 事前不可观测的量只能事后结算。 |
| "超时了就重试一次呗。" | 超时只说明没及时拿到响应，不证明动作没发生。写操作重试会产生第二次作用；本例把 `pending_side_effects` 摊开，就是为了让人先看清已经做了什么。 | 响应状态 ≠ 业务效果。 |
| "没给 usage 就当 0 好了，反正没超。" | 那是"不知道"，不是 0。本例设了 token 上限而缺用量时以 `usage_unknown` 停止，把取舍显式交给你；最终回答那一关同样要问这条（接纳策略第 3 条）。 | 缺证据不能当证据。 |
| "工具抛异常了，那这次写肯定没生效。" | 异常只证明**你没拿到回执**。本例演示的 `raise_after_write` 就是写入之后才抛：复核表里已经有了，清单里标成"结果未知"。把它当"没写"，下一回合的重复写就成了第二次作用。 | 响应状态 ≠ 业务效果；`ok` 回执才是确认。 |
| "模型都返回完整答案了，为什么还要再过一道检查？" | 因为这一路还有两件事可能已经发生：用户在等待期间点了停止，或者这次调用把截止时刻越过去了。文本照样保留（钱已花、内容可查），但 `completed=False`。而回合数与调用次数**不**在这里检查——那会把恰好用完最后一次的合法完成误判成耗尽。 | "拿到了文本"与"按规则完成"是两个判定。 |
| "截止时间设 30 秒，从什么时候算起？" | 从 `run_loop()` 进门那一刻的时钟读数算起（`bind_clock`）。所以带一个已经走过 100 秒的时钟进来，截止是 130 秒，不是"立刻超时"。把它当绝对时刻的实现，会在续跑、复用时钟的场景里莫名秒停。 | 时长与时刻必须分清。 |
| "11 个停止原因太多了。" | 每个都对应一种不同的**后果**：要不要告警、能不能续跑、要不要补偿。合成一个 "stopped" 就把这些决策全丢了。 | 错误分类的价值在于后续动作不同。 |

## 练习与参考检查

1. 手工把演示⑧的上限从 900 改成 400，预测三件事：停止原因、第几回合停、`工具执行` 几次。改 `demo_8_token_budget()` 跑一遍，看预测错在哪。
2. 给 `Budget(wall_clock_seconds=0.0)`，运行一次。为什么这次连模型调用都没发出？这与"零模型调用预算"的差别在哪一行代码上？
3. 阅读 `check_tool_call()` 与 `charge_tool_call()`，回答：如果把 `charge_tool_call()` 提到 `toolkit.invoke()` 之前，演示⑦的哪几个数字会变？为什么这条改动会让"被拒的请求不消耗额度"变成假话？
4. 挑战题（就是本节最难的地方）：设计一个"用户按停止后 3 秒内必须返回"的产品要求。用本章的机制能实现哪一部分，哪一部分必须引入线程／进程隔离，即使那样也仍然做不到什么？
5. 把 `run_loop()` 里 `check_final_answer(clock)` 那行换成 `check_model_call(clock)`，跑 `python3 -m unittest` 里 `FinalAnswerAcceptanceTests` 一组。哪几条测试会红？为什么红的不是"取消"和"截止"那两条？

参考要点：第 1 题——400 的上限低于第一次调用的 490，所以第 1 回合的工具请求就全部被拒，`工具执行=0`：预算检查永远在工具执行之前。第 2 题——`deadline=0.0` 让 ① 的时钟比较立刻为真，而零模型调用预算是在**次数**那一档先返回 `max_model_calls`；两者都发生在请求模型之前，所以都不会有工具调用。第 3 题——`tool_calls_executed` 会把被拒的条目也算进去，`max_tool_calls=1` 的用例里第 2 条就再也到不了"拒绝"分支（额度已被自己吃光），于是"拒绝但仍回传"的语义和实际执行次数就分不开了。第 4 题参考——能实现的：3 秒内一定不再**开始**新工作，且停止原因明确、无悬空请求；必须引入隔离的：让正在执行的那一步能被真正抢占（线程无法强杀，`Future.cancel()` 对运行中的任务返回 `False`，所以只能把它放出去不管）；即使那样也做不到的：撤销已经写入的副作用，以及让"某条工具请求的取消"变成"这次任务从未发生过"。第 5 题——红的是"恰好用完次数的合法完成"那条（`max_model_calls=1`、`max_steps=1` 时 `check_model_call` 在①之前就返回上限，把完成判成耗尽）；取消与截止那两条仍然绿，因为 `check_model_call` 里也含这两项。**这道题就是接纳策略为什么必须单独存在的原因。**

## 自检

1. `STOP_REASONS` 里有几种表示"没做完"？调用方为什么必须能区分 `max_tokens` 和 `cancelled`？
2. 为什么记账在调用之后、检查在之前会导致"最多打超一格"？这个说法适用于回合数预算吗？
3. 已发生作用不可撤销、且失败证明不了"没写"这两条事实，会怎样改变你对"取消"这个按钮的文案？
4. `ManualClock` 在本例里替代了什么？它让哪几类断言从"看运气"变成"可测试"？
5. 接纳策略检查的两件事和刻意不检查的三件事，分别是哪些？各自会让哪种轨迹被误判？

下一节：[循环失败与边界](./loop-failures.md)。
