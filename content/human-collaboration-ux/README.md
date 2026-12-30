# 第 16 章 · 人工协作与交互体验

让用户知道 Agent 处理到哪一步、何时需要决定、决定之后会发生什么。本章以科研资料整理后准备一份待确认的共享摘要为例。

## 学习结果与阅读顺序

| 顺序 | 小节 | 读完应能回答 |
|---|---|---|
| 16.1 | [操作审批、暂停与恢复](./approval-and-handoff.md) | 哪些操作需要停下来确认？恢复时核对什么？ |
| 16.2 | [修改计划与状态、拒绝与撤销](./plan-state-modification.md) | 计划改版、拒绝或撤回后，可以执行哪一步？ |
| 16.3 | [澄清提问与进度展示](./clarification-and-progress.md) | 何时提问？怎样让进度有事实依据？ |
| 16.4 | [不确定性与失败反馈](./uncertainty-and-failure-ux.md) | 共享结果待核对时，怎样提示用户采取下一步？ |
| 16.5 | [多人身份与协作权限](./identity-in-collaboration.md) | 怎样核对权限并记录实际作出决定的人？ |
| 16.6 | [用户反馈的用途](./user-feedback.md) | 怎样把一条反馈变成可复现的改进样例？ |

必要前置是第 05 章的只读／写入区分与第 14 章的状态保存和恢复。后续可用第 24 章深化多人权限设计。

## 运行示例

在项目根目录运行以下命令。示例用内存中的记录模拟审批、撤回和外部回执。

```sh
python3 content/human-collaboration-ux/examples/approval_demo.py
python3 -m unittest discover -s content/human-collaboration-ux/examples -p 'test_*.py' -v
```
