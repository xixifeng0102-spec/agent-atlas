# 第 12 章 · RAG：让回答使用外部证据

RAG 让应用先从资料库找证据，再用证据回答并指出出处。像在馆务前台答疑，馆员先翻正在生效的指南，找到适用条款再告诉访客答案。漏掉条款、拿到旧版本或读错适用对象，都会让回答出错。

本章需要会组织模型的输入、整理资料并检索证据，直接前置为[第 09 章](../context-engineering/README.md)、[第 10 章](../document-ingestion/README.md)和[第 11 章](../retrieval-basics/README.md)。[第 05 章](../tool-calling/README.md)可选，固定问答流程可由普通代码发起检索。

## 学习结果

完成后，你能搭一条带版本引用的问答链路，明确处理证据缺失或冲突，辨认资料中的越权指令，并通过固定证据的对照区分检索与生成失败。

1. [RAG 是什么](./what-is-rag.md)
2. [检索、组织证据与生成](./retrieve-compose-generate.md)
3. [引用与出处](./citations.md)
4. [证据不足、冲突与恶意指令](./insufficient-conflict-injection.md)
5. [检索错误与生成错误的分离](./error-attribution.md)

## 动手验证

下载 [rag.py](./examples/rag.py) 并运行 `python3 -B rag.py`。脚本用规则化资料对象和脚本生成器重演六种情况，包括正确的版本引用、错引与编造数值、存在冲突、检索缺项及权限越界。它接收预先查出的候选，方便替换输入以定位错误。真实检索和自然语言模型行为由正文说明，脚本中的字段比对只覆盖固定格式的借期断言。

全文统一使用虚构馆务规则。需要扩大候选质量时读[第 13 章](../retrieval-optimization/README.md)，需要把错误归因写入运行记录时读[第 26 章](../tracing-debugging/README.md)。
