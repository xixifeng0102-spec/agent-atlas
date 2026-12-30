import { afterEach, expect, it } from "vitest";
import { createServer, type Server } from "node:http";
import { randomUUID } from "node:crypto";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { Store } from "./store";
import { LiveService } from "./interview";
import { createHandler } from "./api";
import { eventData } from "../src/event-stream";
import type { Grade } from "./rubric";
import { liveTurn } from "../src/live-types";

const servers: Server[] = [];
const stores: Store[] = [];
const dirs: string[] = [];
afterEach(async () => {
  await Promise.all(
    servers.splice(0).map((s) => new Promise<void>((r) => s.close(() => r()))),
  );
  stores.splice(0).forEach((s) => s.close());
  dirs.splice(0).forEach((d) => rmSync(d, { recursive: true }));
});
async function setup(
  grade: Grade = async () => {
    throw new Error("No model expected");
  },
) {
  const store = new Store(":memory:", "seeded");
  stores.push(store);
  const service = new LiveService(store, grade, {
    root: process.cwd(),
    model: "deepseek-v4-pro",
    configured: true,
    minIntervalMs: 0,
  });
  const handler = createHandler(service);
  const server = createServer(
    (req, res) =>
      void handler(req, res, () => {
        res.statusCode = 404;
        res.end();
      }),
  );
  servers.push(server);
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  const base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
  return {
    service,
    base,
    headers: {
      "X-Atlas-Request": "1",
      Origin: base,
      "Content-Type": "application/json",
    },
  };
}
it("rejects cross-origin, missing custom headers and browser-authored progress", async () => {
  const { base, headers } = await setup();
  expect((await fetch(base + "/api/live/state")).status).toBe(403);
  expect(
    (
      await fetch(base + "/api/live/state", {
        headers: { ...headers, Origin: "https://attacker.example" },
      })
    ).status,
  ).toBe(403);
  const response = await fetch(base + "/api/live/command", {
    method: "POST",
    headers,
    body: JSON.stringify({ type: "start", id: randomUUID(), balance: 999 }),
  });
  expect(response.status).toBe(400);
});
it("issues HttpOnly identities and isolates state across browsers", async () => {
  const { base, headers } = await setup();
  const a = await fetch(base + "/api/live/state", { headers });
  const cookie = a.headers.get("set-cookie")!;
  expect(cookie).toContain("HttpOnly");
  expect(cookie).toContain("SameSite=Strict");
  await fetch(base + "/api/live/command", {
    method: "POST",
    headers: { ...headers, Cookie: cookie.split(";")[0] },
    body: JSON.stringify({
      type: "open",
      chapter: "tool-calling",
      id: randomUUID(),
    }),
  });
  const one = await (
    await fetch(base + "/api/live/state", {
      headers: { ...headers, Cookie: cookie.split(";")[0] },
    })
  ).json();
  const two = await (await fetch(base + "/api/live/state", { headers })).json();
  expect(one.state.balance).toBe(2);
  expect(two.state.balance).toBe(3);
  expect(one.identity).not.toBe(two.identity);
  expect(JSON.stringify(one)).not.toMatch(/api_key|Bearer|source|contentHash/);
});
it("persists completed grades and reward receipts after database reopen", async () => {
  const dir = mkdtempSync(join(tmpdir(), "atlas-test-"));
  dirs.push(dir);
  const path = join(dir, "test.sqlite");
  const store = new Store(path, "seeded");
  const service = new LiveService(
    store,
    async (spec, index, answer) => ({
      points: spec.questions[index].points.map((p) => ({
        id: p.id,
        status: "met",
        evidence: answer,
      })),
      summary: "达标",
    }),
    {
      root: process.cwd(),
      model: "deepseek-v4-pro",
      configured: true,
      minIntervalMs: 0,
    },
  );
  await service.command("one", {
    type: "open",
    chapter: "tool-calling",
    id: randomUUID(),
  });
  await service.command("one", { type: "start", id: randomUUID() });
  for (let i = 0; i < 3; i++) {
    const s = service.view("one").state.session!;
    await service.command("one", {
      type: "answer",
      id: randomUUID(),
      session: s.id,
      turn: liveTurn(s),
      answer: "答案",
    });
  }
  const result = service.view("one");
  store.close();
  const reopened = new Store(path, "seeded");
  stores.push(reopened);
  expect(reopened.get("one").state).toEqual(result.state);
  expect(reopened.reward("one", "tool-calling")).toBe(false);
  expect(
    reopened.db
      .prepare(
        "SELECT COUNT(*) AS n FROM commands WHERE status='done' AND result IS NOT NULL",
      )
      .get(),
  ).toEqual({ n: 3 });
});

it("delivers HTTP SSE feedback before completion, commits once and replays only the result", async () => {
  let release!: () => void;
  let calls = 0;
  const gate = new Promise<void>((r) => {
    release = r;
  });
  const { base, headers } = await setup(async (spec, i, a, onSummary) => {
    calls++;
    onSummary?.("你已经分清请求与执行");
    await gate;
    return {
      summary: "你已经分清请求与执行",
      points: spec.questions[i].points.map((p) => ({
        id: p.id,
        status: "met",
        evidence: a,
      })),
    };
  });
  const initial = await fetch(base + "/api/live/state", { headers });
  const auth = {
    ...headers,
    Cookie: initial.headers.get("set-cookie")!.split(";")[0],
  };
  const post = (command: unknown, stream = false) =>
    fetch(base + "/api/live/command", {
      method: "POST",
      headers: { ...auth, ...(stream ? { Accept: "text/event-stream" } : {}) },
      body: JSON.stringify(command),
    });
  await post({ type: "open", chapter: "tool-calling", id: randomUUID() });
  const start = await (await post({ type: "start", id: randomUUID() })).json();
  const s = start.state.session;
  const command = {
    type: "answer",
    id: randomUUID(),
    session: s.id,
    turn: liveTurn(s),
    answer: "模型请求，应用执行并回传",
  };
  const response = await post(command, true);
  expect(response.headers.get("content-type")).toContain("text/event-stream");
  const frames = eventData(response.body!);
  const first = JSON.parse((await frames.next()).value!);
  expect(first.type).toBe("feedback");
  expect(first.text).toBe("你已经分清请求与执行");
  const during = await (
    await fetch(base + "/api/live/state", { headers: auth })
  ).json();
  expect(during.state.session.phase).toBe("paused");
  expect(during.state.session.feedback).toEqual([]);
  release();
  const final = JSON.parse((await frames.next()).value!);
  expect(final.type).toBe("result");
  expect(final.view.state.session.question).toBe(1);
  expect(
    final.view.state.session.messages.filter((m: any) => m.kind === "feedback"),
  ).toHaveLength(1);
  await frames.return(undefined);
  const repeated = await post(command, true);
  const replay = [];
  for await (const data of eventData(repeated.body!))
    replay.push(JSON.parse(data));
  expect(replay.map((e) => e.type)).toEqual(["result"]);
  expect(calls).toBe(1);
});

it("accepts a session-scoped reset over HTTP, preserves progress and rejects forged/stale sessions", async () => {
  const { base, headers } = await setup();
  const initial = await fetch(base + "/api/live/state", { headers });
  const auth = {
    ...headers,
    Cookie: initial.headers.get("set-cookie")!.split(";")[0],
  };
  const post = (body: unknown, requestHeaders = auth) =>
    fetch(base + "/api/live/command", {
      method: "POST",
      headers: requestHeaders,
      body: JSON.stringify(body),
    });
  await post({ type: "open", chapter: "tool-calling", id: randomUUID() });
  const before = await (await post({ type: "start", id: randomUUID() })).json();
  const command = {
    type: "reset",
    id: randomUUID(),
    session: before.state.session.id,
  };
  expect((await post({ ...command, balance: 999 })).status).toBe(400);
  expect((await post(command, { ...headers, Cookie: "" })).status).toBe(409);
  const response = await post(command);
  expect(response.status).toBe(200);
  const after = await response.json();
  expect(after.state.session).toBeUndefined();
  expect(after.state.balance).toBe(before.state.balance);
  expect(after.state.progress).toEqual(before.state.progress);
  expect((await post(command)).status).toBe(200);
  expect((await post({ ...command, id: randomUUID() })).status).toBe(409);
});
