import type { Coverage, Feedback, Scenario } from "./types";
import { questionsFor } from "./chapter-assessments";
export const questions = questionsFor("tool-calling");
export const scenarioLabels: Record<Scenario, string> = {
  "needs-review": "未通过",
  passed: "通过待补齐",
  mastered: "完全掌握",
  practice: "自愿练习未通过",
};
export const sampleAnswer =
  "模型只提出请求，应用负责检查并执行。每次调用用独立的 ID 对应结果；超时后先确认实际执行情况。";
export function makeFeedback(
  scenario: Scenario,
  answers: string[],
  chapter = "tool-calling",
): Feedback[] {
  const states: Record<Scenario, Coverage[]> = {
    "needs-review": ["met", "unmet", "insufficient"],
    passed: ["met", "met", "unmet"],
    mastered: ["met", "met", "met"],
    practice: ["met", "unmet", "met"],
  };
  return questionsFor(chapter).map((q, i) => ({
    topic: q.topic,
    status: states[scenario][i],
    summary:
      states[scenario][i] === "met"
        ? "演示记录：已达标。"
        : states[scenario][i] === "insufficient"
          ? `演示记录：关于“${q.topic}”的证据还不充分。`
          : q.criterion,
    criterion: q.criterion,
    path: `content/${chapter}/${q.path}`,
    anchor: q.anchor,
    answer: answers[i] || "",
  }));
}
