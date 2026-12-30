import { z } from "zod";
import { createDemo } from "./demo";
import type { DemoState } from "./types";
export const STORAGE_KEY = "agent-atlas:demo:v1";
const session = z
  .object({
    id: z.string(),
    chapterId: z
      .enum(["agent-overview", "llm-foundations", "tool-calling"])
      .optional(),
    scenario: z.enum(["needs-review", "passed", "mastered", "practice"]),
    phase: z.enum(["active", "uncertain", "paused", "completed"]),
    question: z.number().int().min(0).max(2),
    followups: z.number().int().min(0).max(1),
    messages: z.array(
      z.object({
        role: z.enum(["assistant", "user"]),
        text: z.string(),
        id: z.string(),
      }),
    ),
    submissions: z.array(z.string()),
    pending: z.object({ answer: z.string(), id: z.string() }).optional(),
    answers: z.array(z.string()),
    feedback: z.array(
      z.object({
        topic: z.string(),
        status: z.enum(["met", "unmet", "insufficient", "unasked"]),
        summary: z.string(),
        criterion: z.string(),
        path: z.string(),
        anchor: z.string(),
        answer: z.string(),
      }),
    ),
    outcome: z.enum(["failed", "passed", "mastered"]).optional(),
    awarded: z.boolean().optional(),
  })
  .refine((s) =>
    s.phase === "completed"
      ? !!s.outcome && s.feedback.length === 3
      : s.phase === "active"
        ? !s.pending
        : !!s.pending,
  );
const schema = z.object({
  version: z.literal(1),
  mode: z.enum(["seeded", "fresh"]),
  balance: z.number().int().min(0),
  progress: z.record(z.string(), z.enum(["learning", "passed", "mastered"])),
  rewards: z.array(z.string()),
  read: z.array(z.string()),
  session: session.optional(),
});
export function loadDemo(storage: Pick<Storage, "getItem">): {
  state: DemoState;
  warning?: string;
} {
  try {
    const raw = storage.getItem(STORAGE_KEY);
    if (!raw) return { state: createDemo() };
    return { state: schema.parse(JSON.parse(raw)) };
  } catch {
    return {
      state: createDemo(),
      warning: "本地记录无法恢复，已载入初始演示。",
    };
  }
}
export function saveDemo(
  storage: Pick<Storage, "setItem">,
  state: DemoState,
): boolean {
  try {
    storage.setItem(STORAGE_KEY, JSON.stringify(state));
    return true;
  } catch {
    return false;
  }
}
