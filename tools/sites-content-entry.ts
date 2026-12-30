import { writeFileSync } from "node:fs";
import { snapshot } from "../server/rubric";
import { chapters } from "../src/catalog";
import { assessmentFor } from "../src/chapter-assessments";

const out: Record<string, unknown> = {};
for (const chapter of chapters) {
  if (!assessmentFor(chapter.id)) continue;
  out[chapter.id] = snapshot(process.cwd(), "model-set-at-runtime", chapter.id);
}
writeFileSync("server/sites/content-bundle.json", JSON.stringify(out));
console.log(`content-bundle: ${Object.keys(out).length} chapters`);