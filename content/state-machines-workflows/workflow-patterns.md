# 07.3 · 经典工作流模式

本节说清一件事：**认出四种常见的组织方式，并对每一种说清"模型做什么、代码做什么、什么时候必须停"**。模式是设计分类，不是合规清单。

想象一间餐厅。前台看菜单把客人分到不同窗口（routing）；两道互不依赖的菜由两个厨师同时做（sectioning）；同一道菜做三份、挑出一致的那份（voting）；主厨把一桌宴席拆成几道菜交给帮厨，最后自己汇总摆盘（orchestrator-workers）；试菜员尝一口提意见，厨房改，再尝，直到合格或打烊（evaluator-optimizer）。这五件事的组织方式不同，**但"谁决定下一步"和"什么时候停"都必须有人负责**——本节把这份责任落到代码上。

## 来源与它的边界

分类取自 Anthropic《Building effective agents》（[原文链接](https://www.anthropic.com/engineering/building-effective-agents)，2024-12-19 发布，核对日期 2026-11-18）。工作流与 Agent 的权威区分在[第 01.2 节](../agent-overview/workflow-vs-agent.md)，本节只回顾一句：

> "Workflows are systems where LLMs and tools are orchestrated through predefined code paths."
> "Agents, on the other hand, are systems where LLMs dynamically direct their own processes and tool usage, maintaining control over how they accomplish tasks."

原文对模式的定位很克制：

> "These building blocks aren't prescriptive. They're common patterns that developers can shape and combine to fit different use cases."

以及关于复杂度的建议：

> "we recommend finding the simplest solution possible, and only increasing complexity when needed. This might mean not building agentic systems at all."

**核对边界**：页面自带提示 "Note: Much of the tooling landscape described in this post has changed since December 2024."，并指向其后续文档；该后续链接的目标本章**未核验**，因此本节不沿用页面里的任何具体工具接口或代码示例，只使用它的模式分类与文字论断。第 01.2 节引用的是同一篇文章的 `/research/` 路径，两个路径在核对当日均返回 200；本章不修改其他章节的链接。

原文还列了第五种构件 **prompt chaining**："decomposes a task into a sequence of steps, where each LLM call processes the output of the previous one."（把任务分解成一串步骤，每次调用处理上一次的输出）。演示①用状态机将路由与取证串联起来，取证回执收齐后，由脚本扮演复核人传入通过事件。要观察生成和评估之间的反馈，运行演示⑨。

## 模式一：routing（路由）

> "classifies an input and directs it to a specialized followup task."

**分工**：模型只回答"这属于哪一类"；**走哪条路径由代码按允许表决定**。

案例里允许表是 `("复核", "补证")`，分类替身按虚构记录的状态查表：可借阅 → 复核，整理中 → 补证，已归档 → 归档（不在允许表）。两条路径的处理器类别刻意不同：

```python
HANDLER_KINDS = {"复核": KIND_CODE, "补证": KIND_MODEL}
```

"复核"路径由代码直接查记录给出引用清单；"补证"路径交给模型替身。演示④的实际输出（节选）：

```text
[paper-003｜可借阅] 停止原因 = completed
  台账类别 = ('validate_routing_table', 'classify', 'validate_category', 'handler:复核')｜模型步骤 1 次
[paper-004｜整理中] 停止原因 = completed
  台账类别 = ('validate_routing_table', 'classify', 'validate_category', 'handler:补证')｜模型步骤 2 次
[paper-006｜已归档] 停止原因 = unknown_category
  说明：分类 归档 不在允许表 ('复核', '补证')
```

同一件事走两条路径，台账上的模型步骤数不同（1 次 vs 2 次）——这就是 07.4 要讲的"哪些保证来自代码"可以指着记录回答。

**三条停止原因互不相同**：

| 停止原因 | 触发条件 | 模型调用次数 |
|---|---|---|
| `unknown_category` | 分类结果不在允许表 | 1（分类已发生） |
| `classifier_invalid` | 分类步骤抛异常，或返回的不是带 `category` 字符串的对象 | 1 |
| `routing_table_invalid` | 允许表里的类别没有合格处理器 | **0** |

最后一行是"先检查再执行"的又一次应用：表本身对不上时，连分类都不发起。

```text
模式 = routing | 停止原因 = routing_table_invalid | 完成 = False
模型步骤 0 次 | 代码步骤 1 次
  分类替身实际被调用次数 = 0
```

**为什么不设默认路径**：静默落到"默认处理"会把"模型没看懂"伪装成"已经处理了"。本章选择显式 `unknown_category`，让调用方决定是退回、转人工还是重试。

## 模式二：parallelization（并行化）

> "LLMs can sometimes work simultaneously on a task and have their outputs aggregated programmatically."

原文分两种子形态：

> Sectioning: "Breaking a task into independent subtasks run in parallel."
> Voting: "Running the same task multiple times to get diverse outputs."

### sectioning（分段）

07.2 已经完整讲过：独立子任务、等齐全部结果（含失败结果）、代码汇合、守卫兜底。这里只补一条判据——**子任务之间不能互相依赖**。若 B 需要 A 的输出，那是顺序或编排，不是分段。

### voting（投票）

同一任务跑 `times` 次，**严格多数**才采纳：`best * 2 > times`。计票是代码步骤。演示⑦的实际输出（节选）：

```text
虚构语料自带的事实 = 不能借阅（真实系统里这种对照往往拿不到）
[2:1 严格多数] 停止原因 = completed｜输出 = "不能借阅"
  说明：票数 2/3
  与事实对照 = 一致
[1:1 平票] 停止原因 = no_majority｜输出 = null
  说明：没有严格多数：{'"不能借阅"': 1, '"能借阅"': 1}
[全票一致但与事实相反] 停止原因 = completed｜输出 = "能借阅"
  说明：票数 3/3
  与事实对照 = 不一致
```

三条边界必须一起读：

1. **平票不随便挑一个**。`no_majority` 是显式停止，输出为 `None`，交给调用方决定。
2. **多数按总次数算，不按有效票算**。3 次里 2 次成功且标签相同、第 3 次失败，仍然满足 `2*2 > 3` 而被采纳（测试 `test_two_of_three_is_majority_of_all_runs` 钉住这条，台账里写着 `有效票 2/3`）。这是一个**设计选择**：它意味着一次失败不会自动否决多数，但也意味着"有效票很少时仍可能采纳"。要更保守就把规则改成按有效票计，并显式写下来。
3. **投票不保证正确**。三次都错也会全票通过。示例里之所以能指出"不一致"，是因为虚构语料自带事实；真实系统里这种对照往往拿不到——这正是原文强调每步要从环境取得 "ground truth" 的原因（见本节末尾）。

配置不合法（`times` 不是 ≥2 的整数）时停止原因是 `vote_config_invalid`，替身被调用 **0** 次。

## 模式三：orchestrator-workers（编排－执行）

> "a central LLM dynamically breaks down tasks, delegates them to worker LLMs, and synthesizes their results."

**注意原文里的 dynamically**：中心模型动态拆解任务，意味着计划**不可预先穷举**。这与固定工作流的边界正在此处模糊，也是本章把校验与上限放在代码里的理由——计划越是动态，越需要一道不依赖模型的关卡。

本章的实现顺序是：模型给计划 → **代码整批校验** → 派 worker → 收齐结果 → 模型综合 → 代码校验综合回执。演示⑧的实际输出（节选）：

```text
模式 = orchestrator-workers | 停止原因 = completed_with_failures | 完成 = True
模型步骤 5 次 | 代码步骤 2 次
   1. [model] ok plan｜
   2. [code ] ok validate_plan｜3 个子任务合格
   3. [model] ok worker:paper-001｜成功回执
   4. [model] ok worker:paper-002｜成功回执
   5. [model] 失败 worker:paper-007｜业务失败：NOT_FOUND
   6. [model] ok synthesize｜
   7. [code ] ok validate_synthesis｜
  说明：worker paper-007 失败
  综合输出 = {"data": {"collected": ["paper-001", "paper-002"], "missing": ["paper-007"], "note": "综合只使用收齐的回执，不补写缺失内容"}, "ok": true}
```

计划不合格时**一个 worker 都不派**：

```text
[计划超出上限] 一个 worker 都不派：
  停止原因 = worker_budget｜worker 实际被调用 0 次
  说明：计划超出 worker 上限 3，整批不派
```

| 停止原因 | 触发条件 | worker 实际调用 |
|---|---|---|
| `worker_budget` | 子任务数超过 `max_workers` | 0 |
| `plan_invalid` | 计划不是对象／子任务为空／id 重复／instruction 为空／计划步骤抛异常 | 0 |
| `config_invalid` | `max_workers` 不是 ≥1 的整数 | 0（连计划都不发起） |
| `completed_with_failures` | 有 worker 失败，或综合返回失败或不合格的回执 | 全部派完 |

最后一行有个容易忽略的分支：**综合回执不合格或声明失败时，输出是 `None`，综合步骤也会记为失败**，停止原因仍是 `completed_with_failures`——worker 的活确实干完了，但这次运行没有可信输出。把它记成 `completed` 会让调用方拿到一个空成功。

## 模式四：evaluator-optimizer（评估－优化）

> "one LLM call generates a response while another provides evaluation and feedback in a loop."

**分工**：一个调用生成，另一个调用评估；**代码判结构与轮次**。评估结论必须是 `{"verdict": "accept"|"revise", "gaps": [...]}`，每条缺口都必须是非空字符串。`accept` 可带空列表，`revise` 必须列出至少一个缺口——否则下一轮只是重掷骰子。

案例是给 `paper-001` 写复核草稿，四个字段都要有非空值：`paper_id`、`status`、`evidence_ids`、`conclusion`。生成替身第一稿故意漏掉 `evidence_ids`，只有被点名缺口才补上。演示⑨的实际输出（节选）：

```text
模式 = evaluator-optimizer | 停止原因 = completed | 完成 = True
模型步骤 4 次 | 代码步骤 3 次
  说明：第 2 轮通过评估
  生成替身收到的反馈序列 = [(), ('缺少 evidence_ids',)]
  独立代码检查 missing_fields = ()
```

反馈确实改变了下一轮的输入（第一轮空元组，第二轮带着缺口），这是"循环有效"的最小证据。三条失败路径：

```text
[评估一直要求修正] 轮次用尽就显式停止：
  停止原因 = revision_budget｜模型步骤 4 次｜代码步骤 3 次
  停止时草稿仍缺字段 = ('evidence_ids',)（停下来不等于稿子合格）
[revise 却不给缺口] 下一轮只是重掷骰子，判为不可用：
  停止原因 = evaluator_invalid｜模型步骤 2 次
```

`revision_budget` 那一行是本节最重要的一句：**停下来不等于合格**。轮次上限保证的是"不会无限转"，不是"输出可用"。调用方必须自己检查输出，或者把它交还用户。

## 反模式：生成者兼任评估者

演示⑩把评估入口换成"无条件接受自己的稿子"：

```text
模式 = evaluator-optimizer | 停止原因 = completed | 完成 = True
模型步骤 2 次 | 代码步骤 2 次
  草稿 = {"conclusion": "待复核人确认", "paper_id": "paper-001", "status": "可借阅"}
  独立代码检查 missing_fields = ('evidence_ids',)
```

台账形状与正常路径**一模一样**（generate:1 ＋ evaluate:1），停止原因同样是 `completed`，但草稿缺字段。差别不在循环形状，而在评估是否独立、判据是否可核对。

这条边界要写清楚：**代码能校验结构与轮次，不能证明两个模型调用真的互相独立**。同一个模型、同一段提示、同一份上下文，即使分成两次调用，也可能共享同样的盲点。独立性要靠人把判据分开写（不同的检查清单、不同的证据来源，必要时不同的模型），并留下可核对的检查——例如常规评估替身 `RuleEvaluator` 使用 `missing_fields()`。演示⑩的自批替身直接接受草稿，调用方再用同一个字段检查，发现缺失的 `evidence_ids`。

## 错误与改进对照

| 反模式 | 会出什么问题 | 本章的改法 |
|---|---|---|
| 路由设静默默认路径 | "没看懂"被伪装成"已处理" | 显式 `unknown_category` |
| 分类结果直接当路径用 | 模型可以发明一条不存在的路径 | 代码按允许表校验，表不合法连分类都不发起 |
| 投票平票时取第一个 | 结果依赖调用顺序 | `no_majority` 显式停止 |
| 把全票一致当正确 | 三次都错也全票通过 | 与环境事实对照；拿不到事实就明说无法判定 |
| 边派 worker 边校验计划 | 派了一半发现不合法，动作撤不回 | 整批校验后才派 |
| 综合时补写缺失内容 | 缺失被编造填平 | `missing` 如实列出，不补写 |
| `revise` 不带缺口 | 下一轮只是重掷骰子 | 判为 `evaluator_invalid` |
| 修正轮次无上限 | 无效自我循环 | 硬上限 ＋ `revision_budget` 显式终态 |
| 生成者兼评估者 | 第一轮就"通过"，缺字段照样输出 | 判据分离 ＋ 独立代码检查 |
| 一上来就搭多 Agent 编排 | 成本与延迟上升，错误会累积 | 先问最简方案够不够（原文 simplicity 建议） |

## 适用边界

- **模式不是规范**。原文说它们不是规定式的；本章实现四种加一个 chaining 实例，不声称覆盖全部工作流设计。
- **不是并发验证**。所有"并行"都在单进程里顺序执行，验证的是逻辑结构与汇合／计票规则。并发调度与并行对延迟／成本的权衡归[第 27 章](../reliable-execution/README.md)。
- **多 Agent 编排归[第 21 章](../multi-agent/README.md)**。本节的 orchestrator-workers 是**一个程序内的多个模型调用**，不涉及多个自主 Agent 之间的分工、委派与交接。
- **框架如何承载这些模式归[第 17 章](../agent-frameworks/README.md)**；本节手写，目的是让每条保证指得到代码。
- **任务级规划与反思归[第 08 章](../planning-reflection/README.md)**。本节的"计划"是一次拆解输出加代码校验，不实现计划跟踪、动态重规划或反思策略。
- **评估与验证的系统方法归[第 25 章](../evaluation/README.md)**。本节的评估替身按写死的字段清单判断，它是一个可核对的判据示例，不是评测集，也不证明任何真实模型的评估质量。
- **成本优化归[第 29 章](../cost-latency-model-strategy/README.md)**。原文提醒 "Agentic systems often trade latency and cost for better task performance"，以及 "The autonomous nature of agents means higher costs, and the potential for compounding errors."；本章只数调用次数，不谈计费精度。

关于"每步取得环境事实"，原文的说法是：

> "it's crucial for the agents to gain 'ground truth' from the environment at each step (such as tool call results or code execution) to assess its progress."

以及关于停止条件：

> "it's also common to include stopping conditions (such as a maximum number of iterations) to maintain control."

本章把这两句落成具体机制：守卫只读代码核实过的事实（07.1／07.2），每个模式都有登记过的停止原因与硬上限（本节）。

## 练习与参考分析

**练习 1**：三个需求各选一种组织方式，并说明理由。(a) 把已给定的五篇摘要改写成中文简介；(b) 把一批待处理记录按类型分到三条固定处理线；(c) 一份草稿要反复改到满足一张明确的检查清单。

参考分析：(a) **一次调用或固定顺序流程就够**——输入齐全、没有运行中选路的需要，原文的 simplicity 建议直接适用；套 evaluator-optimizer 只会增加调用与延迟。(b) **routing**：分类交给模型，路径由允许表决定，未知类别显式停止。(c) **evaluator-optimizer**：检查清单必须独立于生成者，`revise` 要带具体缺口，轮次要有硬上限，并且要接受"轮次用尽仍不合格"这个结局。

**练习 2**：投票 5 次，结果是 3 次"甲"、1 次"乙"、1 次失败。会被采纳吗？如果改成 2 次"甲"、2 次"乙"、1 次失败呢？

参考分析：第一种 `3*2 = 6 > 5`，采纳"甲"（有效票 4/5）。第二种最高票 2，`2*2 = 4 ≤ 5`，`no_majority`。注意失败的那一次**计入分母**：它让多数门槛更难达到，这是保守的方向。

**练习 3**：把 `max_workers` 设为 3，计划给出 4 个子任务。会发生什么？如果改成"先派前 3 个、丢掉第 4 个"呢？

参考分析：本章返回 `worker_budget`，worker 实际调用 0 次。"先派前 3 个"看起来更省事，但它悄悄改变了任务范围：综合结果会缺一份证据，而调用方以为计划被完整执行了。要截断就必须显式记录"计划被截断、哪一项未执行"，并让停止原因反映这件事——本章选择不截断。

## 自检

1. routing 里模型负责什么、代码负责什么？为什么未知类别不设默认路径？
2. 投票全票一致能推出结论正确吗？示例里凭什么能指出它错了？
3. `revision_budget` 停下来时，输出算合格吗？调用方该做什么？
4. 生成者与评估者分成两次调用，就一定独立吗？代码能证明这件事吗？

## 答辩追问

| 攻击点 | 回答 | 原理 |
|---|---|---|
| 用了 evaluator-optimizer 就等于有质量保证？ | 不。演示⑩里生成者兼评估者，台账形状一样、停止原因一样，草稿照样缺字段。保证来自判据分离与独立检查。 | 循环形状不产生正确性。 |
| 这不就是 Anthropic 那套模式的照搬？ | 分类取自该文，但原文明说这些构件不是规定式的；本章只实现四种，并把校验、上限与停止原因落到代码，页面里的工具接口一律不沿用（页面自带生态已变化提示）。 | 引用分类不等于采纳规范。 |
| orchestrator-workers 不就是多 Agent？ | 本节是一个程序内的多个模型调用，计划由代码校验、worker 无自主决策权。多 Agent 的分工与交接归第 21 章。 | 调用次数与角色数量不决定自主性。 |
| 模式这么多，是不是越复杂越好？ | 原文建议先找最简方案，必要时才增加复杂度，甚至可能根本不该建 Agent 系统。练习 1(a) 就是这个答案。 | 复杂度要用任务需求换，不是用架构美感换。 |

## 参考与核对

- [Anthropic：Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)：模式分类与全部英文引文。2024-12-19 发布，核对日期 2026-11-18（HTTP 200，无跳转）。页面自带生态已变化提示；其指向的后续文档目标**未核验**。
- 完整实现：[workflow_patterns.py](./examples/workflow_patterns.py)；案例与演示④⑦⑧⑨⑩：[workflow_samples.py](./examples/workflow_samples.py)；测试：[test_workflow.py](./examples/test_workflow.py)。

上一节：[分支、并行与汇合](./branch-parallel-merge.md)。下一节：[确定步骤与模型步骤](./deterministic-vs-model-steps.md)。