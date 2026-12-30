# 第 17 章 · 用框架组织 Agent

框架可以接管步骤调度、状态保存和暂停恢复，让你继续显式定义模型能做什么、什么时候停。就像档案馆用工作票传递卷宗，工作票记录「手上有什么、接下来送哪里」，柜员仍要判断是否具备复核资格。

我们把「查教学目录中的 `paper-001`，将摘录交给人复核」组织成一张图。查找与决策使用固定数据和规则，图通过真实 LangGraph 运行。读完能将手写循环映射到图、解释一次暂停恢复、判断项目是否值得引入框架。直接前置为[第 06 章](../agent-loop/README.md)和[第 16 章](../human-collaboration-ux/README.md)，状态和保存的前置概念见[第 07 章](../state-machines-workflows/README.md)和[第 14 章](../session-state/README.md)。

1. [手写循环与框架抽象的对应](./loop-to-framework.md)
2. [状态、节点、路由与工具](./state-nodes-routing.md)
3. [持久化与人工介入](./persistence-hitl.md)
4. [调试、版本与框架选择](./debugging-and-selection.md)

## 实践入口

从仓库根目录执行。首次安装获取依赖，脚本运行期间仅使用虚构数据和内存检查点，使用预置的批准与拒绝输入。本机验证基线为 Python 3.11.5 与 LangGraph `1.2.22`。LangGraph 是本草稿选用的教学载体，框架选型留待整体审核。 [LangGraph 发布包](https://pypi.org/project/langgraph/1.2.22/)

```sh
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false uv run --no-project --python 3.11 --with 'langgraph==1.2.22' python -B content/agent-frameworks/examples/review_graph.py
```

[示例代码](./examples/review_graph.py)核对正常暂停与批准、误传字符串时拒绝、目录缺失时终止。验证覆盖图运行时和同进程恢复。审批人身份、外部工具、模型调用、进程重启后恢复和生产追踪属于未联调边界。
