import { expect, it } from "vitest";
import { createDemo, reduceDemo } from "./demo";
import { loadDemo, saveDemo } from "./persistence";
it("restores a saved pending answer and rejects malformed or incompatible data", () => {
  let state = reduceDemo(createDemo(), {
    type: "open",
    chapter: "tool-calling",
  });
  state = reduceDemo(state, {
    type: "start",
    scenario: "needs-review",
    id: "session",
  });
  state = reduceDemo(state, {
    type: "answer",
    answer: "answer",
    id: "answer-1",
    fault: "uncertain",
  });
  expect(loadDemo({ getItem: () => JSON.stringify(state) }).state).toEqual(
    state,
  );
  for (const input of [
    "{",
    '{"version":2}',
    JSON.stringify({ ...state, balance: -1 }),
    JSON.stringify({ ...state, session: { ...state.session, question: 999 } }),
  ]) {
    expect(loadDemo({ getItem: () => input }).warning).toBeTruthy();
    expect(loadDemo({ getItem: () => input }).state).toEqual(createDemo());
  }
});
it("reports inaccessible storage without throwing or claiming success", () => {
  expect(
    loadDemo({
      getItem: () => {
        throw Error("disabled");
      },
    }).warning,
  ).toBeTruthy();
  expect(
    saveDemo(
      {
        setItem: () => {
          throw Error("full");
        },
      },
      createDemo(),
    ),
  ).toBe(false);
});

it("retains chapter identity and accepts legacy chapter-05 sessions", () => {
  const fresh = reduceDemo(createDemo("fresh"), {
    type: "open",
    chapter: "llm-foundations",
  });
  const state = reduceDemo(fresh, {
    type: "start",
    chapter: "llm-foundations",
    scenario: "passed",
    id: "02",
  });
  expect(
    loadDemo({ getItem: () => JSON.stringify(state) }).state.session?.chapterId,
  ).toBe("llm-foundations");
  const legacy = reduceDemo(
    reduceDemo(createDemo(), { type: "open", chapter: "tool-calling" }),
    { type: "start", scenario: "passed", id: "old" },
  );
  delete legacy.session!.chapterId;
  expect(
    loadDemo({ getItem: () => JSON.stringify(legacy) }).warning,
  ).toBeUndefined();
});
