# AgentAtlas Phase 2 预发布验收报告

**日期**: 2026-11-24（补验收轮）  
**验收范围**: Qoder Sites 预发布环境隔离确认、0002 迁移本地演练、并发写/面试恢复/访客链路验收、私有测试站点与切换回滚方案  
**公开站点**: https://agent-atlas-7fe913qua22.qoder.zone（本轮未发布，保持原状）  
**本地生产预览**: `ATLAS_PREVIEW=1 pnpm build && pnpm preview` → http://127.0.0.1:4173

## 0. 补验收结果一览

| 项 | 第一轮 | 第二轮（回执注入修正后） |
| --- | --- | --- |
| 生产预览全量浏览器用例（桌面 + 手机） | 140 passed / 0 failed（5.6m） | 140 passed / 0 failed（5.5m） |
| `sites-pre-release.spec.ts` 专项（桌面 + 手机） | 10 passed | 10 passed（开发服务器 + 生产预览各一轮） |
| `tsc --noEmit`（tsconfig 覆盖 `tests/*.ts`） | 通过 | 通过 |
| 上一轮 4 个失败项 | 全部修复（扣点改走 03、手机端先开章节详情、并发不依赖顺序、面试恢复补齐） | 保持通过 |
| 评审新发现的假通过（回执丢失用例断开的是 `start`） | — | 故障注入限定到最后一题 `answer`，并断言被断开的命令类型/题号/路径 |
| 云端迁移 / 建站 / 发布 / 访问策略修改 | 未执行 | 未执行 |
| 失败项 | 无 | 无 |

---

## 1. 预发布环境与公开站点的隔离边界

**结论：无法隔离，停在迁移前。**

Qoder Sites 平台当前模型（本轮只读复核确认）：
- 1 个项目 → 1 个站点 → 1 个后端（`function_backend` 数据库 + `app` edge function）
- `prepare_site` 生成不可变草稿，但草稿绑定到**同一 siteId**，共享同一数据库
- `get_context` 返回 `environment: "prod"`，无 staging/namespace 参数
- 无独立预发布数据库或函数实例

因此：
- 执行 `0002-learner-write-version.sql` 会直接修改公开站点的 `app.learners` 表
- 部署草稿（`prepare_site` + `publish_site`）会替换公开站点的函数，但数据库不变
- 迁移后若旧函数未立即替换，新旧函数会同时写入同一数据库 → 丢写风险（见第 3 节第 6 项）

**决策**：按用户指示"若无法确认环境隔离，请停在迁移前"，本轮不执行云端迁移，不准备草稿，不发布。

### 1.1 另建私有测试站点能否使用独立数据库（本轮只读确认，未建站）

只读检查 `list_sites(scope: owned)` 与 `get_site(include: ["backend"])` 得到：

| 项 | 当前值 |
| --- | --- |
| 项目数 / 站点数 | 1（`AgentAtlas` / `agent-atlas-7fe913qua22.qoder.zone`） |
| `lifecycle` / `governance_status` | `active` / `normal` |
| `access_mode` | `public` |
| 后端能力 | `database`, `functions`, `storage` |
| `database_access_model` | `function_backend` |
| `backendRef` | 单个，绑定该站点 |

结论：**平台没有"同一站点第二个数据库"或"后端环境"这一层。** 想要独立数据库只能新建一个项目/站点，新站点会分配自己的 `function_backend` 数据库。这条路本轮没走，原因有三条，都属于用户划定的边界之外：

1. 建站需要显式的 `createNewSite: true` 意图，且会把本地目录的站点描述文件切到新站点，等于把开发目录的默认交付目标从公开站点移走。
2. 新站点仍需 `ensure_backend` 开通数据库/函数/存储，这会实际分配云资源；且 `backend_sites` 配额只在写入时才回报，只读无法预知是否够建第二个。
3. 即便建成，它和公开站点是两份独立数据，无法验证"公开站点的旧账号进度/技能点/奖励在迁移后保留"这一项——那正是迁移演练要答的问题。

所以本地 PostgreSQL 演练 + Sites fixture 的 `createMemoryDb()` 仍是本轮唯一不与公开数据耦合的验证路径。完整方案（独立目录、后端独立性确认、合成数据边界、四项待验证行为的验收步骤）见 [2026-11-24-private-test-site-plan.md](./2026-11-24-private-test-site-plan.md)。

### 1.2 切换窗口：如何阻止旧函数继续写入

**先排除一个危险选项：站点「暂停」不能当作"停止写入"的开关。**
Sites 文档 `sites-building/references/function-backend.md` 明确：暂停 function_backend 站点会撤销它的数据库凭据；恢复发布只恢复访问入口，不会重新启用该凭据；当前 Sites 插件没有管理员轮转/撤销凭据的入口，重新登录、公开授权、重复迁移、业务写重放都不是凭据恢复手段。也就是说，暂停之后贸然恢复，站点可能能打开但读不到数据（或读空），风险远大于丢写。

平台侧可逆、且不触碰凭据的可行手段只有一个：**把受众从 `public` 临时收紧。** `get_site_access` 回报 `available_modes` 为 `private`（0 人）、`selected`（≤50 人）、`public`（需确认）。切换 `update_access_policy` 是可逆的（`private` → 迁移 → 发布 → `verify` → `public`），且不动后端凭据。

必须说清的未验证点：**仅把站点设为私有还不能证明写入已经停止。** 本轮是只读确认，没有实测访问策略是否拦截已打开页面发出的 `/api/live/**` 写请求，也没有证明在途写会结束。所以在方案里它只是"候选手段"，要通过 [私有测试站方案 §4.3、§4.4](./2026-11-24-private-test-site-plan.md) 的实测（原标签页不刷新直接点开启、记录 POST 状态码与 `commands` 回执是否新增；再量一次在途请求的排空时长 T）之后，才能写进正式切换步骤。

按平台文档 `sites-hosting/references/deployment.md` §"Schema changes while a version is live"，实际可执行的顺序是 expand-and-contract：

1. **先应用兼容迁移**（0002 只 `ADD COLUMN IF NOT EXISTS write_version integer NOT NULL DEFAULT 0`，无删除、无收紧权限），旧函数继续可写。
2. 用迁移后回报的新 `schemaRef` 走 `prepare_site`，发布使用新列的函数。
3. 新旧版本都要对着扩展后的 schema 检查；确认没有旧调用方依赖被改字段之后，删除列或收紧权限另开一次授权变更。
4. 数据回填不属于 schema 工具（不接受业务 DML），要另走授权流程。

### 1.3 回滚

- **函数回滚不是"撤回发布"**：文档写明历史版本要靠校验过的本地源码重新 `prepare_site` + `publish_site` 一个新 action，插件没有一键回退按钮。所以回滚的前置条件是把当前线上源码（`index-BvRtjVx9.js` 那一版）的构建产物留在本地并可复现。
- **迁移不随发布失败而回退**：`A failed publication does not authorize reversing a migration or deleting data.` 0002 增加的可空默认列对旧函数无害（旧函数只写 `data`/`updated_at`，不读 `write_version`），所以发布失败时保留列、修复下一个草稿，**不要 `DROP COLUMN`**。
- **数据保留证据**：演练前后 `learners.data` 的 md5 一致（`cd7c39dcf9690aa0d6102ce117d617a1`），新列默认 0，说明迁移本身不动业务数据。
- 真正的"新旧混写"后果已在演练第 6 项量化：旧函数一次写入就能把新函数刚扣的点覆盖回 3，这就是为什么窗口要短、且要靠受众收紧而不是站点暂停。

---

## 2. 0002 迁移本地演练（PostgreSQL 15.12 临时集群）

**脚本**: `/tmp/atlas-rehearsal/run.sh`  
**日志**: `/tmp/atlas-rehearsal/rehearsal.log`

### 2.1 迁移前基线
- 列定义：`owner_id text NOT NULL | data text NOT NULL | updated_at timestamptz NOT NULL DEFAULT now()`（与云端 live schema 一致）
- 数据：learners 2 行、rewards 4 行、commands 2 行
- `learners_data_md5 = cd7c39dcf9690aa0d6102ce117d617a1`
- alpha: balance=3, progress 6 节点, rewards 4 项, chapterGaps.tool-calling=[call-id]
- beta: session turns=1, updated_at=2026-11-22 09:00:00+08

### 2.2 迁移应用
- `ALTER TABLE app.learners ADD COLUMN IF NOT EXISTS write_version integer NOT NULL DEFAULT 0;`
- 耗时：11ms（PG 11+ 快速默认值，不重写表）
- 重复执行：幂等（NOTICE: column already exists, skipping）
- 迁移后列定义：`... | write_version integer NOT NULL DEFAULT 0`
- 数据快照 md5 完全一致，旧数据无损
- 所有遗留行 `write_version = 0`

### 2.3 并发写演练（两标签页，各读 ws=0）
- Tab A: UPDATE 1 行，write_version→1，balance 3→2
- Tab B: UPDATE 0 行（条件不匹配），事务提交但无写入
- 最终：write_version=1, balance=2 → **点只扣一次** ✓

### 2.4 同一提交标识重放
- 第一次：claim 成功（INSERT 1），reward 成功（INSERT 1）
- 第二次（重放）：claim 返回 0 行（ON CONFLICT DO NOTHING），reward 返回 0 行 → **不重复扣点/发奖** ✓

### 2.5 面试中断恢复
- 写入失败后回滚，答卷草稿（session.turns）保留在库中
- 新账号（learner-gamma）自动获得 `write_version = 0` ✓

### 2.6 旧函数与新函数同时写入（迁移后若立即双跑会丢写）
- 新函数写入：write_version 0→1, balance 3→2
- 旧函数写入（只写 data/updated_at，不看版本）：data 被覆盖为旧 blob，write_version 仍为 1
- 最终：write_version=1, balance=3 → **新函数的写入被旧函数覆盖，进度丢失**

**结论**：迁移与函数发布必须在同一窗口完成，避免新旧函数并发写入。

---

## 3. 浏览器验收（Sites fixture 走真实函数通路）

**测试文件**: `tests/sites-pre-release.spec.ts`（5 个用例）+ `tests/sites-fixture.ts`  
fixture 把 `**/api/live/**` 转发到线上函数同一条通路 `application()`（`server/sites/routes.ts`）+ `createMemoryDb()`，所以 `write_version` 乐观并发、409 文案、命令回执与 `session.pending` 恢复都是真实行为，不是 sqlite 替身。

上一轮把并发/隔离失败归因于"详情面板选择器时机"是错的。真实原因有两条：
1. 02 `llm-foundations` 没有前置，按 `src/demo.ts:35` 的资格计算是免费入口，按钮文案是「免费开启」而不是「开启章节 · 1 点」，所以扣点断言永远命中不到。
2. `src/pages/MapPage.tsx` 的 `detail` 只在视口 >760px 时默认展开，手机端必须先点「查看 03 章」，否则 `章节详情` aside 根本不存在。

修正后用例（桌面 + 手机两个 project 各跑一遍）：

| # | 用例 | 关键断言 |
| --- | --- | --- |
| 1 | `tests/sites-pre-release.spec.ts:18` 同账号两标签页只扣一次点 | 预先标记 02 已通过、余额 3，打开 03；fixture `barrier: 2` 让两个命令读到同一个 `write_version` 再一起放行；断言**两个标签页里恰好一个**看到"学习进度已更新，请核对后重试。"，两页最终都收敛到余额 2 + 03 节点 `learning`，且库里 `writeVersion` 只前进 1 |
| 2 | `tests/sites-pre-release.spec.ts:73` 同一数据库两个账号互不干扰 | alpha 开 03（3→2），beta 开免费的 02（仍 3）；各账号 `progress` 独立；`app.learners` 主键只有两个 owner |
| 3 | `tests/sites-pre-release.spec.ts:126` 评分中断后凭已保存回答恢复 | `grade` 首次抛 `provider_error`；断言"回答已保存"、无重复反馈气泡；重新进入 → 恢复面试 → 主问题 2/3、用户答卷 1 条、反馈 1 条；库里 `session.answers[0]` 保留答案且 `submissions` 只 1 条 |
| 4 | `tests/sites-pre-release.spec.ts:177` 最后一题回执丢失后重放只发一次奖 | fixture 的 `dropReceipt` 收到 `DroppedCommand{type,id,path,question,followups}`，只在 `type === "answer" && question === 2` 时断开；用例断言**被断开的恰好 1 条**、路径是 `/api/live/command`、题号是最后一题、追问数为 0。回执丢失时答案退回输入框且只给「核对状态」；核对后进入完成态、余额 5。再用**同一提交标识同一请求体**重放函数：状态 200、`phase=completed`、评分总次数仍为 3、`submissions` 3 条、`state.rewards` 恰好 `[llm-foundations]` 1 笔、余额停在 5、`commands` 表该 id 只有 1 行且 `status=done` |
| 5 | `tests/sites-pre-release.spec.ts:275` 访客链路 | 地图 + 首节预览 + 大纲↔规则互跳（规则页链接标签是 `outline.md`，大纲页是「规则 v0.2」） |

并发用例不再预设"哪个标签页拿到 409"：`conflicts` 用 `waitFor().then(()=>true).catch(()=>false)` 各页独立判定，再断言 `filter(Boolean).length === 1`，与完成顺序无关。评审提的"控制同版本读取"这条，就是 fixture 里的 `barrier`；409 文案本身另有 `server/sites/routes.test.ts` 的应用层用例兜底。

### 3.1 第二轮：回执丢失用例的假通过修正

评审的独立探针发现，原用例的 `dropReceipt: () => true`（只判断"第一条 POST"）实际断开的是 `start`，而且用例预置了获奖、没走到最后一题，所以"掉线后奖励唯一性"根本没被测到。修正做法：

- fixture 的 `dropReceipt` 改为接收 `DroppedCommand{path, method, body, type, id, question, followups}`，`question`/`followups` 从 answer 命令的 `turn`（`${session}:${question}:${followups}`）解析，不再靠"第几次请求"猜注入位置。
- 用例只在 `type === "answer" && question === finalQuestion` 时断开，并断言被断开的**恰好 1 条**、`path` 命中 `/api/live/command`、`followups` 为 0；题数取自 `assessmentFor("llm-foundations")`，不硬编码。
- 断链前先答完前两题（`calls === 2`），断链时服务端已完成第三次评分（`calls === 3`），界面把答案退回输入框并只给「核对状态」。
- 核对后进入完成态：余额 5、结果页 `.reward-note` 恰好 1 条「首次通过 · 奖励 +2 点已入账」。
- 再用**同一提交标识 + 同一请求体**重放函数：200、`phase=completed`、评分总次数仍 3、`submissions` 3 条且包含该 id、`state.rewards` 恰好 `[llm-foundations]`、余额停在 5、`commands` 表该 id 只有 1 行且 `status=done`。

运行结果：开发服务器桌面 + 手机各 5 项通过（`10 passed (41.1s)`）；生产构建预览全量 `140 passed (5.5m)`；`pnpm test` 应用与接口 `95 passed (9 files)`；`pnpm test:content` 教材与工具 `Ran 25 tests ... OK`。

### 3.2 截图口径

`~/Desktop/Qoder 开发过程证据/AgentAtlas 参赛版预发布验收/第二轮-网页验收图/` 里的 10 张 PNG 是**网页验收图**，只能证明界面行为，不能证明 Qoder 参与开发；改动与终端输出记录单独放在 `05-Qoder 原生改动与测试结果记录.md`。本轮原生 Qoder 界面截图 0 张（抓取窗口需要屏幕录制授权，且会连带拍到屏上其他内容，未经同意不执行）。

---

## 4. 已完成事项

- [x] 确认 Qoder Sites 无独立预发布环境，停在迁移前
- [x] 只读确认私有测试站点的数据库模型、受众收紧与回滚边界（§1.1–§1.3），未建站、未改策略
- [x] 本地 PostgreSQL 15 临时集群演练 0002 迁移，验证数据保留与幂等
- [x] SQL 级并发写演练：乐观锁、claim 幂等、reward PK 幂等、面试草稿恢复、新旧函数混写风险
- [x] `tests/sites-fixture.ts`：新增 `barrier`（同版本并发）与 `dropReceipt`（回执丢失）两个注入点
- [x] `tests/sites-pre-release.spec.ts`：改写为 5 个用例，扣点统一走 03、手机端先开章节详情、并发不再依赖标签页顺序
- [x] 补上面试中断恢复（评分失败）与提交回执丢失两个 Sites fixture 用例
- [x] 访客链路浏览器验收：地图、首节预览、参考页互跳

---

## 5. 未完成事项

- [ ] 手机真机面试流程（用户侧执行）
- [ ] 云端迁移 + 函数发布（需协调窗口，用户授权后执行）
- [ ] 公开站点更新（待复核通过后）
- [ ] §1.2 的两个未验证前提：访问策略是否拦截函数调用、已打开标签页的残余写入

---

## 6. 下一步建议

1. **复核本轮补验收**：§3 的 5 个用例（桌面 + 手机）与 §1 的平台结论
2. **若要走独立数据库**：显式授权新建测试站点，并接受本地描述文件切换到新站点；否则继续用 fixture + 本地 Postgres
3. **协调迁移窗口**：`update_access_policy` 收紧到 `private` → 应用 0002 → `prepare_site`/`publish_site` → 运行时验证 → 恢复 `public`；全程不用站点「暂停」
4. **手机真机测试**：用户在真机上完成一次面试输入和提交
5. **公开部署**：复核通过后执行

---

**证据归档**:
- 第二轮网页验收图（10 张，桌面 + 手机 × 5 用例）+ 全量运行日志：`~/Desktop/Qoder 开发过程证据/AgentAtlas 参赛版预发布验收/第二轮-网页验收图/`（临时目录 `/tmp/atlas-preview-run3/`）
- Qoder 原生改动与测试结果记录（文字）：同目录 `05-Qoder 原生改动与测试结果记录.md`
- 私有测试站与切换验收方案：同目录 `04-私有测试站与切换验收方案.md`，仓库内 [2026-11-24-private-test-site-plan.md](./2026-11-24-private-test-site-plan.md)
- 第一轮网页验收图：同目录 `生产预览-补验收/`
- SQL 演练日志：`/tmp/atlas-rehearsal/rehearsal.log`（摘要版 `01-SQL 迁移与并发写演练.log`）
- 测试代码：`tests/sites-fixture.ts`, `tests/sites-pre-release.spec.ts`, `playwright.config.ts:7`

截图已核对：界面只出现测试账号 `owner-alpha`/`owner-beta`、技能点余额与测试答案文本，无密钥、邮箱、真实账号或私人答卷。

**注意**: 本轮只改本地测试与文档，未执行建站、云端迁移、草稿准备、访问策略修改或发布，未提交 Git、未推送远程；现有站点与生产数据库保持原状。
