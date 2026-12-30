# 07.1 · 状态机基础

本节说清一件事：**把"流程现在走到哪一步、下一步允许发生什么"写成一张能校验的表**，而不是散落在若干布尔变量和 `if` 分支里的隐含约定。

想象档案室的借阅柜台。每份档案卷宗上盖着一个当前状态章：待分流、取证中、评估中、修正中、已复核、已退回、已失败、已取消。柜员不是凭心情决定下一步，而是看两件事——**卷宗上现在是什么章**，以及**来的是什么申请单**。"已复核"的卷宗再递一张"通过复核"的申请单，柜台会拒收，而不是再盖一次章。状态机就是把这套柜台规则写成程序：状态是章，事件是申请单，转移表是"哪个章遇到哪张单子可以换成哪个章"。

这个类比里最关键的一点不是"有几种章"，而是**拒收也要留痕**。柜台拒收时会登记一笔，事后能解释"为什么这份卷宗没动"。本章的状态机同样如此：每一次拒绝都写进运行记录，而状态保持不变。

## 术语先落地

| 术语 | 在本章的含义 |
|---|---|
| **状态（state）** | 流程此刻所处的位置，是一个**显式命名的值**，不是几个布尔变量的组合。本章有 8 个。 |
| **事件（event）** | 外部递进来的一次申请，例如 `classified`（分流完成）、`accepted`（通过复核）。本章有 8 个。 |
| **转移（transition）** | 表里的一行：`状态 --事件[守卫]--> 目标状态`，可以附一个动作。本章有 13 行。 |
| **守卫（guard）** | 一个返回布尔值的函数 `guard(context, payload)`，决定这一行**此刻**是否适用。守卫只读上下文和事件数据，写入由动作负责。本章命名，MathWorks 文档里对应的说法是"条件"。 |
| **动作（action）** | 转移发生时执行的函数。分两种：挂在转移上的 `action`，与挂在状态上的进入／退出动作（`on_enter`／`on_exit`，MathWorks 称 state actions）。 |
| **上下文（context）** | 调用方持有的字典，守卫与动作读它、也可以改它。引擎自己只维护 `state` 与 `log`。 |
| **终态（terminal state）** | 流程的结束位置，**不允许有出边**。本章有 4 个：`reviewed`／`rejected`／`failed`／`cancelled`。 |
| **运行记录（trace）** | 进入、转移、拒绝按发生顺序排成的序列。它是"停下来时已经发生了什么"的唯一依据。 |

状态机是一种**事件驱动的反应式系统**：它不主动推进，只在收到事件时按表反应（[MathWorks Stateflow：有限状态机概念](https://ww2.mathworks.cn/help/releases/R2024a/stateflow/ug/finite-state-machine-concepts.html)，R2024a 中文版，核对日期 2026-11-18）。同一份文档还介绍了层次状态与并行（AND）分解——**本章不实现这两样**，只实现单层、单活动状态的表，因为把"拒绝"和"终止"讲清楚已经需要一整节。

学术源头通常追到 Harel 1987 年的 Statecharts 论文（*Science of Computer Programming* 8(3), 231–274，DOI [10.1016/0167-6423(87)90035-9](https://doi.org/10.1016/0167-6423(87)90035-9)）。**核对边界**：书目信息（期刊、卷期、页码、DOI）已于 2026-11-18 通过 Crossref 与出版方条目核对；**全文未能获取**（出版方与多个镜像返回 403／410）。因此本节不引用该论文的任何页级论断，也不把"守卫""进入／退出动作"这些术语说成出自该论文——它们是本章采用的工程命名。

## 贯穿案例：paper-001 的复核流水线

延续第 05／06 章的**虚构**论文记录（全部数据为教学构造，不是真实论文）：

| 编号 | 状态 | 引用 |
|---|---|---|
| `paper-001` | 可借阅 | `paper-002`、`paper-007` |
| `paper-002` | 整理中 | 无 |
| `paper-003`／`paper-005` | 可借阅 | 无 |
| `paper-004` | 整理中 | 无 |
| `paper-006` | 已归档 | 无 |

`paper-007` **故意不存在**：查不到它是一个合法的业务结果（本章回执里写作 `NOT_FOUND`），不是程序崩溃。这个区分在 07.2 会变成汇合规则的输入。

任务是这一句原话（示例里的 `TASK_TEXT` 就是它）：

> 复核 paper-001：先按状态分流，再把它引用的每篇论文的证据收齐，然后决定通过复核还是退回修正，最多修正 2 轮。

对应的表（`workflow_samples.py` 的 `build_transitions()`，下面是 `table_text()` 的实际打印）：

```text
  intake --classified［守卫］［动作］--> routed｜类别在允许表内，进入取证
  intake --classified［守卫］--> rejected｜类别不在允许表，显式退回而不是静默默认
  intake --cancel--> cancelled｜用户在分流前取消
  routed --evidence_collected［守卫］--> evaluating｜要求的证据全部有结果（含失败结果）才进入评估
  routed --evidence_timeout--> failed｜证据没等齐，显式失败
  routed --evidence_invalid--> failed｜取证清单无效，显式失败
  routed --cancel--> cancelled｜用户在取证期间取消
  evaluating --accepted［动作］--> reviewed｜通过复核：唯一一次写入隔离复核表
  evaluating --needs_revision［守卫］--> revising｜还有修正额度，退回修正
  evaluating --needs_revision［守卫］--> failed｜修正预算耗尽，显式失败而不是无限循环
  evaluating --cancel--> cancelled｜用户在评估期间取消
  revising --revised［动作］--> evaluating｜修正完成回到评估，计数加一
  revising --cancel--> cancelled｜用户在修正期间取消
```

注意 `classified` 与 `needs_revision` 各有**两行**：它们靠守卫分流，而不是靠两个不同的事件名。守卫读的是上下文里已经被代码核实过的事实：

```python
def _evidence_complete(context, payload):
    required = context.get("required_evidence") or ()
    return bool(required) and set(required) <= set(context.get("evidence") or {})
```

`required_evidence` 来自原始论文记录，路由回执中的引用清单仅供展示。`evidence` 来自代码汇合的结果（07.2）。守卫用原始引用编号检查每一份回执是否到齐。空清单或重复编号在派发前被拦下，`evidence_invalid` 将流程转为 `failed`。

## 一次转移要过哪几道判断

`StateMachine.fire(event, payload)` 的顺序是固定的，每一道失败都**先写一行 `refused` 再抛异常**（完整实现见 [state_machine.py](./examples/state_machine.py)）：

1. 事件在不在允许表里？不在 → `IllegalTransition`。
2. 当前状态是不是终态？是 → `TerminalState`。
3. 当前状态有没有接受这个事件的行？没有 → `IllegalTransition`。
4. 这些行里守卫成立的有几条？**零条** → `IllegalTransition`；**多于一条** → `AmbiguousTransition`，拒绝移动。
5. 恰好一条：执行退出动作 → 执行这一行的 `action` → 改 `state` → 写转移记录 → 执行进入动作。

第 4 步是刻意的设计。"取第一条"能把程序跑通，却把表的不确定性藏了起来：同一份上下文可能因为表的书写顺序不同而走向不同终态。本章选择**停下来并留痕**，让人去修表。

第 5 步的顺序也可以核对。演示①里 `accepted` 这一步前后，上下文中的动作日志是：

```text
  exit:evaluating → action:write_review → enter:reviewed
```

动作在状态改变**之前**执行，所以它读到的还是旧状态；测试 `test_action_runs_before_state_changes` 钉住了这一点。

## 跟着走一遍：正常路径与它的记录

演示①（`python3 content/state-machines-workflows/examples/workflow_samples.py` 的第一段）先路由和取证，再由演示脚本扮演复核人，手工传入 `accepted`。实际输出节选如下。

```text
路由停止原因 = completed｜输出 = {"data": {"category": "复核", "note": "引用清单直接来自记录，代码可核对", "required": ["paper-002", "paper-007"]}, "ok": true}
原始论文记录中的取证要求 = ('paper-002', 'paper-007')
取证停止原因 = completed_with_failures｜收齐 2 份结果
状态 = reviewed | 结束 = True | 转移 3 次 | 拒绝 0 次
状态路径 = intake → routed → evaluating → reviewed
隔离复核表写入次数 = 1｜内容 = {"paper-001": {"evidence": ["paper-002", "paper-007"], "iterations": 0, "status": "可借阅"}}
```

`completed_with_failures` 不是矛盾：`paper-007` 查不到，但**两份结果都收齐了**，所以流程可以继续；失败被显式标注，而不是被吞掉（07.2 展开）。

紧接着演示①在终态上再发一次同一个事件：

```text
  拒绝 TerminalState：终态 reviewed 不接受任何事件
    状态 reviewed → reviewed（不变）｜累计拒绝 1 次
  终态再发同一事件：写入次数仍是 1——终态没有出边，动作不会再跑一遍。
```

这就是"写操作只发生一次"的机制来源：**不是靠一个"已经写过"的标志，而是靠终态没有出边**。标志可以被忘记检查，表结构不会。当然，这条保证只覆盖"这台状态机不会再触发第二次写入"；它撤销不了已经写下的那一行，也管不到别的进程（07.4 与第 14 章）。

## 错误与改进对照

| 常见写法 | 会出什么问题 | 本章的改法 | 可核对的证据 |
|---|---|---|---|
| 用 `is_routed`／`is_done` 等布尔变量拼状态 | 非法组合无法枚举，"既已取消又已复核"也能出现 | 一个显式 `state` 值 + 转移表 | `summary()["state"]` 只有一个值 |
| 同一 (状态, 事件) 写两条无条件行，靠顺序生效 | 表的语义取决于书写顺序 | 构造期 `TableError` | 演示③第 1 行 |
| 无条件行与守卫行混在同一组 | 无条件行永远成立，守卫行成死代码或歧义源 | 构造期 `TableError` | 演示③第 2 行 |
| 两条守卫同时成立时取第一条 | 目标不唯一被藏起来 | 运行期 `AmbiguousTransition`，状态不变 | 演示②末尾 `['t', 'u']` |
| 终态还留着出边 | 重复触发写操作 | 构造期拒绝终态出边 + 运行期 `TerminalState` | 写入次数仍为 1 |
| 声明了状态却没有路径能到 | 死代码，读表的人以为它会发生 | 构造期可达性检查 | 演示③`['u']` |
| 非终态没有任何出边 | 运行到那里就卡死，且没有结束标志 | 构造期 `TableError` | 演示③`运行会卡死：u` |
| 拒绝时静默返回 `False` | 事后无法解释"为什么没动" | 每次拒绝写一行 `refused`，含状态与事件 | `refusals()` 计数 |
| 认为"有状态机就会停" | `revising → evaluating` 是环，可以无限转 | 守卫里带计数与上限 | 演示⑥ `iterations = 2 / 上限 2` → `failed` |

最后一行值得单独强调：**状态机不保证终止**。引擎只负责如实执行表；环能不能停下来，取决于守卫里的计数与上限——这与第 06 章循环预算是同一个思路（该章是可选深化，本章的守卫自带计数，不依赖它）。

## 适用边界

- **单层、单活动状态**。层次状态、并行 AND 分解、历史状态在 MathWorks 文档里有介绍，本章不实现，也不声称覆盖。
- **守卫只读已核实的事实**。它不判断"这份证据内容对不对"，只判断"要求的结果是否都有位置"。语义正确性不在状态机的能力范围内（07.4）。
- **内存态、单进程**。状态与记录都在内存里，进程结束就没了；持久化、快照与中断恢复归[第 14 章](../session-state/README.md)。
- **取消是协作式的**。`cancel` 是一个事件，只能在两次 `fire()` 之间被处理；它打断不了正在执行的动作，也撤销不了已经写入的那一行。任务级可靠取消归[第 27 章](../reliable-execution/README.md)。
- **框架如何承载状态与路由**归[第 17 章](../agent-frameworks/README.md)；本节手写表，目的是让每条保证都能指到代码。

## 练习与参考分析

**练习 1**：给表加一个 `on_hold`（挂起）状态与 `resume`（恢复）事件，要求从 `evaluating` 可以挂起、从 `on_hold` 可以回到 `evaluating`，并且构造期校验通过。写出需要新增的行。

参考分析：至少两行——`Transition("evaluating", "hold", "on_hold")` 与 `Transition("on_hold", "resume", "evaluating")`，同时把 `hold`／`resume` 加进 `EVENTS`、`on_hold` 加进 `STATES`。`on_hold` 是非终态，必须有出边（第二行满足）；它从 `evaluating` 可达，所以可达性检查也通过。若只加状态不加出边，构造期就会报 `非终态没有任何出边，运行会卡死：on_hold`——**表先被拒绝，而不是运行到那里才卡住**。还要考虑：挂起期间 `cancel` 要不要接受？如果不加 `on_hold --cancel--> cancelled`，用户在挂起期间就取消不了，这是一个需要显式决定的产品问题，不是引擎能替你补的。

**练习 2**：把 `max_revisions` 改成 0，预测 `evaluating` 收到 `needs_revision` 后的目标状态。

参考分析：`_revision_left` 为假、`_revision_spent` 为真，唯一成立的行指向 `failed`。测试 `test_zero_revision_budget_fails_immediately` 断言了这一点。注意 `can_fire("needs_revision")` 返回 `True`——**"能转移"不等于"能继续修正"**，目标状态才是答案。

**练习 3**：为什么 `can_fire()` 不写记录，而 `fire()` 拒绝时要写？

参考分析：`can_fire()` 只检查可用转移，不执行动作或追加记录。守卫遵守只读约定时，上下文也保持原样（演示②里问之前 6 条、问之后仍是 6 条）。`fire()` 是一次真实提交，被拒绝也是一次发生过的事实，事后要能解释。把询问也记进去，会让"实际发生了几次转移"变得不可读。

## 自检

1. 同一 (状态, 事件) 有两条守卫行，构造期会通过还是被拒绝？运行期两条都成立时发生什么？
2. "已复核的卷宗不会再被盖一次章"这条保证，来自一个标志还是来自表结构？它撤销得了已经写下的那一行吗？
3. 状态机能保证流程一定结束吗？如果不能，本章靠什么让 `revising → evaluating` 这个环停下来？

## 答辩追问

| 攻击点 | 回答 | 原理 |
|---|---|---|
| 这不就是一堆 `if/else` 换个写法？ | 区别在于状态是**一个显式值**、允许的组合被表穷举、非法表在构造期就被拒绝、每次拒绝留痕。`if/else` 版本做不到后三条。 | 可校验性来自表示方式，不是来自语法。 |
| 两条守卫都成立时取第一条更省事，为什么要停？ | 取第一条会让结果依赖表的书写顺序，把不确定性藏进"能跑"。停下来并留痕，逼人修表。 | 确定性要求同一 (状态, 事件, 上下文) 只有一个目标。 |
| 加了状态机就不会死循环了吧？ | 不会。表里可以有环，引擎只如实执行；终止靠守卫里的计数与上限。 | 控制流表示与资源预算是两件事。 |
| 终态拒绝事件，那用户想撤销复核怎么办？ | 那是**新的业务流程**（例如一个显式的 `reopened` 状态与相应审批），不是让终态长出边。撤销已发生的作用需要补偿动作，归第 14／16 章。 | 终态无出边是结构保证；补偿是另一套机制。 |

## 参考与核对

- [MathWorks Stateflow：有限状态机概念（R2024a 中文版）](https://ww2.mathworks.cn/help/releases/R2024a/stateflow/ug/finite-state-machine-concepts.html)：事件驱动反应式系统、状态／转移／状态动作、层次与并行分解。核对日期 2026-11-18（英文页返回 403，使用中文镜像）。该页**不讨论**确定性与非确定性状态机的区分，也不使用"守卫"一词。
- Harel, D. (1987). *Statecharts: a visual formalism for complex systems*. Science of Computer Programming 8(3), 231–274. DOI [10.1016/0167-6423(87)90035-9](https://doi.org/10.1016/0167-6423(87)90035-9)。核对日期 2026-11-18：**书目已核对，全文未获取**，本节不引用其页级论断。
- 完整实现：[state_machine.py](./examples/state_machine.py)；案例与演示：[workflow_samples.py](./examples/workflow_samples.py)；测试：[test_workflow.py](./examples/test_workflow.py)。

下一节：[分支、并行与汇合](./branch-parallel-merge.md)。