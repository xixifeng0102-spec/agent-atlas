import { expect, it } from "vitest";
import { chapters, catalog } from "./catalog";
import {
  recommendedLearningOrder,
  recommendLearningPath,
} from "./learningOrder";
import { createDemo, reduceDemo } from "./demo";

it("推荐包含全部主线且每个前置先于后置，安全权限先于 MCP 服务端", () => {
  const result = recommendedLearningOrder(chapters, catalog.edges).map(
    (c) => c.id,
  );
  expect(new Set(result).size).toBe(31);
  for (const edge of catalog.edges.filter((e) => e.kind === "study")) {
    expect(result.indexOf(edge.from)).toBeLessThan(result.indexOf(edge.to));
  }
  expect(result.indexOf("security-permissions")).toBeLessThan(
    result.indexOf("mcp-server"),
  );
  expect(result.slice(0, 5)).toEqual(chapters.slice(0, 5).map((c) => c.id));
});

it("05 进行中时推荐 01、05、06，同时保留 06 的两个前置", () => {
  const state = reduceDemo(createDemo(), {
    type: "open",
    chapter: "tool-calling",
  });
  const path = recommendLearningPath(
    chapters,
    catalog.edges,
    state,
    "tool-calling",
  );
  expect(path.anchor).toBe("tool-calling");
  expect(path.pendingIds).toEqual([
    "agent-overview",
    "tool-calling",
    "agent-loop",
  ]);
  expect(path.edges.map((e) => `${e.from}->${e.to}`).sort()).toEqual([
    "agent-overview->agent-loop",
    "tool-calling->agent-loop",
  ]);
  expect(state.progress["agent-loop"]).toBeUndefined();
});

it("前置已完成时沿当前分支推进，不重推已经通过的章节", () => {
  const state = createDemo();
  state.progress["agent-overview"] = "mastered";
  state.progress["tool-calling"] = "learning";
  const path = recommendLearningPath(
    chapters,
    catalog.edges,
    state,
    "tool-calling",
  );
  expect(path.pendingIds).toEqual(["tool-calling", "agent-loop", "evaluation"]);
  state.progress["tool-calling"] = "mastered";
  const advanced = recommendLearningPath(
    chapters,
    catalog.edges,
    state,
    path.anchor,
  );
  expect(advanced.pendingIds).not.toContain("tool-calling");
  expect(advanced.pendingIds).toContain("agent-loop");
});

it("空白、缺点数和不同进度下最多五章，缺少的前置不遗漏且不改学习状态", () => {
  for (let completed = 0; completed <= chapters.length; completed++) {
    const state = createDemo("fresh");
    state.balance = 0;
    recommendedLearningOrder(chapters, catalog.edges)
      .slice(0, completed)
      .forEach((c) => (state.progress[c.id] = "mastered"));
    const before = JSON.stringify(state);
    const path = recommendLearningPath(chapters, catalog.edges, state);
    expect(path.pendingIds.length).toBeLessThanOrEqual(5);
    for (const id of path.pendingIds) {
      for (const edge of catalog.edges.filter(
        (e) => e.kind === "study" && e.to === id,
      )) {
        expect(
          state.progress[edge.from] === "mastered" ||
            path.pendingIds.includes(edge.from),
        ).toBe(true);
      }
    }
    expect(JSON.stringify(state)).toBe(before);
  }
});

it("尾节点不为凑数拉入无关章节，全部完成后返回空路径", () => {
  const state = createDemo();
  chapters.forEach((c) => (state.progress[c.id] = "mastered"));
  expect(recommendLearningPath(chapters, catalog.edges, state).nodeIds).toEqual(
    [],
  );
  state.progress["capstone-diagnose"] = "learning";
  expect(
    recommendLearningPath(chapters, catalog.edges, state, "capstone-diagnose")
      .pendingIds,
  ).toEqual(["capstone-diagnose"]);
});

it("循环前置不产生虚假的推荐路线", () => {
  expect(() =>
    recommendedLearningOrder(chapters, [
      ...catalog.edges,
      {
        from: "tool-calling",
        to: "llm-foundations",
        kind: "study",
      },
    ]),
  ).toThrow("循环");
});
