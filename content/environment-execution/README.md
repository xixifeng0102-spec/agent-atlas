# 第 23 章 · 浏览器、文件与代码执行

让 Agent 在明确范围内操作应用、处理文件并核实产物。案例是一项本地资料整理任务，读取授权的虚构检查表，输出一份摘要。

先读[受控循环](../agent-loop/README.md)和第 24 章安全与权限。技能包的组织方式见第 20 章。章节按照[接口与界面](./structured-and-ui.md)、[观察与核实](./observe-act-verify.md)、[文件路径](./files-and-paths.md)、[代码运行](./code-execution-runtime.md)、[执行隔离与产物](./sandbox-and-artifacts.md)展开。

`python3 content/environment-execution/examples/collect_demo.py` 在临时工作区演示固定文件名、读取授权和输出核对。程序只运行预设逻辑，并自测不在名单上的资料请求。
