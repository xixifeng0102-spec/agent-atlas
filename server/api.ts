import type { IncomingMessage, ServerResponse } from "node:http";
import { randomBytes } from "node:crypto";
import type { LiveStreamEvent } from "../src/live-types";
import { commandSchema } from "./command-schema";
import { ApiError, LiveService } from "./interview";

async function readBody(req: IncomingMessage) {
  let size = 0;
  const chunks: Buffer[] = [];
  for await (const chunk of req) {
    size += chunk.length;
    if (size > 32768) throw new ApiError(413, "请求内容过长。");
    chunks.push(Buffer.from(chunk));
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString("utf8"));
  } catch {
    throw new ApiError(400, "请求格式不正确。");
  }
}
export function createHandler(service: LiveService) {
  return async (
    req: IncomingMessage,
    res: ServerResponse,
    next: () => void,
  ) => {
    if (!req.url?.startsWith("/api/live/")) return next();
    res.setHeader("Cache-Control", "no-store");
    res.setHeader("Content-Type", "application/json; charset=utf-8");
    res.setHeader("X-Content-Type-Options", "nosniff");
    try {
      const host = req.headers.host ?? "";
      if (
        !["127.0.0.1", "::1", "::ffff:127.0.0.1"].includes(
          req.socket.remoteAddress ?? "",
        )
      )
        throw new ApiError(403, "仅支持本机访问。");
      if (!/^(127\.0\.0\.1|localhost|\[::1\])(?::\d+)?$/.test(host))
        throw new ApiError(403, "仅支持本机访问。");
      if (
        req.headers["x-atlas-request"] !== "1" ||
        (req.headers.origin && req.headers.origin !== `http://${host}`)
      )
        throw new ApiError(403, "请求来源不受支持。");
      if (
        req.method === "POST" &&
        (req.headers.origin !== `http://${host}` ||
          !req.headers["content-type"]?.startsWith("application/json"))
      )
        throw new ApiError(403, "仅接受同源 JSON 请求。");
      let owner = req.headers.cookie
        ?.split(";")
        .map((c) => c.trim())
        .find((c) => c.startsWith("atlas_live="))
        ?.slice(11);
      if (
        !owner ||
        !/^[a-f0-9]{64}$/.test(owner) ||
        !service.store.db
          .prepare("SELECT 1 FROM learners WHERE owner=?")
          .get(owner)
      ) {
        owner = randomBytes(32).toString("hex");
        service.store.get(owner);
        res.setHeader(
          "Set-Cookie",
          `atlas_live=${owner}; HttpOnly; SameSite=Strict; Path=/api/live; Max-Age=2592000`,
        );
      }
      if (req.method === "GET" && req.url === "/api/live/state")
        res.end(JSON.stringify(service.view(owner)));
      else if (req.method === "POST" && req.url === "/api/live/command") {
        const input = commandSchema.safeParse(await readBody(req));
        if (!input.success) throw new ApiError(400, "操作参数不正确。");
        if (
          req.headers.accept?.includes("text/event-stream") &&
          ["answer", "resume"].includes(input.data.type)
        ) {
          res.setHeader("Content-Type", "text/event-stream; charset=utf-8");
          res.setHeader("X-Accel-Buffering", "no");
          res.flushHeaders();
          const emit = (event: LiveStreamEvent) => {
            if (!res.destroyed && !res.writableEnded)
              res.write(`data: ${JSON.stringify(event)}\n\n`);
          };
          const heartbeat = setInterval(() => {
            if (!res.destroyed) res.write(": waiting\n\n");
          }, 15000);
          try {
            const view = await service.command(owner, input.data, emit);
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
            res.end();
          }
        } else
          res.end(JSON.stringify(await service.command(owner, input.data)));
      } else throw new ApiError(404, "接口不存在。");
    } catch (error) {
      res.statusCode = error instanceof ApiError ? error.status : 500;
      res.end(
        JSON.stringify({
          error:
            error instanceof ApiError
              ? error.message
              : "服务暂时不可用，请稍后核对状态。",
        }),
      );
    }
  };
}
