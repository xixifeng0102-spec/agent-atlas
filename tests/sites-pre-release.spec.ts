import { test, expect, type Page } from "@playwright/test";
import { createMemoryDb } from "../server/sites/memory-db";
import { sitesFixture, metGrade } from "./sites-fixture";
import { assessmentFor } from "../src/chapter-assessments";
import type { Grade } from "../server/assessment";
// 预发布验收证据同样走 ATLAS_EVIDENCE_DIR，避免覆盖已交付界面图。
const evidence = `${process.env.ATLAS_EVIDENCE_DIR ?? "docs/design/evidence"}/AgentAtlas 参赛版预发布验收`;

// 02 没有前置，是免费入口；扣点用例统一用需要 1 点的 03。
const isMobile = (page: Page) => (page.viewportSize()?.width ?? 1440) <= 760;
async function openDetail(page: Page, number: string) {
  await expect(page.getByRole("heading", { name: "技能地图" })).toBeVisible();
  if (isMobile(page))
    await page.getByRole("button", { name: new RegExp(`查看 ${number} 章`) }).click();
  await expect(page.getByRole("complementary", { name: "章节详情" })).toBeVisible();
}

test("two tabs of one account deduct one point once and converge", async ({
  browser,
}, info) => {
  const context = await browser.newContext();
  const { store, owner } = await sitesFixture(context, { barrier: 2 });
  try {
    const record = await store.get(owner);
    record.state.progress["llm-foundations"] = "passed";
    record.state.balance = 3;
    await store.save(owner, record);
    const before = (await store.get(owner)).writeVersion ?? 0;
    const tabs = [await context.newPage(), await context.newPage()];
    for (const tab of tabs) {
      await tab.goto("/#/map?chapter=prompt-design");
      await openDetail(tab, "03");
      await expect(
        tab.getByRole("button", { name: "开启章节 · 1 点", exact: true }),
      ).toBeVisible();
    }
    // 不预设哪个标签页拿到 409：只观察是否恰好出现一次冲突提示。
    const conflicts = tabs.map((tab) =>
      tab
        .getByText("学习进度已更新，请核对后重试。")
        .waitFor({ timeout: 10_000 })
        .then(() => true)
        .catch(() => false),
    );
    await Promise.all(
      tabs.map((tab) =>
        tab
          .getByRole("button", { name: "开启章节 · 1 点", exact: true })
          .click(),
      ),
    );
    expect((await Promise.all(conflicts)).filter(Boolean)).toHaveLength(1);
    for (const tab of tabs) {
      await expect(tab.locator(".balance strong")).toHaveText("2");
      await expect(
        tab.getByRole("button", { name: "03 提示设计", exact: true }),
      ).toHaveClass(/learning/);
    }
    const after = await store.get(owner);
    expect(after.state.balance).toBe(2);
    expect(after.state.progress["prompt-design"]).toBe("learning");
    // 落库只前进一步，说明并发里只有一次写入生效。
    expect((after.writeVersion ?? 0) - before).toBe(1);
    await tabs[0].screenshot({
      path: `${evidence}/${info.project.name}-并发解锁只扣一次点.png`,
      fullPage: true,
    });
  } finally {
    await context.close();
  }
});

test("two accounts on one database keep separate progress and points", async ({
  browser,
}, info) => {
  const database = createMemoryDb();
  const alpha = await browser.newContext();
  const beta = await browser.newContext();
  const a = await sitesFixture(alpha, { owner: "owner-alpha", database });
  const b = await sitesFixture(beta, { owner: "owner-beta", database });
  try {
    const record = await a.store.get(a.owner);
    record.state.progress["llm-foundations"] = "passed";
    record.state.balance = 3;
    await a.store.save(a.owner, record);
    const alphaTab = await alpha.newPage();
    const betaTab = await beta.newPage();
    await alphaTab.goto("/#/map?chapter=prompt-design");
    await openDetail(alphaTab, "03");
    await betaTab.goto("/#/map?chapter=llm-foundations");
    await openDetail(betaTab, "02");
    await alphaTab
      .getByRole("button", { name: "开启章节 · 1 点", exact: true })
      .click();
    await expect(alphaTab.locator(".balance strong")).toHaveText("2");
    await betaTab
      .getByRole("button", { name: "免费开启", exact: true })
      .click();
    await expect(betaTab.locator(".balance strong")).toHaveText("3");
    await expect(
      betaTab.getByRole("button", { name: "03 提示设计", exact: true }),
    ).not.toHaveClass(/learning/);
    const alphaState = (await a.store.get(a.owner)).state;
    const betaState = (await b.store.get(b.owner)).state;
    expect(alphaState.balance).toBe(2);
    expect(alphaState.progress).toEqual({
      "llm-foundations": "passed",
      "prompt-design": "learning",
    });
    expect(betaState.balance).toBe(3);
    expect(betaState.progress).toEqual({ "llm-foundations": "learning" });
    expect(database.tables.learners.map((row) => row.owner_id).sort()).toEqual([
      "owner-alpha",
      "owner-beta",
    ]);
    await alphaTab.screenshot({
      path: `${evidence}/${info.project.name}-双账号数据隔离.png`,
      fullPage: true,
    });
  } finally {
    await alpha.close();
    await beta.close();
  }
});

test("a grading interruption keeps the saved answer and resumes once", async ({
  browser,
}, info) => {
  const context = await browser.newContext();
  let calls = 0;
  const flaky: Grade = async (...args) => {
    if (calls++ === 0) {
      args[3]?.("尚未完成的反馈");
      throw new Error("provider_error");
    }
    return metGrade(...args);
  };
  const { store, owner } = await sitesFixture(context, { grade: flaky });
  try {
    const record = await store.get(owner);
    record.state.progress["llm-foundations"] = "passed";
    record.state.rewards = ["llm-foundations"];
    await store.save(owner, record);
    const page = await context.newPage();
    await page.goto("/#/read/llm-foundations/reasoning-vs-visible-output.md");
    await expect(page.locator("article")).toBeVisible();
    await page.getByRole("link", { name: "进入 AI 面试", exact: true }).click();
    await page.getByRole("button", { name: "开始面试", exact: true }).click();
    const box = page.getByRole("textbox", { name: "你的回答" });
    await expect(box).toBeVisible();
    await box.fill("保留这份回答");
    await page.getByRole("button", { name: "提交", exact: true }).click();
    await expect(page.getByText("回答已保存", { exact: true })).toBeVisible();
    await expect(page.locator(".message.feedback")).toHaveCount(0);
    await page.reload();
    await page.getByRole("button", { name: "恢复面试", exact: true }).click();
    await expect(page.getByText("主问题 2 / 3", { exact: true })).toBeVisible();
    await expect(page.locator(".message.user")).toHaveCount(1);
    await expect(page.locator(".message.feedback")).toHaveCount(1);
    const session = (await store.get(owner)).state.session!;
    expect(session.answers[0]).toContain("保留这份回答");
    expect(session.submissions).toHaveLength(1);
    await page.screenshot({
      path: `${evidence}/${info.project.name}-评分中断后凭已保存回答恢复.png`,
      fullPage: true,
    });
  } finally {
    await context.close();
  }
});

// 面试固定 3 个主问题；用例只断开最后一题的 answer 回执。
const interviewChapter = "llm-foundations";
const questionCount = assessmentFor(interviewChapter)!.questions.length;
const finalQuestion = questionCount - 1;

test("a lost receipt on the final answer replays once and awards once", async (
  { browser },
  info,
) => {
  const context = await browser.newContext();
  let calls = 0;
  const counted: Grade = async (...args) => {
    calls++;
    return metGrade(...args);
  };
  const { store, owner, database, dropped, replay } = await sitesFixture(
    context,
    {
      grade: counted,
      // 故障只落在最后一题的 answer 命令上，前面的 start/read/answer 全部正常返回。
      dropReceipt: (command) =>
        command.type === "answer" && command.question === finalQuestion,
    },
  );
  try {
    expect(questionCount).toBe(3);
    const record = await store.get(owner);
    record.state.balance = 3;
    record.state.rewards = [];
    record.state.progress[interviewChapter] = "learning";
    await store.save(owner, record);
    const page = await context.newPage();
    await page.goto(`/#/read/${interviewChapter}/reasoning-vs-visible-output.md`);
    await page.getByRole("link", { name: "进入 AI 面试", exact: true }).click();
    await page.getByRole("button", { name: "开始面试", exact: true }).click();
    const box = page.getByRole("textbox", { name: "你的回答" });
    await expect(box).toBeVisible();
    const submit = async (text: string) => {
      await box.fill(text);
      await page.getByRole("button", { name: "提交", exact: true }).click();
    };
    await submit("第一题的回答");
    await expect(page.getByText("主问题 2 / 3", { exact: true })).toBeVisible();
    await submit("第二题的回答");
    await expect(page.getByText("主问题 3 / 3", { exact: true })).toBeVisible();
    expect(calls).toBe(2);
    const finalAnswer = "最后一题已落库但回执丢失的回答";
    await submit(finalAnswer);
    // 被断开的必须只有最后一题的 answer 命令，而不是开场或前一题。
    expect(dropped).toHaveLength(1);
    expect(dropped[0].type).toBe("answer");
    expect(dropped[0].question).toBe(finalQuestion);
    expect(dropped[0].followups).toBe(0);
    expect(dropped[0].path).toMatch(/\/api\/live\/command$/);
    // 回执丢失时不假装成功：答案退回输入框，界面只给核对入口。
    await expect(box).toHaveValue(finalAnswer);
    const check = page
      .locator(".answer-tools")
      .getByRole("button", { name: "核对状态", exact: true });
    await expect(check).toBeVisible();
    // 服务端其实已经评完最后一题，第三次评分已经发生。
    expect(calls).toBe(3);
    await check.click();
    await expect(
      page.getByRole("link", { name: "查看上次反馈", exact: true }),
    ).toBeVisible();
    await expect(page.locator(".balance strong")).toHaveText("5");
    await page.getByRole("link", { name: "查看上次反馈", exact: true }).click();
    // 结果页只出现一次入账，说明重发没有把奖励再算一遍。
    await expect(page.locator(".reward-note")).toContainText(
      "首次通过 · 奖励 +2 点已入账",
    );
    await expect(page.locator(".reward-note")).toHaveCount(1);
    // 用完全相同的提交标识重放，函数只回读当前状态，不再评分、不再发奖。
    const response = await replay(dropped[0]);
    expect(response.status).toBe(200);
    const replayed = (await response.json()) as {
      state: { balance: number; session?: { phase?: string } };
    };
    expect(replayed.state.session?.phase).toBe("completed");
    expect(replayed.state.balance).toBe(5);
    expect(calls).toBe(3);
    const state = (await store.get(owner)).state;
    expect(state.balance).toBe(5);
    expect(state.rewards).toEqual([interviewChapter]);
    expect(state.session!.submissions).toHaveLength(questionCount);
    expect(state.session!.submissions).toContain(dropped[0].id);
    expect(state.session!.answers[finalQuestion]).toContain(finalAnswer);
    expect(state.progress[interviewChapter]).toBe("mastered");
    const receipts = database.tables.commands.filter(
      (row) => row.id === dropped[0].id,
    );
    expect(receipts).toHaveLength(1);
    expect(String(receipts[0].status)).toBe("done");
    await page.screenshot({
      path: `${evidence}/${info.project.name}-最后一题回执丢失重放只发一次奖.png`,
      fullPage: true,
    });
  } finally {
    await context.close();
  }
});

test("a guest reads the map, a first section and both reference pages", async ({
  browser,
}, info) => {
  const context = await browser.newContext();
  const live = await sitesFixture(context);
  try {
    live.signOut();
    const page = await context.newPage();
    await page.goto("/#/map");
    await expect(page.getByRole("heading", { name: "技能地图" })).toBeVisible();
    await expect(
      page.getByRole("link", { name: "用 Qoder 登录" }),
    ).toBeVisible();
    await page.goto("/#/read/agent-overview/workflow-vs-agent.md");
    await expect(page.getByRole("link", { name: "预览教材" })).toBeVisible();
    await page.getByRole("link", { name: "预览教材" }).click();
    await expect(page.locator("article h1")).toContainText("01");
    await page.goto("/#/read/reference/outline.md");
    await expect(page.locator("article h1")).toContainText("大纲");
    await page.getByRole("link", { name: "规则 v0.2", exact: true }).click();
    await expect(page).toHaveURL(/#\/read\/reference\/unlock-rules\.md$/);
    await page.getByRole("link", { name: "outline.md", exact: true }).click();
    await expect(page).toHaveURL(/#\/read\/reference\/outline\.md$/);
    await page.screenshot({
      path: `${evidence}/${info.project.name}-访客参考页链路.png`,
      fullPage: true,
    });
  } finally {
    await context.close();
  }
});
