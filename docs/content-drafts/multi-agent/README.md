# 第 21 章 · 多 Agent 协作

多 Agent 协作把一项任务交给可以独立决定下一步的多个执行者，再依据清楚的规则合并结果。想象编一份档案复核报告，有人查目录沿革，有人核课程借阅政策，各自会根据发现调整查法，最后由编辑判断哪些结论可以发表。

本章沿用虚构档案 `paper-001`，区分确定性并行、委派和交接，并练习用小回执保存上下文边界及汇合失败。完成后能说明何时多 Agent 有价值、谁拥有任务、哪些证据能进入最终产物以及怎样估算额外开销。直接前置为[第 08 章](../planning-reflection/README.md)、[第 09 章](../context-engineering/README.md)和[第 14 章](../session-state/README.md)。框架可以承载这些规则，设计可直接用业务代码表达。

1. [何时需要多个 Agent](./when-multi-agent.md)
2. [任务分工、委派与交接](./delegation-handoff.md)
3. [上下文边界与共享状态](./context-and-shared-state.md)
4. [结果汇合、失败与成本](./aggregation-failure-cost.md)

## 实践入口

```sh
python3 -B content/multi-agent/examples/merge_receipts.py
```

[回执汇合示例](./examples/merge_receipts.py)使用 Python 标准库和确定性数据，实测 Python 3.11.5。检查旧版本回执、其他运行的回执、格式不合格、重复、同槽冲突、必要结果缺失和两份收齐。脚本验证协调规则，没有模型调用、并发调度、跨进程认证或真实持久化。正文的开销数字是人工设定的比较例题。
