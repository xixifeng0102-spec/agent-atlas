# 第 09 章 · 上下文工程

上下文工程决定模型在每一步实际能看到哪些信息。用一个实验室差旅问答贯穿本章：模型要回答机票的报销上限，但可用空间不足以放入所有制度、聊天和工具回执。

建议先读[提示设计](../prompt-design/README.md)和[模型接口](../model-api-structured-output/README.md)。前两章帮助理解如何表达任务、如何组装模型消息。有关模型能容纳多少输入，可查阅[模型开发基础](../llm-foundations/README.md)。读完后能为一条请求做预算，选出正确版本的证据，并用失败样例验证关键字段不会被裁掉。

1. [什么是上下文工程](./what-is-context-engineering.md)
2. [信息选择与顺序](./selection-and-ordering.md)
3. [预算、裁剪与摘要](./budget-trimming-summary.md)
4. [按需加载与工具结果压缩](./on-demand-and-compression.md)
5. [缓存的作用边界](./caching-boundary.md)

运行 `python3 content/context-engineering/examples/context_demo.py`，检查过期版本排除、预算不足与可核对的回执投影。样例以明示的虚构计量单位演示选择规则，无需调用模型。
