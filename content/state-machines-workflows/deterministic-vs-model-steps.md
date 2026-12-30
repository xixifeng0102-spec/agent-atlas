# 07.4 · 确定步骤与模型步骤

本节说清一件事：**把每一步标成"代码确定"还是"模型生成"，让"哪些保证来自代码"可以指着台账回答**，而不是靠形容词。

想象档案室的两种工作。盖章规则是确定的：哪个章遇到哪张申请单可以换成哪个章、一份卷宗只能盖一次"已复核"——这些写在柜台的规程里，换谁来都一样。判断"这份档案属于哪一类"却需要有人看内容，不同的人可能给出不同答案。台账上这两栏分开记，事后才能回答"这次出错是规程没写清，还是看内容的人看错了"。

[第 01.2 节](../agent-overview/workflow-vs-agent.md)已经给过定义，本节直接沿用：**确定性步骤**是规则固定、同样输入和条件下结果可预测的程序步骤；**模型步骤**是通过模型生成或判断的步骤，其输出可能变化。那一节还提醒了一件容易被忽略的事：**固定控制流不保证所有模型结果一致**。本章的台账就是把这句话变成可核对的记录。

## 台账：每一步都有类别、结果与序号

`StepLedger` 只有四个字段加一个序号（完整实现见 [workflow_patterns.py](./examples/workflow_patterns.py)）：

```python
ledger.record(kind, name, ok=True, detail="")
# kind 只能是 "code" 或 "model"；返回这一行，之后可以改它的 ok／detail
```

配套三个查询：`count(kind)` 数步数、`names(kind)` 列名字、`failed()` 列出失败步骤。`PatternResult` 把它们汇总成 `model_calls`、`code_steps`、`stop_reason`、`notes`。

演示①整条流水线的台账是这 8 行（实际输出）：

```text
   1. [code ] ok validate_routing_table｜允许表 ('复核', '补证')
   2. [model] ok classify｜
   3. [code ] ok validate_category｜category=复核
   4. [code ] ok handler:复核｜成功回执
   5. [code ] ok validate_subtasks｜2 个子任务
   6. [model] ok section:paper-002｜成功回执
   7. [model] 失败 section:paper-007｜业务失败：NOT_FOUND
   8. [code ] ok aggregate｜汇合 2 份结果
合计：模型步骤 3 次，代码步骤 5 次
```

逐行读它保证了什么：

| 行 | 类别 | 这一步保证的事 | 它**不**保证的事 |
|---|---|---|---|
| 1 | code | 允许表里每个类别都有合格处理器 | 分类结果一定落在表内 |
| 2 | model | 无（这是判断，可能错） | 类别一定正确 |
| 3 | code | 类别在允许表内，否则显式停止 | 类别与内容真的匹配 |
| 4 | code | 引用清单直接来自记录，可核对 | 记录本身在真实世界里成立 |
| 5 | code | 子任务清单整批合格，否则一个都不执行 | 每个子任务都会成功 |
| 6 | model | 无 | 取回的内容可信 |
| 7 | model | 无；但**失败被如实标注** | 这个编号存在 |
| 8 | code | 两份结果都有位置，失败不丢 | 证据内容足以支持复核结论 |

第 3 行是本章的核心分工：**模型可以提议，代码决定是否接受**。分类错了会落到 `unknown_category` 或被允许表挡住，而不是变成一条不存在的路径。第 8 行同理：汇合保证"齐"，不保证"对"。

## 回执契约：不合格的输出不许当成功往下传

本章的执行入口（处理器、子任务、worker、生成者）统一返回一种**回执**：

```python
{"ok": True, "data": ...}                                  # 成功
{"ok": False, "error": {"code": "...", "message": "..."}}   # 失败
```

`check_receipt()` 的判据是四条，全部由代码判定：

1. 必须是对象，且 `ok` 是**布尔值**（`"true"`、`1`、`None` 都不算）。
2. 成功必须有 `data` **键**。值可以是 `None`／空串／空列表／空对象——"查到了但内容为空"是合法结果；**缺键**才是契约破损。
3. 失败必须有登记过的错误码与非空消息。本章只登记两个码：`NOT_FOUND`（业务结果：查的东西不存在）与 `WORKER_FAILED`（执行结果：该分支没取得有效回执）。
4. 整个回执必须能安全编码成 JSON（集合、`NaN`、`Infinity` 都不行）。

不合格的回执被 `_run_guarded()` 转成 `WORKER_FAILED`，**而不是当成空成功**。演示⑤里那个"成功信封缺 `data`"的分支就是这样被拦下的：

```text
[成功信封缺 data] 不合格回执不许当成成功往下传：
  停止原因 = completed_with_failures｜paper-007 的结果 = {"error": {"code": "WORKER_FAILED", "message": "该分支未取得有效结果。"}, "ok": false}
  台账里的失败步骤 = ('section:paper-007',)
```

`NOT_FOUND` 与 `WORKER_FAILED` 的区分值得反复强调：前者是**查过了、确实没有**，后者是**没拿到可信结果**。把前者当崩溃会让一个不存在的编号毁掉整批；把后者当前者会让程序以为"查过了"，而其实什么都没查到。

## 记账要诚实：一次执行一行

`_run_guarded()` 先记一行，再执行；失败时**改这一行**，不追加新行：

```python
step = ledger.record(kind, name)
try:
    result = check_receipt(fn(payload))
except Exception as exc:
    step["ok"] = False
    step["detail"] = f"未取得有效结果（{type(exc).__name__}）"
    return error_result("WORKER_FAILED", "该分支未取得有效结果。")
```

这条规则可以被测试钉住：`model_calls` 必须等于替身**实际被调用次数**。演示⑤里一个分支抛异常，台账仍是 2 次模型步骤，替身也确实被调用 2 次。若失败时补记一行，账上就会变成 3 次——读记录的人会以为多调用了一次模型，成本与归因都跟着错。

**脱敏边界**：记录里只留异常**类型名**，异常原文不进台账、不进结果。整个演示运行只往 `stderr` 写 4 行 `替身内部错误类型：RuntimeError`（演示④分类抛异常、演示⑤取证抛异常、演示⑧worker 抛异常、演示⑨评估抛异常）。这样做是因为异常原文可能带出路径、参数片段或内部细节；类型名足以归因，原文留给本地日志。本章不输出任何凭据，也不声称取得模型的隐藏思维链。

## 停止原因：13 种，各自意味着什么

所有停止原因都在 `STOP_REASONS` 里登记，未登记的字符串会被拒绝。`completed` 属性**只**对前两种为真：

| 停止原因 | 含义 | 算完成 | 输出 |
|---|---|---|---|
| `completed` | 正常走完 | 是 | 合格回执／采纳的标签／通过评估的草稿 |
| `completed_with_failures` | 走完了，但有分支或 worker 失败，或综合返回失败或不合格的回执 | 是 | 可能有。综合步骤失败时为 `None` |
| `unknown_category` | 分类不在允许表 | 否 | `None` |
| `classifier_invalid` | 分类步骤异常或结构不合格 | 否 | `None` |
| `routing_table_invalid` | 允许表与处理器对不上（分类未发起） | 否 | `None` |
| `subtasks_invalid` | 子任务清单不合法（一个都没执行） | 否 | `None` |
| `vote_config_invalid` | 投票次数配置不合法（一次都没跑） | 否 | `None` |
| `no_majority` | 没有严格多数，或没有有效票 | 否 | `None` |
| `plan_invalid` | 计划不合法（一个 worker 都没派） | 否 | `None` |
| `worker_budget` | 计划超出 worker 上限（整批不派） | 否 | `None` |
| `evaluator_invalid` | 生成步骤失败或评估结论不可用 | 否 | 生成失败或评估抛出异常时为 `None`。评估结论格式无效时保留当前草稿 |
| `revision_budget` | 修正轮次用尽仍未通过评估 | 否 | 最后一轮草稿，**未通过评估** |
| `config_invalid` | 模式参数不合法（连第一步都没发起） | 否 | `None` |

读这张表要注意两件事。第一，**"算完成"不等于"输出合格"**：`completed_with_failures` 算完成，但输出可能是 `None`。第二，**"不算完成"也可能有输出**：`revision_budget` 会留下最后一轮草稿供人查看，但它没有通过评估，调用方不能直接拿去用。

测试 `test_every_stop_reason_is_reachable` 用 13 个真实场景覆盖这张表，确保没有"声明了却永远走不到"的死常量。

## 副作用：写一次，且停止撤销不了

本章唯一的写操作是 `evaluating --accepted--> reviewed` 上的动作，落点是一个**隔离的内存复核表**（`ReviewTable`），不接触任何真实业务数据、不发消息、不调用系统命令。

保证来自两处结构，而不是一个"已经写过"的标志：

- **终态无出边**（构造期强制）＋ 运行期 `TerminalState`：`reviewed` 之后任何事件都被拒绝，动作不会再跑。
- **动作只在转移上执行**：拒绝不改状态、不执行动作、不写进入／退出动作（测试 `test_refusal_does_not_run_action_or_hooks`）。

演示①在终态再发一次 `accepted`，写入次数仍是 1。但这条保证的范围要说清：它管的是"这台状态机不会再触发第二次写入"，**它撤销不了已经写下的那一行**，也管不到别的进程或别的代码路径。取消同理——`cancel` 是事件，只能在两次 `fire()` 之间被处理；已经写入的行不会因为取消而消失（测试 `test_cancel_after_write_cannot_undo_it`）。

## 代码证明不了的三件事

1. **语义正确性**。投票可以全票通过一个错误答案（演示⑦：输出"能借阅"，而虚构语料的事实是"不能借阅"）。代码能计票，不能判断票的内容对不对。
2. **评估的独立性**。台账上 `generate:1` 与 `evaluate:1` 两行，无法证明这两次调用真的用了不同判据。演示⑩里生成者兼评估者，第一轮就 `completed`，而独立代码检查 `missing_fields()` 仍报 `('evidence_ids',)`。
3. **真实模型的行为**。本章所有模型入口都是**规则化替身**，规则写在 `workflow_samples.py` 里。152 项测试证明的是执行端逻辑符合本章列出的规则，不证明任何真实模型会分类正确、评估独立或投票可信。

第 3 点也解释了本章为什么不含任何模型调用代码：机制层的规则可以离线逐条覆盖，模型会不会选对不能。要接真实模型，把替身换成第 04 章那样的接口调用即可——入口都是传进来的可调用对象，机制层不认识任何具体替身（测试 `test_model_entries_are_injected_not_imported` 断言两个机制层只依赖标准库 `json`）。

## 错误与改进对照

| 常见写法 | 会出什么问题 | 本章的改法 | 可核对的证据 |
|---|---|---|---|
| 模型输出直接写库 | 分类错误变成既成事实 | 先过允许表与守卫 | `validate_category` 是 code 行 |
| 成功信封缺 `data` 也当成功 | 空成功往下传 | 契约拒绝 → `WORKER_FAILED` | 演示⑤该分支的结果 |
| 失败时补记一行台账 | 一次调用记成两次 | 一次执行一行，失败改这一行 | `model_calls == len(fetcher.calls)` |
| 异常原文进记录 | 可能带出路径与参数片段 | 只留类型名 | `stderr` 只有 4 行类型名 |
| 把 `NOT_FOUND` 当崩溃 | 一个不存在的编号毁掉整批 | 业务失败与执行失败分码 | 两种 detail 并存 |
| 停止原因随手写字符串 | 事后无法归因 | 登记表 ＋ 未登记即拒绝 | `test_unregistered_stop_reason_rejected` |
| "停下来就是合格" | 未通过评估的草稿被直接使用 | `revision_budget` 不算完成，输出标注未通过 | 演示⑨缺字段仍在 |
| 用"已写过"标志防重复 | 标志可能被忘记检查 | 终态无出边 ＋ 动作只挂在转移上 | 写入次数仍为 1 |
| 以为台账能证明评估独立 | 自我评估被当成质量保证 | 判据分离 ＋ 独立代码检查 | 演示⑩ `missing_fields` |
| 把确定性步骤当成"模型输出也会一致" | 高估了控制流给出的保证 | 01.2 的提醒：固定控制流不保证模型结果一致 | 台账里 model 行不承诺正确 |

## 适用边界

- **权限与审批归[第 16 章](../human-collaboration-ux/README.md)与[第 24 章](../security-permissions/README.md)**。本章的写操作只在隔离内存里，不涉及真实授权；"谁批准这次写入"不在本节范围。
- **持久化与中断恢复归[第 14 章](../session-state/README.md)**。台账与状态都在内存里，进程结束就没了。
- **追踪与归因的系统方法归[第 26 章](../tracing-debugging/README.md)**。本章的台账是最小可核验记录，不是分布式追踪。
- **评估与验证归[第 25 章](../evaluation/README.md)**。`missing_fields()` 是一个可核对判据的示例，不是评测集。
- **成本优化归[第 29 章](../cost-latency-model-strategy/README.md)**。本章只数步骤，不模拟任何厂商的计费精度。
- **任务级可靠执行归[第 27 章](../reliable-execution/README.md)**。本章不实现重试策略、并发调度或分布式取消。

## 练习与参考分析

**练习 1**：给下面这段流程标 `code`／`model`，并指出哪一步的保证最容易被高估。
(a) 读取记录状态；(b) 判断记录属于哪一类；(c) 检查类别在允许表内；(d) 按类别取引用清单；(e) 生成复核结论草稿；(f) 检查草稿四个字段非空；(g) 写入复核表。

参考分析：code／model／code／code／model／code／code。最容易被高估的是 (f)：它只保证**结构完整**，不保证结论正确。演示⑩正是这一步被绕过的样子——评估者无条件接受，结构检查若也交给同一个判断者，缺字段就一路写进了 (g)。其次是 (b)：分类是模型步骤，它的正确性没有任何代码保证，只有 (c) 的允许表兜底。

**练习 2**：如果把 `check_receipt()` 的第 2 条改成"成功必须有非空 `data`"，会误伤哪种合法结果？

参考分析：会误伤"查到了但内容为空"——例如某条记录的引用清单本来就是空列表（`paper-003` 就是这样）。空列表是合法业务结果，缺键才是契约破损。把两者混为一谈，会让一批正常记录被记成 `WORKER_FAILED`，进而把 `completed` 变成 `completed_with_failures`，归因全错。

**练习 3**：为什么台账里 `classify` 这一行的 `detail` 是空的，而 `validate_category` 那行写着 `category=复核`？

参考分析：`classify` 是模型步骤，机制层不替它解释判断依据（也不声称取得隐藏推理）；它只记录"这一步发生了、结果可用与否"。`validate_category` 是代码步骤，判据与输入都可以如实写下来。**能写清判据的只有代码步骤**——这本身就是两栏分开记的理由。

## 自检

1. 台账里 `model_calls` 与替身实际被调用次数为什么必须相等？失败时补记一行会造成什么误读？
2. 成功回执缺 `data` 键与 `data` 为空列表，分别该怎么处理？为什么？
3. `revision_budget` 停下来时留下的草稿能直接用吗？谁负责判断它合格？
4. 代码能证明"生成者与评估者互相独立"吗？如果不能，靠什么？

## 答辩追问

| 攻击点 | 回答 | 原理 |
|---|---|---|
| 台账不就是打日志？ | 它把每一步分成 code／model 两类，并让"哪些保证来自代码"可核对；还钉住一次执行一行、失败不重复计数。普通日志不承诺这些。 | 记录的价值在于可核对的分工与计数。 |
| 结构检查通过就等于质量合格？ | 不。演示⑩结构检查被绕过时草稿缺字段；即使检查通过，也只保证四个字段非空，不保证结论正确。 | 结构判据与语义判据是两层。 |
| 只留异常类型名，出问题怎么查？ | 类型名足以归因到分支与失败种类；原文留给本地日志。把原文写进面向学习者的记录，可能带出路径与参数片段。 | 脱敏与可归因要同时满足。 |
| 152 项测试全绿，能说明这套工作流可靠吗？ | 只能说明执行端逻辑符合本章列出的规则。它不证明任意输入下都正确，更不证明真实模型的分类、评估或投票质量。 | 测试覆盖的是规则，不是世界。 |

## 参考与核对

- [第 01.2 节：固定流程与自主决策](../agent-overview/workflow-vs-agent.md)：确定性步骤与模型步骤的定义、"固定控制流不保证所有模型结果一致"。
- [第 04.4 节](../model-api-structured-output/structured-output.md)与[第 04.5 节](../model-api-structured-output/validation-and-errors.md)：结构化输出与校验、解析失败与接口错误——把替身换成真实模型调用时的前置知识。
- [Anthropic：Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)：每步从环境取得 "ground truth" 与设置停止条件的建议（引文见 07.3）。核对日期 2026-11-18。
- 完整实现：[workflow_patterns.py](./examples/workflow_patterns.py)、[state_machine.py](./examples/state_machine.py)；案例：[workflow_samples.py](./examples/workflow_samples.py)；测试：[test_workflow.py](./examples/test_workflow.py)。

上一节：[经典工作流模式](./workflow-patterns.md)。返回[本章导读](./README.md)。