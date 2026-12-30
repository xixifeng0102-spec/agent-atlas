# 17.3 · 持久化与人工介入

人工介入让图等到可核验的人的决定后再继续。想象柜员把待复核资料放进有编号的待办夹，下班后接班人能找到同一份卷宗。编号让人找对资料，审批规则让人知道谁有权签字，两件事都需要处理。

<a id="graph-interrupt-resume"></a>

## 先暂停，再恢复同一线程

检查点是运行到某个步骤边界时保存的状态快照。检查点保存器（checkpointer）收集这些快照。线程（thread）以 `thread_id` 标识一系列相关快照。示例在编译时传入 `InMemorySaver()`，状态留在进程内。

1. 图运行至 `review`。节点调用 `interrupt({"record_id": ..., "excerpt": ...})`，外层应用获得待复核内容。
2. `graph.get_state(config)` 中 `next` 为 `("review",)`，快照尚无 `approved`。
3. 演示脚本模拟应用，用同一 `thread_id` 发出 `Command(resume=True)`，`interrupt()` 在恢复的节点里返回布尔值 `True`，结束为 `approved`。第 2 次故意提交字符串 `"true"`，结束为 `rejected`，因为程序只接受明确的布尔批准。
4. 图以后需要进程重启后继续时，把检查点存入持久后端，并验证同一线程恢复和权限隔离。 [LangGraph 检查点](https://docs.langchain.com/oss/python/langgraph/persistence) · [LangGraph 中断](https://docs.langchain.com/oss/python/langgraph/interrupts)

恢复从**中断所在节点的开头**执行。若先在节点内登记一次复核然后才 `interrupt`，节点重跑可能重复登记。节点在等待前只准备材料。实际写入放在批准后的单独步骤，并用业务唯一键保证同一副作用重复请求只生效一次，即幂等。内存保存器在进程结束时丢失记录，示例只核对进程内的图行为。

生产调用由应用层先验证审批人、当前待审状态、申请版本及过期时间，再调用恢复入口。假设待审摘录从版本 3 改为版本 4，用户给版本 3 的批准不能用于版本 4。可将批准绑定到 `request_id + version + action`，应用原子确认该待办仍有效后才恢复。审计记录保留批准者、判定、版本与时间。 [第 16 章人工协作](../human-collaboration-ux/README.md)

## 自检

1. 刚展示待审摘录时杀掉进程，内存检查点的例子如何表现？
2. 恢复节点会从哪里开始？把写入放在 `interrupt()` 前会产生什么？
3. 知道 `thread_id` 的其他用户能否批准？哪一层负责拦下请求？
