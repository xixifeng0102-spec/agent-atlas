import type { DemoState, Scenario, Session } from "./types";
import { bonusReferences, chapterById, prerequisites } from "./catalog";
import { makeFeedback } from "./interview-data";
import { questionsFor, assessmentFor } from "./chapter-assessments";
export const DEMO_CONFIG = {
  initialBalance: 3,
  cost: 1,
  reward: 2,
  followupLimit: 1,
} as const;
export function createDemo(mode: "seeded" | "fresh" = "seeded"): DemoState {
  return {
    version: 1,
    mode,
    balance: DEMO_CONFIG.initialBalance,
    progress:
      mode === "seeded"
        ? {
            "llm-foundations": "mastered",
            "prompt-design": "mastered",
            "model-api-structured-output": "mastered",
          }
        : {},
    rewards:
      mode === "seeded"
        ? ["llm-foundations", "prompt-design", "model-api-structured-output"]
        : [],
    read: [],
  };
}
export const isPassed = (status?: string) =>
  status === "passed" || status === "mastered";
export const canReadBonus = (id: string, state: DemoState) =>
  bonusReferences(id).some((chapterId) => isPassed(state.progress[chapterId]));
export function eligibility(id: string, state: DemoState) {
  const chapter = chapterById(id);
  const parents = prerequisites(id);
  const missing = parents.filter((p) => !isPassed(state.progress[p]));
  const cost = parents.length ? DEMO_CONFIG.cost : 0;
  const published =
    !!chapter && chapter.kind === "core" && chapter.written === chapter.total;
  const core = chapter?.kind === "core";
  const canEnter = core && !!state.progress[id];
  const canRead = published && canEnter;
  const reasons: string[] = [];
  if (core && !canEnter) {
    if (missing.length) reasons.push("尚缺前置");
    if (state.balance < cost) reasons.push("技能点不足");
  }
  return {
    published,
    canEnter,
    canRead,
    canOpen: core && !canEnter && !missing.length && state.balance >= cost,
    reasons,
    missing,
    cost,
  };
}
export function nodeStatus(id: string, state: DemoState) {
  return (
    state.progress[id] || (eligibility(id, state).canOpen ? "ready" : "locked")
  );
}

export type Action =
  | { type: "open"; chapter: string }
  | { type: "start"; scenario: Scenario; id: string; chapter?: string }
  | {
      type: "answer";
      answer: string;
      id: string;
      fault?: "uncertain" | "paused";
    }
  | { type: "resume" }
  | { type: "read"; path: string };
function acceptAnswer(state: DemoState, answer: string, id: string): DemoState {
  const old = state.session!;
  const chapter = old.chapterId ?? "tool-calling";
  const questions = questionsFor(chapter);
  if (old.submissions.includes(id)) return state;
  const s: Session = {
    ...old,
    pending: undefined,
    phase: "active",
    submissions: [...old.submissions, id],
    answers: [...old.answers],
    messages: [...old.messages],
  };
  if (!s.messages.some((m) => m.id === id))
    s.messages.push({ role: "user", text: answer, id });
  s.answers[s.question] =
    s.followups > 0
      ? `${s.answers[s.question]}\n\n追问回答：${answer}`
      : answer;
  if (s.question === 1 && s.followups === 0) {
    s.followups = 1;
    s.messages.push({
      role: "assistant",
      text: questions[1].followup,
      id: `${s.id}-followup`,
    });
  } else if (s.question < questions.length - 1) {
    s.question++;
    s.followups = 0;
    s.messages.push({
      role: "assistant",
      text: questions[s.question].text,
      id: `${s.id}-q${s.question}`,
    });
  } else {
    s.phase = "completed";
    s.feedback = makeFeedback(s.scenario, s.answers, chapter);
    s.outcome =
      s.scenario === "mastered"
        ? "mastered"
        : s.scenario === "passed"
          ? "passed"
          : "failed";
    if (s.outcome !== "failed") {
      const rewarded = state.rewards.includes(chapter);
      s.awarded = !rewarded;
      return {
        ...state,
        session: s,
        balance: state.balance + (rewarded ? 0 : DEMO_CONFIG.reward),
        rewards: rewarded ? state.rewards : [...state.rewards, chapter],
        progress: {
          ...state.progress,
          [chapter]:
            state.progress[chapter] === "mastered" ? "mastered" : s.outcome,
        },
      };
    }
  }
  return { ...state, session: s };
}
export function reduceDemo(state: DemoState, action: Action): DemoState {
  switch (action.type) {
    case "open": {
      const access = eligibility(action.chapter, state);
      return access.canOpen
        ? {
            ...state,
            balance: state.balance - access.cost,
            progress: { ...state.progress, [action.chapter]: "learning" },
          }
        : state;
    }
    case "start": {
      const chapter = action.chapter ?? "tool-calling";
      const questions = questionsFor(chapter);
      if (
        !assessmentFor(chapter) ||
        !eligibility(chapter, state).canRead ||
        (state.session && state.session.phase !== "completed")
      )
        return state;
      if (action.scenario === "practice" && !isPassed(state.progress[chapter]))
        return state;
      return {
        ...state,
        session: {
          id: action.id,
          chapterId: chapter,
          scenario: action.scenario,
          phase: "active",
          question: 0,
          followups: 0,
          messages: [
            {
              role: "assistant",
              text: questions[0].text,
              id: `${action.id}-q0`,
            },
          ],
          submissions: [],
          answers: [],
          feedback: [],
        },
      };
    }
    case "answer": {
      if (
        !state.session ||
        state.session.phase !== "active" ||
        !action.answer.trim() ||
        state.session.submissions.includes(action.id)
      )
        return state;
      const answer = action.answer.trim();
      if (action.fault)
        return {
          ...state,
          session: {
            ...state.session,
            phase: action.fault,
            pending: { answer, id: action.id },
            messages: [
              ...state.session.messages,
              { role: "user", text: answer, id: action.id },
            ],
          },
        };
      return acceptAnswer(state, answer, action.id);
    }
    case "resume": {
      const s = state.session;
      if (!s || !s.pending || (s.phase !== "paused" && s.phase !== "uncertain"))
        return state;
      return acceptAnswer(state, s.pending.answer, s.pending.id);
    }
    case "read":
      return state.read.includes(action.path)
        ? state
        : { ...state, read: [...state.read, action.path] };
  }
}
