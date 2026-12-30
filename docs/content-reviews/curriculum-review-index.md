# AgentAtlas 全课程审核目录

31 个核心章共 145 节。下面的章名直达正式教材导读，导读链接到各节与配套示例。还可以查看[七类拓展选读](../bonus-reading.md)。

| 章 | 正式教材 | 节数 |
|---|---|---:|
| 01 | [Agent 是什么，何时需要它](../../content/agent-overview/README.md) | 4 |
| 02 | [大语言模型的开发者基础](../../content/llm-foundations/README.md) | 5 |
| 03 | [提示设计与任务表达](../../content/prompt-design/README.md) | 5 |
| 04 | [模型接口与结构化输出](../../content/model-api-structured-output/README.md) | 6 |
| 05 | [工具调用基础](../../content/tool-calling/README.md) | 5 |
| 06 | [用代码构建 Agent 循环（含 ReAct）](../../content/agent-loop/README.md) | 6 |
| 07 | [状态机与工作流](../../content/state-machines-workflows/README.md) | 4 |
| 08 | [规划、执行与修正](../../content/planning-reflection/README.md) | 4 |
| 09 | [上下文工程](../../content/context-engineering/README.md) | 5 |
| 10 | [文档接入与知识整理](../../content/document-ingestion/README.md) | 4 |
| 11 | [搜索、嵌入与向量检索](../../content/retrieval-basics/README.md) | 4 |
| 12 | [RAG：让回答使用外部证据](../../content/rag/README.md) | 5 |
| 13 | [检索优化与 Agent 主动检索](../../content/retrieval-optimization/README.md) | 4 |
| 14 | [会话状态与持久化](../../content/session-state/README.md) | 4 |
| 15 | [长期记忆与维护](../../content/long-term-memory/README.md) | 4 |
| 16 | [人工协作与交互体验](../../content/human-collaboration-ux/README.md) | 6 |
| 17 | [用框架组织 Agent](../../content/agent-frameworks/README.md) | 4 |
| 18 | [MCP：连接工具与资源](../../content/mcp-client/README.md) | 5 |
| 19 | [实现与维护 MCP 服务](../../content/mcp-server/README.md) | 4 |
| 20 | [可复用技能（Skills）](../../content/reusable-skills/README.md) | 4 |
| 21 | [多 Agent 协作](../../content/multi-agent/README.md) | 4 |
| 22 | [多模态与实时交互](../../content/multimodal-realtime/README.md) | 4 |
| 23 | [浏览器、文件与代码执行](../../content/environment-execution/README.md) | 5 |
| 24 | [Agent 安全与权限设计](../../content/security-permissions/README.md) | 7 |
| 25 | [评估与回归验证](../../content/evaluation/README.md) | 6 |
| 26 | [追踪、调试与故障定位](../../content/tracing-debugging/README.md) | 4 |
| 27 | [可靠执行与长任务](../../content/reliable-execution/README.md) | 4 |
| 28 | [服务化与部署](../../content/deployment/README.md) | 6 |
| 29 | [成本、延迟与模型策略](../../content/cost-latency-model-strategy/README.md) | 5 |
| 30 | [综合应用设计与实现](../../content/capstone-build/README.md) | 4 |
| 31 | [综合诊断与持续改进](../../content/capstone-diagnose/README.md) | 4 |

## 整体审核时重点看

- 01、02、10、11 作为起点，逐个检查读者需要提前知道什么。再选 06＋07→08、09＋10＋11→12 两条汇合路径，确认不会用到尚未定义的概念。
- 对照相近主题的归属。第 06 章讲工具循环，第 08 章讲任务级调整，第 14 章讲状态保存，第 27 章讲故障后继续执行。第 24 章讲防护策略，第 25 章讲评估，第 26 章讲诊断。
- 从第 30 章运行本地资料助手，再用第 31 章的验收脚本复现陈旧缓存和缺证据分支。检查综合任务能否支撑前面章节的取舍。
- 逐章核对模拟、真实本机协议、生产验证三个范围。教材的 SDK 示例固定版本。真实模型质量、远程 OAuth、生产隔离、大规模并发与商用用量需要各自的实验。

## 阅读方式

正式教材可从上表直接在仓库中阅读。本地技能地图已收录全部核心正文；学员网页仍按现有前置与技能点规则解锁，AI 面试覆盖全部 31 章。审核时可直接打开正式教材文件。

第 07、09、11 章已接入面试。从空白身份通过所需前置，可以开启第 14–16 章并完成面试。[前置面试验收](./07-09-11-interview-verification.md)

第 08、10、12 章已接入面试。从空白身份通过所需前置，可以开启并阅读第 21、13 章。[前置面试验收](./08-10-12-interview-verification.md)

第 13、21 章已接入面试。两章通过后，第 30 章会移除对应的前置缺项。[第 13、21 章验收](./13-21-interview-verification.md)

第 30 章的全部前置面试已接入，服务端已验证从空白身份逐章完成前置并开启第 30 章。[第 30 章前置路径验收](./capstone-prerequisite-interview-verification.md)

第 26、29、30、31 章已接入面试。隔离身份从 3 点起步，验证了全部 31 章的解锁、考核和首次奖励。[全课程面试验收](./full-curriculum-interview-verification.md)

## 本轮验收

- 31 章导读与 145 节正文均出现在网页目录。新增 Markdown 的本地链接和导出文本均已核对。
- 桌面与手机模拟视口逐节打开了 145 节正文。工具测试 13 项、应用测试 65 项、相关浏览器用例 4 项与构建均通过。
- 正式路径已复跑离线示例、LangGraph 暂停恢复、MCP 的两代本地 stdio 以及第 30–31 章本机 HTTP 验收。Vite 构建仍提示产物体积较大。

第 14–16 章已按独立复核修订。正式示例的 32 项行为测试通过。可从复核结论查看修订重点与面试验收范围。[第 14–16 章复核与验收](./14-16-codex-verification.md)
