# 结果变体与暂停恢复：生成提示词

2026-11-11 · Codex。四稿均用内置 imagegen 编辑，未使用 CLI；图片是模拟状态的静态稿。

## 通过待补齐

输出：interview-result-passed-v1.png

```text
Edit the supplied AgentAtlas result UI into a new high fidelity Chinese desktop mockup. Use case ui-mockup, edit target interview-result-v3.png. Preserve pure black 1536x1024 screen, AgentAtlas header, white typography, subtle gray rules, left content/right sidebar, icon badges and five filter buttons with ONLY “全部” white selected. This is a separate simulated FIRST PASS with a noncritical learning gap. Red belongs ONLY to a failed individual knowledge badge, never the overall passed status. No green, no blue, no numerical scores, no configured points or invented counts.
Header small label “静态设计稿 · 模拟结果”. Top badges “本次面试已结束” and white check “本次已通过”. Large white heading “可以继续，也记得补齐理解”. Subtitle “已达到通行标准，仍有非关键薄弱点待补齐。”
Filter row “全部” / check “已达标” / red X “未达标” / question “证据不足” / dashed circle “未考查”.
Three rows only as illustrative excerpts:
1 white-check badge 已达标; title 请求与执行的分工; description 能说明模型提出请求，应用决定并执行工具。; evidence action 查看回答依据.
2 white-check badge 已达标; title 多个调用的结果对应; description 能用调用 ID 将结果对应到原请求，不依赖返回顺序。; 查看回答依据.
3 dark muted-red small badge red X white text 未达标; title 超时后的重试边界; small outlined neutral chip 非关键薄弱点; description 仍需分清响应超时与操作未执行。; source 05.4 · 未知工具与执行失败; white button 去补学; 查看回答依据.
Bottom calm note “补齐这些理解不会阻止你继续学习。” and small caption “反馈条目为节选；示例中的非关键分类不代表正式配置。”
Sidebar title 下一步. Prominent status badge check “已通过 · 待补齐”. Section 技能点; “首次通行奖励已发放”; muted text “本章奖励只发放一次”. Section 后续学习; “后继资格已更新”; explanation “是否可开启，还取决于其他前置、教材发布与点数。” Primary white button “返回技能地图”; secondary outlined “补齐薄弱点”; subtle “开启新节点仍由你选择”.
Footer “模拟反馈，不是真实成绩；正式判定依据待配置。”
No locks on gap, no forced remediation, no automatic successor unlocked claim. Keep elegant spacious typography and restrained icon-chip styling from reference. Deliver one screen only.
```

## 补齐后完全掌握

输出：interview-result-mastered-v1.png

```text
Use case ui-mockup. Edit supplied AgentAtlas result-v3 screenshot into a new Chinese desktop result screen “完全掌握”, preserving 1536x1024 proportions, pure black theme, gray separators, white text, refined icon badges, left feedback list/right sidebar and top brand. This represents AFTER already passing and receiving the one-time reward, the learner now fills the remaining gap. Do not imply a second reward.
Header “05 工具调用 / 面试反馈”, small “静态设计稿 · 模拟结果”, top right 返回技能地图.
Small badge with white check “本次验证已完成”. Second white seal/check badge “完全掌握”. Large title “本章已完全掌握”. Subtitle “全部必要考查点已验证达标，薄弱点已补齐。”
Keep five filter buttons 全部 (selected white), check 已达标, X 未达标, question 证据不足, dashed circle 未考查. Since nothing failed, ALL icons here white/gray, no red accent anywhere in this screen.
Three illustrative list rows, all white check charcoal badges 已达标:
请求与执行的分工 / 能说明模型提出请求，应用决定并执行工具。
多个调用的结果对应 / 能用调用 ID 将结果对应到原请求，不依赖返回顺序。
超时后的重试边界 / 能区分响应超时与操作未执行，并说明重试前应确认什么。 / small neutral badge 本次补齐.
Each has 查看回答依据, final row optional 回顾教材 linking label 05.4 · 未知工具与执行失败.
Bottom white-check calm strip “本章已无待补齐项”; small text “反馈条目为节选，不代表完整考查点清单。”
Right sidebar title 本章状态; elegant white seal icon and badge 完全掌握. Text “已计入核心技能掌握进度” (not entire tree completed).
Section 技能点: “首次奖励此前已领取”; “本次补齐不重复发放”.
Section 下一步: “回到地图选择下一章”; “新节点仍需满足前置、发布与点数条件。”
Primary white 返回技能地图, secondary outlined 复习本章, quiet text link 自愿练习; small hint “练习结果单独记录，不自动降低已有进度。”
Footer “模拟反馈，不是真实成绩；正式判定依据待配置。”
No fake numeric score, no confetti, no trophy ceremony, no green, no gold, no color gradients, no automatic unlocking of next chapter. Compact icons and white text, one finished screen.
```

## 断网后保存待确认

输出：interview-recovery-uncertain-v1.png

```text
Use case ui-mockup. Edit supplied AgentAtlas interview-session-v1 screenshot into one calm paused Chinese desktop interview UI. Preserve pure black desktop 1536x1024, AgentAtlas header, white/light gray text, subtle gray dividers, left broad conversation column/right progress sidebar. This is a network interruption with last answer save status UNKNOWN. Do not show failure result, grade, red X or success saved icon. No red, green, blue, gradients, timer, token budget.
Top header “05 工具调用 / AI 面试”, small “静态设计稿 · 模拟中断”, top right outlined “返回技能地图”. Under header retain “考查范围：本章内容与你已验证掌握的知识”.
Left top small pause icon badge “面试已暂停”. Large heading “连接中断，先确认刚才的提交”. Supporting “最近一次回答是否保存，尚未确认。”
Keep history visible, no modal or black overlay:
AI 面试官: “如果两个调用并发执行，第二个先返回，你会怎样调整？”
User bubble: “我会用调用 ID 匹配请求与结果，不依赖返回顺序。” Below bubble small neutral clock icon badge “提交状态待确认”.
Below a prominent near-black bordered recovery card, cloud-off icon, heading “恢复连接后核对进度”, body “先确认这次回答是否已保存，再从原来的位置继续。” White primary button with refresh icon “检查连接并恢复”, quiet line “请先不要重复提交这段回答。”
Below disabled composer (readable draft remains in submitted bubble), placeholder “恢复后继续作答”, disabled gray submit button “暂不可提交”. No active retry-submit-answer button.
Right sidebar:
“面试进度”
主问题进度 — / —
当前题剩余追问 —
small “恢复后同步”
“当前状态”
pause icon “等待恢复”
“最近提交”
clock icon “保存待确认”
“本章进度”
book icon “学习中”
“中断不会判为答错，也不会取消已有学习权限。”
Small footer “静态状态示例；进度数值与保存结果均为演示。”
Avoid technical jargon such as transaction, request ID or idempotency in UI. Do not claim ALL progress saved, do not reset followup counters, do not suggest restarting interview, no result score. One polished screen.
```

## 已保存但服务暂停

输出：interview-recovery-saved-v1.png

```text
Edit this supplied Chinese AgentAtlas paused interview screenshot. Use case precise-object-edit, UI mockup. Preserve black theme, 1536x1024, exact header/sidebar/conversation/recovery-card layout and Chinese typography. This is a DIFFERENT paused scenario: the most recent answer IS confirmed saved, but the judging service failed. Replace ONLY scenario-specific status and recovery wording. No numerical scores or counts, no new color, no red failure icon. Existing book and pause icons remain.
Top small label “静态设计稿 · 模拟暂停”.
Pause badge “面试已暂停”.
Replace main title with “服务暂不可用，稍后继续”.
Replace subtitle with “你的回答已保存，正在等待完成判定。”
Keep the AI question and user answer unchanged. Replace bubble status clock “提交状态待确认” with white-check icon badge “回答已保存”.
Recovery card: use subtle refresh icon, title “从当前回答继续”, body “恢复后继续处理已保存的回答，无需重新作答。” White primary refresh button “重试并继续”. Under divider text “如果服务仍不可用，面试会保持暂停。”
Composer stays disabled, placeholder “恢复后继续作答”, disabled button “暂不可提交”.
Sidebar “面试进度”, 主问题进度 — / —, 当前题剩余追问 —, small “题量与次数为设计占位” (not lost progress).
“当前状态” pause icon “服务暂停”.
“最近提交” white-check icon “回答已保存”.
“本章进度” book icon “学习中”.
Explanation “服务故障不会计为答错，已有学习权限保留。”
Footer “静态状态示例；已保存表示本情境已获服务端确认。”
Do not say retry succeeded or that a grade exists, do not reset interview, do not deduct followup count, no duplicate submission. Preserve earlier page structure to make variants comparable. Deliver one final screen.
```
