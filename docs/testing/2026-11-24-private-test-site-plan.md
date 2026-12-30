# AgentAtlas 独立私有测试站与正式切换验收方案

**日期**: 2026-11-24（Phase 2 补验收后续）  
**性质**: 方案 + 只读事实，**本轮不建站、不改访问策略、不做云端迁移、不发布**  
**对应评审**: [Phase 2 补验收复核](./2026-11-24-qoder-phase2-review.md) 第 24 条  
**现有站点状态（未变）**: `agent-atlas-7fe913qua22.qoder.zone`，`lifecycle: active`、`access_mode: public`、前端仍为 `index-BvRtjVx9.js`

---

## 1. 为什么必须换一个目录

Qoder Sites 的模型是 1 项目 → 1 站点 → 1 后端，`prepare_site` 的草稿绑定同一 siteId 并共享同一数据库；同一目录的描述文件（`.AgentAtlas.qoder.site`）决定这个工作树默认交付给哪个站点。当前描述文件里已经写死公开站点：

```
siteId       01a1f761-7132-7433-a30b-15c84cc6276c
projectId    01a1f761-712e-760a-a3cd-5e2ff8069785
deploymentId 01a20785-a5b4-7d3c-800c-0f002ebb7909
releaseId    01a20786-a01b-703d-b5be-4087a5990b6a
actionId     caf2c331-cfea-4920-a8a2-58d8d204c095
artifactSha256 c920cdd5baa631bd4f097039dda8b40a61df4a22d8677ab5726c2204f0be93bb
indexSha256    1610b9f0c82ad03f2caff462cc10f9752b61227427f34ac67aa7444baecd0e5c
```

`createNewSite: true` 会把**所在目录**的描述文件切到新站点。所以测试站必须开在独立目录，否则主仓库工作树会失去指向公开站点的交付记录，后续任何一次 `prepare_site` 都可能误交付到测试站。

方案：

1. 新目录 `~/Git/agent-atlas-testsite`，用 `rsync -a --exclude node_modules --exclude dist` 从主工作树复制（当前工作树几乎未提交，**复制前先把基线提交一次**，这属于需要授权的 Git 操作）。
2. 删除该目录里的 `.AgentAtlas.qoder.site`（它指向公开站点），确认新目录没有残留描述文件。
3. 只在测试目录内执行 `prepare_site`，第一次显式带 `createNewSite: true`；`check_subdomain` 先试 `agent-atlas-test` 之类前缀，再提交同一前缀。可用性不是预留。
4. 站点建成后立刻 `update_access_policy` 设为 `private`（`available_modes` 已确认返回 `private`，`requires_confirmation: false`），在任何数据写入之前收紧受众。
5. `ensure_backend` 开通 database + functions（`databaseAccessModel: function_backend`），轮询 operation 后**独立复核**每一项能力，再对测试库应用 `server/sites/migrations/0002-learner-write-version.sql`，让迁移路径第一次在真实云端跑通——生产库不参与。
6. 测试站的 `DEEPSEEK_API_KEY` 必须由用户在 Site Settings 里录入（插件无密钥值输入入口，也不得在对话或 CLI 传值）。未配置时 `view.configured` 为 false，界面显示「面试暂不可用，请稍后再试」，面试类用例无法执行。

---

## 2. 怎么确认后端真的独立

引用值只能证明"不是同一个"，行级交叉检查才证明"数据不共享"。四步都要留下读数：

| 步骤 | 工具（只读） | 期望 |
| --- | --- | --- |
| 站点身份 | `get_site(test)` / `get_site(public)` | `siteId`、`projectId`、`host`、`backendRef` 全部不同；公开站点的 `deploymentId`/`releaseId` 与上表一致且**未变化** |
| 数据库身份 | `get_database_schema` 两边各一次（必要时 `refresh: true`） | `schemaRef` 不同；测试库表集合是公开库的超集/子集都要记录，不能假设一致 |
| 写入不串台 | 测试账号在测试站开一章 → `query_database_rows(public, learners)` | 公开库中**查不到**该 owner 行；反向在测试库查公开 owner 也应为空 |
| 请求不串台 | `get_function_logs(test, type: "requests")` | 测试站的 POST 只出现在测试站日志；公开站日志无新增 |

任何一步出现"引用不同但数据可见"，立即停止并把结论按阻塞项上报——那意味着两个站点共享了不该共享的东西。

---

## 3. 合成数据边界

- 账号：只用测试用 Qoder 账号（真实登录才能验回跳），不使用生产账号、不输入真实邮箱。
- 进度/点数：一律用固定文本与固定余额（例如余额 3、答案「合成回答 A/B/C」），与 `tests/sites-fixture.ts` 的口径一致，便于把本地结果和云端结果对上。
- 数据搬运：**禁止**从生产库导出真实行到测试库；测试库从空库 + 0002 起步。
- 分层职责：本地 `createMemoryDb()` fixture 负责 409、`session.pending`、回执丢失这类可注入故障；测试站负责真实 SDK、真实凭据、真实登录与真实函数实例——两者不互相替代。

---

## 4. 四项待验证行为的验收步骤

### 4.1 真实 Qoder 登录回跳

1. 未登录浏览器打开 `https://<test-host>/#/map?chapter=prompt-design`（带 hash 参数，专门验回跳保参）。
2. 记录跳转链：状态码、目标地址、回跳后 hash 是否原样保留。
3. 登录后 `GET /functions/v1/app/api/live/state` 应 200，`identity` 非空（identity 是派生值，界面与截图都不出现邮箱）。
4. 匿名再请求一次应仍是 401（与公开站点当前行为一致）。
5. 证据：`get_function_logs(type: "requests")` 里这条链的状态码序列 + 一张不含账号信息的界面图。

### 4.2 真机面试

手机 Safari：02 免费开启 → 进入面试 → 软键盘输入 → ⌘/Ctrl+Enter 或「提交」→ 流式反馈出现 → 中途切后台/锁屏 → 回来后点「恢复面试」→ 结果页。
断言只看界面 affordance 与库内计数（主问题序号、追问次数、`submissions`、`state.rewards` 笔数、余额），不绑定浏览器错误文案；奖励只 1 笔由本地用例 [tests/sites-pre-release.spec.ts:177](../../tests/sites-pre-release.spec.ts) 已锁死，真机只复核同一结论。

### 4.3 已打开标签页是否还能写入（**当前未证明，是方案的缺口**）

这一步专门用来判定"把站点设为私有"到底算不算写入熔断：

1. 登录标签页停在 03 章节详情，**不刷新**。
2. 管理员把策略切到 `private`（或把该测试账号移出 `selected` 名单）。
3. 原标签页直接点「开启章节 · 1 点」。
4. 记录：该 POST 的状态码（200 / 401 / 403 / 网络层拒绝）、`get_function_logs(type: "requests")` 是否出现这条请求、`query_database_rows(commands)` 是否新增回执、`learners` 的 `data` 与 `write_version` 是否变化。
5. 反向对照：切回原策略后重复同一操作，应当成功——排除偶发。

判定口径：**只有第 4 步被拒绝且库里没有新回执，才能把"收紧受众"写成已验证的旧写入隔离手段。** 在此之前，它只是候选，不能进入正式切换步骤。评审指出的正是这一点：仅设为私有并不证明写入已停。

### 4.4 在途请求是否结束（排空时长 T）

1. 标签页发起一次 answer（评分本身有耗时，足以覆盖一个可观测窗口）。
2. 在响应返回之前执行策略切换/迁移动作。
3. 断言该请求最终**有明确终态**：成功返回，或库里命令状态为 `done` / `retryable_error` 之一，不允许停在 `processing`。
4. 定义 `T = 最后一个 POST 的完成时刻 − 策略切换时刻`，用 `get_function_logs` 的时间窗读数量化。
5. 正式切换的等待条件：切换动作之后观察满 `T`，且该窗口内日志无新 POST，才算"旧写入已停"。

---

## 5. 正式切换方案（区分已验证 / 未验证 / 推断）

### 5.1 顺序约束

- **推断（非直接证明）**：线上函数不含 `write_version`。依据是时间线——`server/sites/store.ts`、`server/sites/schema.sql` 与 `server/sites/migrations/0002-*.sql` 的最后修改时间是 2026-11-23 23:43–23:46 (+0800)，晚于最后一次发布 2026-11-23T08:30:02Z（= 16:30 +0800）。mtime 只反映最后一次写入，所以这是推断。
- **决定性探针（只读，需真实登录，本轮未执行）**：在公开站点用真实 Qoder 账号 `GET /functions/v1/app/api/live/state`。`store.get()` 在该路径上不落库，纯读。若返回 200 且能读到进度 → 线上函数不依赖该列（或列已存在）；若返回数据库类错误 → 线上函数已在读该列，那么"生产库缺列"本身就是进行中的故障，迁移优先级要立刻提到最高。插件没有下载已部署函数的入口，匿名请求又都停在 401，所以没有别的只读办法能分辨。
- 新函数**无条件读该列**：[server/sites/store.ts:53](../../server/sites/store.ts#L53) 的 `select("data,write_version")` 一旦列缺失，`get()` 直接失败 → 所有登录用户读不到进度。
- 结论：**必须先迁移、后发布**。反过来（先发布新函数、库里还没列）不是"窗口风险"，而是立即全站登录态故障。
- 迁移先行的代价：列对旧函数无害（旧函数只写 `data`/`updated_at`，不递增 `write_version`），但迁移到发布之间旧函数仍可写，混写会丢写——本地演练第 6 项已量化（新函数扣的点被旧函数覆盖回去）。

### 5.2 已验证 / 未验证的旧写入隔离手段

| 手段 | 状态 | 说明 |
| --- | --- | --- |
| `write_version` 乐观锁 | **已验证**（本地 SQL 演练 + 浏览器用例） | 只约束新函数之间的并发；挡不住不读版本的旧函数 |
| 访问策略收紧到 `private`/`selected` | **未验证** | 可逆、不触碰凭据，但拦截函数写入与已打开标签页的效果都要靠 §4.3 实测；未通过前不得写入切换步骤 |
| 站点「暂停」 | **禁止使用** | 会撤销 function_backend 数据库凭据，恢复发布不恢复凭据，插件无管理员轮转入口 |
| 停用函数 / 流量摘除 / 只读模式 | **平台未提供** | 插件无对应入口 |

因此当前可承诺的切换动作只有一条：**迁移与发布之间不插入可被用户写入的时间**，并在发布前用 §4.4 的 `T` 覆盖在途请求。若 §4.3 实测证明策略收紧有效，则升级为：收紧策略 → 等满 `T` → 迁移 → 发布 → 运行时验证 → 恢复 `public`。

### 5.3 可重新部署的旧版产物（本轮已抓取指纹）

线上前端三份资源 + 服务返回的 index.html（只读 GET，`/tmp/atlas-live/`）：

| 文件 | 字节 | sha256 |
| --- | --- | --- |
| `assets/index-BvRtjVx9.js` | 388453 | `2b0c9702f8f5c4e9dc60829c31ea0cd5f7522e4c61940f3cb47e538365974bcc` |
| `assets/index-B0iiVu6o.css` | 32638 | `b01c1950c1e7a4a0a18d6951a278319c0ac0d28a444a8312f13aa551bfb0f255` |
| `assets/rolldown-runtime-COiEfhsA.js` | 1116 | `174e7e98105b02138bee9b4c62dfc8a01980db395f9e6c916db999c091115562` |
| `index.html`（服务返回，含平台注入） | 57665 | `a0d077d9ba2d9fa062ca8fc5db71b78bd8b0840e42c3642c0725c7ab80db3d4c` |

两点必须说清：

- 描述文件里的 `indexSha256`（`1610b9f0…`）等于**构建产物 index.html**（623 字节）的哈希，不等于服务返回的 HTML；平台在响应里注入了内容。所以前端身份以资源文件名 + JS/CSS 哈希为准，不能拿这两个哈希互证。
- 插件没有下载已部署函数源码的入口。函数回滚只能靠"能复现该 release 的本地源码"重新 `prepare_site` + `publish_site` 一个新 action。**可复现性本轮已实测，结论是不通过**：对当前工作树执行 `pnpm build` 产出 `dist/assets/index-JHejnFkr.js`（sha256 `1d6ced3efd1a5e286ab4059d90f78f8b83250d677f20b6ecc33f95baab0f0616`）与 `index-qhEmGZP2.css`，都不等于线上的 `index-BvRtjVx9.js` / `index-B0iiVu6o.css`。也就是说，**现在这份源码不是那次发布的源码，本地树无法重建旧版产物**；而工作树几乎未提交，没有可回溯的 commit。在补齐"可复现旧版"这一步之前，任何回滚承诺都不成立。
- 补齐办法（按优先级）：① 找到并固化产出 `index-BvRtjVx9.js` 的那份源码，重新构建并比对资源文件名与哈希一致；② 若源码已不可得，把 §5.3 表格里三份线上资源连同服务返回的 `index.html` 作为"静态回滚包"留存，但函数侧只能保留旧行为不变（不发布新函数），因为旧函数无法重建；③ 在正式切换前先把当前工作树提交并打 tag，让"下一次回滚"从这一刻起可复现（属于需要授权的 Git 操作）。
- 迁移本身不回滚：0002 只加默认列，对旧函数无害；发布失败时保留列、修下一个草稿，**不要 `DROP COLUMN`**。

### 5.4 数据保全与核验

- 迁移前用 `get_database_schema` 记录结构，迁移后取新 `schemaRef`；业务行不通过 schema 工具改动（不接受 DML）。
- 发布后核验顺序：`get_site`（`deploymentId`/`releaseId` 已更新）→ `get_function_logs(type: "requests")`（新函数有请求且无异常状态码）→ 真实账号读回进度/技能点/奖励 → 一次受控的开启与面试写入 → `query_database_rows` 确认 `write_version` 随写入递增。
- 任一步失败：保留兼容 schema 与当前线上 release，不在故障窗口里做删除类操作。

---

## 6. 本轮不做、等授权的动作

新建站点、`ensure_backend`、录入 Secret、应用云端迁移、修改任何访问策略、`prepare_site`/`publish_site`、Git 提交与推送、公开站点变更。生产数据库与现有站点保持原状。

## 7. 证据

- 本地专项用例：`tests/sites-pre-release.spec.ts`（桌面 5 项 + 手机 5 项通过），故障注入位置由 `tests/sites-fixture.ts` 的 `DroppedCommand` 断言。
- 只读云端读数：`list_sites`、`get_site(include:["backend"])`、`get_site_access`、`/api/health`、匿名 `/api/live/state`（401）、线上资源指纹（§5.3 表）。
- 运行日志与截图：见 [2026-11-24-phase2-acceptance.md](./2026-11-24-phase2-acceptance.md) 的证据归档一节。
