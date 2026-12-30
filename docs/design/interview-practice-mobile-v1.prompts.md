# 练习结果与窄屏稿：生成提示词

2026-11-11 · Codex。使用内置 imagegen 编辑现有静态稿；未使用 CLI。图片为视觉提案，不是浏览器实测截图，提示中的目标尺寸、字号不等同于最终图片实测或 CSS 配置。

## 自愿练习反馈

输出：interview-practice-result-v1.png

```text
Use case ui-mockup. Edit supplied AgentAtlas result-v3 screen into a new Chinese desktop voluntary-practice feedback screen, preserving pure black 1536x1024 layout, white text, charcoal icon badges, thin gray separators, five filters with 全部 selected, left list/right summary.
Crucial semantic distinction: learner ALREADY has chapter 完全掌握. A new voluntary practice attempt is not passed, but this does NOT downgrade long-term mastery or revoke access or issue any reward. Show both statuses simultaneously, clearly labeled.
Header AgentAtlas | 05 工具调用 / 练习反馈, small 静态设计稿 · 模拟练习, top right 返回技能地图.
Top small badge 本次练习已结束; dark-red chip with red circle-X, WHITE text 本次练习未通过.
Large WHITE title “这次练习，值得再巩固一下”.
Subtitle “练习结果单独记录，不改变已有掌握状态。”
Immediately below place a compact charcoal outlined horizontal summary with WHITE seal/check icon “本章长期进度：完全掌握” and text “已有通行与学习权限保留”.
Five compact filters 全部 (white selected), white check 已达标, red X 未达标, gray question 证据不足, dashed 未考查.
Two illustrative feedback rows only:
1 check chip 已达标, title 请求与执行的分工, description 能区分模型请求与程序实际执行。, action 查看本次回答.
2 small red X dark-red badge 未达标, title 多个调用的结果对应, body 本次回答仍按返回顺序匹配，需要回顾调用 ID 的作用。, source 05.3 · 一轮多个调用与结果对应, white button 去巩固, quiet 查看本次回答.
Bottom note “以下仅记录本次练习，不覆盖既有通行记录。” and tiny “反馈为节选；模拟内容不代表正式题库。”
Right sidebar heading 本章状态, big white seal badge 完全掌握, secondary “保持原进度”. Section 本次练习 small red-X chip 未通过, explanation “可回顾反馈后再次练习”. Section 技能点 text “自愿练习不重复发奖”.
Primary white “回顾本次薄弱点”; secondary outline “返回技能地图”; quiet “再次练习”. No relocking, no re-purchase, no award amount, no score, no green or blue, no celebratory confetti. Footer “静态设计稿，不是真实成绩。”
Ensure the overall mastery WHITE badge is more visible than the secondary red practice failure. Keep all long text white or gray, red only icons/small badge backgrounds. One finished desktop screen.
```

## 窄屏面试

输出：interview-mobile-v1.png

```text
Use case ui-mockup. Edit the supplied AgentAtlas desktop interview page into a responsive MOBILE Chinese UI, one flat tall screenshot, about 768x1536, showing a single narrow screen at a roughly 390px logical viewport. This is layout adaptation, not a miniature desktop. No device frame, no hands, no perspective, no surrounding design board. Keep pure black, charcoal cards, white/gray text, fine gray dividers, no colors, no score/timer/token information.
Header compact “AgentAtlas” left, outlined “暂离” button right. Second line “05 工具调用 · AI 面试”. Small text “静态设计稿 · 模拟对话”.
Persistent compact progress strip with labels “主问题 — / —” and “追问剩余 —” plus small chevron button “详情”. Below fine gray text “本章内容与已验证掌握的知识”. Values are design placeholders, tiny “数值仅为设计占位”. No false configured numbers.
Main conversation single column with generous side gutters and readable Chinese 16px-equivalent typography. Heading “说说你的判断依据” in white.
AI icon and name “AI 面试官”, question paragraph “一轮返回两个同名工具调用，怎样保证结果不会混配？”
Right aligned charcoal user bubble text “我会按返回顺序，把两条结果依次放回对话中。” with small “我”.
Next assistant block “如果两个调用并发执行，第二个先返回，你会怎样调整？请说明请求与结果如何对应。” Neutral small icon pill “等待你的回答”. Below understated helper “可以修正之前的回答”.
At bottom a natural full-width composer dock sitting above a visible bottom safe-area inset, no virtual keyboard visible. Thin top line, black opaque background. Text field placeholder “输入你的分析，可分步骤说明…” with room for 3 lines. Inside footer tiny “支持 Markdown 与代码块”, white button “提交回答 ↑”. Keep all previous conversation and last question above composer, no overlapping.
NO desktop right sidebar. Detailed progress and tips are behind 详情 button; scope, current topic and wait state stay visible in primary view. No bypass/skip question button, no reset counters, no instant scoring. Bottom small “模拟对话，不产生真实成绩。” No irrelevant text.
One polished portrait mobile viewport, legible and balanced rather than cramming the whole desktop.
```

## 窄屏结果

输出：interview-result-mobile-v1.png

```text
Use case ui-mockup. Adapt this AgentAtlas desktop interview result-v3 into ONE realistic narrow MOBILE result page, a tall portrait 1024x2048 screenshot representing about 390px logical width. Flat edge-to-edge UI only, no device frame, no surrounding board, no perspectives. Preserve black theme, gray separators, white body text, icon badges, red only failed-state icons/tinted chips. Do NOT shrink entire desktop. Replace two columns with one scrolling column, concise text, line-wrapped paragraphs, touch-size controls. Typography equivalent 16-18px body at 390px wide, generous padding.
Top compact header back chevron “技能地图” left and small “AgentAtlas” right. Next section “05 工具调用 · 面试反馈”. Tiny “静态设计稿 · 模拟结果”.
Small dark-red rounded chip with red X and white “本次未通过”.
Large two-line white heading “先补齐这些理解”.
Subtitle “章节仍可阅读，补学后可免费再次面试。”
Compact charcoal summary row with book icon “本章：学习中”; next line “访问权保留 · 本次未发放奖励”.
Five visible filter pills WRAPPED INTO TWO ROWS: first row selected white 全部, white-check 已达标, red-X 未达标; second row gray-question 证据不足, dashed-circle 未考查. Do not squeeze all 5 on one line. No counts.
Main area shows two stacked feedback cards, not table columns. First card:
red-X chip 未达标 above title “多个调用的结果对应”.
Body “仍按返回顺序匹配结果，未说明调用 ID 的对应关系。”
Muted source on two lines “05.3 · 一轮多个调用与结果对应”.
White primary button “去补学 →”, quiet separate link “查看回答依据”.
Second card:
gray question chip 证据不足 above heading “超时后的重试边界”.
Body “尚无法判断你是否区分响应超时与操作未执行。”
Muted source “05.4 · 未知工具与执行失败”.
Outlined button “回到教材 →”, separate link 查看回答依据.
Below cards note “证据不足不等于答错。” Small note “反馈条目为节选”.
Bottom action area IN DOCUMENT FLOW rather than overlay: full width white “返回教材补学”, outlined “再次面试”, gray text “补考免费，不重复扣点”. Leave safe padding below. Do not cover card content with sticky actions.
Do not add green, score, award numbers, locked chapter, new qualification. Overall page should look like usable phone UI with readable wrapped content, not a desktop scaled down.
```
