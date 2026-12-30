import type { DemoState } from "./types";

export const MAX_ANSWER_LENGTH = 3000;

export type LiveCommand =
  | { type: "open"; chapter: string; id: string }
  | { type: "read"; path: string; id: string }
  | { type: "start"; id: string; chapter?: string }
  | { type: "reset"; id: string; session: string }
  | {
      type: "answer";
      id: string;
      session: string;
      turn: string;
      answer: string;
    }
  | { type: "resume"; id: string; session: string };
export type LiveMeta = {
  model: string;
  version: string;
  score?: number;
  threshold: number;
  critical: string[];
};
export type LiveView = {
  identity: string;
  state: DemoState;
  revision: number;
  processing: boolean;
  configured: boolean;
  meta: LiveMeta;
  error?: string;
};
export const liveTurn = (session: NonNullable<DemoState["session"]>) =>
  `${session.id}:${session.question}:${session.followups}`;

export type LiveStreamEvent =
  | { type: "feedback"; session: string; turn: string; text: string }
  | { type: "result"; view: LiveView }
  | { type: "error"; error: string };
export type StreamingFeedback = Extract<LiveStreamEvent, { type: "feedback" }>;
