# 第 15 章 · 长期记忆与维护

长期记忆让应用跨会话使用具有明确来源的事实和偏好。延续科研资料整理案例，本章用两个项目的「输出格式」偏好练习写入、读取、更正和删除。

## 学习结果与阅读顺序

| 顺序 | 小节 | 读完应能做到 |
|---|---|---|
| 15.1 | [记忆的类型与写入时机](./memory-types.md) | 判断一条信息是否值得跨会话保存，写明来源、用途和适用项目 |
| 15.2 | [读取与检索式记忆](./retrieval-memory.md) | 从搜索结果找到主记录，并按权限、用途、版本和有效期校验 |
| 15.3 | [冲突、过期与纠正](./conflict-and-correction.md) | 更正指定项目的偏好，让旧版本失效 |
| 15.4 | [删除与隐私](./deletion-and-privacy.md) | 区分停用与清理的证据，让恢复流程先应用删除记录，再开放读取 |

必需前置为第 09 章的模型输入管理、第 11 章的候选检索和第 14 章的快照恢复。权限与隐私工程可延伸阅读第 24 章。[上下文工程](../context-engineering/README.md) · [检索基础](../retrieval-basics/README.md) · [会话状态](../session-state/README.md) · [隐私与合规工程](../security-permissions/privacy-engineering.md)

## 运行离线示例

在仓库根目录用 Python 3.11 或更新版本运行以下命令。示例用内存模拟主表和旧备份，用临时 SQLite 文件保存独立删除台账。运行后可看到旧索引候选被拒绝、删除回执标记清理待完成，以及恢复后只有未删除项目的偏好可读。行为测试还覆盖台账不可用、项目或用途不符、记录过期和未经确认的写入。[离线示例](./examples/memory_demo.py) · [行为测试](./examples/test_memory_demo.py)

```bash
python3 -B content/long-term-memory/examples/memory_demo.py
python3 -B -m unittest discover -s content/long-term-memory/examples -v
```
