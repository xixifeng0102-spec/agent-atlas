# Qoder 复核任务 · 第 14–16 章

请在 AgentAtlas 仓库里独立复核以下三个正式章节。先读 [大纲](../outline.md)里的对应小节表，再对照[解锁规则](./unlock-rules.md)检查正文是否交代了每节所需的知识。

| 章 | 正式教材 | 检查重点 |
|---|---|---|
| 14 | [会话状态与持久化](../content/session-state/README.md) | 同名会话的身份隔离，旧快照迁移，未知版本和缺产物时的恢复 |
| 15 | [长期记忆与维护](../content/long-term-memory/README.md) | 偏好更正的作用域，删除后迟到索引的处理，以及主记录与派生副本的区别 |
| 16 | [人工协作与交互体验](../content/human-collaboration-ux/README.md) | 审批与计划版本的绑定，过期确认、拒绝和重复提交，用户所见状态是否有证据 |

从仓库根目录复跑三个离线示例。

```sh
python3 -B content/session-state/examples/checkpoint_demo.py
python3 -B content/long-term-memory/examples/memory_demo.py
python3 -B content/human-collaboration-ux/examples/approval_demo.py
```

将复核结果保存到 `docs/content-reviews/14-16-qoder-review.md`。先给各章的结论，再写已复现的问题。每个问题附文件和行号、输入、实际结果、预期结果与建议改法。末尾记录实际运行命令、退出结果及验证边界。正式教材以只读方式复核，建议修改放在报告中。完成后在聊天里给出报告路径及需要优先修订的事项。
