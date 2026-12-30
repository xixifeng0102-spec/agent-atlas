import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import { mkdirSync } from "node:fs";
import { resolve } from "node:path";

const require = createRequire(import.meta.url);
const viteRequire = createRequire(require.resolve("vite/package.json"));
const { rolldown } = await import(
  pathToFileURL(viteRequire.resolve("rolldown")).href
);

const cacheDir = resolve("node_modules/.cache/atlas");
mkdirSync(cacheDir, { recursive: true });

const helper = await rolldown({
  input: resolve("tools/sites-content-entry.ts"),
  platform: "node",
});
await helper.write({
  file: resolve(cacheDir, "content-helper.mjs"),
  format: "esm",
});
await import(
  pathToFileURL(resolve(cacheDir, "content-helper.mjs")).href +
    `?v=${Date.now()}`
);

const bundle = await rolldown({
  input: resolve("server/sites/entry.ts"),
  platform: "neutral",
});
await bundle.write({ file: resolve("functions/atlas.mjs"), format: "esm" });
console.log("functions/atlas.mjs built");
