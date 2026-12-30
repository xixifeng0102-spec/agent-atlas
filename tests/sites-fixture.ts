import { expect, type BrowserContext, type Page } from "@playwright/test";
import { application } from "../server/sites/routes";
import { createMemoryDb } from "../server/sites/memory-db";
import { SitesStore } from "../server/sites/store";
import type { Grade } from "../server/assessment";
import type { SiteUser } from "../server/sites/sdk-types";

class TestBackendError extends Error {
  constructor(
    public code: string,
    public status: number,
  ) {
    super(code);
  }
}

export const metGrade: Grade = async (spec, index, answers, onSummary) => {
  onSummary?.("你已经区分了关键概念");
  return {
    summary: "你已经区分了关键概念，回答覆盖本题要点。",
    points: spec.questions[index].points.map((point) => ({
      id: point.id,
      status: "met" as const,
      evidence: answers.slice(0, 12),
    })),
  };
};

// 被丢回执的写命令，字段直接来自请求本身，便于用例断言“断开的到底是哪一次”。
export type DroppedCommand = {
  path: string;
  method: string;
  body: string;
  type: string;
  id: string;
  // answer 命令的 turn 形如 `${session}:${question}:${followups}`。
  question?: number;
  followups?: number;
};

type Fixture = {
  owner?: string;
  database?: ReturnType<typeof createMemoryDb>;
  grade?: Grade;
  // 落库成功但回执没回到浏览器；返回 true 才断开，用例据此把故障限定到具体命令。
  dropReceipt?: (command: DroppedCommand) => boolean;
  // 让 N 个命令先一起到达再放行，制造“读到同一版本”的确定性并发。
  barrier?: number;
};

// 走线上函数同一条 routes.ts 通路，write_version 乐观并发与 409 文案在这里生效。
export async function sitesFixture(
  target: Page | BrowserContext,
  options: Fixture = {},
) {
  const database = options.database ?? createMemoryDb();
  const owner = options.owner ?? "owner-alpha";
  const dropped: DroppedCommand[] = [];
  let pending = 0;
  let releaseGate: () => void = () => {};
  const gate = new Promise<void>((resolve) => {
    releaseGate = resolve;
  });
  let user: SiteUser | null = { id: owner };
  const handle = application({
    db: database.db,
    requireUser: () => {
      if (!user) throw new TestBackendError("login_required", 401);
      return user;
    },
    BackendError: TestBackendError,
    env: {
      get: (name) => (name === "DEEPSEEK_API_KEY" ? "test-key" : undefined),
    },
    grade: options.grade ?? metGrade,
    minIntervalMs: 0,
  });
  await target.route("**/api/live/**", async (route) => {
    const request = route.request();
    const headers: Record<string, string> = {};
    for (const [name, value] of Object.entries(await request.allHeaders()))
      if (["content-type", "accept"].includes(name)) headers[name] = value;
    if (options.barrier && request.method() === "POST") {
      pending++;
      if (pending >= options.barrier) releaseGate();
      else await gate;
    }
    const response = await handle({
      request: new Request(request.url(), {
        method: request.method(),
        headers,
        body: request.method() === "POST" ? request.postData() : undefined,
      }),
      user,
    });
    const body = await response.text();
    if (request.method() === "POST") {
      const payload = request.postData() ?? "{}";
      const command = JSON.parse(payload) as {
        type?: unknown;
        id?: unknown;
        turn?: unknown;
      };
      const parts = typeof command.turn === "string" ? command.turn.split(":") : [];
      const droppedCommand: DroppedCommand = {
        path: new URL(request.url()).pathname,
        method: request.method(),
        body: payload,
        type: String(command.type ?? ""),
        id: String(command.id ?? ""),
        question: parts.length >= 2 ? Number(parts[parts.length - 2]) : undefined,
        followups: parts.length >= 1 ? Number(parts[parts.length - 1]) : undefined,
      };
      if (options.dropReceipt?.(droppedCommand)) {
        dropped.push(droppedCommand);
        await route.abort("connectionreset");
        return;
      }
    }
    await route.fulfill({
      status: response.status,
      headers: Object.fromEntries(response.headers),
      body,
    });
  });
  const store = new SitesStore(database.db, TestBackendError);
  return {
    database,
    store,
    handle,
    owner,
    // 已断开回执的命令，按发生顺序记录，供用例核对故障注入位置。
    dropped,
    // 用完全相同的提交标识与请求体再走一次函数，模拟浏览器重发同一条命令。
    replay: async (command: DroppedCommand) =>
      handle({
        request: new Request(`http://localhost${command.path}`, {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: command.body,
        }),
        user,
      }),
    signIn: (id: string) => {
      user = { id };
    },
    signOut: () => {
      user = null;
    },
  };
}

export { expect };
