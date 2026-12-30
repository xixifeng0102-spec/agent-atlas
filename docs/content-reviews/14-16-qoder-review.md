# 第 14–16 章独立复核（Qoder）

任务单：[docs/qoder-chapters14-16.md](../qoder-chapters14-16.md)。复核日期：2026-11-19。
复核对象：`content/session-state/`（14）、`content/long-term-memory/`（15）、`content/human-collaboration-ux/`（16），**全程只读**。
对照依据：[outline.md:227-267](../../outline.md) 的三节小节表与跨章归属、[docs/unlock-rules.md:40-42](../unlock-rules.md) 的前置基线与 [§6 内容约束](../unlock-rules.md)。
独立探针：[14-16-review-probes.py](./14-16-review-probes.py)（本轮新增，28 项，断言正文承诺的应有行为；不修改教材、不联网、SQLite 只用临时目录）。

三个离线示例已按任务单从仓库根目录复跑，**全部退出码 0**（命令与输出见 §4）。但"示例跑通"不等于"正文承诺被兑现"：探针 28 项里 **12 项通过、16 项未通过**（unittest 汇总 `failures=14, errors=3`；14 条失败断言中有 2 条来自同一用例的两个子用例），未通过全部集中在任务单点名的检查重点上。

---

## 1. 各章结论

### 第 14 章 会话状态与持久化 — **不通过，需修订后再发布面试**

方向正确：三类状态分得清（14.1）、`(owner, session)` 复合键确实做到了同名会话隔离、v1→v2 迁移保留数据库原行供核对、未知版本 9 被明确拒绝、关库重开后数据仍在。这五条本轮都实测通过。

但任务单点名的三项里，**只有"同名会话的身份隔离"和"未知版本"达标**：

- **旧快照迁移会静默丢数据**：v1 记录里除 `step` 以外的字段（产物 ID、审批状态、工作流版本、会话范围、待办）在迁移后全部消失，只剩 `{version, phase}`。这正好推翻 14.4 自检 2"如何确认一次迁移没有改变审批状态"。
- **缺产物时的恢复完全没有实现**：示例没有产物表、没有存在性检查，`artifact_ids` 指向不存在的产物也照样返回"可恢复"。14.4 恢复顺序第 3 步的承诺在代码里找不到对应物。
- 坏快照（缺 `version`、v1 缺 `step`、快照不是对象）抛的是 `KeyError`／`TypeError`，不是正文要求的"明确拒绝"；v2 缺 `phase` 甚至直接放行。
- 14.2 正文写"缺少授权时返回明确的拒绝状态"，示例对越权 owner 返回 `None`，与"会话不存在"无法区分——正文与示例互相矛盾。

### 第 15 章 长期记忆与维护 — **不通过，隐私相关一条须优先修**

方向正确：主记录权威、候选只贡献版本号、版本落后即不采纳、跨 owner 读不到、删除后旧版本号读不到。这五条实测通过，"读取端核对主记录版本"的设计是对的。

但任务单点名的三项都有缺口：

- **删除后迟到索引的处理只在"版本单调"的前提下成立**：删除被写成 `Memory(3, None)`，没有独立的删除事件；一旦主记录被回写成旧版本（正是 15.4 自检 2 问的"旧备份重新上线"），已删内容立刻重新可读。隐私章里这是最该修的一条。
- **偏好更正的作用域没有实现**：键是 `(owner, key)`，没有项目／范围维度。15.3 承诺"若新信息来自另一项目，记录不同范围"，而按现有键写入就是覆盖，且旧值不留任何历史，"标记旧版已替换"无从谈起。
- **主记录与派生副本的区别讲清了，但记录本身撑不起正文承诺**：`Memory` 只有 `version`／`value` 两个字段，15.1 要求的来源 ID、范围、授权、时间、有效期一个都没有；15.2 要求的"按身份、用途、版本和有效期过滤"只做了身份＋版本。未命中／过期／已删除三种情况返回同一个 `None`，调用方无法生成 15.4 要求的差异化删除回应。
- 15.4 的《个人信息保护法》链接指向市场监管总局域名，本轮核验被拦，**未能确认**（见 R15-8）。

### 第 16 章 人工协作与交互体验 — **不通过，有一条危险输入缺陷**

方向正确：过期版本拒绝、非授权身份拒绝、拒绝后停止动作、重复确认幂等、身份检查先于版本检查（不泄露版本信息）。这五条实测通过，README 也诚实声明"只更新本轮内存状态"。

但任务单点名的三项缺口最大：

- **审批与计划版本的绑定只绑了版本号**：`Review` 没有计划标识、没有共享目标／作用范围。两个内容完全不同的计划只要同为 revision 2，旧确认就能通用——16.1 自检 2"用户只确认了草稿内容，能否据此共享给新的组"在示例里无法被阻止。
- **用户所见状态没有证据**：`decide` 只能产出 `approved`／`rejected`，16.1 状态表里的 `draft`／`delivered` 和"发送已发起／结果未知／确认完成"的四态区分都没有实现，也没有任何外部回执对象。`approved` 完全来自一次本地函数调用。
- **过期确认、拒绝、重复提交这三项本身达标，但"改决定"被混进"重复提交"**：已批准后再提交拒绝，返回 `already_decided` 且状态仍是 `approved`，用户的新决定被静默忽略；16.2 表格里的两条撤回路径没有任何代码。
- **危险输入**：`approve` 走真值判定，字符串 `"false"`、`"no"` 会被当成**同意**，`None`／`0`／`[]` 会被当成**拒绝**。一个格式错误的请求就能把共享批准掉。

### 跨章共性结论

三章都是"薄稿"：每节 19–28 行、2–4 个小标题、只有 3 条自检；已出版的 05 章每节 64–104 行、5–6 个小标题（5 节含"常见误区与答辩追问"），06 章每节 112–331 行、8–12 个小标题（含练习与参考检查、常见误区与答辩追问、错误与改进对照、适用边界）。14–16 的小标题只有"自检"（14 处）、"来源"（4 处）与正文主题标题，**练习、答辩追问、错误与改进对照、适用边界四类一个都没有**。三章 README 都没有 unlock-rules §6 要求的"学习结果"清单，也都没有独立测试文件（`find test_*` 为 0），示例即全部验证。三章已在产品目录里标记为正文完成（`catalog.json` written 4/4、4/4、6/6，`.py` 可下载），但 `src/chapter-assessments.ts` 只配置了 01–06，**这三章目前没有面试**，所以下述问题不会被考核暴露。

**优先修订顺序**：R16-1（字符串 `"false"` 变成同意）→ R15-1（已删记忆复活）→ R14-1／R14-2（迁移丢数据、坏快照抛 KeyError）→ R14-5（缺产物恢复未实现）→ R16-2（审批未绑定计划身份）→ R16-5（无交付回执）→ RX-1（`-O` 下断言失效）。其余按 §2 分级。

---

## 2. 已复现的问题

每条给出文件与行号、输入、实际结果、预期结果、建议改法。探针名对应 [14-16-review-probes.py](./14-16-review-probes.py)，可直接复跑。分级：**P1 必须修**（正确性／隐私／授权）、**P2 应修**（正文承诺未兑现）、**P3 建议**（一致性与表述）。

### 2.1 第 14 章

#### R14-1 · P1 · v1→v2 迁移静默丢弃除 `step` 外的全部字段

- 位置：[content/session-state/examples/checkpoint_demo.py:15-16](../../content/session-state/examples/checkpoint_demo.py)；承诺见 [checkpoints.md:7](../../content/session-state/checkpoints.md)（最小记录含会话范围、待办、已确认产物位置、对外动作回执）与 [restart-and-migration.md:21](../../content/session-state/restart-and-migration.md)（自检 2"如何确认一次迁移没有改变审批状态"）。
- 输入：v1 快照 `{"version":1,"step":"waiting_review","owner":"alice","session":"review","workflow_version":"review-v3","artifact_ids":["list-7"],"pending":["paper-007"],"approval":{"revision":2,"state":"awaiting_review"}}`。
- 实际：`restore()` 返回 `{'version': 2, 'phase': 'waiting_review'}`——产物、待办、审批状态、工作流版本、会话范围全部消失，且无任何提示。
- 预期：迁移保住已确认事实；无法映射的字段要么保留、要么明确拒绝恢复，不能静默丢弃。
- 探针：`test_v1_migration_preserves_confirmed_artifacts_and_approval`（FAIL，`None != ['list-7']`）。
- 建议：把迁移改成显式逐字段映射（`step→phase`，其余键原样带过或按白名单转换），遇到未知键给出可定位的拒绝；示例种子数据里放一条**含审批状态**的 v1 记录，并断言迁移前后审批状态与产物 ID 不变。这一条同时是 14.4 自检 2 的可运行答案。

#### R14-2 · P1 · 坏快照抛 `KeyError`／`TypeError`，不是"明确拒绝"

- 位置：[checkpoint_demo.py:15](../../content/session-state/examples/checkpoint_demo.py)、[:16](../../content/session-state/examples/checkpoint_demo.py)、[:19](../../content/session-state/examples/checkpoint_demo.py)；承诺见 [restart-and-migration.md:7](../../content/session-state/restart-and-migration.md)（第 1 步"检查状态字段、数据版本和工作流版本"）与 [:12](../../content/session-state/restart-and-migration.md)（"未知版本应明确拒绝恢复"）。
- 输入／实际（三组，均已复现）：
  | 输入快照 | 实际 | 抛出位置 |
  |---|---|---|
  | `{"phase":"waiting"}`（缺 version） | `KeyError: 'version'` | 第 15 行 |
  | `{"version":1}`（v1 缺 step） | `KeyError: 'step'` | 第 16 行 |
  | `[]`（快照不是对象） | `TypeError: list indices must be integers or slices, not str` | 第 15 行 |
- 预期：与未知版本同一类明确失败（`ValueError` 或自定义恢复异常），带可定位信息，而不是让调用方接到一个裸 `KeyError`。
- 探针：`test_missing_version_is_explicitly_refused`、`test_v1_missing_step_is_explicitly_refused`、`test_non_object_snapshot_is_explicitly_refused`（三项 ERROR）。
- 建议：`restore()` 开头先 `isinstance(data, dict)` 与必需键检查，再判版本；统一抛一种恢复异常，消息里带 owner／session／缺失字段名，**不要回显快照全文**（与 16.4"内部异常和私有资料不应出现在用户消息中"一致）。

#### R14-3 · P2 · v2 快照缺 `phase` 也放行

- 位置：[checkpoint_demo.py:17-19](../../content/session-state/examples/checkpoint_demo.py)。
- 输入：`{"version":2}`。实际：原样返回 `{'version': 2}`，恢复"成功"。预期：缺阶段字段不可恢复，应拒绝或标记为不可用。
- 探针：`test_v2_snapshot_missing_phase_is_refused`（FAIL，`ValueError not raised`）。
- 建议：v2 分支同样校验必需键（`phase`，以及 R14-6 的 `workflow_version`），与 v1 分支共用一套字段检查，避免两处各写一份。

#### R14-4 · P2 · 越权读取与"会话不存在"返回同一个 `None`

- 位置：[checkpoint_demo.py:12-13](../../content/session-state/examples/checkpoint_demo.py)；正文 [isolation-and-storage.md:7](../../content/session-state/isolation-and-storage.md)"缺少授权时返回明确的拒绝状态"。
- 输入：`restore(db,"other","review")`（会话存在但不属于该 owner）与 `restore(db,"alice","no-such-session")`（会话不存在）。
- 实际：两者都是 `None`，调用方无法区分越权与不存在。
- 预期：正文承诺的"明确的拒绝状态"。
- 探针：`test_unauthorized_scope_is_distinguishable_from_missing_session`（FAIL，`None == None`）。
- 建议：二选一，**不要保持现状**。(a) 示例改为返回可区分的拒绝结果或抛授权异常，并在正文说明内部拒绝原因要留痕；(b) 若刻意防会话枚举，则把 14.2 那句改成"对外统一表现为不存在，内部记录拒绝原因与告警"，并解释这一取舍。当前是正文与示例互相矛盾，学习者照哪一边写都会被另一边判错。

#### R14-5 · P1（缺口）· "缺产物时的恢复"没有任何实现

- 位置：[checkpoint_demo.py](../../content/session-state/examples/checkpoint_demo.py) 全文（43 行，无产物表、无存在性检查）；承诺见 [restart-and-migration.md:9](../../content/session-state/restart-and-migration.md)（第 3 步"验证已知产物存在，检查待审批、未知回执和失效引用"）、[isolation-and-storage.md:22](../../content/session-state/isolation-and-storage.md)（自检 3"状态记录引用已删除的产物时，恢复如何呈现"）。这是任务单对 14 章点名的检查重点之一。
- 输入：v2 快照 `{"version":2,"phase":"waiting_review","artifact_ids":["list-7"]}`，数据库里只有 `checkpoint` 一张表，`list-7` 不存在。
- 实际：`restore()` 返回 `{'version': 2, 'phase': 'waiting_review', 'artifact_ids': ['list-7']}`，没有任何缺口提示。
- 预期：恢复结果能指出失效引用，让用户看到"可恢复位置 + 缺失产物"，而不是一个看起来完整的状态。
- 证据：本轮定点运行 E2（§4.3）。
- 建议：示例加一张 `artifact` 表（或一个内存清单）与一条悬空引用，恢复时输出缺失清单并断言缺失被点名；正文 14.4 补一句"缺失产物不等于不可恢复，但必须显式呈现，且不能据此继续写入"。

#### R14-6 · P2（缺口）· `workflow_version` 只在正文表格里，示例数据与恢复逻辑都不含它

- 位置：[checkpoints.md:12](../../content/session-state/checkpoints.md)（表格列 `workflow_version | review-v3 | 避免拿新流程重放旧阶段`）；[checkpoint_demo.py:27-31](../../content/session-state/examples/checkpoint_demo.py) 的三条种子数据都没有该字段；[restart-and-migration.md:7](../../content/session-state/restart-and-migration.md) 第 1 步要求检查它。
- 输入：不含 `workflow_version` 的 v2 快照。实际：照常恢复。预期：能识别"旧流程的阶段被新执行器重放"。
- 证据：E2。
- 建议：种子数据补 `workflow_version`，`restore()` 对不支持的工作流版本明确拒绝，并加一条断言；这样才能回答 14.4 自检 1"为什么快照格式版本和工作流版本要分别记"。

#### R14-7 · P3 · 14.3／14.4 提到示例却没有链接

- 位置：[checkpoints.md](../../content/session-state/checkpoints.md)、[restart-and-migration.md](../../content/session-state/restart-and-migration.md) 全文无 `./examples/` 链接；只有 [isolation-and-storage.md:9](../../content/session-state/isolation-and-storage.md) 有。15.2 与 16.2 都给了直达链接。
- 建议：两节各补一条直达 `./examples/checkpoint_demo.py` 的链接，保持全章一致。

### 2.2 第 15 章

#### R15-1 · P1 · 删除后回写旧版本，已删记忆立刻复活

- 位置：[content/long-term-memory/examples/memory_demo.py:11-15](../../content/long-term-memory/examples/memory_demo.py)（`load` 只比版本号）、[:26](../../content/long-term-memory/examples/memory_demo.py)（删除写成 `Memory(3, None)`）；承诺见 [deletion-and-privacy.md:7](../../content/long-term-memory/deletion-and-privacy.md)（"检查从旧备份恢复后是否重新暴露已删记录"）、[:9](../../content/long-term-memory/deletion-and-privacy.md)（"示例保留删除事件用来阻止旧版本重入"）、[:18](../../content/long-term-memory/deletion-and-privacy.md)（自检 2）。
- 输入：`store[key]=Memory(3,None)`（删除）→ `store[key]=Memory(1,"Markdown")`（模拟从旧备份恢复主记录）→ `load(store,"alice","output_format",1)`。
- 实际：返回 `'Markdown'`。已删除的偏好重新可读，且用的正是删除前的旧索引版本号。
- 预期：删除事件优先于版本比较，任何版本号都不能让已删记录重新生效。
- 探针：`test_deleted_memory_cannot_return_after_older_version_write`（FAIL，`'Markdown' is not None`）。
- 建议：把删除做成**独立记录**（删除事件／墓碑，含删除时间与单调序号），`load` 先查删除事件再比版本；示例补一条"回写旧版仍读不到"的断言。同时把 15.4 那句"示例保留删除事件"改成与代码一致——目前代码里并没有事件，只有一个值为 `None` 的版本。

#### R15-2 · P2 · 键里没有项目／范围维度，另一项目的更正会覆盖本项目且不留历史

- 位置：[memory_demo.py:19-24](../../content/long-term-memory/examples/memory_demo.py)（键为 `("alice","output_format")`）；承诺见 [conflict-and-correction.md:7](../../content/long-term-memory/conflict-and-correction.md)（"若新信息来自另一项目，记录不同范围"）、[:16](../../content/long-term-memory/conflict-and-correction.md)（"标记旧版已替换"）、[:12](../../content/long-term-memory/conflict-and-correction.md)（"保留来源与时间，等待核对"）。这是任务单对 15 章点名的"偏好更正的作用域"。
- 输入：同一 `(owner,key)` 先写 `Memory(1,"Markdown")`（项目 A 的偏好），再写 `Memory(2,"CSV")`（来自项目 B 的更正），然后 `load(...,1)`。
- 实际：返回 `None`——项目 A 的旧值被彻底覆盖，连历史都不存在，无法"等待核对"。
- 预期：不同范围各自成记录；更正只影响声明的范围，旧版可追溯。
- 探针：`test_correction_from_another_project_does_not_destroy_this_project`（FAIL，`None != 'Markdown'`）。
- 建议：键扩为 `(owner, scope, key)`（`scope` 可以是项目／团队／个人），或保留版本历史表；示例加一条"跨项目更正不影响本项目偏好"的断言，并演示 15.3 表格里"团队偏好与个人偏好不同"那一行。

#### R15-3 · P2 · 未命中／过期／已删除三种情况返回同一个 `None`

- 位置：[memory_demo.py:13-15](../../content/long-term-memory/examples/memory_demo.py)；承诺见 [deletion-and-privacy.md:9](../../content/long-term-memory/deletion-and-privacy.md)（"用户可见的删除回应清楚写出已停止使用以及尚待完成的范围"）。
- 输入：`load(store,"alice","no-such-key",1)`、`load(store,*key,1)`（版本落后）、`load(store,*key,3)`（已删除）。
- 实际：三次都是 `None`，调用方无法据此生成不同文案。
- 预期：三种结果可区分，才能分别呈现"没有这条记忆""候选已过期，正在重建索引""已删除，派生副本尚待清理"。
- 探针：`test_missing_stale_and_deleted_are_distinguishable`（FAIL，`1 != 3`）。
- 建议：返回带原因的结果（如 `(reason, value)`）或抛可区分异常；15.2／15.4 补一张"原因 → 用户可见文案"的对照表，与 16.4 的写法一致。

#### R15-4 · P2（缺口）· `Memory` 撑不起 15.1／15.2 承诺的字段与过滤

- 位置：[memory_demo.py:5-8](../../content/long-term-memory/examples/memory_demo.py)（`Memory` 只有 `version`、`value`）；承诺见 [memory-types.md:14](../../content/long-term-memory/memory-types.md)（"候选记忆附上来源 ID、范围、授权、时间和有效期"）、[retrieval-memory.md:7](../../content/long-term-memory/retrieval-memory.md)（"进入上下文前均要按当前身份、用途、版本和有效期过滤"）。
- 输入：任何一条记忆。实际：无来源、无范围、无授权、无时间、无有效期字段；`load` 只过滤身份＋版本，用途与有效期无从过滤。
- 预期：示例能演示"过期记忆不被采纳""用途不符不被采纳"。
- 探针：`test_memory_record_carries_source_scope_and_expiry`（FAIL，`Memory 只有 ['value','version']`）。
- 建议：dataclass 补 `source`／`scope`／`expires_at`（授权可由 `scope` 表达），`load` 增加有效期与用途过滤，并加一条过期反例。15.1 自检 2"如何把候选记忆与授权写入分开"也才有可运行答案。

#### R15-5 · P3 · README 对"迟到副本"的声称强于示例实际验证的范围

- 位置：[content/long-term-memory/README.md:5](../../content/long-term-memory/README.md)"删除后迟到的副本无法重返检索结果"；示例里没有索引对象，"迟到"只体现为调用方传入一个旧版本号（[memory_demo.py:11](../../content/long-term-memory/examples/memory_demo.py) 的 `indexed_version` 参数）。
- 实际：该保证依赖版本单调，R15-1 已证明前提可被打破。
- 建议：README 收窄为"版本号落后的候选不被采纳"，15.2 明写"本示例不模拟真实索引、并发写入与迟到投递"。示例现有的"候选全文不参与判断"是安全的一侧，值得在正文点明（本轮 E5 已确认）。

#### R15-6 · P3 · 15.4 未按大纲引用第 24 章

- 位置：[deletion-and-privacy.md](../../content/long-term-memory/deletion-and-privacy.md) 全文无"24"；[outline.md:249](../../outline.md) 的内容边界写"合规工程边界引用 24"。
- 建议：在"法规边界"段末补一句指向第 24 章的可选阅读（不新增硬前置）。

#### R15-7 · P3 · README 把硬前置写成"建议"

- 位置：[long-term-memory/README.md:5](../../content/long-term-memory/README.md)"建议先读第 09、11、14 章"；[unlock-rules.md:41](../unlock-rules.md) 里 09、11、14 是**直接必须前置**（AND），推荐先学只有 24。
- 对照：[human-collaboration-ux/README.md:3](../../content/human-collaboration-ux/README.md) 写"先读第 05、14 章"，与硬前置一致；[session-state/README.md:3](../../content/session-state/README.md) 写"先读状态机与工作流"，也一致。
- 建议：改为"必须先通过第 09、11、14 章"，避免读者以为可以跳过 11 直接学检索式记忆。

#### R15-8 · P1（未核验）· 《个人信息保护法》链接来源存疑，本轮未能核验

- 位置：[deletion-and-privacy.md:13](../../content/long-term-memory/deletion-and-privacy.md)，链接为 `https://www.samr.gov.cn/zw/zfxxgk/fdzdgknr/bgt/art/2023/art_f374e8245320413181742e6d1baf4366.html`，正文声称"中国《个人信息保护法》第四十七条列出应删除的条件及部分特殊处理边界"。
- 实际：本轮对 samr.gov.cn 的抓取被权限判定拦下，**没有读到页面内容**，因此无法确认该页是否包含 PIPL 全文、是否包含第四十七条。域名属市场监管总局，而 PIPL 通常由全国人大网发布，这一点只能作为疑点，不能作为结论。
- 预期：法条引用指向可核验的官方文本，并标注核对日期（本章其余来源都没有标核对日期，见 RX-4）。
- 建议：人工核验该 URL；若不符，改引 `npc.gov.cn` 的官方文本，逐字核对第四十七条后再写条号，并补核对日期。**在核验前不要宣称该引用已验证。**

### 2.3 第 16 章

#### R16-1 · P1 · 非布尔决定被真值判定静默采纳：字符串 `"false"` 变成同意

- 位置：[content/human-collaboration-ux/examples/approval_demo.py:19](../../content/human-collaboration-ux/examples/approval_demo.py)`state = "approved" if approve else "rejected"`。
- 输入／实际（本轮 E6 全部实测）：
  | `approve` | 实际状态 | 实际 reason |
  |---|---|---|
  | `"false"` | `approved` | `approved` |
  | `"no"` | `approved` | `approved` |
  | `0` | `rejected` | `rejected` |
  | `None` | `rejected` | `rejected` |
  | `[]` | `rejected` | `rejected` |
  | `True` | `approved` | `approved` |
- 预期：决定必须是明确的布尔意图；非法输入明确拒绝（如 `invalid_decision`），既不批准也不拒绝。依据 [approval-and-handoff.md:7](../../content/human-collaboration-ux/approval-and-handoff.md)（保存"用户决定"）与 [uncertainty-and-failure-ux.md:12](../../content/human-collaboration-ux/uncertainty-and-failure-ux.md)（"语言应与实际状态匹配"）。
- 探针：`test_string_false_is_not_an_approval`、`test_none_is_not_a_rejection`（均 FAIL）。
- 建议：在身份与版本检查之后加 `if not isinstance(approve, bool): return review, "invalid_decision"`；示例补 `"false"`／`None` 两条反例断言。这是本轮最危险的一条：一个格式错误的请求就能把"共享给另一个组"批准掉，而 16.1 的全部设计前提正是"有副作用的操作必须先拿到明确同意"。

#### R16-2 · P1 · 审批只绑定版本号，不绑定计划身份与作用范围

- 位置：[approval_demo.py:5-10](../../content/human-collaboration-ux/examples/approval_demo.py)（`Review` 只有 `revision`／`reviewer`／`state`）、[:12-20](../../content/human-collaboration-ux/examples/approval_demo.py)（`decide` 只比 `revision`）；承诺见 [approval-and-handoff.md:7](../../content/human-collaboration-ux/approval-and-handoff.md)（"将待审批的操作、计划版本、作用范围和用户决定保存为可恢复的状态"）、[:21](../../content/human-collaboration-ux/approval-and-handoff.md)（自检 2"用户只确认了草稿内容，能否据此共享给新的组？"）。这是任务单对 16 章点名的"审批与计划版本的绑定"。
- 输入：`plan_a = Review(2,"alice")`（共享给 A 组）与 `plan_b = Review(2,"alice")`（共享给 B 组），对 `plan_b` 调用 `decide(plan_b,"alice",2,True)`。
- 实际：返回 `approved`；且 `plan_a == plan_b` 为 `True`——两个业务内容不同的计划在数据上完全无法区分，同一张确认票可以通用。
- 预期：确认绑定到用户实际看过的那份计划与那个共享目标；换了目标或内容，旧确认失效。
- 证据：E4。
- 建议：`Review` 增加 `plan_id` 与 `scope`（目标组／资源 ID），`decide` 校验 `(plan_id, scope, revision)` 三者一致；示例补一条"只改共享范围、不改版本号，旧确认也必须失效"的断言。当前示例只演示了 revision 递增这一种失效方式，而 16.2 自检 1 问的正是"改了共享范围后，旧确认还对应当前计划吗"。

#### R16-3 · P2 · "改决定"与"重复确认"同一归宿，用户的新决定被静默忽略

- 位置：[approval_demo.py:17-18](../../content/human-collaboration-ux/examples/approval_demo.py)；承诺见 [plan-state-modification.md:11-12](../../content/human-collaboration-ux/plan-state-modification.md)（确认后执行前撤回／已提交后请求撤回）、[uncertainty-and-failure-ux.md:12](../../content/human-collaboration-ux/uncertainty-and-failure-ux.md)。
- 输入：先 `decide(pending,"alice",2,True)` 得到 `approved`，再 `decide(approved,"alice",2,False)`。
- 实际：返回 `(approved, "already_decided")`——状态仍是批准，reason 说的是"已经决定过"，用户以为自己改成了拒绝。
- 预期：区分"重复同一决定"（幂等回执）与"不同决定"（进入撤回流程或明确告知需要撤回），对应 16.2 表格的两条撤回路径。
- 探针：`test_changed_decision_is_not_reported_as_repeat_confirmation`（FAIL）。
- 建议：`already_decided` 分支比较新决定与已记录决定：相同则回幂等回执，不同则回 `needs_withdrawal`（或实现一个最小 `withdraw()`）；16.2 补一段可运行的撤回示例，并说明"已提交后撤回"只能进入核实／补偿，不能保证撤销。

#### R16-4 · P2 · 非法／未就绪状态被说成"已经决定过"

- 位置：[approval_demo.py:17-18](../../content/human-collaboration-ux/examples/approval_demo.py)（`if review.state != "awaiting_review"` 一律回 `already_decided`）；[approval-and-handoff.md:9-14](../../content/human-collaboration-ux/approval-and-handoff.md) 的状态表含 `draft`。
- 输入：`decide(Review(2,"alice","draft"),"alice",2,True)`。实际：`already_decided`。预期：草稿尚未进入待审批，应回 `not_ready`／`invalid_state`，而不是声称用户已经决定过。
- 探针：`test_draft_state_is_not_reported_as_already_decided`（FAIL）。
- 建议：把状态校验改成白名单——只有 `approved`／`rejected` 才回 `already_decided`，`draft` 回 `not_ready`，其余回 `invalid_state`。这也是 16.4"语言应与实际状态匹配"的直接应用。

#### R16-5 · P1（缺口）· 没有交付与回执状态，"用户所见状态是否有证据"无法核验

- 位置：[approval_demo.py](../../content/human-collaboration-ux/examples/approval_demo.py) 全文（模块公开面只有 `Review`、`decide`、`dataclass`）；承诺见 [approval-and-handoff.md:14](../../content/human-collaboration-ux/approval-and-handoff.md)（`delivered` 行要求"显示外部业务回执"）、[:16](../../content/human-collaboration-ux/approval-and-handoff.md)（"服务应区分已经通过确认、发送已发起、发送结果未知、发送确认完成"）、[:22](../../content/human-collaboration-ux/approval-and-handoff.md)（自检 3"通过审批和共享成功各需要什么证据"）。这是任务单对 16 章点名的第三项。
- 输入：任何一次成功确认。实际：`decide` 只能产出 `approved`／`rejected`（E3 实测），没有 `draft`／`delivered`，没有发送中／结果未知态，也没有任何外部回执对象；`approved` 完全来自一次本地函数调用。
- 预期：示例能区分"用户批准了"与"共享真的成功了"，并在回执丢失时停在"结果未知"。
- 建议：补一个隔离的内存"外部服务"对象与 `delivered`／`send_unknown` 两态，演示三种结局：回执成功 → `delivered`；回执丢失 → `send_unknown`（不得当成成功）；未发送 → 仍是 `approved`。这与第 06 章"结果未知的活动"和第 14 章"对外动作回执"是同一套判据，可直接复用其措辞。16.1 自检 3 才有可运行答案。

#### R16-6 · P2（缺口）· 没有决定审计字段，授权审核者与实际决定人被混为一个字段

- 位置：[approval_demo.py:5-10](../../content/human-collaboration-ux/examples/approval_demo.py)、[:20](../../content/human-collaboration-ux/examples/approval_demo.py)（`return Review(revision, actor, state)` 用 `actor` 覆盖 `reviewer`）；承诺见 [identity-in-collaboration.md:3](../../content/human-collaboration-ux/identity-in-collaboration.md)（"记录是谁提出、确认和执行某个动作"）、[:7-12](../../content/human-collaboration-ux/identity-in-collaboration.md)（资料所有者／编辑者／审核者／执行服务四角色）、[:22](../../content/human-collaboration-ux/identity-in-collaboration.md)（自检 3"审批记录还要带上计划版本与资源 ID"）。
- 输入：一次成功确认。实际：结果对象只有 `revision`／`reviewer`／`state`，没有提出人、决定人、决定时间、计划标识、资源 ID。
- 预期：多人协作下决策可追溯，四个角色可分离。
- 探针：`test_decision_records_actor_and_plan_identity`（FAIL，`Review 只有 ['reviewer','revision','state']`）。
- 建议：增加 `requested_by`／`decided_by`／`decided_at`／`plan_id`（与 R16-2 合并实现），保留"授权审核者"与"实际决定人"两个字段；16.5 补一句说明本示例只演示单一审核者，四角色分离需要授权库（指向 24）。

#### R16-7 · P3 · 16.1 未按大纲引用 05 只读／写入与 14 状态恢复

- 位置：[approval-and-handoff.md](../../content/human-collaboration-ux/approval-and-handoff.md) 全文无"05""14""只读"字样；[outline.md:259](../../outline.md) 的内容边界写"引用 05 只读/写入、14 状态恢复"。README 已写"先读第 05、14 章"，但正文没有把"哪些操作可自动做"挂回 05 的只读／写入区分。
- 建议：在"生成摘要通常可自动做"那句后补一句显式引用（只读／可逆操作可自动，有副作用操作走审批 → 05.5；暂停后的状态保存与恢复 → 14.3／14.4）。

### 2.4 跨章共性

#### RX-1 · P1 · 三个示例的成功输出只依赖裸 `assert`，`python3 -O` 下无条件打印成功

- 位置：[checkpoint_demo.py:33-42](../../content/session-state/examples/checkpoint_demo.py)、[memory_demo.py:21-28](../../content/long-term-memory/examples/memory_demo.py)、[approval_demo.py:25-32](../../content/human-collaboration-ux/examples/approval_demo.py)。
- 输入：`python3 -O -B <三个示例>`。实际：三个都退出码 0，成功文案与正常模式**逐字相同**（§4.2）；另实测 `python3 -O -c "assert False"` 不抛异常，证明断言确实被移除。`checkpoint_demo.py:41` 有一处 `raise AssertionError` 兜底，另两个示例完全没有。
- 预期：示例的"通过"结论不得依赖可被解释器优化移除的语句。
- 探针：`test_each_demo_has_a_check_that_survives_optimized_mode`（3 个子用例里 2 个 FAIL，checkpoint 因有 `raise AssertionError` 而通过）。
- 建议：与 05／06／07 一致，改用 `unittest`（或把关键断言改成显式 `if ... raise`）；README 的运行命令旁注明"不要用 `-O` 运行"。

#### RX-2 · P2 · 三章都没有独立测试文件

- 位置：`find content/session-state content/long-term-memory content/human-collaboration-ux -name 'test_*'` 结果为 **0**；对照 `content/agent-loop/examples/test_agent_loop.py`、`content/state-machines-workflows/examples/test_workflow.py` 均存在。
- 实际：示例即全部验证，反例覆盖只有示例里那几条断言；本轮探针 16 项未通过所对应的问题，没有一条会被现有示例发现。
- 建议：每章补一个 `test_*.py`，直接把 [14-16-review-probes.py](./14-16-review-probes.py) 里的反例迁进去（修订者应保留这些反例）。

#### RX-3 · P2 · 三章 README 没有"学习结果"清单

- 位置：[session-state/README.md](../../content/session-state/README.md)、[long-term-memory/README.md](../../content/long-term-memory/README.md)、[human-collaboration-ux/README.md](../../content/human-collaboration-ux/README.md) 的 `##` 小标题数均为 **0**；[unlock-rules.md:104](../unlock-rules.md) 要求"每章正文先列学习结果，明确使用哪些前置能力"。对照 [content/agent-loop/README.md:23](../../content/agent-loop/README.md) 与 [content/tool-calling/README.md:9](../../content/tool-calling/README.md) 都有"学习结果与阅读顺序"表。
- 建议：三章各补一张"顺序｜小节｜读完应能回答"表，并写明硬前置与推荐先学的区别（同时修 R15-7）。

#### RX-4 · P2 · 深度与已出版章节不一致，且来源普遍缺核对日期

- 位置：14–16 每节 19–28 行、2–4 个 `##` 小标题，结构只有"正文／自检／来源"，每节 3 条自检；对照 05 章每节 64–104 行、5–6 个小标题，06 章每节 112–331 行、8–12 个小标题，含**练习与参考检查、常见误区与答辩追问、错误与改进对照、适用边界**，14–16 这四类全部缺失（小标题清单里只有"自检"14 处、"来源"4 处）。来源链接（14.2／14.3／14.4／15.1／15.4／16.1／16.3 共 7 条）均未标核对日期——`grep -c 核对日期` 在三章 20 个文件里全为 0，而 06／07 章逐条标注。
- 建议：按 05／06／07 规格扩写，优先补任务单点名的三处检查重点的可运行案例与错误对照；所有外链补核对日期，未核验的按 R15-8 明确标注。

#### RX-5 · P3 · 三章已在产品目录里标记完成，但没有面试配置

- 位置：`src/generated/catalog.json`（2026-11-19 14:31 生成）里 14／15／16 的 `written` 分别为 4/4、4/4、6/6，`documents` 含三章全部 `.md` 与 `.py`（可下载）；`src/chapter-assessments.ts` 只有 `agent-loop`、`model-api-structured-output`、`prompt-design`、`llm-foundations`、`agent-overview` 五章（01–06）。
- 说明：这不是缺陷，但意味着上述问题目前不会被考核暴露，读者已经能读到并下载这些示例。
- 建议：配置三章面试前先修完 P1；面试考点不要考示例未实现的能力（如 16 的撤回与交付回执、14 的产物校验），否则会出现"正文承诺但代码没有"的考核错位。

#### RX-6 · P3 · 展示标签与大纲标题不一致（记录备查）

- 位置：`catalog.json` 里 15 的 `label` 为"长期记忆"、16 为"人工协作与交互"，而 [outline.md:240](../../outline.md)、[:253](../../outline.md) 的标题是"长期记忆与维护""人工协作与交互体验"。`title` 字段与大纲一致，只有 `label` 缩短。
- 说明：可能是有意的导航短标签，不作为缺陷；若要求全站一致，请在阶段 B 统一。

---

## 3. 复核通过的部分（不要误改）

这些是本轮实测通过的行为，修订时应保留：

- **14**：`(owner, session)` 复合键的同名会话隔离（alice/bo 各取回自己的状态）；未知版本 9 抛 `ValueError` 且不影响其他会话；v1 迁移后数据库原行仍是 version 1（可核对）；关库重开后已提交数据仍在；`restore(db,"other","review")` 不会读到 alice 的数据（隔离本身有效，问题只在返回值不可区分，见 R14-4）。
- **15**：更正后旧版本号不被采纳、新版本号可读；删除后旧版本号不被采纳；跨 owner 读不到；**候选自带的全文不参与判断**，`load` 只信主记录——这是正确的一侧，不要在修订中把候选 payload 引进上下文。
- **16**：过期 revision 拒绝；非授权 actor 拒绝；身份检查先于版本检查（不泄露版本信息）；拒绝后状态停在 `rejected` 且后续批准被挡；重复同一确认幂等、状态不变。
- **链接**：三章 18 条站内相对链接全部可达（含 14 README 指向 `../state-machines-workflows/README.md`——第 07 章已于本轮复核前同步到正式目录，该链接有效）。
- **外链**：SQLite Transaction、SQLite Backup API、LangGraph Persistence、LangGraph Interrupts、MemGPT（arXiv 2310.08560）、WCAG 2.2 `#status-messages` 六条本轮均抓取成功且内容与正文引用相符（详见 §4.4）。14.4 关于"备份应经一次实际恢复验证"的说法与 SQLite Backup API 页面对"直接拷文件"的三条警告一致。

## 4. 实际运行的命令、退出结果与验证边界

### 4.1 任务单要求的三个离线示例（仓库根目录）

| 命令 | 退出码 | stdout |
|---|---|---|
| `python3 -B content/session-state/examples/checkpoint_demo.py` | 0 | `未知版本保持阻塞` / `重开存储后验证旧版本恢复和三种身份范围` |
| `python3 -B content/long-term-memory/examples/memory_demo.py` | 0 | `通过版本更正、作用域隔离和删除后旧索引验证` |
| `python3 -B content/human-collaboration-ux/examples/approval_demo.py` | 0 | `通过过期审批、身份限制、拒绝与重复确认检查` |

三次运行 stderr 均为空；`find content docs -name '__pycache__' -o -name '*.pyc'` 计数为 0（统一加 `-B`）。环境：Python 3.11.5，macOS arm64。

### 4.2 优化模式复跑（RX-1 的证据）

| 命令 | 退出码 | stdout |
|---|---|---|
| `python3 -O -B content/session-state/examples/checkpoint_demo.py` | 0 | 与正常模式逐字相同 |
| `python3 -O -B content/long-term-memory/examples/memory_demo.py` | 0 | 与正常模式逐字相同 |
| `python3 -O -B content/human-collaboration-ux/examples/approval_demo.py` | 0 | 与正常模式逐字相同 |
| `python3 -O -c "assert False, '...'; print('assert 已被 -O 移除')"` | 0 | 打印该行，未抛异常 |

### 4.3 独立探针与定点取证

| 命令 | 退出码 | 结果 |
|---|---|---|
| `python3 -B docs/content-reviews/14-16-review-probes.py -v` | 1 | `Ran 28 tests … FAILED (failures=14, errors=3)`；12 项通过、16 项未通过（13 个用例断言失败——其中示例校验一项的 3 个子用例里 2 个失败——另 3 个用例以 `KeyError`／`TypeError` 报错） |
| 定点取证脚本 E1–E6（临时进程内运行，未落盘到教材目录） | 0 | E1 迁移丢字段；E2 缺 `workflow_version`／产物悬空仍放行；E3 模块公开面与可产出状态；E4 同版本号不同计划无法区分；E5 `load` 只用版本号；E6 非布尔决定的真值判定 |

探针失败是**预期结果**：它断言的是正文承诺的应有行为，当前教材尚未兑现。修订后应复跑至全绿；若调整公开结果结构，请在修订报告里说明断言的等价迁移，不要为了让探针通过而放宽断言。

### 4.4 外链核验（访问日期 2026-11-19）

| 链接 | 结果 |
|---|---|
| `https://www.sqlite.org/lang_transaction.html` | 可达，标题 Transaction；BEGIN/COMMIT/ROLLBACK 语义与 14.2 引用相符 |
| `https://www.sqlite.org/backup.html` | 可达，标题 SQLite Backup API；明确列出"直接拷文件"的三条缺点，与 14.4 的说法一致 |
| `https://docs.langchain.com/oss/python/langgraph/persistence` | 可达，标题 Persistence；讲检查点与持久化，与 14.3 引用相符 |
| `https://docs.langchain.com/oss/python/langgraph/interrupts` | 可达，标题 Interrupts；含 `Command(resume=...)` 与 checkpointer 要求，与 16.1 引用相符 |
| `https://arxiv.org/abs/2310.08560` | 可达，*MemGPT: Towards LLMs as Operating Systems*（Charles Packer 等），虚拟上下文／分层记忆，与 15.1 引用相符 |
| `https://www.w3.org/TR/WCAG22/#status-messages` | 可达，WCAG 2.2（页面标注 W3C Recommendation，2024-12-12），目录含 4.1.3 Status Messages 与 `#status-messages` 锚点；**本轮抓取未取到 4.1.3 正文**，只确认了条目与锚点存在 |
| `https://www.samr.gov.cn/.../art_f374e8245320413181742e6d1baf4366.html` | **未核验**：抓取被权限判定拦下，未读到内容。见 R15-8 |

### 4.5 验证边界

- **只读复核**：本轮未写入 `content/` 下任何文件，未运行 `pnpm content`、未改 `src/`／`server/`／根配置／`STATUS.md`／`outline.md`／`unlock-rules.md`／点数或评分规则，未提交、未推送、未部署、未重启预览。新增文件只有本报告与 [14-16-review-probes.py](./14-16-review-probes.py)。三个示例的 SHA-256（前 12 位）供比对：`checkpoint_demo.py` `454fb5ef724b`、`memory_demo.py` `1d84ae657c8e`、`approval_demo.py` `ff09e1b4d4e8`。
- **未做真实模型调用**：三章示例都不含网络代码，本轮也没有发送任何模型或计费调用；未读取 `.env.local`、`.local/`、浏览器 Cookie 或任何用户数据。探针的 SQLite 全部建在 `tempfile.TemporaryDirectory()` 内，随用例销毁。
- **未做浏览器／网页验收**：没有启动预览，没有验证三章在阅读页与下载入口的实际渲染；`catalog.json` 与 `chapter-assessments.ts` 只做了静态读取（RX-5）。
- **未做并发验证**：16.2 提到的"版本条件更新或事务"、15.2 的真实索引滞后与并发迟到写入、14.2 的多实例并发冲突，本轮都没有复现条件，属于示例未实现的能力，不作为已验证结论。
- **探针不是穷举**：28 项覆盖的是任务单点名的检查重点与正文里可机械判定的承诺；语义质量（文案是否真的可理解、澄清提问是否恰当、反馈流程是否有效）无法用离线探针判定，需要人工试读与后续面试校准。
- **法条与 WCAG 正文未逐字核验**：R15-8 的 PIPL 链接未读到；WCAG 4.1.3 只确认条目与锚点存在，未逐字引用其正文。两处都不得在修订时宣称"已验证"。
- **第 07 章状态说明**：本轮复核开始时 `content/state-machines-workflows/` 已存在（文件修改时间 2026-11-19 14:10，`catalog.json` 14:31 重新生成），因此 14 README 的前置链接有效。该章不在本次复核范围内，本报告不评价其内容。

---

**结论：三章均建议修订后再配置面试。** 优先处理 R16-1、R15-1、R14-1、R14-2、R14-5、R16-2、R16-5、RX-1；其余按 §2 分级。修订者请保留 [14-16-review-probes.py](./14-16-review-probes.py) 的反例，并在修订报告中逐条对应本报告的编号。