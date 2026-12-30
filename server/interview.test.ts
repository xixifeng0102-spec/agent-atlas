import { afterEach, describe, expect, it, vi } from "vitest";
import { randomUUID } from "node:crypto";
import { Store } from "./store";
import { LiveService } from "./interview";
import type { Grade } from "./rubric";
import { eligibility } from "../src/demo";
import { liveTurn } from "../src/live-types";

const stores: Store[] = [];
afterEach(() => stores.splice(0).forEach((s) => s.close()));
const correct: Grade = async (spec, index, answer) => ({
  points: spec.questions[index].points.map((p) => ({
    id: p.id,
    status: "met",
    evidence: answer,
  })),
  summary: "回答覆盖了要点。",
});
function setup(grade: Grade = correct, mode: "fresh" | "seeded" = "seeded") {
  const store = new Store(":memory:", mode);
  stores.push(store);
  const service = new LiveService(store, grade, {
    root: process.cwd(),
    model: "deepseek-v4-pro",
    configured: true,
    minIntervalMs: 0,
  });
  return { store, service };
}
async function start(service: LiveService, owner = "one") {
  await service.command(owner, {
    type: "open",
    chapter: "tool-calling",
    id: randomUUID(),
  });
  return service.command(owner, { type: "start", id: randomUUID() });
}
async function answer(service: LiveService, owner = "one") {
  const s = service.view(owner).state.session!;
  return service.command(owner, {
    type: "answer",
    id: randomUUID(),
    session: s.id,
    turn: liveTurn(s),
    answer: "我的回答",
  });
}
describe("live interview", () => {
  it("keeps a no-op resume receipt from retrying a later pending answer", async () => {
    const grade = vi.fn<Grade>().mockRejectedValue(new Error("provider_error"));
    const { service } = setup(grade);
    const first = await start(service);
    const command = {
      type: "resume" as const,
      id: randomUUID(),
      session: first.state.session!.id,
    };
    await service.command("one", command);
    await answer(service);
    await service.command("one", command);
    expect(grade).toHaveBeenCalledTimes(1);
  });
  it.each([
    { miss: 1, outcome: "passed" },
    { miss: 0, outcome: "failed" },
  ])(
    "requires critical themes independently of score ($outcome)",
    async ({ miss, outcome }) => {
      const { service } = setup(async (spec, i, a) => ({
        ...(await correct(spec, i, a)),
        points: spec.questions[i].points.map((p) => ({
          id: p.id,
          status: i === miss ? "unmet" : "met",
          evidence: a,
        })),
      }));
      await start(service);
      for (
        let i = 0;
        i < 6 && service.view("one").state.session!.phase !== "completed";
        i++
      )
        await answer(service);
      expect(service.view("one").meta.score).toBe(67);
      expect(service.view("one").state.session!.outcome).toBe(outcome);
    },
  );
  it("deduplicates a failed resume attempt and only a new ID retries the model", async () => {
    const grade = vi.fn<Grade>().mockRejectedValue(new Error("provider_error"));
    const { service } = setup(grade);
    await start(service);
    await answer(service);
    const resume = {
      type: "resume" as const,
      id: randomUUID(),
      session: service.view("one").state.session!.id,
    };
    await service.command("one", resume);
    await service.command("one", resume);
    expect(grade).toHaveBeenCalledTimes(2);
    await service.command("one", { ...resume, id: randomUUID() });
    expect(grade).toHaveBeenCalledTimes(3);
  });
  it("keeps unlock eligibility on the server and never imports browser progress", async () => {
    const { service } = setup();
    await expect(
      service.command("one", {
        type: "open",
        chapter: "agent-loop",
        id: randomUUID(),
      }),
    ).rejects.toThrow();
    const id = randomUUID();
    await service.command("one", { type: "open", chapter: "tool-calling", id });
    await service.command("one", { type: "open", chapter: "tool-calling", id });
    expect(service.view("one").state.balance).toBe(2);
    expect(service.view("two").state.balance).toBe(3);
  });
  it("binds submission IDs to content and rejects stale turns and other owners", async () => {
    const grade = vi.fn(correct);
    const { service } = setup(grade);
    const { state } = await start(service);
    const s = state.session!;
    const cmd = {
      type: "answer" as const,
      id: randomUUID(),
      session: s.id,
      turn: liveTurn(s),
      answer: "我的回答",
    };
    await service.command("one", cmd);
    await service.command("one", cmd);
    expect(grade).toHaveBeenCalledTimes(1);
    await expect(
      service.command("one", { ...cmd, answer: "换答案" }),
    ).rejects.toThrow();
    await expect(
      service.command("one", { ...cmd, id: randomUUID() }),
    ).rejects.toThrow();
    await expect(service.command("two", cmd)).rejects.toThrow();
  });
  it("saves errors without marking answers wrong and resumes the same pending answer", async () => {
    const grade = vi
      .fn(correct)
      .mockRejectedValueOnce(new Error("provider_error"));
    const { service } = setup(grade);
    await start(service);
    const paused = await answer(service);
    expect(paused.state.session!.phase).toBe("paused");
    expect(paused.state.session!.feedback).toEqual([]);
    expect(paused.state.session!.question).toBe(0);
    expect(paused.state.session!.pending!.answer).toBe("我的回答");
    const restored = new LiveService(stores[0], grade, {
      root: process.cwd(),
      model: "deepseek-v4-pro",
      configured: true,
      minIntervalMs: 0,
    });
    await restored.command("one", {
      type: "resume",
      id: randomUUID(),
      session: paused.state.session!.id,
    });
    expect(restored.view("one").state.session!.question).toBe(1);
    expect(
      restored
        .view("one")
        .state.session!.messages.filter((m) => m.role === "user"),
    ).toHaveLength(1);
  });
  it("allows one bounded follow-up, accepts correction, and then advances", async () => {
    const grade: Grade = async (spec, i, a) => ({
      ...(await correct(spec, i, a)),
      points: spec.questions[i].points.map((p) => ({
        id: p.id,
        status: a.includes("补答") ? "met" : "insufficient",
        evidence: a,
      })),
    });
    const { service } = setup(grade);
    await start(service);
    const v = await answer(service);
    const s = v.state.session!;
    expect(s.followups).toBe(1);
    expect(s.question).toBe(0);
    const next = await service.command("one", {
      type: "answer",
      id: randomUUID(),
      session: s.id,
      turn: liveTurn(s),
      answer: "补答",
    });
    expect(next.state.session!.question).toBe(1);
    expect(next.state.session!.feedback[0].status).toBe("met");
  });
  it("finishes evidence-insufficient questions after the limit without inventing mastery", async () => {
    const { service } = setup(async (spec, i, a) => ({
      ...(await correct(spec, i, a)),
      points: spec.questions[i].points.map((p) => ({
        id: p.id,
        status: "insufficient",
        evidence: "",
      })),
    }));
    await start(service);
    for (let i = 0; i < 6; i++) await answer(service);
    const s = service.view("one").state.session!;
    expect(s.phase).toBe("completed");
    expect(s.outcome).toBe("failed");
    expect(s.feedback.every((f) => f.status === "insufficient")).toBe(true);
    expect(
      s.messages.filter((m) => m.role === "assistant" && m.kind !== "feedback"),
    ).toHaveLength(6);
  });
  it("awards once across sessions and practice failures never downgrade progress", async () => {
    let fail = false;
    const grade: Grade = async (spec, i, a) => ({
      ...(await correct(spec, i, a)),
      points: spec.questions[i].points.map((p) => ({
        id: p.id,
        status: fail ? "unmet" : "met",
        evidence: a,
      })),
    });
    const { service } = setup(grade);
    await start(service);
    for (let i = 0; i < 3; i++) await answer(service);
    expect(service.view("one").state.balance).toBe(4);
    expect(service.view("one").state.progress["tool-calling"]).toBe("mastered");
    await service.command("one", { type: "start", id: randomUUID() });
    for (let i = 0; i < 3; i++) await answer(service);
    expect(service.view("one").state.balance).toBe(4);
    fail = true;
    await service.command("one", { type: "start", id: randomUUID() });
    for (let i = 0; i < 6; i++) await answer(service);
    expect(service.view("one").state.session!.outcome).toBe("failed");
    expect(service.view("one").state.progress["tool-calling"]).toBe("mastered");
    expect(service.view("one").state.balance).toBe(4);
  });
  it("serializes duplicate processing and rejects competing submissions", async () => {
    let finish!: (v: Awaited<ReturnType<Grade>>) => void;
    const { service } = setup(
      (...args) =>
        new Promise((resolve) => {
          finish = resolve;
          void correct(...args).then((value) => {
            setTimeout(() => finish(value), 30);
          });
        }),
    );
    const { state } = await start(service);
    const s = state.session!;
    const cmd = {
      type: "answer" as const,
      id: randomUUID(),
      session: s.id,
      turn: liveTurn(s),
      answer: "我的回答",
    };
    const one = service.command("one", cmd);
    await expect(
      service.command("one", { ...cmd, id: randomUUID() }),
    ).rejects.toThrow();
    await Promise.all([one, service.command("one", cmd)]);
    expect(service.view("one").state.session!.question).toBe(1);
    expect(service.view("one").state.session!.submissions).toHaveLength(1);
  });
  it("rejects hallucinated evidence or extra model authority without spending a follow-up", async () => {
    const { service } = setup(async () => ({
      points: [{ id: "request", status: "met", evidence: "not in answer" }],
      summary: "通过",
    }));
    await start(service);
    await answer(service);
    const s = service.view("one").state.session!;
    expect(s.phase).toBe("paused");
    expect(s.followups).toBe(0);
    expect(s.feedback).toEqual([]);
  });
});

describe("chapter-scoped assessment and unlock", () => {
  it("masters all chapters from an empty profile and awards each one once", async ({
    onTestFinished,
  }) => {
    const { service } = setup(correct, "fresh");
    let studyTime = Date.now();
    const clock = vi.spyOn(Date, "now").mockImplementation(() => studyTime);
    onTestFinished(() => {
      clock.mockRestore();
    });
    const state = () => service.view("one").state;
    const command = (type: "open" | "start", chapter: string) =>
      service.command("one", { type, chapter, id: randomUUID() });
    const canOpen = (chapter: string) => eligibility(chapter, state()).canOpen;
    const chapters = [
      "agent-overview",
      "llm-foundations",
      "model-api-structured-output",
      "prompt-design",
      "tool-calling",
      "agent-loop",
      "state-machines-workflows",
      "planning-reflection",
      "session-state",
      "human-collaboration-ux",
      "context-engineering",
      "retrieval-basics",
      "long-term-memory",
      "document-ingestion",
      "rag",
      "mcp-client",
      "security-permissions",
    ];
    const chaptersToRepeat = new Set([
      "state-machines-workflows",
      "planning-reflection",
      "context-engineering",
      "document-ingestion",
      "retrieval-basics",
      "rag",
      "mcp-client",
      "security-permissions",
    ]);

    expect(state().progress).toEqual({});
    expect(state().balance).toBe(3);
    expect(canOpen("retrieval-basics")).toBe(true);
    expect(eligibility("document-ingestion", state())).toMatchObject({
      canOpen: true,
      cost: 0,
    });
    expect(canOpen("state-machines-workflows")).toBe(false);
    expect(canOpen("context-engineering")).toBe(false);
    expect(canOpen("session-state")).toBe(false);
    expect(canOpen("human-collaboration-ux")).toBe(false);
    expect(canOpen("long-term-memory")).toBe(false);
    expect(canOpen("rag")).toBe(false);
    expect(canOpen("multi-agent")).toBe(false);
    expect(canOpen("retrieval-optimization")).toBe(false);
    for (const chapter of chapters) {
      studyTime += 60 * 60 * 1000;
      const access = eligibility(chapter, state());
      expect(access.canOpen).toBe(true);
      const balance = state().balance;
      await command("open", chapter);
      expect(state().balance).toBe(balance - access.cost);
      await command("start", chapter);
      for (let i = 0; i < 3; i++) await answer(service);
      const rewardedBalance = balance - access.cost + 2;
      expect(state().session?.outcome).toBe("mastered");
      expect(state().session?.awarded).toBe(true);
      expect(state().balance).toBe(rewardedBalance);
      if (chaptersToRepeat.has(chapter)) {
        await command("start", chapter);
        for (let i = 0; i < 3; i++) await answer(service);
        expect(state().session?.outcome).toBe("mastered");
        expect(state().session?.awarded).toBe(false);
        expect(state().balance).toBe(rewardedBalance);
      }
      if (chapter === "model-api-structured-output") {
        expect(canOpen("state-machines-workflows")).toBe(true);
        expect(canOpen("context-engineering")).toBe(false);
      }
      if (chapter === "agent-loop")
        expect(canOpen("planning-reflection")).toBe(false);
      if (chapter === "state-machines-workflows") {
        expect(canOpen("planning-reflection")).toBe(true);
        expect(canOpen("session-state")).toBe(true);
        expect(canOpen("human-collaboration-ux")).toBe(false);
      }
      if (chapter === "planning-reflection")
        expect(canOpen("multi-agent")).toBe(false);
      if (chapter === "session-state") {
        expect(canOpen("human-collaboration-ux")).toBe(true);
        expect(canOpen("long-term-memory")).toBe(false);
      }
      if (chapter === "context-engineering") {
        expect(canOpen("long-term-memory")).toBe(false);
        expect(canOpen("multi-agent")).toBe(true);
      }
      if (chapter === "retrieval-basics") {
        expect(canOpen("long-term-memory")).toBe(true);
        expect(canOpen("rag")).toBe(false);
      }
      if (chapter === "document-ingestion") {
        expect(canOpen("rag")).toBe(true);
        expect(canOpen("retrieval-optimization")).toBe(false);
      }
      if (chapter === "mcp-client") {
        expect(eligibility("mcp-server", state()).missing).toEqual([
          "security-permissions",
        ]);
        for (const blocked of [
          "mcp-server",
          "environment-execution",
          "deployment",
        ]) {
          await expect(command("open", blocked)).rejects.toThrow("暂不可开启");
        }
      }
      if (chapter === "security-permissions") {
        expect(canOpen("mcp-server")).toBe(true);
        expect(canOpen("environment-execution")).toBe(true);
        expect(canOpen("deployment")).toBe(true);
      }
    }
    expect(state().balance).toBe(24);
    const prerequisitesForCapstone = [
      ["multi-agent", "when-multi-agent.md"],
      ["retrieval-optimization", "hybrid-and-reranking.md"],
      ["agent-frameworks", "loop-to-framework.md"],
      ["mcp-server", "implement-tools-resources.md"],
      ["reusable-skills", "skill-structure.md"],
      ["multimodal-realtime", "multimodal-io.md"],
      ["environment-execution", "observe-act-verify.md"],
      ["evaluation", "success-definition.md"],
      ["reliable-execution", "async-concurrency-queue.md"],
      ["deployment", "client-server-boundary.md"],
    ];
    const capstone = () => eligibility("capstone-build", state());
    for (const [chapter, file] of prerequisitesForCapstone) {
      studyTime += 60 * 60 * 1000;
      expect(capstone().missing).toContain(chapter);
      expect(eligibility(chapter, state())).toMatchObject({
        canOpen: true,
        canRead: false,
        cost: 1,
      });
      const balance = state().balance;
      await command("open", chapter);
      expect(state().progress[chapter]).toBe("learning");
      expect(state().balance).toBe(balance - 1);
      const path = `content/${chapter}/${file}`;
      await service.command("one", { type: "read", path, id: randomUUID() });
      expect(state().read).toContain(path);
      expect(capstone().missing).toContain(chapter);
      if (chapter === "deployment") {
        expect(capstone().missing).toEqual([chapter]);
        await expect(command("open", "capstone-build")).rejects.toThrow(
          "暂不可开启",
        );
        expect(state().balance).toBe(balance - 1);
      }

      for (const awarded of [true, false]) {
        await command("start", chapter);
        for (let i = 0; i < 3; i++) await answer(service);
        expect(state().session?.outcome).toBe("mastered");
        expect(state().session?.awarded).toBe(awarded);
        expect(state().balance).toBe(balance + 1);
      }
      expect(capstone().missing).not.toContain(chapter);
    }
    expect(capstone()).toMatchObject({ missing: [], canOpen: true, cost: 1 });
    const finalChapters = [
      ["tracing-debugging", "traces.md"],
      ["cost-latency-model-strategy", "cost-accounting.md"],
      ["capstone-build", "task-to-architecture.md"],
      ["capstone-diagnose", "find-gaps.md"],
    ];
    const finalAccess = () => eligibility("capstone-diagnose", state());
    expect(finalAccess().missing).toHaveLength(3);
    for (const [chapter, file] of finalChapters) {
      studyTime += 60 * 60 * 1000;
      const balance = state().balance;
      expect(eligibility(chapter, state())).toMatchObject({
        canOpen: true,
        cost: 1,
      });
      await command("open", chapter);
      expect(state().progress[chapter]).toBe("learning");
      expect(state().balance).toBe(balance - 1);
      const path = `content/${chapter}/${file}`;
      await service.command("one", { type: "read", path, id: randomUUID() });
      expect(state().read).toContain(path);

      if (chapter === "capstone-build") {
        expect(finalAccess().missing).toEqual([chapter]);
        await expect(command("open", "capstone-diagnose")).rejects.toThrow(
          "暂不可开启",
        );
        expect(state().balance).toBe(balance - 1);
      }

      for (const awarded of [true, false]) {
        await command("start", chapter);
        for (let i = 0; i < 3; i++) await answer(service);
        expect(state().session?.awarded).toBe(awarded);
        expect(state().progress[chapter]).toBe("mastered");
        expect(state().balance).toBe(balance + 1);
      }
    }
    expect(state().rewards).toEqual([
      ...chapters,
      ...prerequisitesForCapstone.map(([chapter]) => chapter),
      ...finalChapters.map(([chapter]) => chapter),
    ]);
    expect(Object.values(state().progress)).toEqual(Array(31).fill("mastered"));
    expect(state().balance).toBe(38);
  });

  it.each([
    {
      chapter: "planning-reflection",
      parents: ["agent-loop", "state-machines-workflows"],
    },
    {
      chapter: "rag",
      parents: [
        "context-engineering",
        "document-ingestion",
        "retrieval-basics",
      ],
    },
    {
      chapter: "multi-agent",
      parents: ["planning-reflection", "context-engineering", "session-state"],
    },
    {
      chapter: "retrieval-optimization",
      parents: ["agent-loop", "rag"],
    },
    {
      chapter: "capstone-diagnose",
      parents: [
        "capstone-build",
        "cost-latency-model-strategy",
        "tracing-debugging",
      ],
    },
  ])(
    "requires every prerequisite and enough points for $chapter",
    async ({ chapter, parents }) => {
      const { store, service } = setup(correct, "fresh");
      const access = (owner: string) =>
        eligibility(chapter, service.view(owner).state);
      const open = (owner: string) =>
        service.command(owner, { type: "open", chapter, id: randomUUID() });

      for (const missing of parents) {
        const record = store.get(missing);
        for (const parent of parents) {
          if (parent !== missing) record.state.progress[parent] = "mastered";
        }
        store.save(missing, record);
        expect(access(missing)).toMatchObject({
          missing: [missing],
          canOpen: false,
        });
        await expect(open(missing)).rejects.toThrow("暂不可开启");
        expect(service.view(missing).state.balance).toBe(3);
      }

      const owner = "no-points";
      const record = store.get(owner);
      record.state.balance = 0;
      for (const parent of parents) record.state.progress[parent] = "mastered";
      store.save(owner, record);
      expect(access(owner)).toMatchObject({
        canOpen: false,
        missing: [],
        reasons: ["技能点不足"],
      });
      await expect(open(owner)).rejects.toThrow("暂不可开启");
      expect(service.view(owner).state.balance).toBe(0);
    },
  );

  it.each([
    { chapter: "session-state", parents: ["state-machines-workflows"] },
    {
      chapter: "long-term-memory",
      parents: ["context-engineering", "retrieval-basics", "session-state"],
    },
    {
      chapter: "human-collaboration-ux",
      parents: ["tool-calling", "session-state"],
    },
  ])("checks access and rewards for $chapter", async ({ chapter, parents }) => {
    const { store, service } = setup(correct, "fresh");
    const command = (type: "open" | "start") =>
      service.command("one", { type, chapter, id: randomUUID() });
    const state = () => service.view("one").state;
    await expect(command("open")).rejects.toThrow("暂不可开启");
    await expect(command("start")).rejects.toThrow("请先开启对应章节");

    const record = store.get("one");
    for (const parent of parents) record.state.progress[parent] = "mastered";
    store.save("one", record);
    await command("open");
    expect(state().balance).toBe(2);
    for (const awarded of [true, false]) {
      await command("start");
      for (let i = 0; i < 3; i++) await answer(service);
      expect(state().session?.outcome).toBe("mastered");
      expect(state().session?.awarded).toBe(awarded);
      expect(state().balance).toBe(4);
      expect(state().rewards).toEqual([chapter]);
    }
  });

  it("requires safe handling of repeated writes before granting chapter 06 rewards and access", async () => {
    let handlesDuplicateWrites = false;
    const { service } = setup(async (spec, index, input) => {
      const grade = await correct(spec, index, input);
      if (spec.chapterId === "agent-loop" && !handlesDuplicateWrites) {
        for (const point of grade.points) {
          if (point.id === "replay") point.status = "unmet";
        }
      }
      return grade;
    });
    const command = (type: "open" | "start", chapter: string) =>
      service.command("one", { type, chapter, id: randomUUID() });
    const state = () => service.view("one").state;
    for (const chapter of ["agent-overview", "tool-calling"]) {
      expect(eligibility("agent-loop", state()).canOpen).toBe(false);
      await command("open", chapter);
      await command("start", chapter);
      for (let i = 0; i < 3; i++) await answer(service);
    }
    await command("open", "agent-loop");
    const openingBalance = state().balance;
    await command("start", "agent-loop");
    for (let i = 0; i < 4; i++) await answer(service);
    expect(service.view("one").meta.score).toBe(67);
    expect(state().session?.outcome).toBe("failed");
    expect(state().progress["agent-loop"]).toBe("learning");
    expect(state().balance).toBe(openingBalance);
    expect(eligibility("evaluation", state()).canOpen).toBe(false);

    handlesDuplicateWrites = true;
    for (const awarded of [true, false]) {
      await command("start", "agent-loop");
      for (let i = 0; i < 3; i++) await answer(service);
      expect(state().session?.awarded).toBe(awarded);
      expect(state().progress["agent-loop"]).toBe("mastered");
      expect(state().balance).toBe(openingBalance + 2);
      expect(eligibility("evaluation", state()).canOpen).toBe(true);
      expect(eligibility("planning-reflection", state()).canOpen).toBe(false);
    }
  });
  it.each([
    ["model-api-structured-output", "prompt-design"],
    ["prompt-design", "model-api-structured-output"],
  ])(
    "requires both branches before chapter 05 (%s then %s)",
    async (first, second) => {
      const { service, store } = setup(correct, "fresh");
      for (const [index, chapter] of [
        "llm-foundations",
        first,
        second,
      ].entries()) {
        await service.command("one", {
          type: "open",
          chapter,
          id: randomUUID(),
        });
        if (index > 0) {
          expect(service.view("one").state.balance).toBe(3 + index);
          expect(
            eligibility("tool-calling", service.view("one").state).canOpen,
          ).toBe(false);
        }
        await service.command("one", {
          type: "start",
          chapter,
          id: randomUUID(),
        });
        const spec = store.get("one").spec!;
        expect(spec.chapterId).toBe(chapter);
        expect(spec.questions).toHaveLength(3);
        expect(spec.questions.every((q) => q.source.startsWith("# "))).toBe(
          true,
        );
        for (let i = 0; i < 3; i++) await answer(service);
        const state = service.view("one").state;
        expect(state.progress[chapter]).toBe("mastered");
        expect(state.balance).toBe(5 + index);
        expect(
          state.session?.feedback.every((f) =>
            f.path.startsWith(`content/${chapter}/`),
          ),
        ).toBe(true);
        expect(eligibility("tool-calling", state).canOpen).toBe(index === 2);
      }
      const state = service.view("one").state;
      expect(state.rewards).toEqual(["llm-foundations", first, second]);
      expect(state.progress["tool-calling"]).toBeUndefined();
      const restored = new LiveService(store, correct, {
        root: process.cwd(),
        model: "deepseek-v4-pro",
        configured: true,
        minIntervalMs: 0,
      });
      expect(restored.view("one").state).toEqual(state);
      await restored.command("one", {
        type: "start",
        chapter: "model-api-structured-output",
        id: randomUUID(),
      });
      for (let i = 0; i < 3; i++) await answer(restored);
      expect(restored.view("one").state.balance).toBe(7);
      expect(restored.view("one").state.session?.awarded).toBe(false);
      expect(restored.view("one").state.rewards).toEqual(state.rewards);
      await restored.command("one", {
        type: "open",
        chapter: "tool-calling",
        id: randomUUID(),
      });
      expect(restored.view("one").state.balance).toBe(6);
      expect(restored.view("one").state.progress["tool-calling"]).toBe(
        "learning",
      );
    },
  );
  it.each([0, 2])(
    "does not pass chapter 04 when critical theme %i fails despite score 67",
    async (miss) => {
      const { service } = setup(
        async (spec, i, a) => ({
          ...(await correct(spec, i, a)),
          points: spec.questions[i].points.map((p) => ({
            id: p.id,
            status:
              spec.chapterId === "model-api-structured-output" && i === miss
                ? "unmet"
                : "met",
            evidence: a,
          })),
        }),
        "fresh",
      );
      for (const chapter of [
        "llm-foundations",
        "prompt-design",
        "model-api-structured-output",
      ]) {
        await service.command("one", {
          type: "open",
          chapter,
          id: randomUUID(),
        });
        await service.command("one", {
          type: "start",
          chapter,
          id: randomUUID(),
        });
        for (
          let i = 0;
          i < 6 && service.view("one").state.session?.phase !== "completed";
          i++
        )
          await answer(service);
      }
      const view = service.view("one");
      expect(view.meta.score).toBe(67);
      expect(view.state.session?.outcome).toBe("failed");
      expect(view.state.progress["model-api-structured-output"]).toBe(
        "learning",
      );
      expect(view.state.balance).toBe(5);
      expect(view.state.rewards).toEqual(["llm-foundations", "prompt-design"]);
      await expect(
        service.command("one", {
          type: "open",
          chapter: "tool-calling",
          id: randomUUID(),
        }),
      ).rejects.toThrow("暂不可开启");
    },
  );
  it("completes chapter 03 after chapter 02 without bypassing chapter 04 or rewarding practice twice", async () => {
    const { service, store } = setup(correct, "fresh");
    for (const chapter of ["llm-foundations", "prompt-design"]) {
      await service.command("one", { type: "open", chapter, id: randomUUID() });
      if (chapter === "prompt-design")
        expect(service.view("one").state.balance).toBe(4);
      await service.command("one", {
        type: "start",
        chapter,
        id: randomUUID(),
      });
      expect(store.get("one").spec?.chapterId).toBe(chapter);
      for (let i = 0; i < 3; i++) await answer(service);
    }
    const state = service.view("one").state;
    expect(state.progress["prompt-design"]).toBe("mastered");
    expect(state.balance).toBe(6);
    expect(state.rewards).toEqual(["llm-foundations", "prompt-design"]);
    expect(state.session?.feedback).toHaveLength(3);
    expect(
      state.session?.feedback.every((f) =>
        f.path.startsWith("content/prompt-design/"),
      ),
    ).toBe(true);
    expect(eligibility("model-api-structured-output", state).canOpen).toBe(
      true,
    );
    expect(eligibility("tool-calling", state).canOpen).toBe(false);
    expect(state.progress["model-api-structured-output"]).toBeUndefined();
    const restored = new LiveService(store, correct, {
      root: process.cwd(),
      model: "deepseek-v4-pro",
      configured: true,
      minIntervalMs: 0,
    });
    expect(restored.view("one").state.session).toEqual(state.session);
    await restored.command("one", {
      type: "start",
      chapter: "prompt-design",
      id: randomUUID(),
    });
    for (let i = 0; i < 3; i++) await answer(restored);
    expect(restored.view("one").state.balance).toBe(6);
    expect(restored.view("one").state.rewards).toEqual(state.rewards);
  });
  it.each(["agent-overview", "llm-foundations"])(
    "assesses %s with its own sources and rewards",
    async (chapter) => {
      const { service, store } = setup(correct, "fresh");
      expect(service.view("one").state.progress).toEqual({});
      await service.command("one", { type: "open", chapter, id: randomUUID() });
      if (chapter === "llm-foundations") {
        await service.command("one", {
          type: "read",
          path: "content/llm-foundations/context-window.md",
          id: randomUUID(),
        });
        expect(
          eligibility("prompt-design", service.view("one").state).canOpen,
        ).toBe(false);
      }
      await service.command("one", {
        type: "start",
        chapter,
        id: randomUUID(),
      });
      expect(store.get("one").spec?.chapterId).toBe(chapter);
      await expect(
        service.command("one", {
          type: "start",
          chapter: "tool-calling",
          id: randomUUID(),
        }),
      ).rejects.toThrow();
      for (let i = 0; i < 3; i++) await answer(service);
      let state = service.view("one").state;
      expect(state.session?.chapterId).toBe(chapter);
      expect(state.progress[chapter]).toBe("mastered");
      expect(state.progress["tool-calling"]).toBeUndefined();
      expect(state.rewards).toEqual([chapter]);
      expect(state.balance).toBe(5);
      expect(
        state.session?.feedback.every((f) =>
          f.path.startsWith(`content/${chapter}/`),
        ),
      ).toBe(true);
      if (chapter === "llm-foundations") {
        expect(eligibility("prompt-design", state).canOpen).toBe(true);
        expect(eligibility("model-api-structured-output", state).canOpen).toBe(
          true,
        );
        expect(eligibility("tool-calling", state).canOpen).toBe(false);
        await service.command("one", {
          type: "open",
          chapter: "prompt-design",
          id: randomUUID(),
        });
        expect(service.view("one").state.balance).toBe(4);
        await expect(
          service.command("one", {
            type: "start",
            chapter: "model-api-structured-output",
            id: randomUUID(),
          }),
        ).rejects.toThrow("请先开启对应章节");
      }
      const balance = service.view("one").state.balance;
      await service.command("one", {
        type: "start",
        chapter,
        id: randomUUID(),
      });
      for (let i = 0; i < 3; i++) await answer(service);
      expect(service.view("one").state.balance).toBe(balance);
    },
  );
  it("does not open descendants after a failed chapter 02 assessment", async () => {
    const { service } = setup(
      async (spec, i, a) => ({
        ...(await correct(spec, i, a)),
        points: spec.questions[i].points.map((p) => ({
          id: p.id,
          status: "unmet",
          evidence: a,
        })),
      }),
      "fresh",
    );
    await service.command("one", {
      type: "open",
      chapter: "llm-foundations",
      id: randomUUID(),
    });
    await service.command("one", {
      type: "start",
      chapter: "llm-foundations",
      id: randomUUID(),
    });
    for (let i = 0; i < 6; i++) await answer(service);
    const state = service.view("one").state;
    expect(state.session?.outcome).toBe("failed");
    expect(state.balance).toBe(3);
    expect(eligibility("prompt-design", state).canOpen).toBe(false);
    await expect(
      service.command("one", {
        type: "open",
        chapter: "prompt-design",
        id: randomUUID(),
      }),
    ).rejects.toThrow();
  });
  it("rejects unknown chapter definitions and does not reward seeded passage twice", async () => {
    const { service } = setup();
    await expect(
      service.command("one", {
        type: "start",
        chapter: "__proto__",
        id: randomUUID(),
      }),
    ).rejects.toThrow("尚无面试配置");
    await service.command("one", {
      type: "start",
      chapter: "llm-foundations",
      id: randomUUID(),
    });
    for (let i = 0; i < 3; i++) await answer(service);
    expect(service.view("one").state.balance).toBe(3);
    expect(service.view("one").state.session?.awarded).toBe(false);
  });
  it("reads legacy chapter-05 sessions without a chapter ID", async () => {
    const { service, store } = setup();
    await start(service);
    const r = store.get("one");
    delete r.state.session!.chapterId;
    store.save("one", r);
    for (let i = 0; i < 3; i++) await answer(service);
    expect(service.view("one").state.progress["tool-calling"]).toBe("mastered");
  });
});

describe("reset current interview", () => {
  it("clears the session and draft assessment without changing progress or charging points", async () => {
    const { service, store } = setup();
    await start(service);
    await answer(service);
    const before = service.view("one");
    const old = before.state.session!;
    const reset = { type: "reset" as const, id: randomUUID(), session: old.id };
    await service.command("one", reset);
    const after = service.view("one");
    expect(after.state).toEqual({ ...before.state, session: undefined });
    expect(after.revision).toBe(before.revision + 1);
    expect(store.get("one").spec).toBeUndefined();
    expect(after.meta.score).toBeUndefined();
    await start(service);
    const next = service.view("one").state.session!;
    expect(next.id).not.toBe(old.id);
    expect(next.question).toBe(0);
    expect(next.answers).toEqual([]);
    await service.command("one", reset);
    expect(service.view("one").state.session?.id).toBe(next.id);
    await expect(
      service.command("one", { ...reset, id: randomUUID() }),
    ).rejects.toThrow("会话已变化");
    await expect(
      service.command("two", { ...reset, id: randomUUID(), session: next.id }),
    ).rejects.toThrow("会话已变化");
    await expect(
      service.command("one", {
        type: "answer",
        id: randomUUID(),
        session: old.id,
        turn: liveTurn(old),
        answer: "旧窗口回答",
      }),
    ).rejects.toThrow("题目或会话已变化");
    expect(service.view("one").state.session?.id).toBe(next.id);
  });
  it("discards a paused answer without retrying the provider and rejects late resume", async () => {
    const grade = vi.fn<Grade>().mockRejectedValue(new Error("provider_error"));
    const { service, store } = setup(grade);
    await start(service);
    await answer(service);
    const old = service.view("one").state.session!;
    expect(old.pending).toBeDefined();
    await service.command("one", {
      type: "reset",
      id: randomUUID(),
      session: old.id,
    });
    expect(service.view("one").error).toBeUndefined();
    expect(store.get("one").spec).toBeUndefined();
    await start(service);
    await expect(
      service.command("one", {
        type: "resume",
        id: randomUUID(),
        session: old.id,
      }),
    ).rejects.toThrow("会话已变化");
    expect(grade).toHaveBeenCalledTimes(1);
    expect(service.view("one").state.session?.pending).toBeUndefined();
  });
  it("blocks reset while grading and permits it after the in-flight answer is saved", async () => {
    let release!: () => void;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    const { service } = setup(async (...args) => {
      await gate;
      return correct(...args);
    });
    await start(service);
    const session = service.view("one").state.session!.id;
    const work = answer(service);
    try {
      await expect(
        service.command("one", { type: "reset", id: randomUUID(), session }),
      ).rejects.toThrow("仍在处理中");
    } finally {
      release();
    }
    await work;
    expect(service.view("one").state.session?.question).toBe(1);
    await service.command("one", { type: "reset", id: randomUUID(), session });
    expect(service.view("one").state.session).toBeUndefined();
  });
  it("keeps earned qualification and reward receipts after resetting a completed interview", async () => {
    const { service } = setup();
    await start(service);
    for (let i = 0; i < 3; i++) await answer(service);
    const before = service.view("one");
    expect(before.state.balance).toBe(4);
    await service.command("one", {
      type: "reset",
      id: randomUUID(),
      session: before.state.session!.id,
    });
    expect(service.view("one").state.progress["tool-calling"]).toBe("mastered");
    expect(service.view("one").meta.score).toBeUndefined();
    await start(service);
    for (let i = 0; i < 3; i++) await answer(service);
    expect(service.view("one").state.balance).toBe(before.state.balance);
    expect(service.view("one").state.rewards).toEqual(before.state.rewards);
    expect(service.view("one").state.session?.awarded).toBe(false);
  });
});
