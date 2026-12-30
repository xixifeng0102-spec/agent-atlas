# 真实文字面试实施计划

> 执行：本会话继续实现用户已要求的本地接入；不提交、不推送、不部署。

**Goal:** 第 05 章使用 DeepSeek Pro 真实判定，服务端保存会话和试用成绩。
**Architecture:** Vite 本地同源 API + Node SQLite；真实与脚本演示分离；模型只提供细项建议，规则在服务端。
**Tech Stack:** React、TypeScript、Node 22.22、node:sqlite、Zod、Vitest、Playwright。
**Spec:** ../specs/2026-11-12-live-interview-design.md

## 全局约束

密钥仅服务端；仅回环访问；现有演示保持；试用配置可见；不声称生产身份或评分质量已验证。Qoder 教材目录不修改。

## 审查重点

- 重复、并发、旧题提交不能重复推进或计账。
- 模型失败与学生未达标不同，回答保存后可以恢复。
- 身份 Cookie 隔离；跨源或伪造进度请求拒绝。
- 刷新与服务重启不丢失确认记录；前端显示以服务端为准。
- 不接受模型自行修改门槛/路径/奖励；试用评分与来源可见。

## 任务 1：状态与评分服务

文件：server/rubric.ts、server/store.ts、server/interview.ts、server/interview.test.ts、src/live-types.ts。
接口：LiveService.view(owner): LiveView；command(owner, Command): Promise<LiveView>；grader(snapshot, question, answers): Promise<Assessment>。
- [x] 测试幂等、恢复、补答、并发、一次性奖励、不降级及持久化。
- [x] 实现会话快照、事务和固定评分规则。
- [x] pnpm test，新增测试及原单测通过。

## 任务 2：模型及同源 API

文件：server/deepseek.ts、server/api.ts、server/api.test.ts、vite.config.ts、.gitignore。
接口：GET /api/live/state；POST /api/live/command（Zod 严格校验命令）；返回 LiveView 或有限错误码。
- [x] 测试来源与身份隔离、输入边界、缺配置、坏 JSON 与超时。
- [x] 读取服务端环境配置，限定模型源地址，Cookie 与 SQLite 持久化。
- [x] 少量固定样本真实调用；不输出密钥或思考链。

## 任务 3：真实模式界面

文件：src/useLiveSession.ts、src/pages/LiveInterviewPage.tsx、src/App.tsx、src/pages/ResultPage.tsx、src/pages/MapPage.tsx、tests/live-browser.spec.ts。
- [x] 切换模式、真实开始/提交/恢复、刷新保留、反馈补学；共享详情和地图的解锁先等服务端确认。
- [x] 验证模拟及真实 UI、原有地图与脚本流程回归。
- [x] pnpm build；检查 dist 不含密钥；记录限制与启动方式。
