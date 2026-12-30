# 第 20 章 · 可复用技能（Skills）

技能包把任务做法、用到的参考资料和可选脚本放在一起，供符合条件的任务复用。想象博物馆按展品类别整理复核手册。封面说明适用范围，正文给出步骤，附录在遇到特殊记录时使用，馆员的借阅权限仍由档案系统管理。

本章沿用虚构教学目录，把「复核记录」做成一份可选的操作手册。读完能写一份可发现的技能包、拆分上下文加载层次、验证技能选择质量，并独立检查操作权限。直接前置为[第 05 章](../tool-calling/README.md)和[第 09 章](../context-engineering/README.md)。

1. [技能包结构](./skill-structure.md)
2. [渐进式披露](./progressive-disclosure.md)
3. [发现、按需加载与选择质量](./discovery-and-selection.md)
4. [内容、工具与权限的区别](./content-vs-permission.md)

## 实践入口

示例按公开 Agent Skills 格式说明文件型技能。现场发现、激活和权限处理由各主机实现，核验日期 2026-11-19。 [格式规范](https://agentskills.io/specification) · [Microsoft Agent Framework 的实现](https://learn.microsoft.com/en-us/agent-framework/agents/skills)

```sh
python3 -B content/reusable-skills/examples/selection_checks.py
```

[技能选择示例](./examples/selection_checks.py)使用标准库、人工标注和确定性选择器，本机以 Python 3.11.5 实测。表中的小样本用来观察候选过滤的收益和漏选。技能格式、平台激活、真实模型效果与脚本权限由正文练习说明，未做平台联调。
