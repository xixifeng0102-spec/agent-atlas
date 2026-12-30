# 第 07 章交付报告（Qoder · 阶段 A 首轮）

任务：起草第 07 章《状态机与工作流》阶段 A——导读 + 四节正文 + 可独立下载运行的离线 Python 示例与测试，规格沿用第 06 章阶段 A（[docs/qwen-chapter06-next.md](../qwen-chapter06-next.md)）的教学与验证要求。
交付位置：`docs/content-drafts/state-machines-workflows/`（5 个 Markdown + `examples/` 4 个 Python 文件）。
日期：2026-11-18 起草与核源，2026-11-19 完成正文收尾与复跑。状态：**阶段 A 完成，待 Codex 复核**。

未同步正式 `content/state-machines-workflows/`（该目录未建立）、未运行 `pnpm content`、未改 `src/`／`server/`／根配置／`STATUS.md`／`outline.md`／`docs/unlock-rules.md`／前置图／点数／评分规则／产品题库，未提交、未推送、未部署、未重启预览，未继续第 08 章。未读取 `.env.local`、`.local/`、浏览器 Cookie、真实用户数据或任何密钥；本章示例不含任何网络或模型调用代码。

本报告所有数字来自在项目根目录的实际执行（命令与退出码见 §4），不是转抄。开发期失败与已修复缺陷写在 §4.3，不隐藏。同一轮用户请求里的另一条轨道（第 06 章真实评分校准）状态见 §8——**它被权限拦住，尚未执行**。

## 1. 实际新增文件清单

全部为新增，`docs/content-drafts/state-machines-workflows/` 此前不存在，没有覆盖任何他人内容。行数与 SHA-256 在最后一次全绿运行之后复算：

| 文件 | 行数 | SHA-256（前 12 位） |
|---|---|---|
| `docs/content-drafts/state-machines-workflows/README.md` | 74 | `f33207e8b900` |
| `docs/content-drafts/state-machines-workflows/state-machine-basics.md` | 174 | `3bab1ddc7a69` |
| `docs/content-drafts/state-machines-workflows/branch-parallel-merge.md` | 174 | `b347795a9c18` |
| `docs/content-drafts/state-machines-workflows/workflow-patterns.md` | 257 | `309cdbad6b4f` |
| `docs/content-drafts/state-machines-workflows/deterministic-vs-model-steps.md` | 197 | `93f92959c695` |
| `docs/content-drafts/state-machines-workflows/examples/state_machine.py` | 229 | `54923711c964` |
| `docs/content-drafts/state-machines-workflows/examples/workflow_patterns.py` | 421 | `65177d9a28a6` |
| `docs/content-drafts/state-machines-workflows/examples/workflow_samples.py` | 812 | `dd5bd1892155` |
| `docs/content-drafts/state-machines-workflows/examples/test_workflow.py` | 1199 | `b59646d6928f` |

- 四节文件名与 [outline.md:135-138](../../outline.md) 的表逐字一致：`state-machine-basics.md`、`branch-parallel-merge.md`、`workflow-patterns.md`、`deterministic-vs-model-steps.md`；目录 slug `state-machines-workflows` 也与大纲一致。
- **本轮写入范围只有上表 9 个文件 + 本报告。** 仓库里另有 4 个已跟踪文件处于修改态（`.gitignore`、根 `README.md`、`docs/outline-review.md`、`outline.md`），它们的修改时间分别是 2026-11-12 17:01、2026-11-18 16:08、2026-11-05 13:33、2026-11-04 16:50，**均早于本章起草，本轮一字未动**；`content/`、`STATUS.md`、`docs/unlock-rules.md`、`src/`、`server/`、`package.json` 只读。草稿目录整体未跟踪，`git diff` 不能作为"未越界"的证据，故给出上表哈希供复跑比对。
- 草稿相对链接按未来 `content/state-machines-workflows/` 布局设计：同章用 `./`，跨章用 `../agent-overview/…`、`../model-api-structured-output/…`，未写章节一律链接大纲。机械检查结果见 §4.2（缺失链接 0）。
- README 的运行命令使用**未来正式路径**（`content/state-machines-workflows/examples/…`）；本轮实际在草稿路径下运行的命令另记于 §4.1。
- 示例只用 Python 标准库，无第三方依赖、无高层 Agent 框架。运行统一加 `python3 -B`，`docs/` 下 `__pycache__`／`*.pyc` 计数为 **0**。环境：Python 3.11.5（macOS arm64）。

## 2. 四节目标 → 实际小标题 → 案例／练习对应

| 节 | 大纲目标 | 实际小标题 | 案例与练习 |
|---|---|---|---|
| 07.1 `state-machine-basics.md` | 状态、事件、转移；仅需编程背景即可理解，但不据此认定整章可作入口 | 术语先落地／贯穿案例：paper-001 的复核流水线／一次转移要过哪几道判断／跟着走一遍：正常路径与它的记录／错误与改进对照／适用边界／练习与参考分析／自检／答辩追问／参考与核对 | 案例：8 状态·7 事件·12 行转移表全表引用 + `_evidence_complete` 守卫 + `fire()` 五道判断顺序 + 钩子顺序；演示①正常路径、②运行期拒绝与歧义、③构造期校验、⑥修正额度。练习 1 加 `on_hold`/`resume` 并通过构造期校验；练习 2 `max_revisions=0` 的目标状态；练习 3 `can_fire()` 为何不写记录。自检 3 题、答辩 4 条、对照表 9 行 |
| 07.2 `branch-parallel-merge.md` | 控制流的分支、并行与汇合；循环结构 | 术语先落地：控制流模式的词汇／案例：两条引用，一份必须等齐的证据／跟着走一遍：等齐、失败与半批／循环结构：环要自带计数／错误与改进对照／适用边界／练习与参考分析／自检／答辩追问／参考与核对 | 案例：`paper-002` 成功 + `paper-007` `NOT_FOUND` 的汇合；`merge_evidence` 与 `parallel_section` 四步；演示⑤（含分支抛异常、成功信封缺 `data`、子任务清单不合法）、⑥（少一份结果 → 守卫不成立 → `evidence_timeout`；修正额度用尽）。练习 1 引用改三条后的停止原因与键数；练习 2 汇合只留成功回执的后果；练习 3 四态共用 `cancel` 为何不是 Synchronization。自检 3、答辩 4、对照 9 行 |
| 07.3 `workflow-patterns.md` | routing、parallelization、orchestrator-workers、evaluator-optimizer（Anthropic BEA 分类），作为常用设计分类而非规范强制 | 来源与它的边界／模式一：routing／模式二：parallelization／模式三：orchestrator-workers／模式四：evaluator-optimizer／反模式：生成者兼任评估者／错误与改进对照／适用边界／练习与参考分析／自检／答辩追问／参考与核对 | 每种模式：英文原文引文 + 模型／代码分工 + 实际演示节选 + 停止原因表。演示④（含未知类别、分类结构不合格、分类抛异常、允许表与处理器对不上）、⑦（2:1、1:1 平票、全票但与事实相反、次数配置不合法）、⑧（计划超限／字段不合法／为空 → 0 worker；worker 抛异常；综合回执不合格）、⑨（两轮通过、轮次用尽、revise 不给缺口、评估结论不可用）、⑩（自我评估反模式与独立评估对照）。练习 1 三个需求各选组织方式（(a) 的参考答案是"一次调用或固定顺序流程就够"）；练习 2 投票 5 次两种分布；练习 3 `max_workers=3` 遇 4 个子任务。自检 4、答辩 4、对照 10 行 |
| 07.4 `deterministic-vs-model-steps.md` | 工作流中哪些由代码确定、哪些交给模型；依赖 02/04 的模型知识 | 台账：每一步都有类别、结果与序号／回执契约：不合格的输出不许当成功往下传／记账要诚实：一次执行一行／停止原因：13 种，各自意味着什么／副作用：写一次，且停止撤销不了／代码证明不了的三件事／错误与改进对照／适用边界／练习与参考分析／自检／答辩追问／参考与核对 | 案例：演示①整条流水线 8 行台账 + 每行"保证／不保证"；回执契约四条与 `_run_guarded`；脱敏（`stderr` 恰好 4 行类型名，来自演示④⑤⑧⑨）；13 种停止原因表（含"算不算完成""输出是什么"两列）；隔离复核表写一次。练习 1 给流程标 code／model；练习 2 把契约改成"成功必须有非空 `data`"会误伤谁；练习 3 `classify` 的 `detail` 为何为空。自检 4、答辩 4、对照 10 行 |
| README | 学习目标、阅读顺序、案例、运行命令、文件依赖、来源与支持范围 | 贯穿案例／学习结果与阅读顺序／实践入口／版本、来源与验证边界／自检 | 硬前置 **01＋04**（与 [outline.md:141](../../outline.md)、[docs/unlock-rules.md:33](../unlock-rules.md) 一致），05 推荐、06 可选加深；明写"第一节只需编程背景，但整章含模型步骤，不是入口"；四个示例文件各自职责与直达 `.py` 链接；自检 3 题 |

十段演示与正文的对应：①→07.1/07.2/07.4；②③→07.1；④→07.3/07.4；⑤⑥→07.2（⑥的修正额度也在 07.1 引用）；⑦⑧⑨⑩→07.3（⑩同时在 07.4 作反模式证据）。贯穿案例与第 05／06 章同一批虚构论文记录（`paper-001`…`paper-007`，`paper-007` 故意不存在），未换案例。

## 3. 原始来源、核对日期与未能核验的事实

核对日期统一为 **2026-11-18**，正文对应位置就地标注。

| 来源 | 用途 | 核对结果 |
|---|---|---|
| [Anthropic：Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) | 07.3 全部英文引文与四种模式分类；07.4 的 "ground truth" 与停止条件建议 | HTTP 200、无跳转；发布日期 2024-12-19。页面自带"生态已变化"提示，正文如实转述 |
| [MathWorks Stateflow：有限状态机概念（R2024a 中文版）](https://ww2.mathworks.cn/help/releases/R2024a/stateflow/ug/finite-state-machine-concepts.html) | 07.1 事件驱动反应式系统、状态／转移／状态动作、层次与并行分解 | 中文镜像可达；**英文页 403**。该页不讨论确定性／非确定性之分，也不用"守卫"一词——正文已注明这两个术语是本章的工程命名 |
| Harel, D. (1987). *Statecharts: a visual formalism for complex systems*. Science of Computer Programming 8(3), 231–274. DOI [10.1016/0167-6423(87)90035-9](https://doi.org/10.1016/0167-6423(87)90035-9) | 07.1 状态图形式化的出处 | **书目已核对（Crossref + MathWorks），全文未获取**（403／410）。不引用任何页级论断 |
| van der Aalst, ter Hofstede, Kiepuszewski, Barros (2003). *Workflow Patterns*. Distributed and Parallel Databases **14(1)**, 5–51. DOI [10.1023/A:1022883727209](https://doi.org/10.1023/A:1022883727209) | 07.2 控制流模式词汇的学术出处 | Springer 条目与当期目录已核对；**全文付费墙未读**。站点部分页面误写 14(3)，本章以 Springer／Crossref 的 14(1) 为准，并在正文写明这处不一致 |
| [Workflow Patterns：控制流模式](http://www.workflowpatterns.com/patterns/control/) | 07.2 的 Sequence／Exclusive Choice／Parallel Split／Synchronization／Simple Merge／Structured Loop／Arbitrary Cycles／Implicit-Explicit Termination 命名 | **仅 HTTP 可达，HTTPS 握手失败**；BPM-06-22 修订版 PDF 未获取。Multi-Choice、Structured Synchronizing Merge、Multi-Merge、Structured Discriminator 在正文明确标为"本章未实现" |
| [第 01.2 节](../../content/agent-overview/workflow-vs-agent.md)、[第 04.4 节](../../content/model-api-structured-output/structured-output.md)、[第 04.5 节](../../content/model-api-structured-output/validation-and-errors.md) | 07.4 复用 01.2 的确定性步骤／模型步骤定义，不另立定义；接真实模型的前置知识指向 04 | 本地文件已核对存在，链接机械检查通过 |

**未能核验／已降级处理（5 项，正文与 README 均已就地标注）**：① Harel 1987 全文；② Workflow Patterns 2003 全文；③ workflowpatterns.com 的 HTTPS 与 BPM-06-22 PDF；④ MathWorks 英文页；⑤ Anthropic 页面"生态已变化"提示所指向的后续文档目标。没有任何一处凭印象写"已验证"。

引文纪律：07.3 的英文引文逐字取自页面（含 "These building blocks aren't prescriptive."、"we recommend finding the simplest solution possible…"、"Agentic systems often trade latency and cost for better task performance"）；所有 ```text 运行记录块都标为实际输出节选，虚构数据一律注明"教学虚构"，不伪称模型实测。

## 4. 实际执行的命令、退出码与结果

### 4.1 交付验收命令（草稿路径，最终态全绿）

| # | 命令（项目根目录执行） | 退出码 | 结果 |
|---|---|---|---|
| 1 | `python3 -B docs/content-drafts/state-machines-workflows/examples/workflow_samples.py` | 0 | stdout **311 行**，十段演示全部跑完，末行"全部演示结束：没有发送任何网络请求，没有调用任何模型。"；stderr **恰好 4 行**，全部形如 `替身内部错误类型：RuntimeError` |
| 2 | `python3 -B -m unittest discover -s docs/content-drafts/state-machines-workflows/examples -p 'test_*.py' -v` | 0 | `Ran 152 tests … OK`，152 个 `... ok`，0 失败 0 错误 0 跳过 |
| 3 | 重跑命令 1 并与上一次捕获的 stdout 逐字节 `diff` | 0 | **无差异**（正文收尾只改 Markdown，未动示例输出） |

152 项测试按类分布：`TestTableValidation` 18、`TestRuntimeRefusals` 14、`TestTransitionOrdering` 7、`TestGuardsAndBudget` 11、`TestReviewTableSideEffects` 7、`TestRouting` 13、`TestSectioning` 14、`TestVoting` 10、`TestOrchestrate` 13、`TestEvaluateOptimize` 16、`TestReceiptContract` 11、`TestLedger` 7、`TestOfflineByConstruction` 11。

README 里给学习者的是**未来正式路径**命令（`python3 content/state-machines-workflows/examples/workflow_samples.py` 与对应的 `unittest discover`）；上表是本轮实际在草稿路径下跑的命令。两者只差目录前缀，示例不依赖仓库其他文件。

### 4.2 为正文结论做的机械检查

| 检查 | 做法 | 结果 |
|---|---|---|
| 引文逐字一致 | 抽出 5 个 Markdown 里全部 ```text 块，逐行与命令 1 捕获的 stdout 比对 | 首轮 **12 行不匹配**（07.1 转移表缺两格缩进，`table_text()` 每行前缀两个空格）→ 补齐后 **0 行不匹配** |
| 相对链接可达 | 抽出全部 Markdown 链接，按未来 `content/` 布局解析（`./examples/` 落在草稿目录），忽略 http(s) 与锚点 | **缺失 0**（首轮发现 07.4 指向第 04 章 README 而非 04.4／04.5 两节，已改为分别链接 `structured-output.md` 与 `validation-and-errors.md`） |
| 离线构造 | `TestOfflineByConstruction` 11 项：AST 导入白名单（`ast/io/json/sys/unittest/contextlib/state_machine/workflow_patterns/workflow_samples`）、禁用子串扫描（`urllib/socket/http/environ/api_key/subprocess/requests`）、两个机制层只导入 `json`、十段演示跑通、stderr 恰好 4 行且匹配 `^替身内部错误类型：[A-Za-z_]+$` | 全部通过 |
| 停止原因可达性 | `test_every_stop_reason_is_reachable` 逐一构造场景覆盖 13 种 | 全部通过（不再有"声明了但走不到"的常量） |
| 缓存清理 | `find docs -name '__pycache__' -o -name '*.pyc'` | 0 |

### 4.3 开发期失败与已修复缺陷（不隐藏）

| # | 现象 | 根因 | 修复 |
|---|---|---|---|
| 1 | `TypeError: can only concatenate tuple (not "list") to tuple` | `_machine_report` 把 `("intake",)` 与列表路径相加 | 统一转 tuple |
| 2 | `TypeError: 'TerminalState' object is not callable` | `_refuse` 写 `raise error(reason)`，而 `fire()` 传的是已构造的异常实例 | 改为 `raise error` |
| 3 | 失败时台账多出一行，`model_calls` 虚高 | 调用方先记一行、`_run_guarded` 再记一行 | 一次执行一行：`_run_guarded` 记录后就地改 `ok/detail`，调用方不再预记 |
| 4 | `routing_table_invalid`／`config_invalid` 声明了却走不到 | 常量先写后忘接线 | 接进真实返回路径，并加可达性测试 |
| 5 | 子任务 `kind` 不合法时 `parallel_section` 跑到一半才抛 | 校验放在循环内 | 移入整批前置校验，**0 次调用** |
| 6 | 演示⑥在终态 `failed` 之后还发 `revised` | 演示脚本没查终态 | 改用 `matching()` 取目标 + `if machine.finished: break`，终态处显式演示拒绝 |
| 7 | 演示③"到不了的状态"用例报的是另一条 TableError | 该用例终态集合写错 | 该用例 `terminals=("t","u")`，"无出边"用例 `("t",)` |
| 8 | 演示⑩把 `evaluator.calls[0]` 当成评估结论打印 | 取错字段 | 改打印 `missing_fields(...)` |
| 9 | `test_all_demos_run_clean` 失败 | 收尾免责声明只由 `__main__` 打印，直接遍历 `DEMOSTS` 时不出现 | 断言改为"源码含免责声明 + 每段标题首字出现在输出里" |
| 10 | `test_model_entries_are_injected_not_imported` 误报 | 子串扫描命中 docstring 里的词 | 改为 AST 检查两个机制层的导入集合 |
| 11 | 07.2 引文块与实跑不符 | 美化了空格、补写了不存在的 `...` JSON | 恢复逐字输出并标"节选" |
| 12 | 07.1 转移表 12 行缩进不符 | 见 §4.2 | 补两格前缀 |
| 13 | 07.4 跨章链接指向 README | 图省事指了目录导读 | 分别指向 04.4／04.5 |

另清理：未使用的 `copy` 导入、docstring 笔误、中文正文里夹带的英文词。

### 4.4 仍未解决的问题

1. Harel 1987 与 Workflow Patterns 2003 **全文未读**，只核对书目；正文因此不引用页级论断。若 Codex 要求页级证据，需要能访问付费全文的渠道。
2. workflowpatterns.com **HTTPS 不可达**，正文链接只能写 HTTP；若产品要求全站 HTTPS 外链，需要替换为可核验的镜像或改为只引期刊条目。
3. **没有真实模型联调**：本章不含网络代码，模型入口全部是替身。真实分类准确率、评估独立性、投票可信度都未被验证。
4. **没有真正的并发**：分段并行是顺序执行 + 汇合规则，竞态、线程／进程调度、并行延迟与成本权衡未验证（归第 27 章）。
5. **152 项测试是自检性质**：其中演示断言证明"这些开发样本按文档所述停下"，不是独立评测集；测试全绿不等于任意输入下都正确。
6. 未做学习者试读、未启动预览、未做网页／下载验收（按任务约束不动网页与正式目录）。
7. 第 06 章真实评分校准轨道被权限拦住，见 §8。

## 5. 能力边界：哪些被证明、哪些只是模拟

**离线代码真实证明的**（有 152 项测试与 311 行演示输出）：

- 构造期校验（`state_machine.py` 里 13 处 `TableError` 判据）在 `fire()` 之前挡住坏表：初始态未声明、终态集合为空／越界、状态动作挂在未声明状态或不可调用、转移引用未声明的状态或事件、终态有出边、守卫／动作不可调用、同一 (状态, 事件) 多条无条件行、无条件行与守卫行混用、非终态无出边、声明了从初始态到不了的状态。
- 运行期拒绝（三种异常、五种情形）**状态一律不变且各留一行 `refused`**：未知事件、该状态不接受该事件、守卫全不成立（以上 `IllegalTransition`）、多条守卫同时成立（`AmbiguousTransition`，**拒绝移动而不是取第一条**）、终态不接受任何事件（`TerminalState`）。演示②按顺序打印前四种中的三条 `IllegalTransition` 与一条 `TerminalState`，歧义单独演示。
- `can_fire()` 只回答能不能：不改状态、不执行动作、不写记录（测试断言问完之后状态与记录条数不变）。
- 动作顺序可核对：退出钩子 → 转移 action → 进入钩子；终态无出边，因此"已复核的卷宗不会再被盖一次章"是**结构保证**，隔离复核表写入次数恒为 1，终态再发同一事件仍是 1。
- 汇合等齐：要求的证据**全部有结果（含失败结果）**才放行 `evidence_collected`；少一份 → 守卫不成立 → 走 `evidence_timeout` 显式失败；要求清单为空同样不算齐。`NOT_FOUND` 是业务结果、占一个位置，`WORKER_FAILED` 是执行失败，两者都不被丢掉也不被补写。
- 整批前置校验：子任务 id 重复／类别不合法／清单为空／`kind` 不合法 → **0 次调用**；计划超限／字段不合法／为空 → **0 个 worker**；允许表与处理器对不上 → **连分类都不发起**；投票次数配置不合法 → **0 次调用**。
- 回执契约四条（与第 06 章 N1 同一套）：非对象／`ok` 非布尔／成功缺 `data` **键**／失败缺登记错误码或空消息／不可 JSON 编码 → `WORKER_FAILED`；`data` 为 `None`／空串／空列表／空对象**不算坏回执**。
- 记账诚实：一次执行一行，失败不重复计数；`model_calls` 与替身实际被调用次数相等（测试直接数替身的 `calls`）。
- 13 种停止原因全部可达，`completed` 只对 `completed`／`completed_with_failures` 为真；`revision_budget` 停下来时输出是最后一份草稿但**不标记为合格**（测试断言仍缺字段）。
- 投票用严格多数（`best*2 > times`，分母是总运行次数而不是有效票数），平票 → `no_majority` 且输出为 `None`；**全票一致也可能与事实相反**，演示⑦如实标"不一致"。
- 脱敏：记录与 stderr 只出现异常**类型名**，异常原文不进台账；stderr 恰好 4 行。
- 环不自动终止：`revising → evaluating` 是环，停下来靠守卫里的计数（第 06 章的预算思路），第 3 次 `needs_revision` 走向 `failed`。

**明确属于模拟、不可当结论的**：

- **模型行为全部是替身**：`RuleClassifier`／`EvidencePlanner`／`EvidenceFetcher`／`ScriptedVotes`／`RulePlanner`／`RuleWorker`／`RuleSynthesizer`／`RuleGenerator`／`RuleEvaluator` 的规则写在 `workflow_samples.py` 里，是**可核对的策略**，不是自主推理。它们证明"控制流按规则分派与停止"，**不证明**真实模型会分类正确、评估独立、投票可信。
- **"并行"是逻辑结构**：顺序执行 + 代码汇合，没有线程／进程／异步，没有竞态与调度验证。
- **写操作只进隔离的 `ReviewTable` 内存对象**，每个演示新建实例；没有文件、数据库、网络、子进程，也没有真实用户数据。重复执行风险在 07.4 讲清，但真实副作用的补偿未实现（归 14／16）。
- **没有时钟与超时**：本章不做超时／取消抢占，`cancel` 只是一个事件；轮次与 worker 上限是计数预算。第 06 章的协作式取消与截止时间不在本章重讲。
- **层次状态与并行 AND 分解未实现**：MathWorks 页面提到，本章正文明确标为未实现。
- **代码证明不了三件事**（07.4 单列一节）：两次模型调用是否真的互相独立、模型判断的语义正确性、真实环境里的作用是否可撤销。演示⑩是这条边界的实证：台账形状与停止原因和正例一模一样，草稿照样缺字段。
- 未运行 `pnpm`、未启动预览、未做浏览器验证。

## 6. 候选面试考点（供 Codex 配置，未改产品题库）

| 候选考点 | 期望回答要点 | 正文位置 |
|---|---|---|
| "状态机和一堆 `if/else` 有什么区别？" | 状态是一个显式值、允许组合被表穷举、坏表在构造期被拒、每次拒绝留痕；`if/else` 做不到后三条 | [07.1 答辩追问](../content-drafts/state-machines-workflows/state-machine-basics.md)、[一次转移要过哪几道判断](../content-drafts/state-machines-workflows/state-machine-basics.md) |
| "同一 (状态, 事件) 两条守卫都成立，你取哪条？" | 都不取：`AmbiguousTransition` 拒绝移动并留痕；取第一条会让结果依赖表的书写顺序 | [07.1 一次转移要过哪几道判断](../content-drafts/state-machines-workflows/state-machine-basics.md)、演示② |
| "加了状态机就不会死循环了吧？" | 不会。表里可以有环，终止靠守卫里的计数与上限，并且要走向**显式终态**而不是卡在原地 | [07.1 自检 3](../content-drafts/state-machines-workflows/state-machine-basics.md)、[07.2 循环结构：环要自带计数](../content-drafts/state-machines-workflows/branch-parallel-merge.md) |
| "终态拒绝事件，那用户想撤销复核怎么办？" | 那是新的业务流程（显式状态 + 审批），不是让终态长出边；撤销已发生的作用需要补偿，归 14／16 | [07.1 答辩追问](../content-drafts/state-machines-workflows/state-machine-basics.md)、[07.4 副作用](../content-drafts/state-machines-workflows/deterministic-vs-model-steps.md) |
| "一个分支失败了，整个流程还算完成吗？" | 算 `completed_with_failures`：走完了但失败被显式标注点名；说成 `completed` 才是问题 | [07.2 答辩追问](../content-drafts/state-machines-workflows/branch-parallel-merge.md)、[07.4 停止原因表](../content-drafts/state-machines-workflows/deterministic-vs-model-steps.md) |
| "`NOT_FOUND` 和 `WORKER_FAILED` 为什么要分开？" | 前者是合法业务结果（查不到），后者是执行失败；两者都占汇合位置，都不被补写 | [07.2 术语与案例](../content-drafts/state-machines-workflows/branch-parallel-merge.md)、[07.4 回执契约](../content-drafts/state-machines-workflows/deterministic-vs-model-steps.md) |
| "等齐太慢，能不能先到先走？" | 可以，但那是另一种模式（如判别器），要显式声明并处理迟到结果；汇合规则是设计选择，必须写下来 | [07.2 答辩追问](../content-drafts/state-machines-workflows/branch-parallel-merge.md) |
| "顺序执行也敢叫并行模式？" | 实现的是控制流形状与汇合规则，不是并发调度；真并发归 27 | [07.2 适用边界](../content-drafts/state-machines-workflows/branch-parallel-merge.md) |
| "routing 里模型负责什么、代码负责什么？未知类别怎么办？" | 模型只分类；走哪条路径由代码按允许表决定；未知类别显式停止（`unknown_category`），**不设静默默认** | [07.3 模式一](../content-drafts/state-machines-workflows/workflow-patterns.md)、演示④ |
| "投票全票一致能推出结论正确吗？" | 不能。演示⑦全票但与事实相反；计票与采纳规则是代码定的，正确性不是 | [07.3 模式二](../content-drafts/state-machines-workflows/workflow-patterns.md) |
| "投票 5 次：3 甲 1 乙 1 失败，采纳吗？2 甲 2 乙 1 失败呢？" | 前者采纳（3×2>5）；后者 `no_majority`——分母是总次数而不是有效票数 | [07.3 练习 2 与参考分析](../content-drafts/state-machines-workflows/workflow-patterns.md) |
| "计划给出 4 个子任务但上限 3，你派几个？" | 一个都不派（`worker_budget`）；"先派前 3 个丢掉第 4 个"会静默丢任务 | [07.3 模式三与练习 3](../content-drafts/state-machines-workflows/workflow-patterns.md) |
| "用了 evaluator-optimizer 就等于有质量保证？" | 不。保证来自判据分离与独立检查；演示⑩形状与停止原因都一样，草稿照样缺字段 | [07.3 反模式](../content-drafts/state-machines-workflows/workflow-patterns.md)、[07.4 代码证明不了的三件事](../content-drafts/state-machines-workflows/deterministic-vs-model-steps.md) |
| "轮次用尽停下来，留下的草稿能直接用吗？" | 不能默认合格：`revision_budget` 的输出是最后一份草稿，测试断言它仍缺字段；合格判定要交给独立检查或人 | [07.3 模式四](../content-drafts/state-machines-workflows/workflow-patterns.md)、[07.4 停止原因表](../content-drafts/state-machines-workflows/deterministic-vs-model-steps.md) |
| "评估说 revise 却不给缺口，下一轮算什么？" | 只是重掷骰子：`evaluator_invalid` 显式停止，不浪费轮次 | [07.3 模式四](../content-drafts/state-machines-workflows/workflow-patterns.md)、演示⑨ |
| "成功回执缺 `data` 键，和 `data` 是空列表，一样处理吗？" | 不一样：前者坏回执 → `WORKER_FAILED`；后者合法（判据是**键存在性**而不是真值） | [07.4 回执契约](../content-drafts/state-machines-workflows/deterministic-vs-model-steps.md)、[练习 2](../content-drafts/state-machines-workflows/deterministic-vs-model-steps.md) |
| "台账里 `model_calls` 为什么必须等于替身实际被调用次数？" | 失败时补记一行会虚高调用数，把"试过一次失败"读成"试了两次"；一次执行一行 | [07.4 记账要诚实](../content-drafts/state-machines-workflows/deterministic-vs-model-steps.md) |
| "只留异常类型名，出问题怎么查？" | 类型名足以归因到分支与失败种类，原文留本地日志；面向学习者的记录不能带出路径与参数片段 | [07.4 答辩追问](../content-drafts/state-machines-workflows/deterministic-vs-model-steps.md) |
| "152 项测试全绿，能说明这套工作流可靠吗？" | 只说明执行端逻辑符合本章列出的规则；不证明任意输入正确，更不证明真实模型质量 | [07.4 答辩追问](../content-drafts/state-machines-workflows/deterministic-vs-model-steps.md)、[README 验证边界](../content-drafts/state-machines-workflows/README.md) |
| "这些模式是不是必须照着用？" | 原文明说不是规定式的；先找最简方案，必要时才加复杂度，甚至可能根本不该建 Agent 系统 | [07.3 来源与它的边界](../content-drafts/state-machines-workflows/workflow-patterns.md)、练习 1(a) |

## 7. 遗留跨章文案问题（只记录，未修改）

1. **第 06 章末段的"正文未就绪"将在阶段 B 后过时**：[content/agent-loop/loop-failures.md:168](../../content/agent-loop/loop-failures.md) 写"去第 07 章 状态机与工作流（正文未就绪，见大纲）"。本章草稿已就绪但**未同步**，所以这句话现在仍然正确；建议阶段 B 同步时改为直达 `../state-machines-workflows/README.md`。
2. **第 03 章两处指向大纲的链接同上**：[content/prompt-design/decomposition-prompts.md:66](../../content/prompt-design/decomposition-prompts.md) 与 `:81` 把控制流拆分指向 `../../outline.md`。阶段 B 可改为直达 07.2／07.3。
3. **Anthropic 链接路径不一致（不是错误）**：[content/agent-overview/workflow-vs-agent.md:9](../../content/agent-overview/workflow-vs-agent.md) 用 `/research/building-effective-agents`，本章用规范路径 `/engineering/building-effective-agents`。两者本轮均返回 200。建议阶段 B 统一到 `/engineering/`，但**不要**为此改动 01 章的其他文字。
4. **STATUS 待更新**：[STATUS.md:12](../../STATUS.md) 仍是"01–06 章已有正文"。本章只完成阶段 A，按约束未改 STATUS，交由 Codex 处理。
5. **前置与解锁口径一致，无需回改**：[docs/unlock-rules.md:33](../unlock-rules.md) 的"07 状态机与工作流｜硬前置 01、04｜推荐 05｜整章包含模型步骤，不能只因状态机第一节简单就初始开放"与 [outline.md:141](../../outline.md) 的入口说明一致，本章 README 与 07.1 均按此写，未自行放宽。
6. **01.2 的定义被复用而非重写**：07.4 直接引用 [workflow-vs-agent.md:31](../../content/agent-overview/workflow-vs-agent.md) 的确定性步骤／模型步骤定义与"固定控制流不保证所有模型结果一致"。若阶段 B 调整 01.2 措辞，需同步 07.4 的引用句。
7. **与第 06 章的划界已写死，不重讲**：循环级预算与协作式取消／截止时间归 06，本章只做计数预算与 `cancel` 事件；任务级规划反思归 08，持久化与中断恢复归 14，审批归 16，框架承载状态与路由归 17，多 Agent 编排归 21，权限归 24，评估验证系统方法归 25，追踪归因归 26，并发调度与任务级可靠执行归 27，成本优化归 29。这些指向在四节"适用边界"里逐条出现，未扩建任何一章的能力。
8. **本章示例刻意无 live 模式**：与第 06 章一致，四个文件不含任何请求代码。若产品希望"第 07 章也能一键真跑"，那是新增能力，建议另开任务，而不是在本章塞进网络代码。

## 8. 附：第 06 章真实评分校准轨道的状态（同一轮用户请求的另一半）

用户请求的第二条轨道是"开发侧用通过和不通过两组答案校准第 06 章的真实评分"，已确认方案为**隔离身份＋单章测试解锁**。当前状态：

- 已完成：正反例答案文档 [docs/testing/chapter06-interview-answers.md](../testing/chapter06-interview-answers.md)（A 版预期不通过／B 版预期通过，含规则表与隔离身份校准步骤）；驱动 `.superpowers/sdd/2026-11-18-chapter06-scoring-calibration/`（`vitest.config.ts`、`calibration.test.ts`），走真实 `LiveService` + 真实 `deepseekGrader`，教材快照／提示／结构化校验／追问／分数／发奖全部用产品代码，数据库指向脚本目录内的隔离 `dryrun.sqlite`，**未读写 `.local/interviews.sqlite`，未触碰用户已有身份、进度或余额**。
- **dry 模式已跑通**（替身评分器，未调用模型，结果存 `dryrun-result.json`）。
- **真实模型模式尚未执行**：两次尝试被权限判定拦下，随后向用户请求计费授权的提问也被拒绝。按"不重复被拒动作"的约束，**本轮不再尝试**，也没有发送任何真实或计费调用。
- 需要用户批准或自行执行的命令（项目根目录，预计 6–12 次计费调用）：
  `pnpm exec vitest run --config .superpowers/sdd/2026-11-18-chapter06-scoring-calibration/vitest.config.ts`
- 执行后才会有 `docs/content-reviews/06-scoring-calibration.md` 与 `docs/chapter06-scoring-calibration.json`（两者目前**都不存在**，答案文档里的链接是预留）。
- 纪律：实际评分偏离预期时记录为待复核问题，**不为了通过测试改评分规则、阈值或关键主题标记**。单章测试解锁只作用于隔离身份，不改全局前置规则。

---

**停止点：阶段 A 完成，待 Codex 复核。** 未自评通过，未同步正式教材（`content/state-machines-workflows/` 未建立、`pnpm content` 未运行、网页与考核未接入），未提交、未推送、未部署、未重启预览，未继续第 08 章。

复核可直接复跑 §4.1 的三条命令与 §4.2 的两项机械检查，并按 §1 的哈希比对文件是否被改动。第 06 章评分校准轨道需要用户先批准计费调用，见 §8。