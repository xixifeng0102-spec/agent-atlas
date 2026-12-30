import type { Chapter, DemoState, Relation } from "./types";
import { isPassed } from "./demo";

/** 在前置关系允许的范围内优先按课程顺序学习；不会生成新的解锁条件。 */
export function recommendedLearningOrder(
  chapters: Chapter[],
  edges: Relation[],
) {
  const remaining = [...chapters];
  const included = new Set(chapters.map((chapter) => chapter.id));
  const completed = new Set<string>();
  const result: Chapter[] = [];
  while (remaining.length) {
    const next = remaining.findIndex((chapter) =>
      edges.every(
        (edge) =>
          edge.kind !== "study" ||
          edge.to !== chapter.id ||
          !included.has(edge.from) ||
          completed.has(edge.from),
      ),
    );
    if (next === -1) throw new Error("课程前置存在循环，无法生成推荐顺序");
    const [chapter] = remaining.splice(next, 1);
    completed.add(chapter.id);
    result.push(chapter);
  }
  return result;
}

export type LearningPath = {
  completionKey: string;
  anchor?: string;
  nodeIds: string[];
  pendingIds: string[];
  edges: Relation[];
};

/** 返回短小的真实依赖子图；多前置必须一并纳入，不能伪造单线通路。 */
export function recommendLearningPath(
  chapters: Chapter[],
  edges: Relation[],
  state: DemoState,
  preferred?: string,
  keepBranch = false,
): LearningPath {
  const order = recommendedLearningOrder(chapters, edges);
  const ids = new Set(order.map((c) => c.id));
  const study = edges.filter(
    (e) => e.kind === "study" && ids.has(e.from) && ids.has(e.to),
  );
  const passed = (id: string) => isPassed(state.progress[id]);
  const completionKey = `${state.mode}:${chapters
    .filter((c) => passed(c.id))
    .map((c) => c.id)
    .join(",")}`;
  const parents = (id: string) =>
    study.filter((e) => e.to === id).map((e) => e.from);
  const hasNext = (id: string) =>
    study.some((e) => e.from === id && !passed(e.to));
  const learning = (id?: string) =>
    !!id && ids.has(id) && state.progress[id] === "learning";
  const anchor =
    (learning(preferred) ||
    (keepBranch &&
      preferred &&
      ids.has(preferred) &&
      passed(preferred) &&
      hasNext(preferred))
      ? preferred
      : undefined) ??
    order.find((c) => learning(c.id))?.id ??
    (preferred && ids.has(preferred) && passed(preferred) && hasNext(preferred)
      ? preferred
      : undefined) ??
    [...order].reverse().find((c) => passed(c.id) && hasNext(c.id))?.id ??
    order.find((c) => !passed(c.id) && parents(c.id).length === 0)?.id;
  if (!anchor) return { completionKey, nodeIds: [], pendingIds: [], edges: [] };

  const chosen = new Set<string>([anchor]);
  const pendingCount = (set: Set<string>) =>
    [...set].filter((id) => !passed(id)).length;
  const includePrerequisites = (id: string, set: Set<string>) => {
    if (passed(id) || set.has(id)) return;
    parents(id).forEach((parent) => includePrerequisites(parent, set));
    set.add(id);
  };
  let tip = anchor;
  while (pendingCount(chosen) < 3) {
    const successors = order.filter(
      (c) =>
        !chosen.has(c.id) &&
        !passed(c.id) &&
        study.some((e) => e.from === tip && e.to === c.id),
    );
    const candidates = successors.map((c) => {
      const nodes = new Set(chosen);
      includePrerequisites(c.id, nodes);
      return { tip: c.id, nodes };
    });
    // 先找三章内能走通的分支；只有必要前置无法容纳时才扩展，最多五章。
    const next =
      candidates.find((c) => pendingCount(c.nodes) <= 3) ??
      candidates
        .filter((c) => pendingCount(c.nodes) <= 5)
        .sort((a, b) => pendingCount(a.nodes) - pendingCount(b.nodes))[0];
    if (!next) break;
    next.nodes.forEach((id) => chosen.add(id));
    tip = next.tip;
  }
  return {
    completionKey,
    anchor,
    nodeIds: order.filter((c) => chosen.has(c.id)).map((c) => c.id),
    pendingIds: order
      .filter((c) => chosen.has(c.id) && !passed(c.id))
      .map((c) => c.id),
    edges: study.filter((e) => chosen.has(e.from) && chosen.has(e.to)),
  };
}
