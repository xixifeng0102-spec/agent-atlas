# AgentAtlas 本地交互预览 Implementation Plan

> **For agentic workers:** 使用 superpowers:executing-plans 在当前会话逐项实施；用户已授权开始，无须重复询问执行方式。

**Goal:** 实现技能地图、现有教材、概念关联、第 05 章脚本面试及反馈补学的本地闭环。
**Architecture:** Vite 静态 React 前端；构建时复用现有大纲解析器导出目录与正文；纯函数管理独立的本地演示状态，页面仅消费状态。Hash 路由便于静态部署，真实后端尚不接入。
**Tech Stack:** React、TypeScript、Vite、React Flow、react-markdown、Lucide、Vitest；pnpm。Python 仅用于已有知识库导出。
**Spec:** docs/development-scope.md

## Global Constraints

- 保留 31 核心章、62 必要前置、7 Bonus 类别；展示现有 14 节，不编造未发布内容。
- 精简 UI；细节按需展开，保存状态与必要阻塞仍直接可见。
- 持续显示预置进度／模拟面试标识。演示参数单独注明，不创建真实成绩。
- 用户未授权提交／推送／部署；保留全部既有工作区改动。
- 初始 02／03／04 为模拟通行，05 可演示开启；教材未发布状态独立保留。

## Review Focus

1. 重复提交／刷新暂停不能重复扣追问或奖励 → Task 2 单测。
2. URL 直达不能绕过访问资格；未发布前置与本章发布分开 → Task 2／3。
3. 中文标题锚点、Markdown 相对链接、概念 ID 和 HTML 注入 → Task 1／3。
4. 本地存储损坏／不可写应有恢复提示，不能白屏 → Task 2／4。
5. 手机侧栏、对话输入、键盘弹窗与长代码不能遮挡 → Task 4 浏览器。

## Task 1: 目录与构建入口
Files: package.json、vite.config.ts、tsconfig.json、index.html、tools/export_web.py、src/catalog.ts、src/types.ts；tests/test_export_web.py。
Interfaces: 导出 JSON {nodes, edges, documents}；每章包含 section 路径，每份正文包含源路径与原始 Markdown。
- [x] 写导出测试：31／62／14、真实来源、无未知路径。
- [x] 复用 read_current，不改共享解析器；导出只含明确允许的教材和示例。
- [x] 建立 pnpm dev／build／test 入口；构建内容更新。

## Task 2: 演示状态与恢复
Files: src/demo.ts、src/demo.test.ts、src/interview-data.ts、src/persistence.ts。
Interfaces: createDemo(); eligibility(chapterId,state); reduceDemo(state,action); startSession(scenario); submit(answer,submissionId)。状态持久化独立 key，保留 session ID、已提交标识、每题追问、已领奖集合。
- [x] 测试缺前置／未发布／缺点数均保留、开启只扣一次、重复提交不推进、最后追问待答、恢复不重复、练习不降级、奖励一次。
- [x] 固定演示题与场景驱动反馈，明确不根据任意输入作真实判分。
- [x] 测试损坏存储与数据版本恢复。

## Task 3: 地图与阅读
Files: src/App.tsx、src/components/、src/pages/MapPage.tsx、src/pages/ReadPage.tsx、src/concepts.ts、src/styles.css。
Interfaces: 页面接收 state 与 dispatch，统一路由 map/read/interview/result，全部进入阅读先核对资格。
- [x] 圆形图谱、关系高亮、搜索、章节抽屉、Bonus 规划。
- [x] Markdown 正文、目录、实际锚点、概念面板、来源与示例下载；不执行 Markdown HTML。
- [x] 浏览器确认 31 章可选、14 节可读、缺前置无法直达。

## Task 4: 面试与精简结果
Files: src/pages/InterviewPage.tsx、src/pages/ResultPage.tsx、src/components/DemoPanel.tsx、tests/browser.spec.ts。
- [x] 问答、追问、暂停／恢复、场景控制、持久化提示。
- [x] 结果 v4 层级、状态筛选、详情折叠、精准补学、练习与长期进度区分。
- [x] 窄屏与键盘支持，焦点管理、关闭抽屉返回入口。
- [x] pnpm test、pnpm build；实际浏览器走完整演示与恢复，检查窄屏、错误日志。
- [x] 独立代码复核并修正关键问题；更新 README／STATUS，保留本地预览供用户检查。

## Execution ledger

- 用户于 2026-11-11 明确“开始吧”，范围已批准；无提交或部署授权。
- Ruling: 当前工作区含大量正式但未提交的共同资料；在当前目录新建任务分支，避免新 worktree 丢失这些资料。不移动／暂存／覆盖已有改动。
- Ruling: 使用 Vite 静态前端，符合本轮无服务端的边界；Qoder CLI 不在当前 PATH，账号检查未完成，不阻塞本地里程碑。
- Ruling: 单测集中在内容与业务状态，不为纯视觉小改写镜像测试；实际页面用浏览器验证。
- Pre-flight: Task 1 catalog 为 Task 2／3 提供稳定 ID 与内容；Task 2 状态由所有页面消费；浏览器路由统一使用 hash。

- Task 1: complete — 导出测试 2/2，31 核心章／62 前置／14 正文；pnpm build 成功。
- Task 2: complete — Vitest 12/12；先观测失败再修复损坏存储、长回答与追问覆盖。
- Ruling: 本地演示使用单一 localStorage 文档，并明确客户端状态不可信；不宣称数据库事务或真实模型质量已验证。正式接入需服务端重做授权与并发控制。
- Ruling: gstack 浏览器二进制在沙箱内外均 exit 137；改用 Playwright＋本机 Chrome，保留自动浏览器证据，未宣称 gstack 验收成功。
- Ruling: 无提交授权，不执行技能的自动提交／清理记录流程；保留实施计划与测试证据供下一轮继承。
- 本轮修复：教材空锚点在 Markdown AST 中分成两段，改为仅允许既有安全锚点；受控图谱节点初始化信号不适合固定布局，改在视口就绪后按已知尺寸定位。两项均有浏览器失败记录与回归用例。

- Task 3: complete — 31 节点、14 正文标题、HTML 锚点、概念入口和下载均经桌面／手机浏览器验证。
- Task 4: complete — 16/16 浏览器用例；12/12 状态测试；2/2 导出测试；17/17 原图谱回归；build exit 0。软键盘只验证模拟尺寸，真机未测，不声称真机验收完成。
- Final review: fresh-context gpt-6-astra 只读复核；无 Critical／Important，可交付本地预览。
- Final: minor (deferred): 已经处于同锚点 URL、滚离段落后再次点击相同概念入口不会重新定位。首次跳转与补学已通过。
- Final: Ruling: 真实评分／正式参数、服务端授权与并发、草稿／完整历史、未发布课程、Qoder 平台与生产依赖审计不属于本地预览验收；均保留待办，不以脚本演示代替正式验证。成本是后续阶段仍须单独实现与验收。
- Finish: 遵从用户无提交／推送／部署授权，保留 codex/interactive-preview 及当前工作区，不开启集成审批菜单。完整证据见 docs/interactive-preview-verification.md。
