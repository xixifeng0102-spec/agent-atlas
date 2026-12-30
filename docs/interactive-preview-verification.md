# 本地交互预览验收

2026-11-11—12 · Codex；范围见 [开发范围](./development-scope.md)。交付为本地脚本预览，不是生产系统。

## 已验证

| 检查 | 结果与覆盖 |
|---|---|
| `pnpm test` | 12／12：前置与发布资格、开启一次扣点、空白／重复回答、最后追问、两种暂停恢复、首次奖励一次、练习不降级、损坏／不可写存储、长回答与主答／追问留存。 |
| `pnpm test:content` | 2／2：31 核心章、62 前置、14 正文；只导出目录中的教材与示例。 |
| `pnpm test:browser` | 16／16：桌面 Chrome 1440×1000、iPhone 13 尺寸的 Chromium 模拟；31 章、14 节实际标题、访问阻塞、概念弹窗与 Escape、脚本面试、四种结果、两种暂停与刷新、精准补学、状态筛选、奖励不重复、坏存储提示、代码和 Mermaid 不撑破视口、Python 下载。 |
| `python3 -m unittest discover -s tools -p 'test_*.py' -v` | 17／17：原关系图工具回归通过；包含临时本地 HTTP 服务。 |
| `pnpm build` | TypeScript 与 Vite 构建通过。地图、阅读与 Mermaid 按需加载；主入口约 477 KB（压缩前），较拆分前约 904 KB 减少。可选 Mermaid 图表分块仍有体积提示。 |
| 独立只读复核 | 无 Critical／Important；可交付本地预览。唯一 Minor 见下文。 |

本轮先观测到导出／状态／存储测试失败再实现；浏览器发现显式锚点缺失、地图初始定位问题后补正并通过回归。手机测试曾因懒加载等待条件不足超时，已修改为等抽屉入口出现，没有跳过失败路径。

## 工具与证据

gstack 浏览器二进制在沙箱内外均以 137 退出，未能启动；实际浏览器验收改用 Playwright＋已安装的 Google Chrome。本地端口与浏览器运行经授权在沙箱外执行。原图谱回归的 HTTP 测试也曾被沙箱阻止，授权重跑后 17 项全过，没有将环境失败算成通过。

截图目录：[2026-11-11-interactive](./design/evidence/2026-11-11-interactive/)。

- [桌面地图](./design/evidence/2026-11-11-interactive/desktop-map.png)、[阅读](./design/evidence/2026-11-11-interactive/desktop-reading.png)、[面试](./design/evidence/2026-11-11-interactive/desktop-interview.png)、[结果](./design/evidence/2026-11-11-interactive/desktop-result.png)。
- [手机地图](./design/evidence/2026-11-11-interactive/mobile-map.png)、[阅读](./design/evidence/2026-11-11-interactive/mobile-reading.png)、[面试](./design/evidence/2026-11-11-interactive/mobile-interview.png)、[结果](./design/evidence/2026-11-11-interactive/mobile-result.png)。

截图是实际界面，脚本面试仍是模拟结果。记录工具贡献时注明 Codex 实现与 Playwright 验收，不将其当作 Qoder 操作证据。

## 已知边界与复核结论

- Minor 延后：已经位于带锚点的 URL、滚离目标后，再点同一概念入口不会重复滚动。首次跳转与反馈补学通过；下一轮可补同地址定位行为。
- 手机验证为 Chromium 模拟，未做真机 Safari 或系统软键盘检查。
- 仅已提交内容持久化，输入中的草稿与完整历史不在本轮范围。
- localStorage 是本地演示便利性，不是可信成绩或跨标签并发事务。真实权限、奖励、追问计数与会话归属需服务端实现。
- 预置结果不按输入评分；真实模型、正式题库与参数、未发布章节内容、Qoder 账号和部署尚未验证。
- 未做生产依赖安全审计；未提交 Git、推送或发布。原有未提交资料不属于本轮新增实现复核。

复核中以上范围明确排除项均保留为后续任务，没有用预览验收替代正式系统验收。

## 2026-11-12 状态与动效修正

用户指出预置掌握与不可开启矛盾，并明确可学习＝已解锁、解锁仅检查点数和前置。已分开 canEnter（章节入口）和 canRead（已发布正文），03／04 可进入规划页；未发布不再阻挡解锁。尚未购买的可解锁节点保留锁标记，不再与蓝色可学习混用。现有本地进度兼容，无需清空。

验证：`pnpm test` 14/14，`pnpm test:browser` 20/20，`pnpm build` 通过。新增用例验证预置 03／04 入口、未发布章解锁及一次扣点、余额不足独立提示、62 条边的光点偏移随时间变化、目标箭头及减少动态效果设置。桌面／手机截图另存 [本轮证据](./design/evidence/2026-11-12-state-motion/)，保留上一里程碑截图。构建的 Mermaid 可选分块提示与既有真机验证边界保持不变。
