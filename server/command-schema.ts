import { z } from "zod";
import { MAX_ANSWER_LENGTH } from "../src/live-types";

const id = z.string().uuid();
export const commandSchema = z.discriminatedUnion("type", [
  z
    .object({ type: z.literal("open"), chapter: z.string().max(100), id })
    .strict(),
  z.object({ type: z.literal("read"), path: z.string().max(200), id }).strict(),
  z
    .object({
      type: z.literal("start"),
      id,
      chapter: z.string().max(100).optional(),
    })
    .strict(),
  z
    .object({
      type: z.literal("answer"),
      id,
      session: id,
      turn: z.string().max(100),
      answer: z.string().trim().min(1).max(MAX_ANSWER_LENGTH),
    })
    .strict(),
  z.object({ type: z.literal("resume"), id, session: id }).strict(),
  z.object({ type: z.literal("reset"), id, session: id }).strict(),
]);
