import type { Chapter, Relation } from "./types";

export const SKILL_WIDTH = 160;
export const SKILL_HEIGHT = 124;
export const ORIGIN_ID = "learning-origin";

/** 层级取全部前置中的最深一层；导航起点不参与课程解锁。 */
export function layoutSkillTree(chapters: Chapter[], relations: Relation[]) {
  const ids = new Set(chapters.map((chapter) => chapter.id));
  const parents = new Map(
    chapters.map((chapter) => [chapter.id, [] as string[]]),
  );
  for (const edge of relations) {
    if (edge.kind !== "reference" && ids.has(edge.from) && ids.has(edge.to)) {
      parents.get(edge.to)!.push(edge.from);
    }
  }
  const ranks = new Map<string, number>();
  const visiting = new Set<string>();
  const rank = (id: string): number => {
    if (ranks.has(id)) return ranks.get(id)!;
    if (visiting.has(id)) throw new Error(`技能树存在循环前置：${id}`);
    visiting.add(id);
    const depth = 1 + Math.max(0, ...parents.get(id)!.map(rank));
    visiting.delete(id);
    ranks.set(id, depth);
    return depth;
  };
  chapters.forEach((chapter) => rank(chapter.id));
  const positions = new Map<string, { x: number; y: number }>();
  positions.set(ORIGIN_ID, { x: -SKILL_WIDTH / 2, y: 0 });
  const order = new Map(chapters.map((chapter, index) => [chapter.id, index]));
  const parentCenter = (id: string) => {
    const incoming = parents.get(id)!;
    return incoming.length
      ? incoming.reduce((sum, parent) => sum + positions.get(parent)!.x, 0) /
          incoming.length
      : 0;
  };
  for (let depth = 1; depth <= Math.max(0, ...ranks.values()); depth++) {
    const row = chapters.filter((chapter) => ranks.get(chapter.id) === depth);
    // 同层按前置的横向重心排序，避免章节编号强行造成左右交叉。
    row.sort(
      (a, b) =>
        parentCenter(a.id) - parentCenter(b.id) ||
        order.get(a.id)! - order.get(b.id)!,
    );
    row.forEach((chapter, index) => {
      positions.set(chapter.id, {
        x: (index - (row.length - 1) / 2) * 208 - SKILL_WIDTH / 2,
        y: depth * 192,
      });
    });
  }
  return {
    positions,
    ranks,
    roots: chapters
      .filter((chapter) => parents.get(chapter.id)!.length === 0)
      .map((chapter) => chapter.id),
  };
}
