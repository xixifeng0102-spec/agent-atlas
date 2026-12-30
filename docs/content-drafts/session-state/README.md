# 第 14 章 · 会话状态与持久化

把对话、执行进度和工作产物分别保存，让应用像交接研究档案一样，在重启后能核对进度和材料。本章沿用工作流的阶段和转移规则，直接前置为[第 07 章 · 状态机与工作流](../state-machines-workflows/README.md)。

## 学习结果

1. 按用途区分对话、程序进度和产物，给产物建立可核对的引用。[14.1 对话记录、执行状态与工作产物](./state-types.md)
2. 给同名会话和产物划定读取范围，并解释为什么范围外与查无记录采用同一对外结果。[14.2 会话隔离与存储](./isolation-and-storage.md)
3. 根据可确认的业务进度选取保存点，分别记录快照格式与工作流版本。[14.3 检查点与快照](./checkpoints.md)
4. 转换旧记录时保留已有业务事实，识别坏快照和缺失产物，并定位为什么暂时无法继续。[14.4 重启、恢复与状态迁移](./restart-and-migration.md)

## 离线练习

示例把虚构复核任务写入临时 SQLite 数据库。它关闭并重开数据库，展示同名会话隔离、旧记录转换、未知版本拒绝和缺少产物时的恢复阻塞。[checkpoint_demo.py](./examples/checkpoint_demo.py) · [test_checkpoint_demo.py](./examples/test_checkpoint_demo.py)

在项目根目录用 Python 3.11 或更新版本运行以下命令。单独下载时，把两个 Python 文件放在同一目录。

```sh
python3 -B content/session-state/examples/checkpoint_demo.py
python3 -B -m unittest discover -s content/session-state/examples -p 'test_*.py' -v
```
