import { mkdirSync, chmodSync } from "node:fs";
import { resolve } from "node:path";
import { loadEnv, type Plugin } from "vite";
import { Store } from "./store";
import { LiveService } from "./interview";
import { deepseekGrader } from "./deepseek";
import { createHandler } from "./api";

export function liveInterviewPlugin(): Plugin {
  return {
    name: "atlas-live-interview",
    apply: "serve",
    configureServer(server) {
      const root = server.config.root;
      const env = loadEnv(server.config.mode, root, "DEEPSEEK_");
      const dir = resolve(root, ".local");
      mkdirSync(dir, { recursive: true, mode: 0o700 });
      chmodSync(dir, 0o700);
      const store = new Store(resolve(dir, "interviews.sqlite"));
      const service = new LiveService(
        store,
        deepseekGrader(
          env.DEEPSEEK_API_KEY ?? "",
          env.DEEPSEEK_BASE_URL ?? "https://api.deepseek.com",
        ),
        {
          root,
          model: env.DEEPSEEK_MODEL ?? "deepseek-v4-pro",
          configured: !!env.DEEPSEEK_API_KEY?.trim(),
        },
      );
      server.middlewares.use(createHandler(service));
      server.httpServer?.once("close", () => store.close());
    },
  };
}
