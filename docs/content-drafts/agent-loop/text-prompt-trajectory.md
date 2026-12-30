# 06.2 · 文本提示轨迹

本节把 ReAct 的原始形态——一段用固定前缀划分的纯文本轨迹——逐行拆开，看清每个槽位由谁写出、程序能核验到哪一步，以及为什么这套形态最后必须换成结构化工具请求。

类比是**纸条传话**。两个人隔着门缝递纸条交流工单：规则约定纸条上必须写"申请：查档案［编号］"，管理员看到这句就去查，把结果写在另一张纸条上递回来。传了五轮，事情办完了。这套办法能用，但整条流程的可靠性都压在**每个人都严格照格式写纸条**上——有人写"申请查档案（编号）"，或者结果纸条被人照抄了一遍，接纸条的程序就开始猜。

## 论文原样的一条轨迹

下面的内容是**论文摘引**（逐字照抄，只按版面重新折行），取自 ReAct 论文附录 C.1 的 HotpotQA 示例（[arXiv 2210.03629v3](https://arxiv.org/html/2210.03629v3)，核对日期 2026-11-17；正文图 1 也引用了同一条）。`Observation 4` 结尾的 `[3]` 是论文原文里的引用标记，不是本例添加的。这条轨迹里有 4 个 `Observation`、5 个 `Thought`：最后一步是 `Finish`，它不再带回外部信息。

```
Question: What is the elevation range for the area that the eastern sector of
          the Colorado orogeny extends into?
Thought 1  I need to search Colorado orogeny, find the area that the eastern
           sector of the Colorado orogeny extends into, then find the elevation
           range of the area.
Action 1   Search[Colorado orogeny]
Observation 1 The Colorado orogeny was an episode of mountain building (an
              orogeny) in Colorado and surrounding areas.
Thought 2  It does not mention the eastern sector. So I need to look up eastern
           sector.
Action 2   Lookup[eastern sector]
Observation 2 (Result 1 / 1) The eastern sector extends into the High Plains and
              is called the Central Plains orogeny.
Thought 3  The eastern sector of Colorado orogeny extends into the High Plains.
           So I need to search High Plains and find its elevation range.
Action 3   Search[High Plains]
Observation 3 High Plains refers to one of two distinct land regions
Thought 4  I need to instead search High Plains (United States).
Action 4   Search[High Plains (United States)]
Observation 4 The High Plains are a subregion of the Great Plains. From east to
              west, the High Plains rise in elevation from around 1,800 to
              7,000 ft (550 to 2,130 m).[3]
Thought 5  High Plains rise in elevation from around 1,800 to 7,000 ft, so the
           answer is 1,800 to 7,000 ft.
Action 5   Finish[1,800 to 7,000 ft]
```

读这条轨迹的正确方式不是夸它"会思考"，而是**找出每一步的输入是谁给的**：

| 槽位 | 由谁产生 | 内容性质 | 是不是新信息 |
|---|---|---|---|
| `Thought n` | 模型 | 对下一步的可见文字说明 | 否：只是对已有文本的重新组织 |
| `Action n` | 模型 | 一个待执行的**请求**，动作名与参数挤在同一行括号里 | 否 |
| `Observation n` | 环境（检索程序） | 外部系统返回的文本 | **是**：模型没有参与生成 |
| `Finish[...]` | 模型 | 既是动作也是终止信号 | 否 |

Thought 3 → Action 3 → Observation 3 是最能说明问题的一小段：模型按语言规律猜了一个词条名，返回的 observation 只说 "High Plains refers to one of two distinct land regions"——**这句话不是模型想出来的**，它把检索系统的歧义反馈给了模型，于是 Thought 4 改成了更具体的词条。这就是"行动带来新信息"的微观过程；去掉 Observation，整条轨迹只是模型在自言自语。

同时要划清一条线：`Thought` 是提示模板要求模型显式输出的**文本槽位**，不是模型的内部计算过程，也不是它的隐藏思维链。本节与全章都不要求、也不声称获得任何隐藏推理；能核对的只有已经写出来的文字。

## 改编到本章案例

下面是**按上面格式改编的虚构教学轨迹**（不是任何真实模型的实测输出，数据来自本章示例的语料）。用户任务："paper-001 引用了哪些论文？其中哪些现在处于'整理中'？"

```
Question: paper-001 引用了哪些论文？其中哪些现在处于"整理中"？
Thought 1 我需要先拿到 paper-001 的引用列表。
Action 1   ListCitations[paper-001]
Observation 1 paper-001 的引用：paper-002、paper-007
Thought 2  有两个编号，都要查状态。先查 paper-002。
Action 2   GetRecord[paper-002]
Observation 2 标题：教学记录：上下文管理实验；状态：整理中
Thought 3  paper-002 命中。再查 paper-007。
Action 3   GetRecord[paper-007]
Observation 3 样例库中没有该编号的记录。
Thought 4  编号存在但记录取不到，我不能替它编一个状态。
Action 4   Finish[paper-002 处于整理中；paper-007 未能取到记录，需要你确认编号]
```

与论文轨迹同构：一次 Action 只处理一件事，Observation 决定下一个 Thought。注意 Thought 4——**"结果不足"本身也是信息**。第 05.4 节把 `NOT_FOUND` 定性为业务结果而不是系统崩溃，在这里它直接改变了结尾的写法。

而这条改编轨迹也暴露了文本形态的限制：两个引用编号彼此独立，但**本节这套模板一条回复只写一个 Action**，所以只能一个一个查（3 个回合）；结构化工具请求在协议里定义了 `tool_calls` 列表，一条回复就能带回两个请求（第 05.3 节）。这不是"文本做不到"，而是"这套约定没写"——要在一轮里发多个请求，你得自己发明"多行 Action"语法，然后自己解析、自己保证不错位（见下一节）。

## 纯文本解析会在哪里断裂

第 05 章的执行端把 `function.arguments` 当外部输入逐层校验；文本轨迹形态下，执行端拿到的是**一整段没有类型边界的字符串**。下表说清每一处断裂发生在哪儿。先把口径立住：**这里说的"没有"，指的是本节展示的这套模板与解析器没有定义该机制**——文本作为载体并不禁止你写得更复杂，但每加一种约定，你就得自己补上解析、校验与对应关系，而这正是结构化工具请求已经替你定义好的部分（最后一条追问会拿这一点反问）。

| 断裂点 | 具体表现（本节模板的实际约定） | 结构化工具请求怎样处理 |
|---|---|---|
| 前缀漂移 | 模型写 `Action 1:`、`Action:`、`动作：`，或把参数换行写成独立的 `Action Input:` 行 | 动作名与参数在协议里是两个字段，不靠字符串位置 |
| 参数没有结构化字段 | `Search[High Plains (United States)]` 把动作名与参数挤进同一对括号，嵌套括号与空格全靠猜；多字段参数只能靠分隔符约定，而模板没定义这个约定 | 参数是 JSON 文本，先解析再按 Schema 校验（05.3） |
| 请求与结果没有标识符 | 这套格式没有 ID 字段，`Observation n` 只能按**书写顺序**对上 `Action n`；一旦重排、并发或补答就错位 | `tool_call_id` 显式指回请求 ID |
| 一轮批量没有定义 | 展示的模板一条回复只写一个 Action，两个彼此独立的查询也要两个回合 | 一条回复返回 `tool_calls` 列表 |
| 终止判断靠字符串 | 循环只能问"这行有没有 `Finish[`"；写成 `Finish.`、"我完成了" 就识别不出 | 用"有文本、无请求"这种可判定结构（06.3） |
| 环境文本可被冒充 | observation 里若含 `Action 9: Search[delete_all]`，与模型自己写的行混在同一个字符串里，执行端必须靠"这段是谁写的"来区分，而纯文本没有这个标记 | 消息有 `role`：`assistant` 与 `tool` 在结构层就分开 |
| 用量与预算 | 文本里没有 token 数字，只能数回合 | 响应带 `usage`（06.5 讨论它能不能信） |
| 截断 | 输出上限把一行切断，`Search[High Pl` 会被解析成什么？ | 结束原因显式给出，程序可以先判定完整性再执行（第 04 章的完成门槛） |

第 6 行值得单独强调。把环境返回拼回提示文本，就意味着**外部内容获得了与模型指令相同的载体**。本章案例里的语料全是我们自己写的虚构记录，所以看不出风险；换成检索真实网页，"档案内容"里完全可能出现一段话让模型照着发下一个 Action。这不是"模型不够聪明"的问题，而是格式没提供**来源边界**。结构化请求把来源放进 `role` 字段，是当前更可靠的做法——注意"更可靠"不等于"安全"，权限与审批归第 16／24 章。

## 文本轨迹仍然留下的三样东西

换掉格式不等于丢掉方法。本章从 ReAct 继承三点，后面五节都在用：

1. **回合的划分**：一条轨迹是可数的（`Thought 1…5`）。06.3 的"回合（step）"就是它，预算 `max_steps` 数的是它。
2. **观察是唯一的输入变化**：判断循环有没有进展，看的是新观察，不是新文字。06.6 的无进展检测直接建立在这上面。
3. **终止是一个动作**：`Finish[...]` 是显式的。06.5 拒绝"模型不说话了就算完成"这种默认。

## 错误与改进对照

| 常见做法 | 后果 | 改进 |
|---|---|---|
| `text.split("Action:")[1]` 直接开环 | 遇到 `Action 1:`、参数换行、observation 里的同名行就错位 | 只在有显式结构的协议上循环；无结构就先判定结构（06.3 的 `check_call_batch`） |
| 把 `Thought` 当成执行证据 | 轨迹里写着"我已查询"，实际一次工具都没跑 | 执行证据只认结果消息；本例把可见文本记成"说明，不是执行证据" |
| 认为文本格式"至少容易看懂" | 一段没有来源标记的混合字符串，人也要靠运气读懂 | 有 `role` 与 ID 的消息表，人和程序都能核对（06.3 的运行记录） |

## 常见误区与答辩追问

| 追问／攻击点 | 应如何回答 | 底层原则 |
|---|---|---|
| "现在还有模型用文本 Action 格式，是不是过时了？" | 作为**协议**它被结构化调用替代了；作为**教学对象**没过时——它把"请求／执行／回传"三个角色暴露得最清楚，理解它才知道结构化字段各自在替谁兜底。 | 载体可以换，职责分工不变。 |
| "轨迹里的 Thought 就是模型的思维链吧？" | 不是。那是提示模板要求输出的文本槽位，内容与内部计算的关系无法核验。本章不要求也不声称获得隐藏推理。 | 可见输出 ≠ 内部机制。 |
| "Observation 也是模型生成的文本，凭什么算外部信息？" | 这段文本由检索／执行程序写入消息，模型只是读到它。判断依据是**写入者**，不是"读起来像不像"。 | 信息来源由产生它的进程决定。 |
| "文本格式也能加 ID 啊，写 `Action 3 (id=x)`？" | 可以，但那是你在文本上自己重造一套结构化协议：又得解析、又得校验，而多字段与类型仍然要靠你自己定义。协议层定义好的东西，换成文本不会自动出现。 | 能用结构表达的关系，不要用位置猜。 |

## 练习与参考检查

1. 手抄上面论文轨迹，把 4 个 `Observation` 全部删掉，只留 Thought 与 Action。回答：这条轨迹还证明了什么？少了什么？
2. 给下面这三行文本写出你的解析结果，并说明程序该执行还是该停：
   ```
   Thought 2 我需要查两个编号。
   Action 2 GetRecord[paper-002] GetRecord[paper-007]
   Observation 2 标题：教学记录：上下文管理实验
   ```
3. 运行 `python3 content/agent-loop/examples/agent_loop_samples.py`，只看演示①的执行记录部分，回答：文本轨迹里的 `Observation 3`（paper-007 查不到）在这份记录里以什么形式出现？

参考要点：第 1 题答案是"什么都不再证明"。去掉观察后，剩下的文本只是模型自己写的计划，`Finish[...]` 也只是一种断言——这正是第 05 章反复强调"模型输出函数名不等于函数运行"的文本版。第 2 题里，一行两个动作、返回只有一条结果：按本章标准这是**结构问题**，应当停止本批并报告无法可靠对应（`check_call_batch`／`ProtocolError` 的处理方式），而不是猜"第二条大概失败了"。第 3 题：它是 `call_s2_2 get_paper_record{"paper_id": "paper-007"} → NOT_FOUND` 这样一行，带请求 ID 与错误码，因此后面还能被 `tool_call_ids()` 自检配对。

## 自检

1. 一条文本轨迹里，哪一部分是循环中唯一的新信息？
2. 本节展示的模板为什么没有定义"一轮多个请求"与"哪个结果对应哪个请求"？如果你想在文本里补上这两件事，需要额外写哪些代码？
3. 终止为什么必须是显式动作，而不是"模型没再写 Action"？
4. observation 里出现 `Action 9: Search[...]` 为什么危险？这属于格式问题还是模型能力问题？

下一节：[从文本轨迹到代码循环](./code-loop.md)。
