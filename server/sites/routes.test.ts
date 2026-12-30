import { describe, expect, it, vi } from "vitest";
import { randomUUID } from "node:crypto";
import { application } from "./routes";
import { createMemoryDb } from "./memory-db";
import { SitesStore } from "./store";
import type { Grade } from "../assessment";
import type { LiveView } from "../../src/live-types";
import { createDemo } from "../../src/demo";
import { eventData } from "../../src/event-stream";

class TestBackendError extends Error {
  constructor(
    public code: string,
    public status: number,
  ) {
    super(code);
  }
}
const metGrade: Grade = async (spec, index, answers, onSummary) => {
  onSummary?.("理解到位。");
  return {
    summary: "理解到位。",
    points: spec.questions[index].points.map((p) => ({
      id: p.id,
      status: "met" as const,
      evidence: answers.slice(0, 12),
    })),
  };
};
function setup(
  grade: Grade = metGrade,
  key = "test-key",
  database = createMemoryDb(),
) {
  const { db, tables } = database;
  const handle = application({
    db,
    requireUser: (ctx) => {
      if (!ctx.user) throw new TestBackendError("login_required", 401);
      return ctx.user;
    },
    BackendError: TestBackendError,
    env: { get: (name) => (name === "DEEPSEEK_API_KEY" ? key : undefined) },
    grade,
    minIntervalMs: 0,
  });
  const call = async (
    path: string,
    init?: { method?: string; body?: unknown; accept?: string },
  ) => {
    const response = await handle({
      request: new Request(`http://local/functions/v1/app${path}`, {
        method: init?.method ?? (init?.body ? "POST" : "GET"),
        headers: {
          ...(init?.body ? { "Content-Type": "application/json" } : {}),
          ...(init?.accept ? { Accept: init.accept } : {}),
        },
        body: init?.body ? JSON.stringify(init.body) : undefined,
      }),
      user: { id: "owner-a" },
    });
    return response;
  };
  const view = async () =>
    (await call("/api/live/state")).json() as Promise<LiveView>;
  const command = async (body: unknown, accept?: string) => {
    const response = await call("/api/live/command", { body, accept });
    return response;
  };
  return { handle, db, tables, call, view, command };
}
const answerCommand = (view: LiveView, text: string) => ({
  type: "answer",
  id: randomUUID(),
  session: view.state.session!.id,
  turn: `${view.state.session!.id}:${view.state.session!.question}:${view.state.session!.followups}`,
  answer: text,
});
async function openAndStart(
  s: ReturnType<typeof setup>,
  chapter = "agent-overview",
) {
  await s.command({ type: "open", chapter, id: randomUUID() });
  await s.command({
    type: "read",
    path: `content/${chapter}/README.md`,
    id: randomUUID(),
  });
  const started = await (
    await s.command({ type: "start", chapter, id: randomUUID() })
  ).json();
  return started as LiveView;
}
describe("sites live routes", () => {
  it("游客不能读取进度或提交学习操作", async () => {
    const { handle, tables } = setup();
    const origin = "http://local/functions/v1/app/api/live";
    const state = await handle({ request: new Request(`${origin}/state`) });
    const command = await handle({
      request: new Request(`${origin}/command`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          type: "open",
          chapter: "llm-foundations",
          id: randomUUID(),
        }),
      }),
    });
    expect(state.status).toBe(401);
    expect(command.status).toBe(401);
    expect(tables.learners).toHaveLength(0);
  });
  it("GET state 只读，不创建记录", async () => {
    const s = setup();
    const v = await s.view();
    expect(v.state.balance).toBe(3);
    expect(v.configured).toBe(true);
    expect(s.tables.learners.length).toBe(0);
  });
  it("开启章节、阅读、开始面试并持久化", async () => {
    const s = setup();
    const v = await openAndStart(s);
    expect(v.state.progress["agent-overview"]).toBe("learning");
    expect(v.state.read).toContain("content/agent-overview/README.md");
    expect(v.state.session?.phase).toBe("active");
    expect(s.tables.learners.length).toBe(1);
  });
  it("完成全部回答后发放技能点，刷新（新实例）可恢复", async () => {
    const s = setup();
    let v = await openAndStart(s);
    for (let i = 0; i < 3; i++) {
      const r = await s.command(answerCommand(v, `第${i}题的完整回答内容。`));
      expect(r.status).toBe(200);
      v = (await r.json()) as LiveView;
    }
    expect(v.state.session?.phase).toBe("completed");
    expect(v.state.session?.outcome).toBe("mastered");
    expect(v.state.balance).toBe(5);
    expect(v.state.rewards).toContain("agent-overview");
    expect(v.meta.score).toBe(100);

    const fresh = application({
      db: s.db,
      requireUser: () => ({ id: "owner-a" }),
      BackendError: TestBackendError,
      env: { get: () => "test-key" },
      grade: metGrade,
    });
    const restored = (await (
      await fresh({
        request: new Request("http://local/functions/v1/app/api/live/state"),
        user: { id: "owner-a" },
      })
    ).json()) as LiveView;
    expect(restored.revision).toBe(v.revision);
    expect(restored.state.progress["agent-overview"]).toBe("mastered");
    expect(restored.state.session?.outcome).toBe("mastered");
    expect(restored.state.balance).toBe(5);
  });
  it("同一回答命令重发不重复计分或奖励", async () => {
    const s = setup();
    let v = await openAndStart(s);
    const cmd = answerCommand(v, "唯一且稳定的回答文本。");
    const first = (await (await s.command(cmd)).json()) as LiveView;
    const again = (await (await s.command(cmd)).json()) as LiveView;
    expect(again.revision).toBe(first.revision);
    expect(again.state.session?.question).toBe(first.state.session?.question);
    expect(s.tables.rewards.length).toBe(0);
  });
  it("多个函数实例不能覆盖同时开启的章节和扣点", async () => {
    const database = createMemoryDb();
    const a = setup(metGrade, "test-key", database);
    const b = setup(metGrade, "test-key", database);
    const store = new SitesStore(database.db, TestBackendError);
    const record = await store.get("owner-a");
    record.state.progress["llm-foundations"] = "mastered";
    await store.save("owner-a", record);

    const chapters = ["prompt-design", "model-api-structured-output"];
    const commands = chapters.map((chapter) => ({
      type: "open",
      chapter,
      id: randomUUID(),
    }));
    const responses = await Promise.all([
      a.command(commands[0]),
      b.command(commands[1]),
    ]);
    expect(responses.map((r) => r.status).sort()).toEqual([200, 409]);
    expect((await a.view()).state.balance).toBe(2);
    const rejected = responses.findIndex((r) => r.status === 409);
    expect((await b.command(commands[rejected])).status).toBe(200);
    const state = (await b.view()).state;
    expect(chapters.map((chapter) => state.progress[chapter])).toEqual([
      "learning",
      "learning",
    ]);
    expect(state.balance).toBe(1);
  });
  it("完成时进度写入失败，恢复后首次奖励仍能完整到账", async () => {
    const a = setup();
    let view = await openAndStart(a);
    for (let index = 0; index < 2; index++) {
      view = (await (
        await a.command(answerCommand(view, `第 ${index} 题回答`))
      ).json()) as LiveView;
    }
    const storeSave = SitesStore.prototype.save;
    let failed = false;
    const write = vi
      .spyOn(SitesStore.prototype, "save")
      .mockImplementation(async function (this: SitesStore, owner, record) {
        if (!failed && record.state.session?.phase === "completed") {
          failed = true;
          throw new TestBackendError("database_unavailable", 503);
        }
        return storeSave.call(this, owner, record);
      });
    try {
      await a.command(answerCommand(view, "最后一题回答"));
      expect(failed).toBe(true);
      expect((await a.view()).state.balance).toBe(3);
      const next = await a.command({
        type: "resume",
        id: randomUUID(),
        session: view.state.session!.id,
      });
      expect(next.status).toBe(200);
      const result = (await next.json()) as LiveView;
      expect(result.state.balance).toBe(5);
      expect(result.state.rewards).toEqual(["agent-overview"]);
      expect(result.state.progress["agent-overview"]).toBe("mastered");
    } finally {
      write.mockRestore();
    }
  });
  it("旧进度行从数据库默认版本起步，保留已入账奖励和技能点", async () => {
    const s = setup();
    const state = createDemo("fresh");
    state.balance = 5;
    state.progress["agent-overview"] = "mastered";
    state.rewards = ["agent-overview"];
    await s.db
      .from("learners")
      .insert({
        owner_id: "owner-a",
        data: JSON.stringify({ state, revision: 9 }),
        write_version: 0,
      })
      .select("owner_id");

    expect((await s.view()).state).toEqual(state);
    let view = await openAndStart(s);
    for (let question = 0; question < 3; question++)
      view = (await (
        await s.command(answerCommand(view, `练习 ${question}`))
      ).json()) as LiveView;
    expect(view.state.session?.outcome).toBe("mastered");
    expect(view.state.session?.awarded).toBe(false);
    expect(view.state.balance).toBe(5);
    expect(view.state.rewards).toEqual(["agent-overview"]);
    expect(s.tables.learners[0].write_version).toBeGreaterThan(0);
  });
  it("0002 之前的旧行首次提交不再永久 409，冲突方重读后可以继续", async () => {
    const database = createMemoryDb();
    const stamp = "2026-11-20T06:30:38.468+00:00";
    const state = createDemo("fresh");
    state.balance = 5;
    state.rewards = ["llm-foundations"];
    state.progress["llm-foundations"] = "mastered";
    await database.db
      .from("learners")
      .insert({
        owner_id: "owner-a",
        data: JSON.stringify({ state, revision: 4 }),
        write_version: null,
        updated_at: stamp,
      })
      .select("owner_id");

    const a = setup(metGrade, "test-key", database);
    const b = setup(metGrade, "test-key", database);
    const chapters = ["prompt-design", "model-api-structured-output"];
    const commands = chapters.map((chapter) => ({
      type: "open",
      chapter,
      id: randomUUID(),
    }));
    const responses = await Promise.all([
      a.command(commands[0]),
      b.command(commands[1]),
    ]);
    expect(responses.map((r) => r.status).sort()).toEqual([200, 409]);
    const row = database.tables.learners[0];
    expect(database.tables.learners).toHaveLength(1);
    expect(row.write_version).toBe(1);
    expect(Date.parse(row.updated_at as string)).toBeGreaterThan(
      Date.parse(stamp),
    );
    expect((await a.view()).state.rewards).toEqual(["llm-foundations"]);

    const rejected = responses.findIndex((r) => r.status === 409);
    expect((await (rejected ? b : a).command(commands[rejected])).status).toBe(
      200,
    );
    const stateAfter = (await a.view()).state;
    expect(chapters.map((chapter) => stateAfter.progress[chapter])).toEqual([
      "learning",
      "learning",
    ]);
    expect(stateAfter.balance).toBe(3);
    expect(stateAfter.rewards).toEqual(["llm-foundations"]);
    expect(database.tables.learners[0].write_version).toBe(2);
  });
  it("面试结果已保存但回执写入失败时，重放同一回答不重新评分或发奖", async () => {
    const grade = vi.fn(metGrade);
    const s = setup(grade);
    let view = await openAndStart(s);
    for (let question = 0; question < 2; question++)
      view = (await (
        await s.command(answerCommand(view, `回答 ${question}`))
      ).json()) as LiveView;

    const final = answerCommand(view, "最后一题回答");
    const putCommand = SitesStore.prototype.putCommand;
    const receipt = vi
      .spyOn(SitesStore.prototype, "putCommand")
      .mockImplementation(function (
        this: SitesStore,
        owner,
        id,
        payload,
        status,
        assessment,
      ) {
        if (id === final.id && status === "done")
          throw new Error("receipt unavailable");
        return putCommand.call(this, owner, id, payload, status, assessment);
      });
    try {
      const submitted = await s.command(final);
      expect(submitted.status).toBe(200);
      const result = (await submitted.json()) as LiveView;
      expect(result.state.session?.phase).toBe("completed");
      const replay = (await (await s.command(final)).json()) as LiveView;
      expect(replay.state.balance).toBe(5);
      expect(replay.state.rewards).toEqual(["agent-overview"]);
      expect(grade).toHaveBeenCalledTimes(3);
    } finally {
      receipt.mockRestore();
    }
  });
  it("一个实例恢复评分时，另一实例不能再次评分同一已保存回答", async () => {
    const database = createMemoryDb();
    const initial = setup(
      async () => {
        throw new Error("provider_error");
      },
      "test-key",
      database,
    );
    const v = await openAndStart(initial);
    await initial.command(answerCommand(v, "需要继续评分的回答"));

    let signalStarted!: () => void;
    const started = new Promise<void>((resolve) => {
      signalStarted = resolve;
    });
    let release!: () => void;
    const hold = new Promise<void>((resolve) => {
      release = resolve;
    });
    const a = setup(
      async (spec, index, answers) => {
        signalStarted();
        await hold;
        return metGrade(spec, index, answers);
      },
      "test-key",
      database,
    );
    const otherGrade = vi.fn(metGrade);
    const b = setup(otherGrade, "test-key", database);
    const resume = () => ({
      type: "resume",
      session: v.state.session!.id,
      id: randomUUID(),
    });
    const first = a.command(resume());
    try {
      await started;
      expect((await b.view()).processing).toBe(true);
      expect((await b.command(resume())).status).toBe(409);
      expect(otherGrade).not.toHaveBeenCalled();
    } finally {
      release();
      await first;
    }
    expect((await b.view()).state.session?.question).toBe(1);
  });
  it("面试接受 3000 字新回答，超限回答不保存也不评分", async () => {
    const graded: string[] = [];
    const s = setup((spec, index, answers) => {
      graded.push(answers);
      return metGrade(spec, index, answers);
    });
    const v = await openAndStart(s);
    const text = "答".repeat(3000);
    const rejected = await s.command(answerCommand(v, text + "答"));
    expect(rejected.status).toBe(400);
    expect((await s.view()).revision).toBe(v.revision);
    expect(graded).toEqual([]);

    const accepted = await s.command(answerCommand(v, text));
    expect(accepted.status).toBe(200);
    expect(graded).toEqual([text]);
  });
  it("旧版本已保存的超长待评分回答可以恢复", async () => {
    const s = setup();
    const v = await openAndStart(s);
    const text = "答".repeat(3500);
    const cmd = answerCommand(v, text);
    const store = new SitesStore(s.db, TestBackendError);
    const record = await store.get("owner-a");
    record.state.session!.phase = "paused";
    record.state.session!.pending = { id: cmd.id, answer: text };
    await store.save("owner-a", record);
    await store.putCommand(
      "owner-a",
      cmd.id,
      JSON.stringify(cmd),
      "processing",
    );

    const response = await s.command({
      type: "resume",
      id: randomUUID(),
      session: v.state.session!.id,
    });
    expect(response.status).toBe(200);
    const resumed = (await response.json()) as LiveView;
    expect(resumed.state.session?.answers[0]).toBe(text);
    expect(resumed.state.session?.pending).toBeUndefined();
  });
  it.each([
    ["validation", ["response-validation"]],
    ["retry", undefined],
  ] as const)(
    "第 04 章的 %s 缺口只提示对应概念",
    async (missedPoint, expected) => {
      const chapter = "model-api-structured-output";
      const s = setup(async (spec, question, answers) => {
        const grade = await metGrade(spec, question, answers);
        if (question === 1)
          grade.points = grade.points.map((point) =>
            point.id === missedPoint
              ? { ...point, status: "insufficient", evidence: "" }
              : point,
          );
        return grade;
      });
      const store = new SitesStore(s.db, TestBackendError);
      const record = await store.get("owner-a");
      record.state.progress["llm-foundations"] = "mastered";
      await store.save("owner-a", record);

      let view = await openAndStart(s, chapter);
      for (let index = 0; index < 4; index++)
        view = (await (
          await s.command(answerCommand(view, `回答 ${index}`))
        ).json()) as LiveView;
      expect(view.state.session?.outcome).toBe("passed");
      expect(view.state.chapterGaps?.[chapter]).toEqual(expected);
    },
  );
  it("通过但待补齐的概念留在章节记录里，复测掌握后取消提示", async () => {
    let missesCallId = true;
    const s = setup(async (spec, question, answers) => {
      const grade = await metGrade(spec, question, answers);
      if (missesCallId && question === 1)
        grade.points = grade.points.map((point) => ({
          ...point,
          status: "insufficient",
          evidence: "",
        }));
      return grade;
    });
    const store = new SitesStore(s.db, TestBackendError);
    const record = await store.get("owner-a");
    record.state.progress["prompt-design"] = "mastered";
    record.state.progress["model-api-structured-output"] = "mastered";
    await store.save("owner-a", record);

    let view = await openAndStart(s, "tool-calling");
    for (let index = 0; index < 4; index++)
      view = (await (
        await s.command(answerCommand(view, `首考答案 ${index}`))
      ).json()) as LiveView;
    expect(view.state.session?.outcome).toBe("passed");
    expect(view.state).toMatchObject({
      chapterGaps: { "tool-calling": ["call-id"] },
    });

    missesCallId = false;
    view = await openAndStart(s, "tool-calling");
    expect(view.state).toMatchObject({
      chapterGaps: { "tool-calling": ["call-id"] },
    });
    for (let index = 0; index < 3; index++)
      view = (await (
        await s.command(answerCommand(view, `复测答案 ${index}`))
      ).json()) as LiveView;
    expect(view.state.session?.outcome).toBe("mastered");
    expect(
      (await s.view()).state.chapterGaps?.["tool-calling"],
    ).toBeUndefined();
  });
  it("评分失败保存回答，resume 恢复成功", async () => {
    let fail = true;
    const s = setup(async (spec, index, answers, onSummary) => {
      if (fail) throw new Error("provider_error");
      return metGrade(spec, index, answers, onSummary);
    });
    let v = await openAndStart(s);
    const cmd = answerCommand(v, "需要恢复的回答文本。");
    const failed = (await (await s.command(cmd)).json()) as LiveView;
    expect(failed.state.session?.phase).toBe("paused");
    expect(failed.state.session?.pending?.answer).toBe("需要恢复的回答文本。");
    expect(failed.error).toBeTruthy();

    fail = false;
    const resumed = (await (
      await s.command({
        type: "resume",
        id: randomUUID(),
        session: v.state.session!.id,
      })
    ).json()) as LiveView;
    expect(resumed.state.session?.pending).toBeUndefined();
    expect(resumed.state.session?.question).toBe(1);
    expect(resumed.error).toBeUndefined();
  });
  it("SSE 返回反馈与结果事件", async () => {
    const s = setup();
    const v = await openAndStart(s);
    const response = await s.command(
      answerCommand(v, "流式回答的完整文本。"),
      "text/event-stream",
    );
    expect(response.headers.get("content-type")).toContain("text/event-stream");
    const events: { type: string }[] = [];
    for await (const data of eventData(response.body!))
      events.push(JSON.parse(data));
    expect(events.some((e) => e.type === "feedback")).toBe(true);
    const result = events.find((e) => e.type === "result") as
      { type: "result"; view: LiveView } | undefined;
    expect(result?.view.state.session?.question).toBe(1);
  });
  it("重置保留奖励账本", async () => {
    const s = setup();
    let v = await openAndStart(s);
    for (let i = 0; i < 3; i++)
      v = (await (
        await s.command(answerCommand(v, `回答${i}的完整文本。`))
      ).json()) as LiveView;
    const reset = (await (
      await s.command({
        type: "reset",
        id: randomUUID(),
        session: v.state.session!.id,
      })
    ).json()) as LiveView;
    expect(reset.state.session).toBeUndefined();
    expect(reset.state.balance).toBe(5);
    expect(reset.state.rewards).toContain("agent-overview");
  });
  it("未配置密钥时 start 返回 503", async () => {
    const s = setup(metGrade, "");
    await s.command({
      type: "open",
      chapter: "agent-overview",
      id: randomUUID(),
    });
    const r = await s.command({
      type: "start",
      chapter: "agent-overview",
      id: randomUUID(),
    });
    expect(r.status).toBe(503);
    expect(((await r.json()) as { error: string }).error).toContain("密钥");
  });
  it("拒绝未知路径、错误方法与非法参数", async () => {
    const s = setup();
    expect((await s.call("/api/nope")).status).toBe(404);
    expect((await s.call("/api/live/state", { method: "POST" })).status).toBe(
      405,
    );
    expect((await s.command({ type: "open", chapter: "x" })).status).toBe(400);
    expect((await s.call("/api/live/command", { method: "GET" })).status).toBe(
      405,
    );
  });
  it("不同登录身份的数据互相隔离", async () => {
    const s = setup();
    await openAndStart(s);
    const other = await s.handle({
      request: new Request("http://local/functions/v1/app/api/live/state"),
      user: { id: "owner-b" },
    });
    const v = (await other.json()) as LiveView;
    expect(v.state.balance).toBe(3);
    expect(v.state.progress["agent-overview"]).toBeUndefined();
  });
});
