import { commandSchema } from "../command-schema";
import { deepseekGrader } from "../deepseek";
import type { LiveCommand, LiveStreamEvent } from "../../src/live-types";
import type { Grade, Snapshot } from "../assessment";
import { ApiError, SitesLiveService } from "./service";
import { SitesStore } from "./store";
import type {
  BackendErrorCtor,
  DbClient,
  EnvReader,
  SiteContext,
  SiteUser,
} from "./sdk-types";
import specs from "./content-bundle.json" with { type: "json" };

type Deps = {
  db: DbClient;
  requireUser: (ctx: SiteContext) => SiteUser;
  BackendError: BackendErrorCtor;
  env: EnvReader;
  grade?: Grade;
  minIntervalMs?: number;
};
const dbErrorMessages: Record<string, string> = {
  learning_write_conflict: "学习进度已更新，请核对后重试。",
  database_unavailable: "服务暂时不可用，请稍后核对状态。",
  database_not_configured: "站点数据库尚未就绪，请稍后重试。",
  database_credential_rejected: "站点数据库凭据失效，请联系站点管理员。",
  login_required: "请先登录后再继续。",
  invalid_user_context: "登录状态已失效，请刷新页面后重试。",
};
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
    },
  });
async function readBody(request: Request): Promise<unknown> {
  if (!request.headers.get("content-type")?.startsWith("application/json"))
    throw new ApiError(403, "仅接受同源 JSON 请求。");
  const reader = request.body?.getReader();
  if (!reader) throw new ApiError(400, "请求格式不正确。");
  let size = 0;
  const chunks: Uint8Array[] = [];
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.length;
      if (size > 32768) throw new ApiError(413, "请求内容过长。");
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.length;
  }
  try {
    return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
  } catch {
    throw new ApiError(400, "请求格式不正确。");
  }
}
function errorResponse(error: unknown): Response {
  if (error instanceof ApiError)
    return json({ error: error.message }, error.status);
  const code = (error as { code?: string })?.code;
  if (code && dbErrorMessages[code])
    return json(
      { error: dbErrorMessages[code] },
      (error as { status?: number }).status ?? 503,
    );
  return json({ error: "服务暂时不可用，请稍后核对状态。" }, 500);
}
export function application({ db, requireUser, BackendError, env, grade: gradeOverride, minIntervalMs }: Deps) {
  const store = new SitesStore(db, BackendError);
  const configured = () => !!(env.get("DEEPSEEK_API_KEY") ?? "").trim();
  const grade: Grade =
    gradeOverride ??
    ((spec, index, answers, onSummary) =>
      deepseekGrader(
        (env.get("DEEPSEEK_API_KEY") ?? "").trim(),
        "https://api.deepseek.com",
      )(spec, index, answers, onSummary));
  // 服务实例常驻：进程内锁与限频计数跨请求生效；密钥每次调用时读取。
  const service = new SitesLiveService(store, grade, {
    get configured() {
      return configured();
    },
    get model() {
      return env.get("DEEPSEEK_MODEL") || "deepseek-v4-pro";
    },
    specs: specs as unknown as Record<string, Snapshot>,
    minIntervalMs,
  });
  return async (ctx: SiteContext): Promise<Response> => {
    const request = ctx.request;
    const pathname = new URL(request.url).pathname;
    const match = pathname.match(
      /^\/(?:functions\/v1\/)?(?:app|app-d[0-9a-f]{32})(\/.*)?$/,
    );
    if (!match) return json({ error: "接口不存在。" }, 404);
    const path = match[1] || "/";
    if (path === "/api/health" && request.method === "GET")
      return json({ ok: true });
    try {
      const user = requireUser(ctx);
      const owner = user.id;
      if (path === "/api/live/state") {
        if (request.method !== "GET")
          return json({ error: "请求方法不支持。" }, 405);
        return json(await service.view(owner));
      }
      if (path === "/api/live/command") {
        if (request.method !== "POST")
          return json({ error: "请求方法不支持。" }, 405);
        const input = commandSchema.safeParse(await readBody(request));
        if (!input.success) throw new ApiError(400, "操作参数不正确。");
        const command = input.data as LiveCommand;
        if (
          request.headers.get("accept")?.includes("text/event-stream") &&
          (command.type === "answer" || command.type === "resume")
        ) {
          const encoder = new TextEncoder();
          let heartbeat: ReturnType<typeof setInterval> | undefined;
          let closed = false;
          const stream = new ReadableStream<Uint8Array>({
            start(controller) {
              const emit = (event: LiveStreamEvent) => {
                if (!closed)
                  controller.enqueue(
                    encoder.encode(`data: ${JSON.stringify(event)}\n\n`),
                  );
              };
              heartbeat = setInterval(() => {
                if (!closed) {
                  try {
                    controller.enqueue(encoder.encode(": waiting\n\n"));
                  } catch {
                    closed = true;
                  }
                }
              }, 15000);
              void (async () => {
                try {
                  const view = await service.command(owner, command, emit);
                  emit({ type: "result", view });
                } catch (error) {
                  emit({
                    type: "error",
                    error:
                      error instanceof ApiError
                        ? error.message
                        : "连接中断，请核对回答状态",
                  });
                } finally {
                  clearInterval(heartbeat);
                  closed = true;
                  try {
                    controller.close();
                  } catch {
                    // 客户端已断开；评分结果仍已落库，可恢复。
                  }
                }
              })();
            },
            cancel() {
              closed = true;
              clearInterval(heartbeat);
            },
          });
          return new Response(stream, {
            headers: {
              "Content-Type": "text/event-stream; charset=utf-8",
              "Cache-Control": "no-store",
              "X-Accel-Buffering": "no",
            },
          });
        }
        return json(await service.command(owner, command));
      }
      return json({ error: "接口不存在。" }, 404);
    } catch (error) {
      return errorResponse(error);
    }
  };
}
