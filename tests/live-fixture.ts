import { test as base, expect, type Page } from "@playwright/test";
import { Store } from "../server/store";
import { LiveService, ApiError } from "../server/interview";
import type { Grade } from "../server/rubric";
export const correct: Grade = async (spec, i, a, onSummary) => {
  onSummary?.("你已经区分了关键概念");
  onSummary?.("你已经区分了关键概念，回答覆盖本题要点。");
  return {
    points: spec.questions[i].points.map((p) => ({
      id: p.id,
      status: "met",
      evidence: a,
    })),
    summary: "你已经区分了关键概念，回答覆盖本题要点。",
  };
};
export async function fixture(
  page: Page,
  grade: Grade = correct,
  mode: "fresh" | "seeded" = "seeded",
  dropAnswer = false,
) {
  const store = new Store(":memory:", mode);
  const service = new LiveService(store, grade, {
    root: process.cwd(),
    model: "deepseek-v4-pro",
    configured: true,
    minIntervalMs: 0,
  });
  await page.route("**/api/live/**", async (route) => {
    try {
      const events: unknown[] = [];
      const command =
        route.request().method() === "POST"
          ? route.request().postDataJSON()
          : undefined;
      const view = command
        ? await service.command("browser-test", command, (e) => events.push(e))
        : service.view("browser-test");
      if (dropAnswer && command?.type === "answer") {
        dropAnswer = false;
        await route.abort("connectionreset");
        return;
      }
      if (command && ["answer", "resume"].includes(command.type)) {
        events.push({ type: "result", view });
        await route.fulfill({
          contentType: "text/event-stream",
          body: events.map((e) => `data: ${JSON.stringify(e)}\n\n`).join(""),
        });
      } else
        await route.fulfill({
          contentType: "application/json",
          body: JSON.stringify(view),
        });
    } catch (e) {
      await route.fulfill({
        status: e instanceof ApiError ? e.status : 500,
        contentType: "application/json",
        body: JSON.stringify({
          error: e instanceof ApiError ? e.message : "测试服务不可用",
        }),
      });
    }
  });
  return { store, service };
}
export const test = base.extend<{ service: LiveService }>({
  service: [
    async ({ page }, use) => {
      const f = await fixture(page);
      try {
        await use(f.service);
      } finally {
        f.store.close();
      }
    },
    { auto: true },
  ],
});
export { expect };
