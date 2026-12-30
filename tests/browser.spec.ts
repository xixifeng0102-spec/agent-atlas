import type { Page } from "@playwright/test";
import { test, expect } from "./live-fixture";
import { createDemo } from "../src/demo";
import fs from "node:fs";
import type { Catalog } from "../src/types";
const catalog: Catalog = JSON.parse(
  fs.readFileSync("src/generated/catalog.json", "utf8"),
);
const foundationsAsset = /\/llm-foundations(?:-[\w-]+)?\.json$/;

test("bonus guides open after one referenced chapter without spending points", async ({
  page,
  service,
}, info) => {
  const owner = "browser-test";
  const record = service.store.get(owner);
  record.state.progress = {};
  service.store.save(owner, record);
  await page.goto("/#/read/bonus/b7.md");
  await expect(
    page.getByRole("heading", { name: "通过任一关联章" }),
  ).toBeVisible();
  await expect(page.locator("article")).toHaveCount(0);

  const bonuses = catalog.nodes.filter((node) => node.kind === "bonus");
  for (const chapter of bonuses) {
    const reference = catalog.edges.find(
      (edge) => edge.kind === "bonus" && edge.to === chapter.id,
    )!;
    record.state.progress[reference.from] = "passed";
  }
  record.revision++;
  service.store.save(owner, record);
  await page.goto("/#/map?chapter=bonus:B7");
  await page.reload();
  await expect(page.getByRole("button", { name: /^B7 / })).toHaveAttribute(
    "aria-description",
    "可选读",
  );
  if (info.project.name === "mobile")
    await page.getByRole("button", { name: /查看 B7 章/ }).click();
  await page.getByRole("link", { name: "阅读拓展" }).click();
  await expect(page.locator("article h1")).toContainText(
    "B7 · 本地模型部署与推理服务",
  );
  await expect(
    page.locator("article").getByRole("link", { name: "Ollama 官方文档" }),
  ).toBeVisible();
  await expect(page.locator(".balance strong")).toHaveText("3");
  for (const chapter of bonuses.filter((chapter) => chapter.number !== "B7")) {
    await page.goto(`/#/read/bonus/${chapter.number.toLowerCase()}.md`);
    await expect(page.locator("article h1")).toContainText(chapter.number);
  }
  expect(service.view(owner).state.rewards).toEqual(record.state.rewards);
});

test("known prerequisite gaps link to the lesson and do not block chapter opening", async ({
  page,
  service,
}, info) => {
  const owner = "browser-test";
  const record = service.store.get(owner);
  record.state.progress["agent-overview"] = "mastered";
  record.state.progress["tool-calling"] = "passed";
  service.store.save(owner, record);
  const details = async () => {
    await page.goto("/#/map?chapter=agent-loop");
    await page.reload();
    if (info.project.name === "mobile")
      await page.getByRole("button", { name: /查看 06 章/ }).click();
    await expect(
      page.getByRole("button", { name: "开启章节 · 1 点" }),
    ).toBeEnabled();
  };
  await details();
  await expect(page.getByRole("heading", { name: "建议补学" })).toHaveCount(0);

  record.state.chapterGaps = { "tool-calling": ["call-id"] };
  record.revision++;
  service.store.save(owner, record);
  await details();
  await expect(page.getByRole("heading", { name: "建议补学" })).toBeVisible();
  await page.getByRole("link", { name: "调用 ID" }).click();
  await expect(page.locator("article h1")).toContainText("参数验证与结果回传");
  await expect(page.locator('[id="一轮多个调用与结果对应"]')).toBeInViewport();

  if (info.project.name === "desktop") {
    await page
      .locator(".concept-rail")
      .getByRole("button", { name: "响应内容校验" })
      .click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: /^04 · / })
      .click();
    await expect(page.locator('[id="第一组内容检查的三步"]')).toBeInViewport();
  }

  const mastered = service.store.get(owner);
  mastered.state.progress["tool-calling"] = "mastered";
  delete mastered.state.chapterGaps;
  mastered.revision++;
  service.store.save(owner, mastered);
  await details();
  await expect(page.getByRole("heading", { name: "建议补学" })).toHaveCount(0);
});

test("the map defers lesson data and reading reuses the current chapter", async ({
  page,
}) => {
  const loaded: string[] = [];
  page.on("request", (request) => {
    if (request.resourceType() !== "fetch") return;
    const pathname = new URL(request.url()).pathname;
    if (pathname.endsWith(".json")) loaded.push(pathname);
  });
  await page.goto("/#/map?chapter=llm-foundations");
  await expect(page.getByRole("heading", { name: "技能地图" })).toBeVisible();
  expect(loaded).toEqual([]);

  await page.goto("/#/read/llm-foundations/tokens-and-sampling.md");
  await expect(page.locator("article h1")).toContainText("Token、生成与采样");
  expect(loaded).toHaveLength(1);
  expect(loaded[0]).toMatch(foundationsAsset);
  await page.getByRole("link", { name: "下一节" }).click();
  await expect(page.locator("article h1")).toContainText("上下文窗口");
  expect(loaded).toHaveLength(1);
});

test("reading can retry a failed lesson request", async ({ page }) => {
  let first = true;
  await page.route(
    (url) => foundationsAsset.test(url.pathname),
    (route) => {
      if (first && route.request().resourceType() === "fetch") {
        first = false;
        return route.abort("failed");
      }
      return route.continue();
    },
  );
  await page.goto("/#/read/llm-foundations/tokens-and-sampling.md");
  await expect(
    page.getByRole("heading", { name: "教材暂时无法加载" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "重试" }).click();
  await expect(page.locator("article h1")).toContainText("Token、生成与采样");
});

test("a linked example loads its chapter only when downloaded", async ({
  page,
  service,
}) => {
  const record = service.store.get("browser-test");
  record.state.progress.evaluation = "learning";
  record.revision++;
  service.store.save("browser-test", record);
  const exampleAsset = /\/security-permissions(?:-[\w-]+)?\.json$/;
  const chapterRequests: string[] = [];
  page.on("request", (request) => {
    const pathname = new URL(request.url()).pathname;
    if (request.resourceType() === "fetch" && exampleAsset.test(pathname))
      chapterRequests.push(pathname);
  });
  await page.goto("/#/read/evaluation/adversarial-testing.md");
  const exampleLink = page.getByRole("button", { name: "本地权限示例 ↓" });
  await expect(exampleLink).toBeVisible();
  expect(chapterRequests).toHaveLength(0);
  const pending = page.waitForEvent("download", { timeout: 5000 });
  await exampleLink.click();
  const example = await pending;
  expect(chapterRequests).toHaveLength(1);
  expect(example.suggestedFilename()).toBe("policy_demo.py");
  expect(fs.readFileSync((await example.path())!, "utf8")).toBe(
    fs.readFileSync(
      "content/security-permissions/examples/policy_demo.py",
      "utf8",
    ),
  );
});
// 复跑用 ATLAS_EVIDENCE_DIR 指向工件目录，避免覆盖已交付的界面证据。
const evidence = `${process.env.ATLAS_EVIDENCE_DIR ?? "docs/design/evidence"}/AgentAtlas 炭黑界面与流式面试`;
async function openChapter(page: Page) {
  await page.goto("/");
  if ((page.viewportSize()?.width ?? 1440) <= 760)
    await page.getByRole("button", { name: /查看 05 章/ }).click();
  await page
    .getByRole("button", { name: "开启章节 · 1 点", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "05 工具调用", exact: true }),
  ).not.toHaveClass(/unlocking/);
  if ((page.viewportSize()?.width ?? 1440) <= 760)
    await page.getByRole("button", { name: /查看 05 章/ }).click();
  await page.getByRole("button", { name: "继续学习", exact: true }).click();
  await expect(page.locator("article")).toBeVisible();
}
async function capture(page: Page, name: string) {
  fs.mkdirSync(evidence, { recursive: true });
  await expect(page.locator(".skip-link")).not.toBeFocused();
  await page.screenshot({ path: `${evidence}/${name}.png`, fullPage: true });
}
test("map includes all 31 chapters; mastered entries and prerequisite gates agree", async ({
  page,
  service,
}, info) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await expect(page.locator(".skill-node")).toHaveCount(31);

  const viewport = page.locator(".react-flow__viewport");
  await expect(page.locator(".tree-origin")).toBeInViewport();
  const origin = await page.locator(".tree-origin").boundingBox();
  const graph = await page.locator(".graph-area").boundingBox();
  expect(
    Math.abs(origin!.x + origin!.width / 2 - graph!.x - graph!.width / 2),
  ).toBeLessThan(2);
  await capture(page, `${info.project.name}-map-start`);
  await page.getByRole("button", { name: "定位当前", exact: true }).click();
  await page.waitForTimeout(300);
  const legendBefore = await page.getByLabel("节点状态图例").boundingBox();
  const graphBefore = await page.locator(".graph-area").boundingBox();
  expect(legendBefore!.y - graphBefore!.y).toBeLessThan(100);
  expect(legendBefore!.x - graphBefore!.x).toBeLessThan(40);
  const beforeZoom = await viewport.getAttribute("style");
  await page.locator(".react-flow__controls-zoomin").click();
  await expect.poll(() => viewport.getAttribute("style")).not.toBe(beforeZoom);
  expect(await page.getByLabel("节点状态图例").boundingBox()).toEqual(
    legendBefore,
  );
  await page.getByRole("button", { name: "定位当前", exact: true }).click();
  // 取景动画完成后，当前节点须处于底部工具区上方，且可直接点击。
  const current = page.getByRole("button", {
    name: "05 工具调用",
    exact: true,
  });
  await expect
    .poll(async () => {
      const node = await current.boundingBox();
      const dock = await page.locator(".graph-bottom").boundingBox();
      return !!node && !!dock && node.y + node.height <= dock.y;
    })
    .toBe(true);
  await current.click({ trial: true });
  if (info.project.name === "desktop") {
    await page.keyboard.press("/");
    await expect(page.getByRole("textbox", { name: "搜索章节" })).toBeFocused();
    await page.keyboard.type("/");
    await expect(page.getByRole("textbox", { name: "搜索章节" })).toHaveValue(
      "/",
    );
    await page.getByRole("textbox", { name: "搜索章节" }).fill("");
    await page.getByRole("textbox", { name: "搜索章节" }).blur();
  }
  await expect.poll(() => viewport.getAttribute("style")).toBe(beforeZoom);
  if (info.project.name === "mobile") {
    const visibleFontSize = await current
      .locator(".node-label")
      .evaluate((el) => {
        const label = el as HTMLElement;
        return (
          (parseFloat(getComputedStyle(label).fontSize) *
            label.getBoundingClientRect().width) /
          label.offsetWidth
        );
      });
    expect(visibleFontSize).toBeGreaterThanOrEqual(11);
  }
  await expect(current.locator(".node-ready-dot")).toBeVisible();
  await expect(current.locator(".node-mark")).toHaveCount(0);
  await capture(page, `${info.project.name}-map`);
  if (info.project.name === "desktop") {
    const orb = current.locator(".node-orb");
    await current.hover();
    await expect
      .poll(() => orb.evaluate((el) => getComputedStyle(el).transform))
      .not.toBe("none");
    await capture(page, "desktop-node-hover");
    await page.mouse.move(0, 0);
    await expect(orb).toHaveCSS("transform", "none");
  }
  await page.getByRole("button", { name: "Bonus", exact: true }).click();
  await expect(page.locator(".skill-node")).toHaveCount(38);
  await page.getByRole("button", { name: "Bonus", exact: true }).click();
  await expect(page.locator(".skill-node")).toHaveCount(31);
  await page.getByRole("button", { name: "查看全图", exact: true }).click();
  await expect(page.locator(".tree-origin")).toBeInViewport();
  await page.getByRole("button", { name: "回到起点", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "02 模型基础", exact: true }),
  ).toBeInViewport();
  await page.getByRole("textbox", { name: "搜索章节" }).fill("03");
  await page
    .locator(".search-results")
    .getByRole("button", { name: "03 · 提示设计" })
    .click();
  await expect(
    page.getByRole("button", { name: "继续学习", exact: true }),
  ).toBeEnabled();
  await expect(page.locator(".chapter-detail")).toContainText("已掌握");
  await page.getByRole("button", { name: "继续学习", exact: true }).click();
  await expect(
    page.getByRole("heading", {
      name: "03.1 · 任务目标、输入边界与输出要求",
      exact: true,
    }),
  ).toBeVisible();
  await expect(page.locator("article")).toContainText("NoteFlow");
  await page.goto("/#/read/model-api-structured-output/README.md");
  await expect(page.locator("article h1")).toHaveText(
    "第 04 章 · 模型接口与结构化输出",
  );
  await expect(page.locator("article")).toContainText("NoteFlow 工单分诊");
  const reset = service.store.get("browser-test");
  reset.state = createDemo("fresh");
  reset.revision++;
  service.store.save("browser-test", reset);
  await page.reload();
  await page.goto("/#/read/tool-calling/tool-definition.md");
  await expect(page.getByRole("button", { name: "暂不可开启" })).toBeDisabled();
  await expect(page.getByText("尚缺前置", { exact: true })).toBeVisible();
  expect(errors).toEqual([]);
});
test("chapter 07 unlocks and downloads the four published Python files", async ({
  page,
  service,
}) => {
  const record = service.store.get("browser-test");
  record.state.progress["agent-overview"] = "mastered";
  record.revision++;
  service.store.save("browser-test", record);

  await page.goto("/#/map?chapter=state-machines-workflows");
  if ((page.viewportSize()?.width ?? 1440) <= 760)
    await page.getByRole("button", { name: /查看 07 章/ }).click();
  await page
    .getByRole("button", { name: "开启章节 · 1 点", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "07 状态机与工作流", exact: true }),
  ).toHaveClass(/learning/);

  await page.goto("/#/read/state-machines-workflows/README.md");
  for (const name of [
    "state_machine.py",
    "workflow_patterns.py",
    "workflow_samples.py",
    "test_workflow.py",
  ]) {
    const pending = page.waitForEvent("download");
    await page.getByRole("button", { name: `${name} ↓`, exact: true }).click();
    const file = await pending;
    expect(file.suggestedFilename()).toBe(name);
    expect(fs.readFileSync((await file.path())!, "utf8")).toBe(
      fs.readFileSync(
        `content/state-machines-workflows/examples/${name}`,
        "utf8",
      ),
    );
  }
});
test("all published lessons load, code and diagrams stay inside viewport, anchors and downloads work", async ({
  page,
  service,
}) => {
  test.setTimeout(60_000);
  const record = service.store.get("browser-test");
  record.state.progress["agent-overview"] = "mastered";
  record.state.progress["tool-calling"] = "mastered";
  for (const chapter of catalog.nodes) {
    if (chapter.kind === "core" && Number(chapter.number) >= 7)
      record.state.progress[chapter.id] = "learning";
  }
  record.revision++;
  service.store.save("browser-test", record);
  await page.goto("/#/map?chapter=agent-loop");
  if ((page.viewportSize()?.width ?? 1440) <= 760)
    await page.getByRole("button", { name: /查看 06 章/ }).click();
  await page
    .getByRole("button", { name: "开启章节 · 1 点", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "06 ReAct 与代码循环", exact: true }),
  ).toHaveClass(/learning/);
  for (const c of catalog.nodes.filter((c) => c.written > 0))
    for (const section of c.sections) {
      await page.goto(`/#/read/${c.id}/${section.file}`);
      await expect(page.locator("article h1")).toHaveText(
        fs
          .readFileSync(`content/${c.id}/${section.file}`, "utf8")
          .match(/^# (.+)$/m)![1],
      );
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= window.innerWidth,
        ),
      ).toBe(true);
    }
  await page.goto("/#/read/tool-calling/request-vs-execution.md");
  await expect(page.locator(".diagram svg")).toBeVisible({ timeout: 15000 });
  await page.goto(
    "/#/read/tool-calling/validation-and-results.md?anchor=validation-layers",
  );
  await expect(page.locator("#validation-layers")).toBeInViewport();
  await page.goto(
    "/#/read/tool-calling/request-vs-execution.md?anchor=live-call",
  );
  await expect(page.locator("#live-call")).toBeInViewport();
  await page.goto("/#/read/tool-calling/README.md");
  const download = page.waitForEvent("download");
  await page
    .getByRole("button", { name: "tool_calling.py ↓", exact: true })
    .click();
  expect((await download).suggestedFilename()).toBe("tool_calling.py");
  await page.goto("/#/read/agent-loop/README.md");
  for (const name of [
    "agent_loop.py",
    "agent_loop_samples.py",
    "test_agent_loop.py",
  ]) {
    const pending = page.waitForEvent("download");
    await page.getByRole("button", { name: `${name} ↓`, exact: true }).click();
    const file = await pending;
    expect(file.suggestedFilename()).toBe(name);
    expect(fs.readFileSync((await file.path())!, "utf8")).toBe(
      fs.readFileSync(`content/agent-loop/examples/${name}`, "utf8"),
    );
  }
  await page.goto("/#/read/model-api-structured-output/README.md");
  for (const name of [
    "model_api_parsing.py",
    "api_samples.py",
    "test_model_api.py",
  ]) {
    const pending = page.waitForEvent("download");
    await page.getByRole("button", { name: `${name} ↓`, exact: true }).click();
    const file = await pending;
    expect(file.suggestedFilename()).toBe(name);
    expect(fs.readFileSync((await file.path())!, "utf8")).toBe(
      fs.readFileSync(
        `content/model-api-structured-output/examples/${name}`,
        "utf8",
      ),
    );
  }
  await page.goto("/#/read/prompt-design/README.md");
  for (const name of [
    "prompt_testing.py",
    "injection_demo.py",
    "test_prompt_design.py",
  ]) {
    const pending = page.waitForEvent("download");
    await page.getByRole("button", { name: `${name} ↓`, exact: true }).click();
    const file = await pending;
    expect(file.suggestedFilename()).toBe(name);
    expect(fs.readFileSync((await file.path())!, "utf8")).toBe(
      fs.readFileSync(`content/prompt-design/examples/${name}`, "utf8"),
    );
  }
});
test("reopening the same concept location scrolls back to the paragraph", async ({
  page,
}) => {
  await openChapter(page);
  await page.goto("/#/read/tool-calling/read-vs-write.md");
  const term = page
    .locator("article .concept-word")
    .filter({ hasText: /^授权$/ })
    .first();
  const target = page.locator('[id="模型可以建议不能给自己授权"]');
  for (let attempt = 0; attempt < 2; attempt++) {
    await term.click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "05 · 工具调用" })
      .click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(target).toBeInViewport();
    await expect(target).toBeFocused();
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await expect(target).not.toBeInViewport();
  }
});
test("ready is locked until purchased, and points stay independent of publication", async ({
  page,
  service,
}) => {
  await page.goto("/");
  const record = service.store.get("browser-test");
  record.state.progress = { "llm-foundations": "mastered" };
  record.state.balance = 1;
  record.revision++;
  service.store.save("browser-test", record);
  await page.reload();
  await page.getByRole("textbox", { name: "搜索章节" }).fill("03");
  await page
    .locator(".search-results")
    .getByRole("button", { name: "03 · 提示设计" })
    .click();
  await expect(
    page.getByRole("button", { name: "03 提示设计", exact: true }),
  ).toHaveClass(/ready/);
  await expect(page.locator(".unlock-conditions")).toContainText(
    "需要 1 · 剩余 1",
  );
  await page
    .getByRole("button", { name: "开启章节 · 1 点", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "03 提示设计", exact: true }),
  ).not.toHaveClass(/unlocking/);
  await expect(page.locator(".map-page")).toBeVisible();
  await expect(page.locator(".balance strong")).toHaveText("0");
  await page.goto("/#/map?chapter=prompt-design");
  await expect(
    page.getByRole("button", { name: "03 提示设计", exact: true }),
  ).toHaveClass(/learning/);
  await page.getByRole("textbox", { name: "搜索章节" }).fill("04");
  await page
    .locator(".search-results")
    .getByRole("button", { name: "04 · 接口与结构化输出" })
    .click();
  await expect(
    page.getByRole("button", { name: "暂不可开启", exact: true }),
  ).toBeDisabled();
  await expect(page.locator(".unlock-conditions")).toContainText(
    "需要 1 · 剩余 0",
  );
  await expect(page.getByText("技能点不足", { exact: true })).toBeVisible();
});
test("edges flow toward target and motion respects reduced-motion", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.locator(".react-flow__edge:not(.flow-entry) .edge-stream"),
  ).toHaveCount(62);
  await expect(page.locator(".flow-entry")).toHaveCount(4);
  await expect(page.locator(".react-flow__edge-path").first()).toHaveAttribute(
    "d",
    /C/,
  );
  const stream = page.locator(".edge-stream").first();
  const initial = await stream.evaluate(
    (el) => getComputedStyle(el).strokeDashoffset,
  );
  await expect
    .poll(() => stream.evaluate((el) => getComputedStyle(el).strokeDashoffset))
    .not.toBe(initial);
  await expect(page.locator(".react-flow__edge-path").first()).toHaveAttribute(
    "marker-end",
    /url/,
  );
  await expect
    .poll(() =>
      page
        .locator(".node-orb")
        .first()
        .evaluate((el) => getComputedStyle(el, "::after").animationName),
    )
    .toBe("node-breathe");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(stream).toHaveCSS("display", "none");
  await expect
    .poll(() =>
      page
        .locator(".node-orb")
        .first()
        .evaluate((el) => getComputedStyle(el, "::after").animationName),
    )
    .toBe("none");
});

test("unlock animates in place and requires a separate learning action", async ({
  page,
  service,
}, info) => {
  await page.goto("/");
  await page.getByRole("button", { name: "定位当前", exact: true }).click();
  const node = page.getByRole("button", { name: "05 工具调用", exact: true });
  await expect(node).toHaveClass(/ready/);
  await capture(page, `${info.project.name}-unlock-before`);
  if (info.project.name === "mobile")
    await page.getByRole("button", { name: /查看 05 章/ }).click();
  await page
    .getByRole("button", { name: "开启章节 · 1 点", exact: true })
    .click();
  await expect(node).toHaveClass(/learning.*unlocking/);
  await expect(node.locator(".node-orb")).toHaveCSS(
    "animation-name",
    "node-unlock",
  );
  await capture(page, `${info.project.name}-unlock-transition`);
  await expect(page.locator(".map-page")).toBeVisible();
  await expect(page.locator("article")).toHaveCount(0);
  await expect(page.locator(".balance strong")).toHaveText("2");
  await expect(node).not.toHaveClass(/unlocking/);
  await expect(node.locator(".node-orb")).toHaveCSS(
    "background-color",
    "rgb(37, 63, 105)",
  );
  await expect(node.locator(".node-ready-dot")).toHaveCount(0);
  await capture(page, `${info.project.name}-unlock-after`);
  await page.reload();
  await expect(node).toHaveClass(/learning/);
  await expect(node).not.toHaveClass(/unlocking/);
  await expect(page.locator(".balance strong")).toHaveText("2");
  if (info.project.name === "mobile")
    await page.getByRole("button", { name: /查看 05 章/ }).click();
  await page.getByRole("button", { name: "继续学习", exact: true }).click();
  await expect(page.locator("article")).toBeVisible();
});

async function unlockForPath(page: Page) {
  await page.goto("/");
  if ((page.viewportSize()?.width ?? 1440) <= 760)
    await page.getByRole("button", { name: /查看 05 章/ }).click();
  await page
    .getByRole("button", { name: "开启章节 · 1 点", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "05 工具调用", exact: true }),
  ).toHaveClass(/learning/);
  await expect(
    page.getByRole("button", { name: "05 工具调用", exact: true }),
  ).not.toHaveClass(/unlocking/);
  await page.getByRole("switch", { name: "推荐路径" }).click();
}
async function pathLabels(page: Page) {
  return page
    .locator(".skill-node.recommended")
    .evaluateAll((nodes) =>
      nodes.map((n) => n.getAttribute("aria-label")).sort(),
    );
}
async function selectChapter(page: Page, number: string, label: string) {
  await page.getByRole("textbox", { name: "搜索章节" }).fill(number);
  await page
    .locator(".search-results")
    .getByRole("button", { name: `${number} · ${label}`, exact: true })
    .click();
}

test("short recommended path includes missing prerequisites and stays fixed while browsing", async ({
  page,
  service,
}, info) => {
  await unlockForPath(page);
  const toggle = page.getByRole("switch", { name: "推荐路径" });
  await expect(toggle).toBeChecked();
  await expect(page.locator(".skill-node.recommended")).toHaveCount(3);
  expect(await pathLabels(page)).toEqual([
    "01 Agent 概览",
    "05 工具调用",
    "06 ReAct 与代码循环",
  ]);
  await expect(page.locator(".flow-recommended")).toHaveCount(2);
  await expect(page.locator(".recommendation-route")).toHaveCount(0);
  await expect(page.locator(".recommended-number")).toHaveCount(0);
  const before = service.view("browser-test").state;
  await capture(page, `${info.project.name}-recommended-path`);
  await selectChapter(page, "06", "ReAct 与代码循环");
  await expect(
    page.getByRole("button", { name: "暂不可开启", exact: true }),
  ).toBeDisabled();
  await selectChapter(page, "02", "模型基础");
  expect(await pathLabels(page)).toEqual([
    "01 Agent 概览",
    "05 工具调用",
    "06 ReAct 与代码循环",
  ]);
  expect(service.view("browser-test").state).toEqual(before);
  await toggle.click();
  await expect(page.locator(".skill-node.recommended")).toHaveCount(0);
  await expect(page.locator(".flow-recommended")).toHaveCount(0);
});

test("recommended and unrelated nodes can unlock; unrelated chapters can still be entered", async ({
  page,
  service,
}, info) => {
  await unlockForPath(page);
  const expected = await pathLabels(page);
  await selectChapter(page, "01", "Agent 概览");
  await page.getByRole("button", { name: "免费开启", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "01 Agent 概览", exact: true }),
  ).toHaveClass(/learning/);
  await expect(
    page.getByRole("button", { name: "01 Agent 概览", exact: true }),
  ).not.toHaveClass(/unlocking/);
  expect(await pathLabels(page)).toEqual(expected);
  await selectChapter(page, "10", "文档接入");
  const outside = page.getByRole("button", {
    name: "10 文档接入",
    exact: true,
  });
  await expect(outside).not.toHaveClass(/recommended/);
  await page.getByRole("button", { name: "免费开启", exact: true }).click();
  await expect(outside).toHaveClass(/learning/);
  await expect(outside).not.toHaveClass(/unlocking/);
  expect(await pathLabels(page)).toEqual(expected);
  await expect(page.locator(".balance strong")).toHaveText("2");
  if (info.project.name === "mobile")
    await page.getByRole("button", { name: /查看 10 章/ }).click();
  await page.getByRole("button", { name: "继续学习", exact: true }).click();
  await expect(page.locator("article h1")).toHaveText("10.1 · 来源与使用许可");
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("link", { name: "技能地图", exact: true })
    .click();
  await expect(page.getByRole("switch", { name: "推荐路径" })).toBeChecked();
  expect(await pathLabels(page)).toEqual(expected);
  // Another tab updates server progress; the polling view must extend the recommendation.
  const record = service.store.get("browser-test");
  record.state.progress["agent-overview"] = "mastered";
  record.state.progress["tool-calling"] = "mastered";
  record.revision++;
  service.store.save("browser-test", record);
  await expect(
    page.getByRole("button", { name: "01 Agent 概览", exact: true }),
  ).not.toHaveClass(/recommended/);
  await expect(
    page.getByRole("button", { name: "06 ReAct 与代码循环", exact: true }),
  ).toHaveClass(/recommended/);
});

test("reading gate unlock returns to the map with reduced motion and no extra charge", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/#/read/tool-calling/tool-definition.md");
  await expect(page.locator(".gate-page")).toBeVisible();
  await page
    .getByRole("button", { name: "开启章节 · 1 点", exact: true })
    .click();
  await expect(page).toHaveURL(/#\/map\?chapter=tool-calling$/);
  const node = page.getByRole("button", { name: "05 工具调用", exact: true });
  await expect(node).toHaveClass(/learning/);
  await expect(node).not.toHaveClass(/unlocking/);
  await expect(node.locator(".node-orb")).toHaveCSS("animation-name", "none");
  await expect(page.locator(".balance strong")).toHaveText("2");
  await expect(page.locator("article")).toHaveCount(0);
  await page.reload();
  await expect(page.locator(".balance strong")).toHaveText("2");
});

test("selecting nodes, search results and prerequisites preserves the viewport", async ({
  page,
  service,
}, info) => {
  await page.goto("/");
  await expect(page.locator(".tree-origin")).toBeInViewport();
  const close = page.getByRole("button", { name: "关闭章节详情" });
  if (await close.isVisible()) await close.click();
  await page.locator(".react-flow__controls-zoomout").click();
  const viewport = page.locator(".react-flow__viewport");
  const box = (await page.locator(".graph-area").boundingBox())!;
  await page.mouse.move(box.x + 30, box.y + 200);
  await page.mouse.down();
  await page.mouse.move(box.x + 50, box.y + 220, { steps: 6 });
  await page.mouse.up();
  const camera = await viewport.getAttribute("style");
  const unchanged = async () => {
    // 覆盖原有 250ms 取景动画，防止只检查动画开始前的一帧。
    await page.waitForTimeout(350);
    expect(await viewport.getAttribute("style")).toBe(camera);
  };
  await capture(page, `${info.project.name}-before-selection`);
  await page.getByRole("button", { name: "02 模型基础", exact: true }).click();
  await expect(page.locator(".skill-node.selected")).toHaveAttribute(
    "aria-label",
    "02 模型基础",
  );
  await expect(page.locator(".chapter-detail h2")).toHaveText("模型基础");
  await unchanged();
  await capture(page, `${info.project.name}-after-selection`);
  await close.click();
  await unchanged();
  for (let attempt = 0; attempt < 2; attempt++) {
    await selectChapter(page, "05", "工具调用");
    await expect(page.locator(".chapter-detail h2")).toHaveText("工具调用");
    await unchanged();
  }
  await page
    .locator(".prereqs")
    .getByRole("button", { name: /03 · 提示设计/ })
    .click();
  await expect(page.locator(".chapter-detail h2")).toHaveText("提示设计");
  await unchanged();
  await close.click();
  await unchanged();
  await page.getByRole("button", { name: "定位当前", exact: true }).click();
  await expect.poll(() => viewport.getAttribute("style")).not.toBe(camera);
  await expect(
    page.getByRole("button", { name: "03 提示设计", exact: true }),
  ).toBeInViewport();
});

test("recommendation toggle preserves existing edges and a manually panned and zoomed viewport", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator(".skill-node")).toHaveCount(31);
  await page.locator(".react-flow__controls-zoomin").click();
  const viewport = page.locator(".react-flow__viewport");
  const beforePan = await viewport.getAttribute("style");
  const box = (await page.locator(".graph-area").boundingBox())!;
  await page.mouse.move(box.x + 40, box.y + 200);
  await page.mouse.down();
  await page.mouse.move(box.x + 100, box.y + 240, { steps: 6 });
  await page.mouse.up();
  await expect.poll(() => viewport.getAttribute("style")).not.toBe(beforePan);
  const camera = await viewport.getAttribute("style");
  const edgeGeometry = () =>
    page.locator(".react-flow__edge-path").evaluateAll((edges) =>
      edges
        .map((edge) => {
          const path = edge.getAttribute("d")!;
          return {
            id: edge.id,
            commands: path.replace(/-?\d*\.?\d+(?:e[-+]?\d+)?/gi, "#"),
            coordinates: path.match(/-?\d*\.?\d+(?:e[-+]?\d+)?/gi)!.map(Number),
          };
        })
        .sort((a, b) => a.id.localeCompare(b.id)),
    );
  const originalEdges = await edgeGeometry();
  const edgeCount = await page.locator(".react-flow__edge").count();
  const toggle = page.getByRole("switch", { name: "推荐路径" });
  for (const checked of [true, false, true, false]) {
    await toggle.click();
    await expect(toggle).toBeChecked({ checked });
    await page.evaluate(
      () =>
        new Promise<void>((resolve) =>
          requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
        ),
    );
    expect(await viewport.getAttribute("style")).toBe(camera);
    const currentEdges = await edgeGeometry();
    expect(currentEdges.map(({ id, commands }) => ({ id, commands }))).toEqual(
      originalEdges.map(({ id, commands }) => ({ id, commands })),
    );
    currentEdges.forEach((edge, index) => {
      expect(edge.coordinates).toHaveLength(
        originalEdges[index].coordinates.length,
      );
      edge.coordinates.forEach((coordinate, point) => {
        // React Flow 重新测量端点会产生亚像素误差；任何实际绕线仍会失败。
        expect(coordinate).toBeCloseTo(
          originalEdges[index].coordinates[point],
          2,
        );
      });
    });
    await expect(page.locator(".react-flow__edge")).toHaveCount(edgeCount);
  }
});

test("chapter references in a lesson open the referenced chapters", async ({
  page,
  service,
}) => {
  const record = service.store.get("browser-test");
  record.state.progress = {
    "agent-overview": "mastered",
    "llm-foundations": "mastered",
    "prompt-design": "mastered",
    "tool-calling": "mastered",
    "model-api-structured-output": "mastered",
    "agent-loop": "learning",
    "reliable-execution": "learning",
  };
  record.revision++;
  service.store.save("browser-test", record);

  await page.goto(
    "/#/read/model-api-structured-output/validation-and-errors.md",
  );
  await expect(page.locator("article h1")).toContainText("04.5");
  await page.getByRole("link", { name: "第 06 章", exact: true }).click();
  await expect(page).toHaveURL(/#\/read\/agent-loop\/README\.md$/);
  await expect(page.locator("article h1")).toContainText(
    "用代码构建 Agent 循环",
  );

  await page.goBack();
  await expect(page.locator("article h1")).toContainText("04.5");
  await page.getByRole("link", { name: "第 27 章", exact: true }).click();
  await expect(page).toHaveURL(/#\/read\/reliable-execution\/README\.md$/);
  await expect(page.locator("article h1")).toContainText("可靠执行与长任务");
});

test("a split multi-chapter reference reaches each chapter it names", async ({
  page,
  service,
}) => {
  const record = service.store.get("browser-test");
  record.state.progress = {
    "llm-foundations": "mastered",
    "prompt-design": "learning",
    "model-api-structured-output": "learning",
  };
  record.revision++;
  service.store.save("browser-test", record);

  await page.goto("/#/read/llm-foundations/reasoning-vs-visible-output.md");
  await expect(page.locator("article h1")).toContainText("02.5");
  await page.getByRole("link", { name: "第 03 章提示设计" }).click();
  await expect(page).toHaveURL(/#\/read\/prompt-design\/README\.md$/);
  await expect(page.locator("article h1")).toContainText("提示设计与任务表达");

  await page.goto("/#/read/llm-foundations/reasoning-vs-visible-output.md");
  await page.getByRole("link", { name: "第 04 章模型接口" }).click();
  await expect(page).toHaveURL(
    /#\/read\/model-api-structured-output\/README\.md$/,
  );
  await expect(page.locator("article h1")).toContainText(
    "模型接口与结构化输出",
  );
});

test("reference pages open from a lesson and link to each other", async ({
  page,
  service,
}) => {
  const record = service.store.get("browser-test");
  record.state.progress = { "agent-overview": "mastered" };
  record.revision++;
  service.store.save("browser-test", record);

  await page.goto("/#/read/agent-overview/README.md");
  await page.getByRole("link", { name: "大纲", exact: true }).click();
  await expect(page).toHaveURL(/#\/read\/reference\/outline\.md$/);
  await expect(page.locator("article h1")).toContainText("知识库章节大纲");
  await expect(page.getByText("未找到章节")).toHaveCount(0);

  await page.getByRole("link", { name: "规则 v0.2", exact: true }).click();
  await expect(page).toHaveURL(/#\/read\/reference\/unlock-rules\.md$/);
  await expect(page.locator("article h1")).toContainText("技能节点解锁规则");
  await expect(page.getByText("未找到章节")).toHaveCount(0);

  await page.getByRole("link", { name: "outline.md" }).click();
  await expect(page).toHaveURL(/#\/read\/reference\/outline\.md$/);
  await expect(page.locator("article h1")).toContainText("知识库章节大纲");

  // 未公开的内部记录只作为正文出现，不再产生死链。
  await expect(page.getByRole("link", { name: "共享评审记录" })).toHaveCount(0);
  await expect(page.getByText("评审过程与共识见共享评审记录")).toBeVisible();
});

test("reference pages keep the reading space and reach a valid interview", async ({
  page,
}) => {
  await page.goto("/#/read/reference/unlock-rules.md");
  await expect(page.locator("article h1")).toContainText("技能节点解锁规则");
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("link", { name: "AI 面试" })
    .click();
  await expect(page).not.toHaveURL(/chapter=reference/);
  await expect(
    page.getByRole("heading", { name: "本章考核待开放" }),
  ).toHaveCount(0);

  await page.goto("/#/read/reference/unlock-rules.md");
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("link", { name: "学习空间" })
    .click();
  await expect(page).toHaveURL(/#\/read\/reference\/unlock-rules\.md$/);
  await expect(page.locator("article h1")).toContainText("技能节点解锁规则");
});

test("guests open the reference pages and jump between them", async ({
  page,
}) => {
  await page.route("**/api/live/state", (route) =>
    route.fulfill({ status: 401, json: { error: "请先登录后再继续。" } }),
  );
  await page.goto("/#/read/reference/outline.md");
  await expect(page.locator("article h1")).toContainText("知识库章节大纲");
  await page.getByRole("link", { name: "规则 v0.2", exact: true }).click();
  await expect(page).toHaveURL(/#\/read\/reference\/unlock-rules\.md$/);
  await expect(page.locator("article h1")).toContainText("技能节点解锁规则");
  await expect(page.getByText("未找到章节")).toHaveCount(0);
});

test("a chapter link to a locked chapter shows its eligibility page", async ({
  page,
  service,
}) => {
  const record = service.store.get("browser-test");
  record.state.progress = { "prompt-design": "mastered" };
  record.revision++;
  service.store.save("browser-test", record);

  await page.goto("/#/read/prompt-design/decomposition-prompts.md");
  await expect(page.locator("article h1")).toContainText("03.3");
  await page
    .locator("article")
    .getByRole("link", { name: "第 07 章" })
    .first()
    .click();
  await expect(page).toHaveURL(
    /#\/read\/state-machines-workflows\/README\.md$/,
  );
  await expect(page.locator(".gate-page")).toBeVisible();
  await expect(page.getByRole("heading", { name: "必要前置" })).toBeVisible();
  await expect(page.getByText("未找到章节")).toHaveCount(0);
});
