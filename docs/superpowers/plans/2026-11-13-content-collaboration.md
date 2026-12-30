# 教材协作与章节接入 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 由 Qoder 补写第 03 章，Codex 复核后接入章节考核，再由 Qoder 同步网页；改进同步时不必要的服务重载。

**Architecture:** 复用现有 Markdown→catalog 导出，不建第二套正文系统。未审核教材写在独立草稿目录；通过后移动至正式 content。导出内容相同时保持生成文件不变，避免仅运行检查就触发热重载。

**Tech Stack:** Python 标准库内容工具，React/TypeScript/Vite，Node/SQLite，DeepSeek Pro。

**Spec:** 用户 2026-11-13 当前请求；`docs/qoder-content-next.md`；`outline.md` 第 03 章。

## Global Constraints

- Qoder 负责 `docs/content-drafts/prompt-design/`、`docs/content-reviews/03-qoder-handoff.md`；复核通过前不改正式 content。
- Codex 负责 tools/export_web.py、导出测试、复核报告与考核配置，STATUS 汇总由 Codex 写。
- 不改前置、点数或评分规则，不提交/推送/部署，不输出密钥。
- Computer use 交给 Terra high；真实证据只存桌面既有 Qoder 目录，按主题命名，不能冒充工具归属。
- 题库以审核通过的正文为依据；来源未核对、示例未运行、截图失败必须直报。

## Review Focus

- 未审核草稿不能被 catalog 收录；用导出文档路径断言覆盖。
- 内容没变时导出不得改写文件或 mtime；临时目录重复导出测试。
- 内容改变时必须更新 JSON，旧输出不可残留；临时目录修改样本测试。
- 第 03 章题目与补学锚点必须来自通过正文；实际章节配置和浏览器闭环验证。
- Qoder 未接收或未完成时不能宣称教材已写好；送达与交付各自记录。

---

### Task 1: 发送教材任务并实施稳定同步

**Files:** `docs/qoder-content-next.md`、`tools/export_web.py`、`tests/test_export_web.py`。
**Interfaces:** 保留 `export_catalog()`；增加 `write_catalog(target: Path, data: dict) -> bool`，返回是否实际写入。

- [x] 通过 Qoder 实际界面发送阶段 A/B，核实送达和交付，保留真实文字记录。
- [ ] 可读 Qoder 截图归档：接口仅返回不可读缩略图，本轮 0 张，保留待补项。
- [x] 增加测试：相同内容二次导出不改变 bytes/mtime，改变内容会更新，drafts 路径未进入公开文档。
- [x] 实现仅变化时写入，输出同步/无变化两种准确日志。
- [x] 跑内容测试、单测和构建（与真实模型调用顺序执行）。

### Task 2: 逐节复核与接入

**Files:** Qoder 草稿、`docs/content-reviews/03-codex-review.md`、`src/chapter-assessments.ts` 及对应测试。
**Interfaces:** 现有 `assessmentFor(chapter)`、`questionsFor(chapter)` 和章节 snapshot。

- [x] 核对五节完整性、来源、例子、术语、失败边界、练习与自检；执行离线例子，列出具体修订项。
- [x] 让 Qoder 修订；两轮完成，Codex 末次编辑校正后阶段 A 通过。
- [x] 通过后准备本章题目、评分要点及补学锚点，保持现有试用规则。
- [x] 阶段 B 实际同步、导出和网页验收完成，Qoder 过程文字记录已追加（截图另列待补）。
- [x] 验证 02→03 阅读/考核/奖励/恢复与 04 前置保护；真实 Pro 六次评分通过，下一批为 04。

用户已指定执行分工并要求继续，按该方法直接实施，不再次请求流程确认。若 Qoder 工具阻塞，说明实际阻塞并完成独立可做部分，不替其编写后谎称 Qoder 产出。

### Task 3: 等待教材期间修复已记录的重复概念跳转

- [x] 浏览器重现：概念弹层跳到段落后滚离，再点同一入口应重新滚动并聚焦段落。
- [x] 仅修改阅读页的重复导航触发，保持地图视角不变。
- [x] 桌面、手机回归；更新 STATUS 已知问题。
