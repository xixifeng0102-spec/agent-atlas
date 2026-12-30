import { test, expect, type Page } from "@playwright/test";
import { fixture, correct } from "./live-fixture";
import type { Grade } from "../server/rubric";
// 复跑用 ATLAS_EVIDENCE_DIR 指向工件目录，避免覆盖已交付的界面证据。
const resetEvidence = `${process.env.ATLAS_EVIDENCE_DIR ?? "docs/design/evidence"}/AgentAtlas 面试重置`;

for (const status of [403, 503]) {
  test(`read-only browsing survives a progress API ${status} and can recover`, async ({
    page,
  }) => {
    const { store } = await fixture(page, correct, "fresh");
    let unavailable = true;
    try {
      await page.route("**/api/live/state", (route) =>
        unavailable ? route.fulfill({ status, json: {} }) : route.fallback(),
      );
      await page.goto("/#/map?chapter=llm-foundations");
      await expect(
        page.getByRole("heading", { name: "技能地图" }),
      ).toBeVisible();
      await expect(page.locator(".balance")).toHaveCount(0);
      await expect(
        page.getByRole("link", { name: "用 Qoder 登录" }),
      ).toHaveCount(0);
      await page.getByRole("link", { name: "学习空间" }).click();
      await expect(page.locator("article h1")).toContainText(
        "Token、生成与采样",
      );
      await expect(page.getByRole("button", { name: "标记已读" })).toHaveCount(
        0,
      );

      await page
        .getByRole("navigation", { name: "主导航" })
        .getByRole("link", { name: "AI 面试" })
        .click();
      await expect(
        page.getByRole("button", { name: "核对状态" }),
      ).toBeVisible();
      await expect(page.getByRole("button", { name: "开始面试" })).toHaveCount(
        0,
      );
      await expect(
        page.getByRole("link", { name: "用 Qoder 登录" }),
      ).toHaveCount(0);
      unavailable = false;
      await page.getByRole("button", { name: "核对状态" }).click();
      await expect(page.locator(".balance strong")).toHaveText("3");
      await expect(page.getByRole("button", { name: "核对状态" })).toHaveCount(
        0,
      );
    } finally {
      store.close();
    }
  });
}

test("guests can preview the course and sign in from the interview route", async ({
  page,
}, info) => {
  await page.route("**/api/live/state", (route) =>
    route.fulfill({ status: 401, json: { error: "请先登录后再继续。" } }),
  );
  await page.goto("/#/map?chapter=llm-foundations&unlock=1");
  await expect(page.getByRole("heading", { name: "技能地图" })).toBeVisible();
  await expect(page.locator(".balance")).toHaveCount(0);
  await expect(
    page.getByRole("link", { name: "用 Qoder 登录" }),
  ).toHaveAttribute(
    "href",
    "/__qoder_auth/start?return_path=%2F%23%2Fmap%3Fchapter%3Dllm-foundations",
  );
  if (info.project.name === "mobile")
    await page.getByRole("button", { name: /查看 02 章/ }).click();
  await expect(page.getByRole("button", { name: "免费开启" })).toHaveCount(0);
  await page.getByRole("link", { name: "预览教材" }).click();
  await expect(page.locator("article h1")).toContainText("Token、生成与采样");
  await expect(page.getByRole("button", { name: "标记已读" })).toHaveCount(0);

  await page.goto("/#/read/llm-foundations/reasoning-vs-visible-output.md");
  await expect(page.getByRole("link", { name: "预览教材" })).toBeVisible();
  await expect(page.locator("article")).toHaveCount(0);

  await page.goto("/#/interview?chapter=llm-foundations");
  await expect(page.getByRole("button", { name: "开始面试" })).toHaveCount(0);
  const login = page
    .getByRole("main")
    .getByRole("link", { name: "用 Qoder 登录" });
  await expect(login).toHaveAttribute(
    "href",
    "/__qoder_auth/start?return_path=%2F%23%2Finterview%3Fchapter%3Dllm-foundations",
  );
});

async function begin(page: Page) {
  await page.goto("/#/map?chapter=llm-foundations");
  if ((page.viewportSize()?.width ?? 1440) <= 760)
    await page.getByRole("button", { name: /查看 02 章/ }).click();
  await page.getByRole("button", { name: "免费开启", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "02 模型基础", exact: true }),
  ).toHaveClass(/learning/);
  await page.goto("/#/read/llm-foundations/reasoning-vs-visible-output.md");
  await expect(page.locator("article")).not.toContainText("**思维链");
  await page.getByRole("link", { name: "进入 AI 面试", exact: true }).click();
  await page.getByRole("button", { name: "开始面试", exact: true }).click();
  await expect(page.getByRole("textbox", { name: "你的回答" })).toBeVisible();
}
async function submit(page: Page, answer = "本题回答") {
  await page.getByRole("textbox", { name: "你的回答" }).fill(answer);
  await page.getByRole("button", { name: "提交", exact: true }).click();
}
async function finish(page: Page) {
  for (let i = 0; i < 3; i++) {
    await expect(
      page.getByText(`主问题 ${i + 1} / 3`, { exact: true }),
    ).toBeVisible();
    await submit(page);
  }
  await expect(page.getByRole("heading", { name: /考查反馈/ })).toBeVisible();
}
test("interview shows the 3000-character limit only near the end", async ({
  page,
}) => {
  const { store, service } = await fixture(page, correct, "fresh");
  try {
    await begin(page);
    const answerBox = page.getByRole("textbox", { name: "你的回答" });
    await expect(answerBox).toHaveAttribute("maxlength", "3000");
    await answerBox.fill("答".repeat(2699));
    await expect(page.getByText(/还可输入/)).toHaveCount(0);
    await answerBox.fill("答".repeat(2800));
    await expect(page.getByText("还可输入 200 字")).toBeVisible();

    const session = service.view("browser-test").state.session!;
    const oldDraft = "答".repeat(3200);
    await page.evaluate(
      ({ session, oldDraft }) => {
        sessionStorage.setItem(
          `agent-atlas:live-draft:${session.id}`,
          JSON.stringify({
            id: crypto.randomUUID(),
            turn: `${session.id}:${session.question}:${session.followups}`,
            answer: oldDraft,
          }),
        );
      },
      { session, oldDraft },
    );
    await page.reload();
    await expect(answerBox).toHaveValue(oldDraft);
    await expect(page.getByText("超出 200 字，请删减")).toBeVisible();
    const submitButton = page.getByRole("button", {
      name: "提交",
      exact: true,
    });
    await expect(submitButton).toBeDisabled();
    await answerBox.fill("答".repeat(3000));
    await expect(submitButton).toBeEnabled();
  } finally {
    store.close();
  }
});
test("only AI interview is exposed; old demo storage cannot supply progress or grades", async ({
  page,
}) => {
  const { store } = await fixture(page, correct, "fresh");
  try {
    await page.addInitScript(() => {
      localStorage.setItem("agent-atlas:mode", "demo");
      localStorage.setItem(
        "agent-atlas:demo:v1",
        JSON.stringify({
          balance: 999,
          progress: { "llm-foundations": "mastered" },
        }),
      );
    });
    await page.goto("/");
    await expect(page.locator(".balance strong")).toHaveText("3");
    await expect(
      page.getByRole("navigation", { name: "主导航" }),
    ).toContainText("AI 面试");
    await expect(
      page.getByText(/模拟面试|真实试用|演示设置|预置进度/),
    ).toHaveCount(0);
    await begin(page);
    await expect(
      page.getByText(/本机服务端|规则未经|脚本|填入示例/),
    ).toHaveCount(0);
  } finally {
    store.close();
  }
});
test("chapter 02 feedback is persisted, rewards once and permits manual chapter 03 unlock", async ({
  page,
}, info) => {
  const { store, service } = await fixture(page, correct, "fresh");
  try {
    await begin(page);
    await page.goto("/#/interview?chapter=agent-overview");
    await expect(
      page.getByRole("heading", { name: "先继续进行中的面试" }),
    ).toBeVisible();
    await page.getByRole("link", { name: "继续原面试" }).click();
    await submit(page);
    await expect(page.getByText("主问题 2 / 3", { exact: true })).toBeVisible();
    await expect(page.locator(".message.feedback")).toHaveCount(1);
    await page.reload();
    await expect(page.locator(".message.feedback")).toHaveCount(1);
    await submit(page);
    await expect(page.getByText("主问题 3 / 3", { exact: true })).toBeVisible();
    await submit(page);
    await expect(
      page.getByRole("heading", { name: "模型基础", exact: true }),
    ).toBeVisible();
    await expect(page.getByText("得分 100 / 100")).toBeVisible();
    await expect(page.locator(".balance strong")).toHaveText("5");
    await page.getByRole("link", { name: "自愿练习", exact: true }).click();
    await page.getByRole("button", { name: "开始面试", exact: true }).click();
    await finish(page);
    await expect(page.locator(".balance strong")).toHaveText("5");
    await page.goto("/#/map?chapter=prompt-design");
    await expect(
      page.getByRole("button", { name: "03 提示设计", exact: true }),
    ).toHaveClass(/ready/);
    if (info.project.name === "mobile")
      await page.getByRole("button", { name: /查看 03 章/ }).click();
    await page
      .getByRole("button", { name: "开启章节 · 1 点", exact: true })
      .click();
    await expect(
      page.getByRole("button", { name: "03 提示设计", exact: true }),
    ).toHaveClass(/learning/);
    await expect(page).toHaveURL(/map/);
    await expect(page.locator(".balance strong")).toHaveText("4");
    expect(
      service.view("browser-test").state.progress["tool-calling"],
    ).toBeUndefined();
  } finally {
    store.close();
  }
});
test("chapter 03 reading, assessment, review links and rewards survive reload", async ({
  page,
}, info) => {
  const { store, service } = await fixture(page, correct, "fresh");
  try {
    await begin(page);
    await finish(page);
    await page.goto("/#/map?chapter=prompt-design");
    if (info.project.name === "mobile")
      await page.getByRole("button", { name: /查看 03 章/ }).click();
    await page
      .getByRole("button", { name: "开启章节 · 1 点", exact: true })
      .click();
    await expect(
      page.getByRole("button", { name: "03 提示设计", exact: true }),
    ).toHaveClass(/learning/);
    await expect(page).toHaveURL(/map/);
    await expect(page.locator(".balance strong")).toHaveText("4");
    if (info.project.name === "mobile")
      await page.getByRole("button", { name: /查看 03 章/ }).click();
    await page.getByRole("button", { name: "继续学习", exact: true }).click();
    await expect(page.locator("article")).toBeVisible();
    await page.goto("/#/read/prompt-design/untrusted-input.md");
    await expect(page.locator("article h1")).toContainText("不可信输入");
    await page.getByRole("link", { name: "进入 AI 面试", exact: true }).click();
    await page.getByRole("button", { name: "开始面试", exact: true }).click();
    await finish(page);
    await expect(
      page.getByRole("heading", { name: "提示设计", exact: true }),
    ).toBeVisible();
    await expect(page.locator(".balance strong")).toHaveText("6");
    await page.reload();
    await expect(page.locator(".feedback-row")).toHaveCount(3);
    const resultUrl = page.url();
    for (let i = 0; i < 3; i++) {
      const row = page.locator(".feedback-row").nth(i);
      await row.locator("summary").click();
      const link = row.getByRole("link", { name: "查看对应教材" });
      const href = await link.getAttribute("href");
      expect(href).toContain("/read/prompt-design/");
      const anchor = new URLSearchParams(href!.split("?")[1]).get("anchor")!;
      await link.click();
      await expect(page.locator(`[id="${anchor}"]`)).toBeInViewport();
      await page.goto(resultUrl);
    }
    await page.getByRole("link", { name: "自愿练习", exact: true }).click();
    await page.getByRole("button", { name: "开始面试", exact: true }).click();
    await finish(page);
    await expect(page.locator(".balance strong")).toHaveText("6");
    expect(service.view("browser-test").state.rewards).toEqual([
      "llm-foundations",
      "prompt-design",
    ]);
    await page.goto("/#/map?chapter=tool-calling");
    if (info.project.name === "mobile")
      await page.getByRole("button", { name: /查看 05 章/ }).click();
    await expect(
      page.getByRole("button", { name: "暂不可开启", exact: true }),
    ).toBeDisabled();
    await expect(page.locator(".chapter-detail")).toContainText(
      "接口与结构化输出",
    );
  } finally {
    store.close();
  }
});
test("chapter 04 unlocks after 02, preserves interview results and gates 05", async ({
  page,
}, info) => {
  const { store, service } = await fixture(page, correct, "fresh");
  try {
    await begin(page);
    await finish(page);
    await page.goto("/#/map?chapter=model-api-structured-output");
    await expect(
      page.getByRole("button", { name: "04 接口与结构化输出", exact: true }),
    ).toHaveClass(/ready/);
    if (info.project.name === "mobile")
      await page.getByRole("button", { name: /查看 04 章/ }).click();
    await page
      .getByRole("button", { name: "开启章节 · 1 点", exact: true })
      .click();
    await expect(page.locator(".map-page")).toBeVisible();
    await expect(page.locator("article")).toHaveCount(0);
    await expect(page.locator(".balance strong")).toHaveText("4");
    expect(
      service.view("browser-test").state.progress["prompt-design"],
    ).toBeUndefined();
    if (info.project.name === "mobile")
      await page.getByRole("button", { name: /查看 04 章/ }).click();
    await page.getByRole("button", { name: "继续学习", exact: true }).click();
    await expect(page.locator("article h1")).toHaveText(
      "04.1 · 消息与响应结构",
    );
    await page.goto("/#/read/model-api-structured-output/api-key-basics.md");
    await page.getByRole("link", { name: "进入 AI 面试", exact: true }).click();
    await page.getByRole("button", { name: "开始面试", exact: true }).click();
    const heading = page.locator(".interview-heading");
    const chapterLabel = await heading.locator(".eyebrow").boundingBox();
    const resetButton = await heading
      .getByRole("button", { name: "重置面试" })
      .boundingBox();
    expect(chapterLabel).not.toBeNull();
    expect(resetButton).not.toBeNull();
    expect(chapterLabel!.x + chapterLabel!.width).toBeLessThanOrEqual(
      resetButton!.x,
    );
    expect(resetButton!.x + resetButton!.width).toBeLessThanOrEqual(
      page.viewportSize()!.width,
    );
    if (process.env.RESET_EVIDENCE && info.project.name === "mobile") {
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({
        path: `${resetEvidence}/Codex-fixture-mobile-chapter04.png`,
      });
    }
    await finish(page);
    await expect(page.locator(".balance strong")).toHaveText("6");
    await page.reload();
    await expect(page.locator(".feedback-row")).toHaveCount(3);
    const resultUrl = page.url();
    for (let i = 0; i < 3; i++) {
      const row = page.locator(".feedback-row").nth(i);
      await row.locator("summary").click();
      const link = row.getByRole("link", { name: "查看对应教材" });
      const href = await link.getAttribute("href");
      expect(href).toContain("/read/model-api-structured-output/");
      const anchor = new URLSearchParams(href!.split("?")[1]).get("anchor")!;
      expect(anchor).toBeTruthy();
      await link.click();
      await expect(page.locator(`[id="${anchor}"]`)).toBeInViewport();
      await page.goto(resultUrl);
    }
    await page.getByRole("link", { name: "自愿练习", exact: true }).click();
    await page.getByRole("button", { name: "开始面试", exact: true }).click();
    await finish(page);
    await expect(page.locator(".balance strong")).toHaveText("6");
    expect(service.view("browser-test").state.rewards).toEqual([
      "llm-foundations",
      "model-api-structured-output",
    ]);
    await page.goto("/#/map?chapter=tool-calling");
    if (info.project.name === "mobile")
      await page.getByRole("button", { name: /查看 05 章/ }).click();
    await expect(
      page.getByRole("button", { name: "暂不可开启", exact: true }),
    ).toBeDisabled();
    await expect(page.locator(".chapter-detail")).toContainText("提示设计");
    // 03 and 04 are both prerequisites: passing 03 makes 05 available.
    const record = service.store.get("browser-test");
    record.state.progress["prompt-design"] = "mastered";
    record.revision++;
    service.store.save("browser-test", record);
    await page.reload();
    if (info.project.name === "mobile")
      await page.getByRole("button", { name: /查看 05 章/ }).click();
    await expect(
      page.getByRole("button", { name: "开启章节 · 1 点", exact: true }),
    ).toBeEnabled();
  } finally {
    store.close();
  }
});
for (const { number, chapter, file } of [
  { number: "06", chapter: "agent-loop", file: "loop-failures.md" },
  {
    number: "07",
    chapter: "state-machines-workflows",
    file: "deterministic-vs-model-steps.md",
  },
  {
    number: "08",
    chapter: "planning-reflection",
    file: "reflection-and-completion.md",
  },
  { number: "09", chapter: "context-engineering", file: "caching-boundary.md" },
  {
    number: "10",
    chapter: "document-ingestion",
    file: "dedup-update-provenance.md",
  },
  {
    number: "11",
    chapter: "retrieval-basics",
    file: "filtering-and-quality.md",
  },
  { number: "12", chapter: "rag", file: "error-attribution.md" },
  {
    number: "13",
    chapter: "retrieval-optimization",
    file: "freshness-and-eval.md",
  },
  { number: "14", chapter: "session-state", file: "restart-and-migration.md" },
  {
    number: "15",
    chapter: "long-term-memory",
    file: "deletion-and-privacy.md",
  },
  { number: "16", chapter: "human-collaboration-ux", file: "user-feedback.md" },
  {
    number: "17",
    chapter: "agent-frameworks",
    file: "debugging-and-selection.md",
  },
  { number: "18", chapter: "mcp-client", file: "transports-and-auth.md" },
  { number: "19", chapter: "mcp-server", file: "compatibility-testing.md" },
  {
    number: "20",
    chapter: "reusable-skills",
    file: "content-vs-permission.md",
  },
  { number: "21", chapter: "multi-agent", file: "aggregation-failure-cost.md" },
  {
    number: "22",
    chapter: "multimodal-realtime",
    file: "realtime-and-cost.md",
  },
  {
    number: "23",
    chapter: "environment-execution",
    file: "sandbox-and-artifacts.md",
  },
  {
    number: "24",
    chapter: "security-permissions",
    file: "privacy-engineering.md",
  },
  { number: "25", chapter: "evaluation", file: "adversarial-testing.md" },
  {
    number: "26",
    chapter: "tracing-debugging",
    file: "log-privacy-feedback.md",
  },
  {
    number: "27",
    chapter: "reliable-execution",
    file: "scheduled-background.md",
  },
  {
    number: "28",
    chapter: "deployment",
    file: "release-monitoring-rollback.md",
  },
  {
    number: "29",
    chapter: "cost-latency-model-strategy",
    file: "adaptation-finetuning-boundary.md",
  },
  { number: "30", chapter: "capstone-build", file: "implementation.md" },
  {
    number: "31",
    chapter: "capstone-diagnose",
    file: "acceptance-delivery.md",
  },
]) {
  test(`chapter ${number} interview passes and feedback links to textbook anchors`, async ({
    page,
  }) => {
    const { store, service } = await fixture(page, correct, "fresh");
    try {
      service.view("browser-test");
      const record = store.get("browser-test");
      record.state.progress[chapter] = "learning";
      record.revision++;
      store.save("browser-test", record);

      await page.goto(`/#/read/${chapter}/${file}`);
      await expect(page.locator("article h1")).toContainText(number);
      await page
        .getByRole("link", { name: "进入 AI 面试", exact: true })
        .click();
      await page.getByRole("button", { name: "开始面试", exact: true }).click();
      await finish(page);
      await expect(page.locator(".result-badge")).toContainText("完全掌握");
      expect(service.view("browser-test").state.progress[chapter]).toBe(
        "mastered",
      );
      await page.reload();
      await expect(page.locator(".feedback-row")).toHaveCount(3);
      const resultUrl = page.url();
      for (let i = 0; i < 3; i++) {
        const row = page.locator(".feedback-row").nth(i);
        await row.locator("summary").click();
        const link = row.getByRole("link", { name: "查看对应教材" });
        const href = await link.getAttribute("href");
        expect(href).toContain(`/read/${chapter}/`);
        const anchor = new URLSearchParams(href!.split("?")[1]).get("anchor");
        expect(anchor).toBeTruthy();
        await link.click();
        await expect(page.locator(`[id="${anchor}"]`)).toBeInViewport();
        await page.goto(resultUrl);
      }
    } finally {
      store.close();
    }
  });
}
test("incremental feedback is visible before the final result and disappears safely after interruption", async ({
  page,
}) => {
  const { store, service } = await fixture(page, correct, "fresh");
  try {
    // A controllable browser stream, paired with real HTTP SSE timing tests in server/api.test.ts.
    await page.addInitScript(() => {
      const original = window.fetch.bind(window);
      (window as any).finishTestStream = undefined;
      window.fetch = async (input, init) => {
        const cmd =
          typeof init?.body === "string" ? JSON.parse(init.body) : undefined;
        if (cmd?.type !== "answer") return original(input, init);
        const encoder = new TextEncoder();
        return new Response(
          new ReadableStream({
            start(controller) {
              (window as any).appendTestFeedback = (text: string) => {
                controller.enqueue(
                  encoder.encode(
                    `data: ${JSON.stringify({ type: "feedback", session: cmd.session, turn: cmd.turn, text })}\n\n`,
                  ),
                );
              };
              controller.enqueue(
                encoder.encode(
                  `data: ${JSON.stringify({ type: "feedback", session: cmd.session, turn: cmd.turn, text: "你已区分了模型与应用" })}\n\n`,
                ),
              );
              (window as any).finishTestStream = async (interrupt = false) => {
                if (interrupt) {
                  controller.close();
                  return;
                }
                const response = await original(input, init);
                controller.enqueue(
                  new Uint8Array(await response.arrayBuffer()),
                );
                controller.close();
              };
            },
          }),
          { headers: { "Content-Type": "text/event-stream" } },
        );
      };
    });
    await begin(page);
    await submit(page);
    await expect(page.getByRole("textbox", { name: "你的回答" })).toHaveValue(
      "",
      { timeout: 1000 },
    );
    await expect(page.locator(".message.user")).toHaveCount(1);
    await expect(page.locator(".message.user")).toContainText("本题回答");
    await expect(
      page.getByRole("status", { name: "面试官正在回复" }),
    ).toContainText("你已区分了模型与应用");
    expect(service.view("browser-test").state.session!.question).toBe(0);
    await expect(
      page.getByRole("button", { name: "评估中…", exact: true }),
    ).toBeDisabled();
    await page.evaluate(() =>
      (window as any).appendTestFeedback("逐段反馈\n".repeat(60) + "最新一句"),
    );
    await expect(page.locator(".streaming")).toContainText("最新一句");
    await expect(page.locator(".stream-cursor")).toBeInViewport();
    await expect
      .poll(() =>
        page
          .locator(".stream-cursor")
          .evaluate(
            (el) =>
              el.getBoundingClientRect().bottom <=
              innerHeight - (matchMedia("(max-width: 760px)").matches ? 56 : 0),
          ),
      )
      .toBe(true);
    // 阅读旧消息时暂停跟随，回到底部后恢复；新提交也会主动跟随。
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.evaluate(() => new Promise(requestAnimationFrame));

    await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
    await page.evaluate(() =>
      (window as any).appendTestFeedback("逐段反馈\n".repeat(65) + "再来一句"),
    );
    await expect(page.locator(".streaming")).toContainText("再来一句");
    await expect(page.locator(".stream-cursor")).not.toBeInViewport();
    await page.locator(".stream-cursor").scrollIntoViewIfNeeded();
    await page.evaluate(() => new Promise(requestAnimationFrame));
    await page.evaluate(() =>
      (window as any).appendTestFeedback("逐段反馈\n".repeat(80) + "恢复跟随"),
    );
    await expect(page.locator(".stream-cursor")).toBeInViewport();
    await page.evaluate(() => (window as any).finishTestStream());
    await expect(page.getByText("主问题 2 / 3", { exact: true })).toBeVisible();
    await submit(page, "第二题草稿");
    await expect(page.locator(".streaming")).toBeVisible();
    await page.evaluate(() => (window as any).finishTestStream(true));
    await expect(page.getByRole("alert")).toContainText("连接中断");
    await expect(page.locator(".streaming")).toHaveCount(0);
    await expect(page.locator(".message.user")).toHaveCount(1);
    await expect(page.getByRole("textbox", { name: "你的回答" })).toHaveValue(
      "第二题草稿",
    );
    expect(service.view("browser-test").state.session!.question).toBe(1);
  } finally {
    store.close();
  }
});
test("pending server acknowledgement replaces the local answer without duplicates", async ({
  page,
}) => {
  let release!: () => void;
  const pending = new Promise<void>((resolve) => {
    release = resolve;
  });
  const { store, service } = await fixture(
    page,
    async (...args) => {
      await pending;
      return correct(...args);
    },
    "fresh",
  );
  try {
    await begin(page);
    await submit(page, "待确认但立即显示的回答");
    await expect(page.getByRole("textbox", { name: "你的回答" })).toHaveValue(
      "",
      { timeout: 1000 },
    );
    await expect(page.locator(".message.user")).toHaveCount(1);
    await expect
      .poll(() => service.view("browser-test").state.session?.pending?.answer)
      .toBe("待确认但立即显示的回答");
    await page
      .locator(".answer-tools")
      .getByRole("button", { name: "核对状态", exact: true })
      .click();
    await expect(page.locator(".message.user")).toHaveCount(1);
    await expect(page.getByRole("textbox", { name: "你的回答" })).toHaveValue(
      "",
    );
    release();
    await expect(page.getByText("主问题 2 / 3", { exact: true })).toBeVisible();
    await expect(page.locator(".message.user")).toHaveCount(1);
  } finally {
    release();
    store.close();
  }
});
test("lost final response does not carry the answer into the next question", async ({
  page,
}) => {
  const { store, service } = await fixture(page, correct, "fresh", true);
  try {
    await begin(page);
    await submit(page, "已提交的回答");
    await expect
      .poll(() => service.view("browser-test").state.session!.question)
      .toBe(1);
    await page
      .locator(".answer-tools")
      .getByRole("button", { name: "核对状态", exact: true })
      .click();
    await expect(page.getByText("主问题 2 / 3", { exact: true })).toBeVisible();
    await expect(page.getByRole("textbox", { name: "你的回答" })).toHaveValue(
      "",
    );
    expect(
      service.view("browser-test").state.session!.submissions,
    ).toHaveLength(1);
  } finally {
    store.close();
  }
});
test("model errors preserve answers and recovery does not duplicate feedback", async ({
  page,
}) => {
  let failed = false;
  const grade: Grade = async (...args) => {
    if (!failed) {
      failed = true;
      args[3]?.("尚未完成的反馈");
      throw new Error("provider_error");
    }
    return correct(...args);
  };
  const { store } = await fixture(page, grade, "fresh");
  try {
    await begin(page);
    await submit(page, "保留这份回答");
    await expect(page.getByText("回答已保存", { exact: true })).toBeVisible();
    await expect(page.locator(".message.feedback")).toHaveCount(0);
    await page.reload();
    await page.getByRole("button", { name: "恢复面试", exact: true }).click();
    await expect(page.getByText("主问题 2 / 3", { exact: true })).toBeVisible();
    await expect(page.locator(".message.user")).toHaveCount(1);
    await expect(page.locator(".message.feedback")).toHaveCount(1);
  } finally {
    store.close();
  }
});
test("gaps produce one follow-up, retain passage and link to the correct lesson", async ({
  page,
}) => {
  const { store } = await fixture(
    page,
    async (spec, i, a, stream) => ({
      ...(await correct(spec, i, a, stream)),
      points: spec.questions[i].points.map((p) => ({
        id: p.id,
        status: i === 1 ? "insufficient" : "met",
        evidence: i === 1 ? "" : a,
      })),
    }),
    "fresh",
  );
  try {
    await begin(page);
    await submit(page);
    await expect(page.getByText("主问题 2 / 3", { exact: true })).toBeVisible();
    await submit(page);
    await expect(
      page.getByText("本题剩余追问 0 次", { exact: true }),
    ).toBeVisible();
    await submit(page);
    await expect(page.getByText("主问题 3 / 3", { exact: true })).toBeVisible();
    await submit(page);
    await expect(page.locator(".result-badge")).toContainText(
      "已通过 · 待补齐",
    );
    await page.getByLabel("筛选考查状态").selectOption("insufficient");
    await expect(page.locator(".feedback-row")).toHaveCount(1);
    await page.getByRole("link", { name: "开始补学" }).click();
    await expect(page).toHaveURL(
      /llm-foundations\/model-selection-basics.md\?anchor=/,
    );
    await expect(
      page.locator("#设计一个足够小但有代表性的比较"),
    ).toBeInViewport();
  } finally {
    store.close();
  }
});

test("reset cancellation preserves the interview and confirmation clears its draft", async ({
  page,
}, info) => {
  const { store, service } = await fixture(page, correct, "fresh");
  try {
    await begin(page);
    await submit(page, "已完成的第一题");
    await expect(page.getByText("主问题 2 / 3", { exact: true })).toBeVisible();
    await page
      .getByRole("textbox", { name: "你的回答" })
      .fill("尚未提交的草稿");
    const session = service.view("browser-test").state.session!.id;
    if (process.env.RESET_EVIDENCE) {
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({
        path: `${resetEvidence}/Codex-fixture-${info.project.name}-active.png`,
      });
    }
    await page.getByRole("button", { name: "重置面试", exact: true }).click();
    const dialog = page.getByRole("dialog", { name: "重置本次面试？" });
    await expect(dialog).toContainText(
      "本次回答与反馈将从当前会话移除，技能点和已取得的通行资格保留。",
    );
    if (process.env.RESET_EVIDENCE)
      await page.screenshot({
        path: `${resetEvidence}/Codex-fixture-${info.project.name}-confirm.png`,
      });
    await dialog.getByRole("button", { name: "取消", exact: true }).click();
    await expect(dialog).toHaveCount(0);
    await expect(page.getByRole("textbox", { name: "你的回答" })).toHaveValue(
      "尚未提交的草稿",
    );
    expect(service.view("browser-test").state.session!.id).toBe(session);
    await page.getByRole("button", { name: "重置面试", exact: true }).click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "确认重置", exact: true })
      .click();
    await expect(
      page.getByRole("button", { name: "开始面试", exact: true }),
    ).toBeVisible();
    expect(service.view("browser-test").state.session).toBeUndefined();
    expect(
      await page.evaluate(
        (id) => sessionStorage.getItem(`agent-atlas:live-draft:${id}`),
        session,
      ),
    ).toBeNull();
    await page.reload();
    await expect(
      page.getByRole("button", { name: "开始面试", exact: true }),
    ).toBeVisible();
    await page.getByRole("button", { name: "开始面试", exact: true }).click();
    await expect(page.getByText("主问题 1 / 3", { exact: true })).toBeVisible();
    await expect(page.getByRole("textbox", { name: "你的回答" })).toHaveValue(
      "",
    );
    await expect(page.locator(".message.user, .message.feedback")).toHaveCount(
      0,
    );
    expect(service.view("browser-test").state.session!.id).not.toBe(session);
  } finally {
    store.close();
  }
});

test("resetting a completed interview preserves rewards and passage", async ({
  page,
}, info) => {
  const { store, service } = await fixture(page, correct, "fresh");
  try {
    await begin(page);
    await finish(page);
    if (process.env.RESET_EVIDENCE) {
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({
        path: `${resetEvidence}/Codex-fixture-${info.project.name}-result.png`,
      });
    }
    const before = service.view("browser-test").state;
    const progress = structuredClone(before.progress);
    const rewards = [...before.rewards];
    const balance = before.balance;
    await page.getByRole("button", { name: "重置面试", exact: true }).click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "确认重置", exact: true })
      .click();
    await expect(
      page.getByRole("button", { name: "开始面试", exact: true }),
    ).toBeVisible();
    const after = service.view("browser-test").state;
    expect(after.session).toBeUndefined();
    expect(after.progress).toEqual(progress);
    expect(after.rewards).toEqual(rewards);
    expect(after.balance).toBe(balance);
    await page.reload();
    await expect(page.locator(".balance strong")).toHaveText(String(balance));
    await expect(
      page.getByRole("button", { name: "开始面试", exact: true }),
    ).toBeVisible();
  } finally {
    store.close();
  }
});

test("reset is disabled during grading and available after grading fails", async ({
  page,
}) => {
  let release!: () => void;
  const pending = new Promise<void>((resolve) => {
    release = resolve;
  });
  const { store, service } = await fixture(
    page,
    async () => {
      await pending;
      throw new Error("provider_error");
    },
    "fresh",
  );
  try {
    await begin(page);
    await submit(page, "需要重置的回答");
    await expect
      .poll(() => service.view("browser-test").state.session?.pending?.answer)
      .toBe("需要重置的回答");
    await expect(
      page.getByRole("button", { name: "重置面试", exact: true }),
    ).toBeDisabled();
    release();
    await expect(page.getByText("回答已保存", { exact: true })).toBeVisible();
    await expect(
      page.getByRole("button", { name: "重置面试", exact: true }),
    ).toBeEnabled();
    await page.getByRole("button", { name: "重置面试", exact: true }).click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "确认重置", exact: true })
      .click();
    await expect(
      page.getByRole("button", { name: "开始面试", exact: true }),
    ).toBeVisible();
    expect(service.view("browser-test").state.session).toBeUndefined();
  } finally {
    release();
    store.close();
  }
});
