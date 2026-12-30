# 第 08 章 · 规划、执行与修正

用一份可修改的任务清单组织多步工作，并用证据决定何时可以交付。假设你要核对两篇论文的复现实验，第一篇的附录在镜像站也有一份，第二篇用的数据集却没公开。计划要能处理这两种变化，并在报告里留下它们各自的结论。

建议先读[受控循环](../agent-loop/README.md)和[状态机](../state-machines-workflows/README.md)。这里以同一份虚构资料包为例，将单步工具结果提升成任务级决定。

1. [计划与子任务](./plans-and-subtasks.md)定义工作项、依赖和验收条件。
2. [固定规划与动态调整](./static-vs-dynamic-planning.md)选择可预测的流程和受边界约束的调整。
3. [失败反馈与修正](./failure-feedback.md)把观察变成可审计的局部变更。
4. [验证、反思与完成条件](./reflection-and-completion.md)决定何时可以对用户宣布完成。

四节共用[离线示例](./examples/plan_demo.py)。运行 `python3 content/planning-reflection/examples/plan_demo.py`。示例验证计划与证据判断，文献和工具结果均为虚构。
