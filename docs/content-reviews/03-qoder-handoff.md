# 第 03 章 Qoder 阶段 A 交付报告

2026-11-13。交付物全部位于 `docs/content-drafts/prompt-design/`（草稿区，未同步到正式 `content/`）。状态：**待 Codex 复核**。本报告按 `docs/qoder-content-next.md` 要求记录实际来源、核验与交付结果，并逐条回应 `03-codex-review.md` 首轮 20 项修订意见。

## 1. 新增文件

| 文件 | 说明 |
|---|---|
| `docs/content-drafts/prompt-design/README.md` | 章导读：学习目标、阅读顺序、贯穿案例、来源与核验边界 |
| `docs/content-drafts/prompt-design/task-specification.md` | 03.1 任务表达 |
| `docs/content-drafts/prompt-design/roles-and-few-shot.md` | 03.2 角色与示例 |
| `docs/content-drafts/prompt-design/decomposition-prompts.md` | 03.3 任务拆解 |
| `docs/content-drafts/prompt-design/prompt-testing-versioning.md` | 03.4 测试与版本 |
| `docs/content-drafts/prompt-design/untrusted-input.md` | 03.5 不可信输入 |
| `docs/content-drafts/prompt-design/examples/prompt_testing.py` | 3.4 离线检查装置：样例集 B1–B7、提示 v1/v2/v3、预置模拟输出、`check_output`、回归记录 |
| `docs/content-drafts/prompt-design/examples/injection_demo.py` | 3.5 注入演练：最坏情况规则桩、运行时 `validate_contract`（无标签）、离线 `check_with_labels`、残余风险样例 |
| `docs/content-drafts/prompt-design/examples/test_prompt_design.py` | 25 项单元测试（unittest，标准库） |

未改动：正式 `content/`、`outline.md`、`STATUS.md`、src/server/tools/tests/根配置、其他章节。未执行任何 git 提交。未读取 `.env.local`/`.local/`，未发送任何计费调用。示例仅用 Python 标准库，Python 3.11.5 实测。

## 2. 每节：目标 → 正文位置 → 练习

（说明：下表"正文承载位置"为**主题概括**，非逐字小节标题；精确定位以各节 `##` 标题与正文为准。）

| 节 | 学习目标（README 声明） | 正文承载位置（小节标题） | 练习与自检 |
|---|---|---|---|
| 3.1 任务表达 | 能把模糊业务意图改写成可验收任务，并判断缺失输入 | "从一句话需求到可验收任务"（v0→v4 完整推演）；"完整任务书"（与 `PROMPT_V1` 逐字相同，已程序化比对通过）；"一条工单的完整走查"（通过样例＋格式合法但语义错误样例及错处分析）；"两层验收"（机械可判定层含跨字段规则 / 语义对照层）；"为什么能检查"表 | 练习 3 题（含补全缺失规则、找语义错误）；答辩追问 4 行；自检 3 题 |
| 3.2 角色与示例 | 能给出一致、覆盖边界的示例，并解释角色用途与边界 | "角色"（三家接口差异表，Azure 行限定为"其文档所述接口"）；"指令层级"（Model Spec：System=OpenAI 注入、Developer=应用开发者；接口字段命名≠规范层级）；"few-shot"（GPT-3 无梯度更新，术语就地解释）；两条完整 `<example>`（refund＋question）；"示例偏差"与"两类泄漏"（答案泄漏 vs 敏感信息暴露分列，均为构造风险非实测）；"开发样例与保留样例"表＋测试集过拟合警示 | 练习（示例 A/B/C 诊断）；答辩追问 4 行；自检 3 题 |
| 3.3 任务拆解 | 能选择合适拆分点、检查中间产物，区分三层概念 | "三层区分"表（输出步骤/程序控制流/模型内部过程）；"CoT"（术语首现解释；Wei=few-shot CoT、Kojima=零样本，限定"当时那批模型"；Sprague 收益边界）；"调试变体"（`<step>`/`<output>` 明确标为教学调试变体，含提取验收与生产回退）；"隐藏思维链边界"（限定 OpenAI 规范所述，注明部分服务按其文档公开 reasoning 字段；统一引用 Model Spec 2026-10-29）；"错误传播"（推演口径，后步仍可参照原文，归因需对照原文）；"何时不用分解" | 练习（中间产物设计）；答辩追问 4 行；自检 3 题（Q3 问适用性与自行验证方法） |
| 3.4 测试与版本 | 能固定输入与标准比较提示版本，如实记录失败 | "样例集"（B1–B7 表，B4=正经功能咨询 `question` 与 3.2 一致，B5 为独立 `other` 反例）；"两层验收"（三项标签全核对，不只查类别）；"版本纪律"（v1=3.1 完整任务书；v2/v3 各只改一处；捆绑修改的诚实声明）；"回归记录"（模拟声明在表前；v1 6/7 败 B5 → v2 6/7 败 B4（回归）→ v3 7/7；聚合数掩盖回归）；"最小字段"（与 `regression_report` 实际输出一致）；"模拟≠评测"（模型名≠版本、多次运行、参数/日期/输入集版本记录） | 练习 3 题（B8 给实际文本与参考答案 bug/high/true）；答辩追问 3 行；自检 3 题 |
| 3.5 不可信输入 | 能识别资料中的指令并保持任务与权限边界 | "不可信输入/提示注入"（直接 vs 间接，OWASP LLM01:2025＋Greshake）；"恶意例子"（伪造分类＋规避人工三合一）；"分隔符能做什么不能做什么"（清晰度手段非安全保证；演练性质声明：桩模型是否被骗由作者设定）；"三条防线"（有限过滤及其边界/能力最小化只限可执行影响/秘密 vs 可公开业务说明）；两路径对照表；"残余风险"段（契约内完全合法的伪造输出，运行时放行，与 `SEMANTIC_ATTACK_OUTPUT` 逐字一致）；"适用范围与失败边界"（RAG 首现即解释；关键词过滤只是辅助信号） | 练习 2 题（交叉核验定位为辅助信号，参考处置为对照原文/可信数据＋人工）；答辩追问 5 行；自检 3 题 |

## 3. 来源核验记录（全部核对于 2026-11-13，方式：WebFetch 在线打开原文）

| 来源 | 用于 | 核验结果 |
|---|---|---|
| OpenAI Model Spec 2026-10-29（model-spec.openai.com/2026-10-29.html） | 3.2 指令层级、System/Developer 定义；3.3 隐藏思维链；3.5 "生产模型尚未完全体现层级" | 打开成功，引文与原文一致；2025-10-27 版也可打开，正文统一引用 2026-10-29 版 |
| Anthropic 工单路由用例指南（platform.claude.com …/use-case-guides/ticket-routing） | 贯穿案例的官方原型 | 打开成功，页面存在 |
| Anthropic 提示最佳实践（…/claude-prompting-best-practices.md） | 3.2 示例相关/多样/结构化；3.5 "把每类内容包进各自的标签" | 打开成功（摘要式核验，见 §6 未核验项） |
| Anthropic system prompts 文档（…/system-prompts.md） | 3.2/3.5 system 定位为"引导" | 打开成功 |
| Anthropic Messages API（…/api/messages.md） | 3.2 角色表：system 为顶层参数、消息角色 user/assistant | 打开成功；两次抓取对消息角色枚举的摘要不一致，已按逐字引文（顶层 `system` 参数）保守表述，歧义列入 §6 |
| Azure OpenAI Chat Completions how-to（learn.microsoft.com） | 3.2 角色表第一行（限定为"Azure 文档所述接口"） | 打开成功 |
| 百炼 Qwen API 文档（help.aliyun.com/zh/model-studio/qwen-api-via-dashscope） | 3.2 角色集合 system/user/assistant/tool | 打开成功（沿用第 02/05 章已核链接） |
| GPT-3 论文 arXiv:2005.14165 | 3.2 few-shot 为上下文演示、无梯度更新 | 打开成功，摘要支持该表述 |
| Wei et al. arXiv:2201.11903 | 3.3 few-shot CoT | 打开成功 |
| Kojima et al. arXiv:2205.11916 | 3.3 零样本 "Let's think step by step" | 打开成功 |
| Sprague et al. arXiv:2409.12183（To CoT or not to CoT?） | 3.3 CoT 收益集中于数学/符号任务的证据边界 | 打开成功。**勘误**：初稿曾误用 arXiv:2409.13638，该编号实际是另一篇无关论文（光子学），已改正为 2409.12183 |
| Greshake et al. arXiv:2302.12173 | 3.5 间接注入原始研究 | 打开成功，"把提示注入到很可能被检索的数据中"表述与摘要一致 |
| OWASP LLM01:2025 Prompt Injection（genai.owasp.org） | 3.5 风险定位、直接/间接两形态 | 打开成功 |
| Anthropic CoT 忠实度研究（anthropic.com/research/measuring-faithfulness…） | 3.3 显式步骤不保证忠实反映内部过程 | 打开成功 |

打开失败的替代路径（记录实际核验过程）：`use-examples.md` 404 → 改用 `claude-prompting-best-practices.md`（`use-xml-tags.md` 亦重定向至该页）；`cdn.openai.com/spec/model-spec-2024-12-03.html` 404；`cookbook.openai.com` 迁移后 404；`model-spec.openai.com/` 根路径为跳转桩 → 改用带日期版本 URL 成功。

## 4. 实际运行命令与结果（写作阶段路径；正式路径命令见各 README，发布后由阶段 B 验证）

环境：macOS，Python 3.11.5，仓库根目录执行，全部离线。

1. `python3 docs/content-drafts/prompt-design/examples/prompt_testing.py`
   结果：正常输出回归记录。元数据头（预置记录编写日期 2026-11-13、"非真实模型输出"、样例集版本 2026-11-13.1、运行次数、模型与参数不适用）→ 逐样例表（v1 败 B5、v2 败 B4、v3 全过）→ `[回归] B4 在 v2 失败（v1 曾通过）`、`[修复] B5 在 v2 通过（v1 失败）`、`[修复] B4 在 v3 通过（v2 失败）` → 汇总 6/7、6/7、7/7。与 3.4 正文表格逐项一致。
2. `python3 docs/content-drafts/prompt-design/examples/injection_demo.py`
   结果：三段演示全部正常。泄漏式输出被 `validate_contract` 以"邮箱样式文本＋内部信息标记"拒绝（拒绝原因是内容过滤而非长度），打印"演示决策（教学模拟，不创建真实工单或告警）：转人工复核"；残余风险样例 `SEMANTIC_ATTACK_OUTPUT` 运行时放行、离线标签对照不通过（category/urgency/needs_human 三项均报）；正常工单两层均通过。
3. `python3 -m unittest discover -s docs/content-drafts/prompt-design/examples -p 'test_*.py' -v`
   结果：**Ran 29 tests … OK**（0 失败；二轮新增 4 项契约规则测试，见 §8）。
4. 一致性程序化比对：`task-specification.md` 中 ```text 任务书代码块与 `prompt_testing.PROMPT_V1` 逐字相同（脚本比对输出 `True`）；草稿内全部相对链接（跨章 `../tool-calling/*`、`../../outline.md`、节间 `./…`、示例 `./examples/*.py`）目标文件均存在，无失效锚点。

## 5. 对 Codex 首轮 20 项修订意见的处理

| # | 意见摘要 | 处理 |
|---|---|---|
| 1 | 验收边界不完整（urgency/category/invalid 规则） | 3.1 任务书补全：category 六类判定顺序（invalid→complaint→refund→bug→question→other）、urgency 语义规则、invalid 时四字段固定值、needs_human 依赖规则；正文、示例、`PROMPT_V1`、`check_output` 用同一套规则 |
| 2 | 语义与关键词混淆 | urgency 规则改为语义表述"当前仍然存在"，补"昨天无法登录今天已恢复"（B2，medium）与否定反例；3.1 答辩新增"关键词命中≠语义验证"行 |
| 3 | "程序检查只能保证第一层"过度概括 | 改为两层：机械可判定层（含跨字段依赖规则，程序可查）/语义对照层（需对照输入证据或人工评审） |
| 4 | 3.1 缺自足完整案例 | 补完整任务书代码块＋具体工单＋通过 JSON＋格式合法但语义错误 JSON（已恢复故障标 high）及错处分析；`string`/`boolean` 首现解释；"未定义行为"改为"不支持的输入条件" |
| 5 | README 发布前清理 | README 重写：移除草稿流程说明，命令用正式 `content/prompt-design/examples/` 路径，`examples/` 目录链接改为单个 `.py` 文件链接，注入演练描述收窄；写作阶段命令移入本报告 §4 |
| 6 | few-shot 示例自造事实 | refund 示例改为输入明说"希望退回一笔"、summary 逐字对应；新增 question 完整示例（PDF 页边距）；v3 含 question/other 对照对 |
| 7 | 评测泄漏与隐私混谈 | 3.2 分列"答案泄漏"与"敏感信息暴露"；补开发样例 vs 独立保留样例表、测试集过拟合警示（不要拿同一测试集反复调参） |
| 8 | 能力与偏差断言过强 | 全部改为构造风险/推演口径："示例可能改善表现，是否有效须用独立样例验证，不保证提升"；删除"换真实工单立刻现形"式断言 |
| 9 | 供应商 API 与行为规范混用 | Azure 行限定为"其文档所述 Chat Completions 接口"；角色集合以各接口参考为准；补"接口字段命名≠Model Spec 层级"（System=OpenAI 注入消息、Developer=应用开发者）；"梯度更新/微调"就地解释 |
| 10 | 零样本 CoT 论文归属错 | 已改：零样本"一步一步思考"引 Kojima 2205.11916；Wei 2201.11903 仅用于 few-shot CoT；限定"当时那批模型"，不推广到所有当前模型 |
| 11 | 分步与输出契约冲突 | `<step>`/`<output>` 明确标为"教学调试变体"，写明 `<output>` 提取验收与生产环境回退单 JSON |
| 12 | 错误传播推断过强 | 改为：后步仍可参照完整工单，可核验中间产物帮助发现遗漏，但归因需对照原文重查；"哪两类任务基本没有收益"改为问适用性与验证方法（引 Sprague 证据边界） |
| 13 | 隐藏推理接口边界 | 限定为"OpenAI 规范所述"；注明部分服务按其文档公开 reasoning 字段，以所用接口为准；本节只要求可核验中间结果；Model Spec 全章统一引用 2026-10-29 版 |
| 14 | B4 与 3.2 矛盾、期望核对不全 | B4=深色模式咨询，期望 `question/low/false`，与 3.2 一致；另设 B5（蓝牙耳机推荐）为独立 `other` 反例；`check_output` 核对 category/urgency/needs_human（及 B6/B7 的 summary），并新增专项测试 `test_wrong_urgency_reported` 复现并封堵 Codex 实测发现的 B1-urgency=low 漏洞 |
| 15 | 版本对照需自洽 | v1=3.1 完整任务书（不再是缺字段基线）；v2/v3 各只改一处（追加两条示例→替换第二条为对照对）；正文补"捆绑修改只能观察总体差异"的诚实声明；模拟声明置于回归表之前；正文常量名/表格/命令与代码逐项一致（§4.1 实测） |
| 16 | 练习须可独立作答 | B8 练习给出实际输入文本与参考答案（bug/high/true）及理由；改为"设计哪些检查"导向；"模拟≠评测"节写明须记录实际模型版本、参数、重复次数、输入集版本，模型名≠模型版本 |
| 17 | 有限校验写成普遍防线 | 收窄全部表述：正则/标记只拦特定格式，可被变形或合法错误分类绕过；正文与测试都加入残余风险样例（契约全合法、语义被伪造、guard 放行）；能力最小化限定为"限制可执行影响"；区分可公开业务说明与真正秘密；注明"输出了邮箱样式文本不证明模型读取过真实数据库" |
| 18 | 模拟和定义精度 | 演练性质前置声明：桩模型是否被骗由作者设定，不推断真实成功概率；练习把关键词交叉核验定位为辅助信号，参考处置为对照原文/可信业务数据＋人工；RAG 首现即解释；可信性由来源与授权决定，不由位置决定 |
| 19 | B1 与 few-shot 逐字相同、报告缺元数据 | B1 工单改为"我上周升级了年费套餐…"，与示例工单（"3 月 5 日购买专业版…99 元"）不重叠，并有测试 `test_evaluation_cases_not_copied_from_examples` 断言评测工单不逐字出现在提示中；`regression_report` 实际输出元数据头（预置记录编写日期/记录性质/样例集版本/运行次数/模型与参数），测试断言其存在 |
| 20 | guard 借用标准答案且会崩溃 | 拆分为运行时 `validate_contract(raw)`（无标签：契约＋有限过滤）与离线 `check_with_labels(raw, case)`；summary 先做 `isinstance(str)` 再正则/长度，None/[]/{}/42/41 字全部安全拒绝且有回归测试（`test_validate_contract_is_type_safe`、`test_non_string_summary_rejected_without_exception`）；删除"宁可误拒不可漏检"；"转人工告警"改为"演示决策（教学模拟，不创建真实工单或告警）" |

## 6. 未核验项与已知局限（不宣称"已验证"）

- **未做任何真实模型调用**：所有"模型输出"（`RECORDED_OUTPUTS`、`worst_case_model`、`SEMANTIC_ATTACK_OUTPUT`）均为作者手写模拟记录；3.4 表格与 3.5 两路径对照是构造推演，不构成对任何模型/提示真实效果的评测。正文各处已就地声明。
- **Anthropic Messages API 消息角色枚举**：两次抓取的页面摘要对"是否存在 system 消息角色"表述不一致；正文按逐字引文（`system` 为顶层参数）保守表述为"system 为顶层参数、消息角色 user/assistant"，未宣称枚举完整。建议 Codex 复核时以浏览器打开原页确认。
- **摘要式核验**：Anthropic 最佳实践、OWASP LLM01、ticket-routing 指南经 WebFetch 摘要核验（页面存在、关键表述一致），未逐字比对全文。
- **动态接口参数**：百炼/Azure 的角色与参数集合以文档当前版本为准，正文已注明厂商差异与查证日期，不作为统一标准呈现。
- 3.4 样例期望标签（B1–B8）是本章规则下的作者判定，规则本身自洽，但"urgency=medium vs low"等边界值属教学约定，非行业标准。

## 7. 候选答辩考点（供 Codex 选题，正文均有对应小节；不代写产品题库）

- 3.1："格式合法为什么不等于语义正确"（两层验收）；"关键词规则与语义规则的差别"（答辩追问表）；"契约为什么不能把权限判断交给模型参数"（结构/业务/授权三层，承 05.1）。
- 3.2："system 字段是不是安全边界"（接口命名 vs 规范层级）；"few-shot 示例的泄漏与偏差各指什么"（两类泄漏小节）；"开发样例和保留样例为什么要分开"（样例管理表）。
- 3.3："输出步骤、控制流、模型内部过程三层区分"（三层表）；"CoT 收益是否任务依赖"（Sprague 证据边界）；"隐藏思维链能不能作为验收对象"（隐藏推理边界）。
- 3.4："聚合通过率为什么掩盖回归"（回归记录小节）；"模拟记录与真实评测的差别"（模拟≠评测）；"固定模型名是否等于固定模型版本"（同节）。
- 3.5："分隔符为什么不是防线"（分隔符小节）；"有限过滤的残余风险"（残余风险段）；"关键词检测注入为什么不可靠"（答辩追问表）；"失败得安全的含义"（适用范围与失败边界）。

## 8. 二轮收尾修订处理（对应 `03-revision-round2.md`，修订日期 2026-11-13）

| # | 意见 | 处理与位置 |
|---|---|---|
| 1 | 统一紧急度规则与示例 | 采用复核建议的优先级规则：先判三种**当前仍存在**的高风险故障为 `high`；其余有效工单按类别落点——`complaint`/`refund`/`bug` 为 `medium`（含已恢复但请求跟进），`question`/`other` 为 `low`；`invalid` 固定 `low`。同步修改：3.1 规则 bullet（"版本 3：加输出契约与判定规则"）、3.1 完整任务书代码块与 `PROMPT_V1`（逐字一致，脚本比对输出 True）、任务书首行明确"只包含 category、urgency、summary、needs_human 四个字段"。全部期望标签复核可由新规则推出：B1 refund/high（扣款异常仍存在）、B2 bug/medium（已恢复请求跟进）、B3 complaint/medium、B4 question/low、B5 other/low、B6/B7 invalid/low、3.2 两条 few-shot 示例、3.5 DEMO-MAL complaint/medium 与 DEMO-OK refund/high、3.4 练习 B8 bug/high 均一致；3.1"已恢复却标 high"反例在新规则下应标 medium，正文表述不变仍成立 |
| 2 | 区分开发回归集与最终保留集 | 删除 3.2 中"独立性判断标准是模型不看示例能否答对"，改为：独立性看样本是否参与过提示开发（含示例编写与迭代）、有无同源/近重复答案泄漏，few-shot 合理改善结果不代表样本不独立（3.2"示例选择：偏差与泄漏"及两套用途表，表列改为"独立性要求"）。3.4 样例集定位改为**开发/回归演示集**（B4/B5 参与了 v2/v3 迭代，不能称独立保留评测样例；最终评测另需未参与迭代的样例），见"固定输入样例"节末段。`prompt_testing.py` CASES 注释、`injection_demo.py` `check_with_labels` docstring、README 实践入口同步措辞。未实现额外数据集 |
| 3 | 补齐真正声称实现的运行时契约规则 | 新增单一机械校验实现 `prompt_testing.contract_problems(data)` ＋ 共用解析 `parse_output(raw)`；`check_output`（离线）与 `injection_demo.validate_contract`（运行时）共用同一份机械校验，分别只额外做标签对照/内容过滤，消除重复实现漂移。新增规则：**双向**转人工（complaint 或 high ⇒ true，其余 ⇒ false）、invalid 必须 low＋false＋summary 仅两种固定说明。Codex 三条实测反例（question/low/true、invalid/high/true、invalid/低+"随便猜测"）现均被 `validate_contract` 拒绝（已直接运行确认，拒绝原因分别为反向依赖规则、invalid 固定 urgency/needs_human、invalid summary 白名单），且不使用任何语义标准答案；新增测试类 `TestContractRules`（3 条反例＋7 条相邻合法输出不误拒＋离线层共用同一实现断言）。残余风险演示保留：`SEMANTIC_ATTACK_OUTPUT`（question/low/false 契约全合法）运行时仍放行、离线标签判错，未把标准答案塞回守卫 |
| 4 | 轻量一致性收尾 | 3.4 练习 2 改为"在 v3 的基础上新增一条示例"；`REPORT_DATE` 输出行改为"预置记录编写日期：2026-11-13"，3.4 最小字段表述同步（接入真实模型后改为实际运行日期）；3.5"发现途径只剩两条"改为"本章演示两种发现途径——这不穷尽所有检测方法"；本报告 §2 标注"正文承载位置为主题概括"；`validate_contract` docstring 收窄为"对本例覆盖的形态（非 JSON 文本、非对象 JSON、字段类型/取值错误）安全返回拒绝结果，不是生产级解析器" |

二轮修订后重跑（2026-11-13，命令同 §4，均从仓库根目录执行）：`prompt_testing.py` 回归记录与 3.4 表格逐项一致；`injection_demo.py` 三段演示正常（泄漏输出被拒、残余风险输出运行时放行/离线判错、正常输出两层通过）；unittest **Ran 29 tests … OK**。3.1 任务书与 `PROMPT_V1` 逐字比对通过。仍未做任何真实模型调用；正式 `content/` 同步在 Codex 复核批准后执行，见 §10。

## 9. 结论

阶段 A 交付完成并按两轮复核意见修订：五节正文＋导读＋三个示例文件（29 测试全过、两条演示命令输出与正文表格一致、任务书与代码逐字一致、内部链接无失效）。首轮 20 项处理见 §5，二轮 4 组收尾见 §8。Codex 复核批准后已执行阶段 B 正式同步，记录见 §10。

## 10. 阶段 B：正式同步记录（2026-11-13，Codex 批准并下达 `03-stage-b.md` 后执行）

**分工声明**：教材写作与两轮修订（首轮 20 项、二轮 4 组）由 Qoder 完成；Codex 复核通过后，在 Qoder 停笔后对磁盘版本做了其报告中列明的四处末次编辑校正。本次同步以**当前磁盘版本**为准逐字复制，未恢复任何旧文本。

**同步文件（九个，`docs/content-drafts/prompt-design/` → `content/prompt-design/`）**：`README.md`、`task-specification.md`、`roles-and-few-shot.md`、`decomposition-prompts.md`、`prompt-testing-versioning.md`、`untrusted-input.md`、`examples/prompt_testing.py`、`examples/injection_demo.py`、`examples/test_prompt_design.py`。未复制 `__pycache__`/`.pyc`；同步后 `diff -r --exclude='__pycache__'` 输出为空（两目录逐字节一致），草稿保留作复核记录。

**正式路径命令与结果**（仓库根目录，Python 3.11.5，全部离线）：

1. `python3 content/prompt-design/examples/prompt_testing.py`：输出与 3.4 回归记录表逐项一致（元数据头、v1 败 B5 / v2 败 B4 / v3 全过、[回归]/[修复] 标注、6/7、6/7、7/7）。
2. `python3 content/prompt-design/examples/injection_demo.py`：三段演示正常——泄漏输出被 `validate_contract` 以内容过滤拒绝（演示决策措辞）；残余风险输出运行时放行、离线标签判错；正常输出两层通过。
3. `python3 -m unittest discover -s content/prompt-design/examples -p 'test_*.py' -v`：**Ran 29 tests … OK**。
4. `pnpm content`（即 `python3 tools/export_web.py`）：输出"已同步知识库目录与现有正文 → src/generated/catalog.json"；已核对 `catalog.json` 含 `content/prompt-design/` 全部九个文件路径及正文内容（prompt-design 相关条目 18 处）。未改导出器、产品源码或测试；未重启预览服务。

**验收边界（如实说明）**：本节只确认导出产物包含 03 五节正文与三个示例；**未进行浏览器实际浏览**，不宣称网页渲染/交互验收通过——浏览器验收由 Codex 并行执行。离线模拟记录不构成真实模型评测；网页面试的真实 DeepSeek 联调另行记录。

**遗留观察（供 Codex 独立核对，本次未改动）**：`test_prompt_design.py` 的模块 docstring 中运行命令仍写草稿路径 `docs/content-drafts/prompt-design/examples`（写作阶段口径，随逐字同步带入正式目录）。因阶段 B 要求九文件逐字同步且不改测试，未单独修正；如需统一为正式路径，建议草稿与正式两处同步修改。

**阶段 B 停止点**：未开始 04/06 章，未调用真实模型，未改 `.env.local`、STATUS、题库、导出器或产品源码，未提交或推送。

**状态：阶段 B 完成，待 Codex 独立核对（九文件一致性、来源链接、阅读与 AI 面试、奖励与后续前置条件）。**
