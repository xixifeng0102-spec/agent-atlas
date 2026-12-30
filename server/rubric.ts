import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { assessmentFor } from "../src/chapter-assessments";
import type { Snapshot } from "./assessment";

export {
  ruleVersion,
  assessmentSchema,
  validateAssessment,
  coverage,
} from "./assessment";
export type { Assessment, Grade, Snapshot } from "./assessment";

export function snapshot(
  root: string,
  model: string,
  chapter = "tool-calling",
): Snapshot {
  const definition = assessmentFor(chapter);
  if (!definition) throw new Error("unsupported_chapter");
  const questions = definition.questions;
  const items = questions.map((q, index) => ({
    ...q,
    critical: index !== 1,
    points: q.points.map(([id, criterion, followup]) => ({
      id,
      criterion,
      followup,
    })),
    source: readFileSync(resolve(root, "content", chapter, q.path), "utf8"),
  }));
  return {
    version: `${chapter}-trial-1`,
    chapterId: chapter,
    model,
    threshold: 67,
    followupLimit: 1,
    questions: items,
    contentHash: createHash("sha256")
      .update(JSON.stringify(items))
      .digest("hex"),
  };
}