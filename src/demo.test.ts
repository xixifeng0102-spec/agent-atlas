import { describe, it, expect } from "vitest";
import { createDemo, eligibility, reduceDemo, nodeStatus } from "./demo";
import type { DemoState, Scenario } from "./types";

function begin(scenario: Scenario = "needs-review", initial = createDemo()) {
  let state = reduceDemo(initial, { type: "open", chapter: "tool-calling" });
  return reduceDemo(state, { type: "start", scenario, id: "session-1" });
}
function finish(state: DemoState) {
  for (let i = 0; i < 6 && state.session?.phase === "active"; i++) {
    state = reduceDemo(state, {
      type: "answer",
      answer: "示例回答",
      id: `submit-${i}`,
    });
  }
  return state;
}
describe("演示进度与真实依赖保持分离", () => {
  it("separates publication from prerequisite blockers", () => {
    const access = eligibility("agent-loop", createDemo("fresh"));
    expect(access.canRead).toBe(false);
    expect(access.published).toBe(true);
    expect(access.reasons).not.toContain("教材未发布");
    expect(access.missing).toEqual(
      expect.arrayContaining(["agent-overview", "tool-calling"]),
    );
    expect(eligibility("tool-calling", createDemo("fresh")).canOpen).toBe(
      false,
    );
  });
  it("can read published seeded prerequisites", () => {
    expect(eligibility("prompt-design", createDemo()).canRead).toBe(true);
    expect(
      eligibility("model-api-structured-output", createDemo()).canRead,
    ).toBe(true);
  });
  it("opens only eligible chapters and charges once", () => {
    const initial = createDemo();
    expect(eligibility("tool-calling", initial).canOpen).toBe(true);
    const once = reduceDemo(initial, { type: "open", chapter: "tool-calling" });
    expect(once.balance).toBe(initial.balance - 1);
    expect(reduceDemo(once, { type: "open", chapter: "tool-calling" })).toEqual(
      once,
    );
    const poor = { ...initial, balance: 0 };
    expect(reduceDemo(poor, { type: "open", chapter: "tool-calling" })).toEqual(
      poor,
    );
  });
});
describe("可恢复脚本面试", () => {
  it("ignores empty and duplicate submissions and blocks a new active session", () => {
    const start = begin();
    expect(start.session?.phase).toBe("active");
    expect(
      reduceDemo(start, { type: "answer", answer: "  ", id: "empty" }),
    ).toEqual(start);
    const once = reduceDemo(start, {
      type: "answer",
      answer: "回答",
      id: "same",
    });
    expect(
      reduceDemo(once, { type: "answer", answer: "回答", id: "same" }),
    ).toEqual(once);
    expect(
      reduceDemo(once, { type: "start", scenario: "mastered", id: "new" }),
    ).toEqual(once);
  });
  it("waits for last follow-up answer before advancing", () => {
    let state = begin();
    state = reduceDemo(state, { type: "answer", answer: "主问题一", id: "a" });
    state = reduceDemo(state, { type: "answer", answer: "主问题二", id: "b" });
    expect(state.session?.question).toBe(1);
    expect(state.session?.followups).toBe(1);
    expect(state.session?.phase).toBe("active");
    state = reduceDemo(state, { type: "answer", answer: "补答", id: "c" });
    expect(state.session?.question).toBe(2);
  });
  it.each(["uncertain", "paused"] as const)(
    "resumes %s after serialization without duplicate evidence",
    (fault) => {
      const paused = reduceDemo(begin(), {
        type: "answer",
        answer: "保留回答",
        id: "original",
        fault,
      });
      expect(paused.session?.phase).toBe(fault);
      const resumed = reduceDemo(JSON.parse(JSON.stringify(paused)), {
        type: "resume",
      });
      expect(
        resumed.session?.messages.filter((m) => m.role === "user"),
      ).toHaveLength(1);
      expect(resumed.session?.question).toBe(1);
      expect(reduceDemo(resumed, { type: "resume" })).toEqual(resumed);
      expect(
        reduceDemo(resumed, {
          type: "answer",
          answer: "保留回答",
          id: "original",
        }),
      ).toEqual(resumed);
    },
  );
  it("awards first passage once and upgrading mastery never awards twice", () => {
    const passed = finish(begin("passed"));
    expect(passed.progress["tool-calling"]).toBe("passed");
    expect(passed.rewards).toContain("tool-calling");
    const completed = finish(
      begin("mastered", { ...passed, session: undefined }),
    );
    expect(completed.progress["tool-calling"]).toBe("mastered");
    expect(completed.balance).toBe(passed.balance);
  });
  it("failed voluntary practice never downgrades mastery or rewards", () => {
    const initial = {
      ...createDemo(),
      progress: {
        ...createDemo().progress,
        "tool-calling": "mastered" as const,
      },
      rewards: ["tool-calling"],
    };
    const result = finish(begin("practice", initial));
    expect(result.session?.outcome).toBe("failed");
    expect(result.progress["tool-calling"]).toBe("mastered");
    expect(result.balance).toBe(initial.balance);
  });
});

it("retains both the main answer and follow-up evidence without truncating long answers", () => {
  let state = begin();
  const long = "长回答".repeat(2500);
  state = reduceDemo(state, { type: "answer", answer: long, id: "long" });
  expect(state.session?.answers[0]).toBe(long);
  state = reduceDemo(state, {
    type: "answer",
    answer: "用函数名对应",
    id: "main",
  });
  state = reduceDemo(state, {
    type: "answer",
    answer: "更正：用调用 ID 对应",
    id: "followup",
  });
  state = reduceDemo(state, { type: "answer", answer: "确认效果", id: "last" });
  expect(state.session?.feedback[1].answer).toContain("用函数名对应");
  expect(state.session?.feedback[1].answer).toContain("更正：用调用 ID 对应");
});

it("mastered chapters remain enterable after their content is published", () => {
  for (const id of [
    "llm-foundations",
    "prompt-design",
    "model-api-structured-output",
  ]) {
    const access = eligibility(id, createDemo());
    expect(access.canEnter).toBe(true);
    expect(access.canOpen).toBe(false);
    expect(nodeStatus(id, createDemo())).toBe("mastered");
  }
  expect(eligibility("prompt-design", createDemo()).canRead).toBe(true);
  expect(eligibility("model-api-structured-output", createDemo()).canRead).toBe(
    true,
  );
});
it("unlock depends on points and all prerequisites, not publication", () => {
  const initial = {
    ...createDemo("fresh"),
    progress: { "llm-foundations": "mastered" as const },
  };
  expect(eligibility("prompt-design", initial).canOpen).toBe(true);
  expect(nodeStatus("prompt-design", initial)).toBe("ready");
  const unlocked = reduceDemo(initial, {
    type: "open",
    chapter: "prompt-design",
  });
  expect(unlocked.balance).toBe(2);
  expect(eligibility("prompt-design", unlocked).canEnter).toBe(true);
  expect(nodeStatus("prompt-design", unlocked)).toBe("learning");
  expect(nodeStatus("tool-calling", createDemo())).toBe("ready");
  expect(
    nodeStatus(
      "tool-calling",
      reduceDemo(createDemo(), { type: "open", chapter: "tool-calling" }),
    ),
  ).toBe("learning");
  const poor = { ...initial, balance: 0 };
  expect(eligibility("prompt-design", poor).canOpen).toBe(false);
  expect(
    eligibility("tool-calling", { ...createDemo("fresh"), balance: 0 }).reasons,
  ).toEqual(["尚缺前置", "技能点不足"]);
  expect(eligibility("nonexistent", initial).canOpen).toBe(false);
});

it.each(["passed", "mastered", "needs-review"] as const)(
  "chapter 02 requires passage, not reading (%s)",
  (scenario) => {
    let state = reduceDemo(createDemo("fresh"), {
      type: "open",
      chapter: "llm-foundations",
    });
    state = reduceDemo(state, {
      type: "read",
      path: "content/llm-foundations/context-window.md",
    });
    expect(eligibility("prompt-design", state).canOpen).toBe(false);
    state = reduceDemo(state, {
      type: "start",
      chapter: "llm-foundations",
      scenario,
      id: "chapter-02",
    });
    expect(state.session?.messages[0].text).toContain("聊天记录");
    state = finish(state);
    expect(eligibility("prompt-design", state).canOpen).toBe(
      scenario !== "needs-review",
    );
    expect(eligibility("model-api-structured-output", state).canOpen).toBe(
      scenario !== "needs-review",
    );
    expect(state.progress["tool-calling"]).toBeUndefined();
    expect(
      state.session?.feedback.every((f) =>
        f.path.startsWith("content/llm-foundations/"),
      ),
    ).toBe(true);
    if (scenario !== "needs-review") {
      expect(
        eligibility("prompt-design", { ...state, balance: 0 }).canOpen,
      ).toBe(false);
      expect(state.balance).toBe(5);
    } else expect(state.balance).toBe(3);
  },
);
