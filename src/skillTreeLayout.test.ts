import { describe, expect, it } from "vitest";
import { catalog, chapters } from "./catalog";
import {
  layoutSkillTree,
  ORIGIN_ID,
  SKILL_WIDTH,
  SKILL_HEIGHT,
} from "./skillTreeLayout";

describe("居中分叉布局", () => {
  it("保留所有章节，让每条真实前置从上往下，并避免节点重叠", () => {
    const { positions } = layoutSkillTree(catalog.nodes, catalog.edges);
    expect(positions.size).toBe(catalog.nodes.length + 1);
    for (const edge of catalog.edges.filter((e) => e.kind !== "reference")) {
      expect(positions.get(edge.to)!.y).toBeGreaterThan(
        positions.get(edge.from)!.y + SKILL_HEIGHT,
      );
    }
    const points = [...positions.values()];
    points.forEach((a, i) =>
      points.slice(i + 1).forEach((b) => {
        expect(
          Math.abs(a.x - b.x) >= SKILL_WIDTH ||
            Math.abs(a.y - b.y) >= SKILL_HEIGHT,
        ).toBe(true);
      }),
    );
  });

  it("导航起点和每层居中，四个独立入口不变，关联边不改变层级", () => {
    const { positions, ranks, roots } = layoutSkillTree(
      chapters,
      catalog.edges,
    );
    expect(positions.get(ORIGIN_ID)!.x + SKILL_WIDTH / 2).toBe(0);
    expect(roots).toEqual([
      "agent-overview",
      "llm-foundations",
      "document-ingestion",
      "retrieval-basics",
    ]);
    for (const depth of new Set(ranks.values())) {
      const row = chapters
        .filter((c) => ranks.get(c.id) === depth)
        .map((c) => positions.get(c.id)!.x);
      expect(Math.min(...row) + Math.max(...row) + SKILL_WIDTH).toBe(0);
    }
    expect(
      layoutSkillTree(
        chapters,
        catalog.edges.filter((e) => e.kind === "study"),
      ).positions,
    ).toEqual(positions);
  });

  it("循环前置明确报错，不能静默给出错误层级", () => {
    expect(() =>
      layoutSkillTree(chapters, [
        ...catalog.edges,
        { from: "tool-calling", to: "llm-foundations", kind: "study" },
      ]),
    ).toThrow("循环前置");
  });
});
