import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import { execFileSync } from "node:child_process";
import { sitesFunctionPlugin } from "./server/sites/dev-plugin.ts";

export default defineConfig({
  plugins: [
    react(),
    sitesFunctionPlugin(),
    {
      name: "atlas-curriculum",
      configureServer(server) {
        server.watcher.add(["outline.md", "content", "docs/bonus-reading.md"]);
        server.watcher.on("change", (path) => {
          if (
            path.endsWith("/outline.md") ||
            path.endsWith("/docs/bonus-reading.md") ||
            path.includes("/content/")
          ) {
            try {
              execFileSync("python3", ["tools/export_web.py"]);
            } catch (error) {
              server.config.logger.error(String(error));
            }
          }
        });
      },
    },
  ],
  server: {
    host: "127.0.0.1",
    fs: {
      deny: [
        ".env",
        ".env.*",
        "*.{crt,pem}",
        "**/.git/**",
        "**/.local/**",
        "**/server/**",
      ],
    },
  },
  test: {
    include: ["src/**/*.test.ts", "server/**/*.test.ts"],
    environment: "node",
  },
});
