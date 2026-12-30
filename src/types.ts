export type Section = { title: string; file: string; scope: string };
export type Chapter = {
  id: string;
  number: string;
  title: string;
  label: string;
  kind: "core" | "bonus";
  goal: string;
  sections: Section[];
  written: number;
  total: number;
};
export type Relation = {
  from: string;
  to: string;
  kind: "study" | "reference" | "bonus";
};
export type Catalog = {
  nodes: Chapter[];
  edges: Relation[];
  documentPaths: string[];
};
export type Progress = "learning" | "passed" | "mastered";
export type Coverage = "met" | "unmet" | "insufficient" | "unasked";
export type Scenario = "needs-review" | "passed" | "mastered" | "practice";
export type Message = {
  role: "assistant" | "user";
  text: string;
  id: string;
  kind?: "feedback";
};
export type Feedback = {
  topic: string;
  status: Coverage;
  summary: string;
  criterion: string;
  path: string;
  anchor: string;
  answer: string;
  missingPoints?: string[];
};
export type Session = {
  id: string;
  chapterId?: string;
  scenario: Scenario;
  phase: "active" | "uncertain" | "paused" | "completed";
  question: number;
  followups: number;
  messages: Message[];
  submissions: string[];
  pending?: { answer: string; id: string };
  answers: string[];
  feedback: Feedback[];
  outcome?: "failed" | "passed" | "mastered";
  awarded?: boolean;
};
export type DemoState = {
  version: 1;
  mode: "seeded" | "fresh";
  balance: number;
  progress: Record<string, Progress>;
  rewards: string[];
  read: string[];
  chapterGaps?: Record<string, string[]>;
  session?: Session;
};
