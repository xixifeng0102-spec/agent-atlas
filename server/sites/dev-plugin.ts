import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { loadEnv, type Plugin } from "vite";
import { createMemoryDb } from "./memory-db.ts";

class LocalBackendError extends Error {
  constructor(
    public code: string,
    public status: number,
  ) {
    super(code);
  }
}

/** 本地开发运行与云端相同的打包产物，数据库/身份为内存替身。 */
export function sitesFunctionPlugin(): Plugin {
  return {
    name: "atlas-sites-function",
    apply: "serve",
    configureServer(server) {
      const root = server.config.root;
      const env = loadEnv(server.config.mode, root, "DEEPSEEK_");
      const { db } = createMemoryDb();
      const artifact = pathToFileURL(resolve(root, "functions/atlas.mjs")).href;
      let handlePromise: Promise<(ctx: unknown) => Promise<Response>> | undefined;
      const getHandle = () =>
        (handlePromise ??= import(artifact).then((mod) =>
          mod.application({
            db,
            requireUser: (ctx: { user?: { id: string } }) => {
              if (!ctx.user) throw new LocalBackendError("login_required", 401);
              return ctx.user;
            },
            BackendError: LocalBackendError,
            env: { get: (name: string) => env[name] },
          }),
        ));
      server.middlewares.use(async (req, res, next) => {
        if (!req.url?.startsWith("/functions/v1/app")) return next();
        try {
          const handle = await getHandle();
          const url = new URL(
            req.url,
            `http://${req.headers.host ?? "127.0.0.1"}`,
          );
          const chunks: Buffer[] = [];
          if (!["GET", "HEAD"].includes(req.method ?? "GET"))
            for await (const chunk of req) chunks.push(Buffer.from(chunk));
          const request = new Request(url, {
            method: req.method,
            headers: req.headers as Record<string, string>,
            body: chunks.length ? Buffer.concat(chunks) : undefined,
          });
          const response = await handle({ request, user: { id: "local-dev" } });
          res.writeHead(response.status, Object.fromEntries(response.headers));
          if (response.body) {
            const reader = response.body.getReader();
            for (;;) {
              const { done, value } = await reader.read();
              if (done) break;
              res.write(value);
            }
          }
          res.end();
        } catch (error) {
          res.statusCode = 500;
          res.setHeader("Content-Type", "application/json; charset=utf-8");
          res.end(
            JSON.stringify({ error: "本地 Function 运行失败，请查看终端日志。" }),
          );
          server.config.logger.error(String(error));
        }
      });
    },
  };
}