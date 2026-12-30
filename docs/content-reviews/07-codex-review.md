# 第 07 章「状态机与工作流」首轮复核

2026-11-19。结论为退回修订。四节与大纲对应，可以保留现有结构。发布前要让贯穿案例、失败处理和教材中的保证一致。

## 需要修订

| 优先级 | 实际行为 | 修订与验收 |
|---|---|---|
| 高 | 07.1 称取证要求已被代码核实。演示①先从论文原始记录取得两条引用，随后用处理器的输出覆盖整份要求。处理器少给出 `paper-007` 时，取证与守卫都按缩短后的同一份清单工作，最后确实写了一次「已复核」，记录里只有 `paper-002`。见 [案例第 481 行](../content-drafts/state-machines-workflows/examples/workflow_samples.py#L481) 和 [07.1](../content-drafts/state-machines-workflows/state-machine-basics.md)。 | 用论文原始引用独立确定必须收齐的编号。若接纳处理器提供的类别和清单，先核对类别、数据形状与必需编号。漏项时显式停止，或按可信清单补齐后再评估。验收应查看实际写入的证据 ID。 |
| 高 | 综合步骤返回结构合法的失败回执，且所有 worker 成功时，整批得到 `completed`，台账零失败。生成步骤返回正常的失败信封时，取 `draft["data"]` 抛错，评估器实际调用 0 次，台账却多算 1 次模型调用并把失败归给评估器。若失败信封还带有 `data`，甚至能以失败草稿完成。见 [综合第 353 行](../content-drafts/state-machines-workflows/examples/workflow_patterns.py#L353) 与 [生成第 388 行](../content-drafts/state-machines-workflows/examples/workflow_patterns.py#L388)。 | 分别处理回执结构与执行结果。综合失败应有失败步骤和相应停止原因。生成失败应在生成步骤停止。用计数替身断言评估器调用 0 次，并核对成功、业务失败、坏回执三条路径。 |
| 高 | 导读鼓励修改引用关系。把演示论文的引用换成空列表或重复编号，分段函数按约定返回 `subtasks_invalid`，上层却对空输出取长度而抛出 `TypeError`。将状态改成已有的「已归档」，路由返回 `unknown_category`，上层也会直接取空输出的下标。见 [贯穿案例第 478 行](../content-drafts/state-machines-workflows/examples/workflow_samples.py#L478)。 | 路由和取证各自检查停止原因，走明确的业务终态。按本章当前的空要求策略，此路径写入应为 0。用空引用、重复引用及未知类别核对终态和写入次数。 |
| 中 | 路由表里类别存在、处理器为 `None` 时，预检通过并调用一次分类器，最后显示路径执行失败。07.3 承诺这类配置错误在分类前拦住。见 [路由第 187 行](../content-drafts/state-machines-workflows/examples/workflow_patterns.py#L187)。 | 预检时核对可调用性。分类器调用 0 次，停止原因应为 `routing_table_invalid`。 |

## 需要同步的教学表述

- 07.3 将演示①称为「分类 → 取证 → 评估」的 prompt chaining 实例。演示取证后直接手工触发 `accepted`，没有评估步骤决定是否退回。可保留手工事件以演示状态转移，并在导读、07.3 和演示标题说明是谁提供通过事件。若保留自动评估的教学目标，应展示同一入口在不同证据下产生通过与退回两条轨迹。[演示第 490 行](../content-drafts/state-machines-workflows/examples/workflow_samples.py#L490) · [Anthropic 对 prompt chaining 的定义](https://www.anthropic.com/research/building-effective-agents)
- 07.3 声称 `missing_fields()` 独立于评估者，但常规 `RuleEvaluator` 直接调用它。独立对照成立于演示⑩的无条件自批替身。07.2 练习 2 也请区分演示⑤和⑥：⑥只发起了对 `paper-002` 的请求，根本没有可被过滤掉的 `paper-007` 回执。[评估器](../content-drafts/state-machines-workflows/examples/workflow_samples.py#L287) · [07.2 练习](../content-drafts/state-machines-workflows/branch-parallel-merge.md#L146)
- 07.1 的「无副作用询问」依赖守卫只读。以会向上下文列表追加元素的守卫调用一次 `can_fire()`，上下文会改变。说明守卫必须是无副作用的谓词，并修订源码允许守卫修改上下文的注释。07.3 关于评估结论必须带 `gaps` 的说明也需与校验统一，目前只返回 `{"verdict":"accept"}` 就能通过。[守卫调用](../content-drafts/state-machines-workflows/examples/state_machine.py#L155) · [结论校验](../content-drafts/state-machines-workflows/examples/workflow_patterns.py#L404)

## 复跑结果

- 九个交付文件的哈希前缀全部与交接记录一致。Python 原有 152 项测试通过。示例连续两次标准输出相同，均为 311 行，标准错误 4 行。五份 Markdown 的输出节选均能逐行找到，按未来正式目录布局解析的相对文件路径均存在。
- 独立反例运行命令为 `python3 -B docs/content-reviews/07-review-regressions.py`。本版结果为 4 个断言失败、1 个未处理异常。修订后请重跑原套件和[这组反例](./07-review-regressions.py)。
- 范围为草稿与离线示例，本轮没有发布第 07 章。涉及模型质量的结论需另行验证。

## 第 06 章评分校准附件

交接记录同时提到了第 06 章。现有原始记录的模式为 dry，A、B 两版均被替身判为完全掌握，首次奖励给了 A。这能证明脚本执行过，不能用于判断 DeepSeek 是否能区分两套答案。驱动的测试只断言存在提交、没有服务故障，评分偏差另记在 `deviations`。真实结果应逐组检查该字段、分数与奖励。答案文档所链接的 Markdown 报告目前缺失，驱动结束时只写 JSON，运行后还需根据实际结果生成报告。本轮仅复核现有记录，未发起计费请求。

## 修订与同步验收

2026-11-19，第 07 章四节正文、导读和四个 Python 文件已同步至正式教材，网页目录收录 4／4 节。取证清单取自原始论文记录。空清单和重复编号进入失败终态，未知类别进入退回终态。生成和综合的失败回执会标记对应步骤，生成失败时评估调用次数为零。演示①由脚本扮演复核人，手工传入通过事件。[第 07 章正式教材](../../content/state-machines-workflows/README.md)

正式目录的 152 项章节测试与 7 项复核回归通过，13 项工具测试、65 项应用测试和构建通过。桌面和手机模拟视口均验证了地图解锁、全部已发布课节的可读性，以及四个下载文件与正式目录的内容一致。正文中的输出节选与实际演示一致。
