# 07.2 · 分支、并行与汇合

本节说清一件事：**"走哪条路、哪些事可以同时做、什么时候才算收齐"这三件事由程序规则决定**，而不是靠模型自觉，也不是靠"看起来都回来了"。

想象档案室把一份申请拆成两张查档单，分别送到两个柜台。收件台要做的不是"收到一张就先往下走"，而是**等两张单子都回来**——哪怕其中一张写着"查无此件"。写着"查无此件"的那张也是结果：它证明这个编号查过了、确实没有。如果收件台把它丢掉，剩下的材料看起来就"全齐了"，而实际上少查了一份。

这个类比里有三个容易混淆的动作：**拆分**（把一件事分成几件）、**并行**（几件事同时在做）、**汇合**（等齐之后按规则合成一份）。本节把它们分开讲，因为出错几乎总是出在第三个上。

## 术语先落地：控制流模式的词汇

工作流控制流有一套沿用二十多年的模式命名，来自 Workflow Patterns 研究（[workflowpatterns.com 控制流模式页](http://www.workflowpatterns.com/patterns/control/)，核对日期 2026-11-18）。本节用到这几个：

| 模式名 | 含义 | 本章对应物 |
|---|---|---|
| **Sequence**（顺序） | 一步接一步 | 演示①的 intake → routed → evaluating → reviewed |
| **Exclusive Choice**（互斥选择） | 按条件走**恰好一条**分支 | `classified` 的两行守卫：允许表内 → routed，否则 → rejected |
| **Parallel Split**（并行拆分） | 一个点分出多条同时进行的分支 | `parallel_section()` 的子任务清单 |
| **Synchronization**（同步汇合） | 等**全部**分支到达后再继续 | `merge_evidence()` ＋ `_evidence_complete` 守卫 |
| **Simple Merge**（简单合并） | 多条互斥分支汇到同一点，不要求同时到达 | 四个非终态的 `cancel` 都指向 `cancelled` |
| **Structured Loop**（结构化循环） | 有明确入口与出口的循环 | `revising → evaluating` 加上计数守卫 |
| **Arbitrary Cycles**（任意环） | 没有结构化限制的跳转 | 本章**刻意不实现**：它会让终止性无法从表上读出 |
| **Implicit / Explicit Termination**（隐式／显式终止） | 隐式＝没有活动分支就算结束；显式＝到达某个指定状态才算结束 | 本章要求**显式终态**，构造期强制至少声明一个 |

**核对边界**：该站点只支持 HTTP，HTTPS 握手失败（2026-11-18 实测）；上表的模式名与编号在该页核对。站点引用的 BPM-06-22 修订版 PDF 未能获取。期刊出处为 van der Aalst, ter Hofstede, Kiepuszewski & Barros, *Workflow Patterns*, **Distributed and Parallel Databases 14(1), 5–51, 2003**，DOI [10.1023/A:1022883727209](https://doi.org/10.1023/A:1022883727209)（卷期页码已于 2026-11-18 通过 Springer 条目与当期目录核对；**全文付费墙，未能阅读**）。注意站点部分页面把卷期写成 14(3)，与 Springer 条目不一致，本章以 Springer／Crossref 为准。

这些名字是**分类词汇**，不是某个框架的 API。本章实现其中一小部分，其余只介绍名字，不声称覆盖。

## 案例：两条引用，一份必须等齐的证据

`paper-001` 引用 `paper-002` 与 `paper-007`，后者故意不存在。取证阶段的子任务清单由代码从路由结果里取出（07.3 讲它怎么来的）：

```python
subtasks = [{"id": "paper-002"}, {"id": "paper-007"}]
result = parallel_section(subtasks, EvidenceFetcher(), merge_evidence)
```

三个入口各司其职：`subtasks` 是**清单**，`EvidenceFetcher` 是**可替换的执行入口**（离线演示里是规则化替身），`merge_evidence` 是**汇合函数**，它是代码：

```python
def merge_evidence(results):
    """汇合是代码步骤：按 id 收齐每份回执，失败结果也保留，不丢弃、不补写。"""
    return {item["id"]: item["result"] for item in results}
```

`parallel_section()` 内部做四件事（完整实现见 [workflow_patterns.py](./examples/workflow_patterns.py)）：

1. **整批校验清单**：非空、每项是对象、`id` 唯一且非空、类别合法。不合格 → 停止原因 `subtasks_invalid`，**一个子任务都不执行**。
2. 逐个执行子任务。每次执行都经过 `_run_guarded()`：异常或不合格回执被转成 `WORKER_FAILED` 的失败回执，**其余子任务照样执行**。
3. 台账里**一次执行只记一行**，失败不重复计数。
4. 调用汇合函数，然后按回执里的 `ok` 点名失败分支：有失败 → `completed_with_failures`，全成功 → `completed`。

第 1 步与第 2 步的顺序是刻意的，与第 06.3 节"先检查整批再执行"同一条原则（该章是可选深化）：**边派边校验**会留下"派了一半才发现清单有问题"的既成事实，而已经执行的动作撤不回来。

## 跟着走一遍：等齐、失败与半批

演示⑤的实际输出（`python3 content/state-machines-workflows/examples/workflow_samples.py`，台账部分节选）：

```text
模式 = parallelization-sectioning | 停止原因 = completed_with_failures | 完成 = True
模型步骤 2 次 | 代码步骤 2 次
   1. [code ] ok validate_subtasks｜2 个子任务
   2. [model] ok section:paper-002｜成功回执
   3. [model] 失败 section:paper-007｜业务失败：NOT_FOUND
   4. [code ] ok aggregate｜汇合 2 份结果
  说明：分支 paper-007 失败
  取证替身实际被调用 = ['paper-002', 'paper-007']
```

三个细节值得停下来看：

- **`NOT_FOUND` 是"有结果"**。它照样占一个位置，汇合不丢它，也不替它编一条记录。台账把它标成失败，`notes` 点名它，但停止原因是 `completed_with_failures` 而不是崩溃——流程走完了，只是有分支没拿到想要的东西。
- **模型步骤 2 次 ＝ 替身实际被调用 2 次**。台账不是"打算做几步"，而是"实际做了几步"。
- **汇合是 `code` 行**。谁保证"等齐"？不是模型，是这一行代码加上 07.1 的守卫。

同一段演示接着把一个分支换成抛异常（节选）：

```text
   2. [model] 失败 section:paper-002｜未取得有效结果（RuntimeError）
   3. [model] 失败 section:paper-007｜业务失败：NOT_FOUND
  模型步骤计数 = 2（一次执行只记一行，失败不重复计数）
```

此时汇合结果里两个键都还在：`paper-002` 是 `WORKER_FAILED`，`paper-007` 是 `NOT_FOUND`。记录里只留异常**类型名**，异常原文不进台账（07.4 讲这条脱敏边界）。

演示⑥是这一节的反面：**只收齐一份**。

```text
只收齐 1 份：['paper-002']｜要求 ('paper-002', 'paper-007')
  拒绝 IllegalTransition：事件 evidence_collected 的守卫全不成立
    状态 routed → routed（不变）｜累计拒绝 1 次
状态 = failed | 结束 = True | 转移 2 次 | 拒绝 1 次
状态路径 = intake → routed → failed
   2. intake --classified--> routed｜类别在允许表内，进入取证
   4. 拒绝：事件 evidence_collected 的守卫全不成立（状态仍是 routed）
   5. routed --evidence_timeout--> failed｜证据没等齐，显式失败
隔离复核表写入次数 = 0｜内容 = {}
```

半批证据**进不了评估**：守卫不成立，状态停在 `routed`；等不到就走 `evidence_timeout` 这条显式失败路径，而不是拿半批当齐全。注意写入次数是 0——失败路径不产生副作用。

同一段还演示了空要求：`required_evidence` 为空列表时守卫同样不成立。**"没有要求"不等于"已经齐全"**，否则一个空清单就能悄悄通过汇合检查。

## 循环结构：环要自带计数

`revising → evaluating` 是一个环。演示⑥把修正上限设为 2，实际输出：

```text
  第 1 次 needs_revision：iterations = 0 / 上限 2｜守卫选中的目标 = revising
  第 2 次 needs_revision：iterations = 1 / 上限 2｜守卫选中的目标 = revising
  第 3 次 needs_revision：iterations = 2 / 上限 2｜守卫选中的目标 = failed
状态路径 = intake → routed → evaluating → revising → evaluating → revising → evaluating → failed
```

第三次不是"被拒绝"，而是**守卫选中了另一行**：额度用尽时 `needs_revision` 合法地走向 `failed`。这比"拒绝并停在 evaluating"更好——它给了流程一个显式终态，读记录的人知道这是预算耗尽，而不是卡住。

Structured Loop 的价值就在这里：循环的入口、出口与次数上限都能从表上读出来。Arbitrary Cycles 做不到这一点，所以本章不实现它。

## 错误与改进对照

| 常见写法 | 会出什么问题 | 本章的改法 | 可核对的证据 |
|---|---|---|---|
| 拿到第一份结果就往下走 | 半批证据被当成齐全 | 等齐全部结果 ＋ 守卫做集合比较 | 演示⑥ `IllegalTransition` |
| 失败分支被丢掉 | 汇合结果看起来"全成功" | 失败也占位，`notes` 点名 | `sorted(result.output)` 含 `paper-007` |
| 把 `NOT_FOUND` 当崩溃 | 一个查不到的编号毁掉整批 | 业务失败与执行失败分开：`NOT_FOUND` vs `WORKER_FAILED` | 演示⑤两种 detail |
| 一个分支抛异常整批崩 | 其余结果丢失 | `_run_guarded()` 转成失败回执 | 两份结果都还在 |
| 边派边校验清单 | 派了一半才发现不合法，动作撤不回 | 整批校验后才执行 | `subtasks_invalid` 时替身被调用 0 次 |
| 失败时补记一行台账 | 一次调用被记成两次 | 一次执行一行，失败改这一行 | `model_calls == len(fetcher.calls)` |
| 空要求视为齐全 | 空清单悄悄通过 | `bool(required) and ...` | `test_empty_requirement_is_not_complete` |
| 环不带计数 | 无限修正 | 守卫带上限，额度用尽走向显式终态 | `iterations = 2 / 上限 2` → `failed` |
| 把顺序执行说成并发 | 读者以为测过并行竞态 | 明确声明：单进程顺序执行 | 见下方边界 |

## 适用边界

- **本示例不是真并发**。`parallel_section()` 在单进程里按顺序执行子任务，它实现的是"可并行"的**逻辑结构**与汇合规则。真正的并发调度、竞态、超时与任务级可靠执行归[第 27 章](../reliable-execution/README.md)；并行对延迟与成本的权衡也在那里（该章引用本章）。因此本章**不声称**验证了任何并发正确性。
- **子任务必须独立**。sectioning 的前提是分支之间不互相依赖。若 B 需要 A 的输出，那是顺序（Sequence）或编排（07.3），不是并行拆分。
- **只实现结构化汇合**。Multi-Choice、Structured Synchronizing Merge、Multi-Merge、Structured Discriminator 这些更复杂的汇合模式在模式页上有名字，本章不实现，也不声称覆盖。
- **显式终止**。本章要求声明终态；隐式终止（"没有活动分支就算结束"）在并行场景下容易与"分支还没启动"混淆，本章不用它。
- **汇合不判断内容对错**。它只保证"每份要求的结果都有位置、失败被标注"。证据内容是否可信、结论是否正确，不在这一层（07.4）。

## 练习与参考分析

**练习 1**：把 `paper-001` 的引用改成 `["paper-002", "paper-003", "paper-007"]`（改 `RECORDS` 即可），预测取证阶段的停止原因、汇合结果的键数，以及 `evidence_collected` 能不能通过守卫。

参考分析：三项都执行，`paper-007` 仍回 `NOT_FOUND`，所以停止原因仍是 `completed_with_failures`；汇合结果有 3 个键；守卫要求 3 个 id 都有位置，条件满足，可以进入 `evaluating`。**失败分支不阻止汇合**——它只被标注。若把 `paper-003` 从清单里去掉但保留在 `required_evidence` 里，守卫就不成立，这正是演示⑥的情形。

**练习 2**：演示⑤和⑥里，分别在哪一步会丢掉 `paper-007` 的位置？

参考分析：演示⑤会收到 `paper-007` 的 `NOT_FOUND` 回执。如果汇合时只保留成功项，它的位置就被过滤掉了。演示⑥只派出 `paper-002`，因此从一开始就没有 `paper-007` 的回执。两种情况都无法通过守卫。演示①的守卫使用原始论文记录中的引用清单，因此即使路由处理器漏报一项，取证范围仍覆盖原始清单。

**练习 3**：为什么 `cancel` 从四个非终态都指向同一个 `cancelled`，却不属于 Synchronization？

参考分析：这是 Simple Merge——四条**互斥**分支汇到一点，一次运行只会走其中一条，不需要"等齐"。Synchronization 要求多条**同时进行**的分支都到达。把两者混为一谈，就会给取消加上"等所有分支都取消完"的荒谬语义。

## 自检

1. `NOT_FOUND` 与 `WORKER_FAILED` 分别代表什么？为什么前者不阻止汇合？
2. "等齐"这条保证由哪两处代码共同承担？只靠其中一处够不够？
3. 本示例的"并行"验证了什么、没验证什么？

## 答辩追问

| 攻击点 | 回答 | 原理 |
|---|---|---|
| 一个分支失败了还叫"完成"？ | 叫 `completed_with_failures`：流程走完了，失败被显式标注并点名。把它说成 `completed` 才是问题。 | 停止原因要区分"走完"与"全部拿到想要的东西"。 |
| 等齐太慢，能不能先到先走？ | 可以，但那是另一种模式（例如判别器），需要显式声明并处理"迟到的结果怎么办"。本章选等齐，因为证据缺失会直接影响复核结论。 | 汇合规则是设计选择，必须写下来而不是默认。 |
| 顺序执行也敢叫并行模式？ | 实现的是逻辑结构与汇合规则，不是并发调度；正文明确声明了这一点，真并发归第 27 章。 | 模式描述的是控制流形状，与执行器是否并发是两件事。 |
| 循环有上限就够了吧？ | 上限要放在守卫里并走向显式终态，否则只是"拒绝后卡在原地"，读记录的人分不清是耗尽还是故障。 | 终止原因要可区分，才能事后归因。 |

## 参考与核对

- [Workflow Patterns：控制流模式](http://www.workflowpatterns.com/patterns/control/)：模式命名与分类。核对日期 2026-11-18；**仅 HTTP 可达，HTTPS 握手失败**；BPM-06-22 修订版 PDF 未获取。
- van der Aalst, W.M.P., ter Hofstede, A.H.M., Kiepuszewski, B., & Barros, A.P. (2003). *Workflow Patterns*. Distributed and Parallel Databases 14(1), 5–51. DOI [10.1023/A:1022883727209](https://doi.org/10.1023/A:1022883727209)。核对日期 2026-11-18：**卷期页码已核对，全文付费墙未读**。
- 完整实现：[workflow_patterns.py](./examples/workflow_patterns.py)；守卫与表：[state_machine.py](./examples/state_machine.py)、[workflow_samples.py](./examples/workflow_samples.py)。

上一节：[状态机基础](./state-machine-basics.md)。下一节：[经典工作流模式](./workflow-patterns.md)。