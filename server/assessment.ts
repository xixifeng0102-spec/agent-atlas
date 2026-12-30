import { z } from "zod";

export const ruleVersion = "tool-calling-trial-1";
export type SnapshotQuestion = {
  topic: string;
  text: string;
  followup: string;
  criterion: string;
  path: string;
  anchor: string;
  critical: boolean;
  points: { id: string; criterion: string; followup: string }[];
  source: string;
};
export type Snapshot = {
  version: string;
  chapterId: string;
  model: string;
  threshold: number;
  followupLimit: number;
  questions: SnapshotQuestion[];
  contentHash: string;
};
export const assessmentSchema = z
  .object({
    points: z
      .array(
        z
          .object({
            id: z.string(),
            status: z.enum(["met", "unmet", "insufficient"]),
            evidence: z.string().max(1500),
          })
          .strict(),
      )
      .min(1)
      .max(10),
    summary: z.string().min(1).max(500),
  })
  .strict();
export type Assessment = z.infer<typeof assessmentSchema>;
export type Grade = (
  spec: Snapshot,
  index: number,
  answers: string,
  onSummary?: (text: string) => void,
) => Promise<Assessment>;
export function validateAssessment(
  raw: unknown,
  spec: Snapshot,
  index: number,
  answers: string,
) {
  const assessment = assessmentSchema.parse(raw);
  const expected = spec.questions[index].points.map((p) => p.id).sort();
  const actual = assessment.points.map((p) => p.id).sort();
  if (JSON.stringify(expected) !== JSON.stringify(actual))
    throw new Error("invalid_points");
  for (const p of assessment.points) {
    if (
      p.status !== "insufficient" &&
      (!p.evidence.trim() || !answers.includes(p.evidence))
    )
      throw new Error("invalid_evidence");
  }
  return assessment;
}
export function coverage(a: Assessment) {
  return a.points.some((p) => p.status === "unmet")
    ? ("unmet" as const)
    : a.points.some((p) => p.status === "insufficient")
      ? ("insufficient" as const)
      : ("met" as const);
}