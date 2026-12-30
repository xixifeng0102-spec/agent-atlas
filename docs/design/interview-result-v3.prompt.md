# 面试结果 v3 生成提示词

2026-11-10 · Codex。使用内置 imagegen 编辑 `interview-result-v2.png`，生成 `interview-result-v3.png`；未使用 CLI。以下为实际提交的完整提示词。

```text
Use case: precise-object-edit. Asset type: high fidelity Chinese web UI static mockup for AgentAtlas, interview feedback page.
Input image: edit target /Users/plonguo/Git/agent-atlas/docs/design/interview-result-v2.png. Preserve the black theme, desktop proportions, header brand, two-column layout, real Chinese sample feedback, sidebar actions and evidence links. Refine status presentation, not product rules.
Primary request: replace red-colored text as the primary status cue with thoughtfully designed compact icon badges and real-looking filter buttons. Crisp polished flat UI, pure black background, subtle charcoal surfaces, thin gray dividers, excellent Chinese typography.
Header area: small neutral label “本次面试已结束”, then a compact rounded dark-red-tinted status badge with red circle-X icon and WHITE text “本次未通过”. Under that, large entirely WHITE title “先补齐这些理解”. Supporting line “章节仍可阅读，补学后可免费再次面试。” in light gray. No red headline text.
Filter bar: five compact rounded segmented filter BUTTONS, with clearly selected white “全部” button and black text. Remaining buttons on near-black gray outlined surfaces, labels white/light gray, each with a leading icon: check “已达标”; red circle-X “未达标”; gray circle-question “证据不足”; gray dashed-circle “未考查”. The page shows a mixed overview so ONLY “全部” is selected. No fake counts or numeric scores.
Three feedback rows: retain exact topics and explanations from image. Left status column now contains neat compact pill-shaped BADGES, visually distinct from filters: white check on subtle charcoal tile plus white “已达标”; red X on small muted dark-red tile plus white “未达标”; gray question-circle plus gray “证据不足”. Give badges padding and soft small corner radii. All topic headings, explanatory text and evidence links remain white/light gray. A tiny red accent may mark the failed row, but NO long red text, no full red row, no red body copy.
Keep row 1 “请求与执行的分工” with explanation “能说明模型提出请求，应用决定并执行工具。” and “查看回答依据”.
Keep row 2 “多个调用的结果对应” with explanation “仍按返回顺序匹配结果，未说明调用 ID 的对应关系。” and source “05.3 · 一轮多个调用与结果对应”, white primary action “去补学”.
Keep row 3 “超时后的重试边界” with explanation “尚无法判断你是否区分响应超时与操作未执行。” and source “05.4 · 未知工具与执行失败”, secondary action “回到教材”.
Retain neutral text “未考查：本示例无此类项目” and “证据不足不等于答错，也不计为掌握。”
Sidebar retain “下一步”, “本章状态”, small charcoal badge with book icon and “学习中”, “访问权限保留，无需再次开启”, “技能点”, “本次未发放奖励”, “首次达到通行标准时发放”, primary white “返回教材补学”, outlined “再次面试”, “补考免费，不重复扣点”.
Keep small header “静态设计稿 · 模拟结果” and bottom “模拟反馈，不是真实成绩；正式判定依据待配置。”
Constraints: no green, no blue, no gradients, no glowing effects, no 3D, no progress scores, no new numerical settings, no video, no changes to learning rules. Only red icons/small tinted badge backgrounds signal failure. Icons, white text, subdued surfaces distinguish states even without color. Deliver ONE finished screen, no surrounding board or comparison.
```
