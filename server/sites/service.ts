import { eligibility, isPassed, reduceDemo } from "../../src/demo";
import { hasDocument } from "../../src/catalog";
import { assessmentFor } from "../../src/chapter-assessments";
import { rememberChapterGaps } from "../../src/concepts";
import {
  liveTurn,
  MAX_ANSWER_LENGTH,
  type LiveCommand,
  type LiveView,
  type StreamingFeedback,
} from "../../src/live-types";
import {
  coverage,
  ruleVersion,
  validateAssessment,
  type Grade,
  type Snapshot,
} from "../assessment";
import { LearningWriteConflict, SitesStore } from "./store";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
type Options = {
  model: string;
  configured: boolean;
  specs: Record<string, Snapshot>;
  minIntervalMs?: number;
};
const providerErrors: Record<string, string> = {
  balance_unavailable: "DeepSeek 余额不足，回答已保存。充值后可以恢复。",
  invalid_key: "DeepSeek 密钥不可用，回答已保存。更新服务端配置后恢复。",
};
// DeepSeek 请求上限为 90 秒，留出保存结果和函数重启的时间。
const GRADING_LEASE_MS = 120_000;
async function identityOf(owner: string) {
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(owner),
  );
  return [...new Uint8Array(digest)]
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("")
    .slice(0, 24);
}
export class SitesLiveService {
  private running = new Map<
    string,
    { id: string; payload: string; promise: Promise<LiveView> }
  >();
  private attempts = new Map<string, number[]>();
  constructor(
    public store: SitesStore,
    private grade: Grade,
    private options: Options,
  ) {}
  async view(owner: string): Promise<LiveView> {
    const r = await this.store.get(owner);
    return {
      identity: await identityOf(owner),
      state: r.state,
      revision: r.revision,
      processing:
        this.running.has(owner) || (r.grading?.until ?? 0) > Date.now(),
      configured: this.options.configured,
      meta: {
        model: r.spec?.model ?? this.options.model,
        version: r.spec?.version ?? ruleVersion,
        score: r.score,
        threshold: r.spec?.threshold ?? 67,
        critical: r.spec?.questions
          .filter((q) => q.critical)
          .map((q) => q.topic) ?? ["请求与执行", "重试边界"],
      },
      error: r.error,
    };
  }
  async command(
    owner: string,
    input: LiveCommand,
    onFeedback?: (event: StreamingFeedback) => void,
  ): Promise<LiveView> {
    let command = input;
    let retry = false;
    const resumePayload =
      input.type === "resume" ? JSON.stringify(input) : undefined;
    if (command.type === "resume") {
      const receipt = await this.store.command(owner, command.id);
      if (receipt) {
        if (receipt.payload !== resumePayload)
          throw new ApiError(409, "提交标识已用于其他内容。");
        return this.view(owner);
      }
      const s = (await this.store.get(owner)).state.session;
      if (!s || s.id !== command.session)
        throw new ApiError(409, "会话已变化，请刷新后继续。");
      if (!s.pending) {
        await this.store.putCommand(owner, command.id, resumePayload!, "done");
        return this.view(owner);
      }
      const pending = await this.store.command(owner, s.pending.id);
      // 回执缺失时从已保存的 pending 重建命令，覆盖落库中断的恢复场景。
      command = pending
        ? (JSON.parse(pending.payload) as LiveCommand)
        : {
            type: "answer",
            id: s.pending.id,
            session: s.id,
            turn: liveTurn(s),
            answer: s.pending.answer,
          };
      retry = true;
    }
    const payload = JSON.stringify(command);
    const existing = await this.store.command(owner, command.id);
    if (existing && existing.payload !== payload)
      throw new ApiError(409, "提交标识已用于其他内容。");
    if (existing?.status === "done") return this.view(owner);
    const running = this.running.get(owner);
    if (running) {
      if (!retry && running.id === command.id && running.payload === payload)
        return running.promise;
      throw new ApiError(409, "上一份回答仍在处理中，请稍后核对。");
    }
    if (existing && !retry) return this.view(owner);
    if (command.type !== "answer") return this.simple(owner, command, payload);
    if (this.running.size >= 2)
      throw new ApiError(429, "面试服务正忙，请稍后重试。");
    const now = Date.now();
    const attempts = (this.attempts.get(owner) ?? []).filter(
      (t) => now - t < 3600000,
    );
    if (
      attempts.length >= 60 ||
      (attempts.length &&
        now - attempts.at(-1)! < (this.options.minIntervalMs ?? 1500))
    )
      throw new ApiError(429, "提交过于频繁，请稍后重试。");
    attempts.push(now);
    this.attempts.set(owner, attempts);
    if (resumePayload)
      await this.store.putCommand(owner, input.id, resumePayload, "processing");
    const work = Promise.resolve().then(() =>
      this.answer(
        owner,
        command as Extract<LiveCommand, { type: "answer" }>,
        payload,
        retry,
        onFeedback,
      ),
    );
    this.running.set(owner, { id: command.id, payload, promise: work });
    try {
      await work;
    } finally {
      this.running.delete(owner);
      if (resumePayload)
        await this.store.putCommand(owner, input.id, resumePayload, "done");
    }
    return this.view(owner);
  }
  private async simple(
    owner: string,
    c: Exclude<LiveCommand, { type: "answer" }>,
    payload: string,
  ): Promise<LiveView> {
    // 先占回执再改状态：中断后重试同一命令只会读回当前状态，不会重复扣点。
    const claimed = await this.store.claimCommand(owner, c.id, payload);
    if (!claimed) {
      const existing = await this.store.command(owner, c.id);
      if (existing && existing.payload !== payload)
        throw new ApiError(409, "提交标识已用于其他内容。");
      return this.view(owner);
    }
    try {
      const r = await this.store.get(owner);
      if ((r.grading?.until ?? 0) > Date.now())
        throw new ApiError(409, "上一份回答仍在处理中，请稍后核对。");
      if (r.state.session?.pending && c.type !== "reset")
        throw new ApiError(409, "请先恢复已保存的回答。");
      if (c.type === "reset") {
        if (!r.state.session || r.state.session.id !== c.session)
          throw new ApiError(409, "会话已变化，请刷新后再重置。");
        r.state.session = undefined;
        r.grading = undefined;
        r.spec = undefined;
        r.score = undefined;
        r.error = undefined;
      } else if (c.type === "open") {
        const access = eligibility(c.chapter, r.state);
        if (!access.canOpen && !access.canEnter)
          throw new ApiError(409, "暂不可开启：请核对前置章节与剩余点数。");
        r.state = reduceDemo(r.state, { type: "open", chapter: c.chapter });
      } else if (c.type === "read") {
        const id = c.path.split("/")[1];
        if (!hasDocument(c.path) || !eligibility(id, r.state).canRead)
          throw new ApiError(403, "章节尚不可阅读。");
        r.state = reduceDemo(r.state, { type: "read", path: c.path });
      } else if (c.type === "start") {
        if (!this.options.configured)
          throw new ApiError(503, "请先配置服务端 DeepSeek 密钥。");
        const chapter = c.chapter ?? "tool-calling";
        if (!assessmentFor(chapter))
          throw new ApiError(400, "该章节尚无面试配置。");
        if (!eligibility(chapter, r.state).canRead)
          throw new ApiError(403, "请先开启对应章节并确认教材已发布。");
        if (r.state.session && r.state.session.phase !== "completed")
          throw new ApiError(409, "已有未结束的面试，请继续原会话。");
        const bundle = this.options.specs[chapter];
        if (!bundle) throw new ApiError(400, "该章节尚无面试配置。");
        r.spec = { ...bundle, model: this.options.model };
        r.score = undefined;
        r.error = undefined;
        r.state = reduceDemo(r.state, {
          type: "start",
          chapter,
          scenario: isPassed(r.state.progress[chapter])
            ? "practice"
            : "needs-review",
          id: crypto.randomUUID(),
        });
      } else throw new ApiError(400, "不支持的操作。");
      r.revision++;
      await this.store.save(owner, r);
      await this.store.putCommand(owner, c.id, payload, "done");
    } catch (error) {
      if (error instanceof ApiError || error instanceof LearningWriteConflict)
        await this.store.releaseCommand(owner, c.id);
      throw error;
    }
    return this.view(owner);
  }
  private async answer(
    owner: string,
    c: Extract<LiveCommand, { type: "answer" }>,
    payload: string,
    retry: boolean,
    onFeedback?: (event: StreamingFeedback) => void,
  ): Promise<LiveView> {
    const r = await this.store.get(owner);
    const s = r.state.session;
    const spec = r.spec;
    if (
      !s ||
      !spec ||
      s.id !== c.session ||
      liveTurn(s) !== c.turn ||
      s.phase === "completed"
    )
      throw new ApiError(409, "题目或会话已变化，请核对最新状态后作答。");
    if (s.pending && (!retry || s.pending.id !== c.id))
      throw new ApiError(409, "请先恢复已保存的回答。");
    if ((r.grading?.until ?? 0) > Date.now())
      throw new ApiError(409, "上一份回答仍在处理中，请稍后核对。");
    const chapter = s.chapterId ?? "tool-calling";
    const q = spec.questions[s.question];
    if (!q) throw new ApiError(409, "题目不存在。");
    const answer = c.answer.trim();
    const restoringSavedAnswer = retry && s.pending?.answer === answer;
    if (!answer || (answer.length > MAX_ANSWER_LENGTH && !restoringSavedAnswer))
      throw new ApiError(400, `回答需为 1–${MAX_ANSWER_LENGTH} 字。`);
    if (!s.pending) {
      s.pending = { answer, id: c.id };
      s.phase = "paused";
      s.messages.push({ id: c.id, role: "user", text: answer });
    }
    r.error = undefined;
    const gradingId = crypto.randomUUID();
    r.grading = { id: gradingId, until: Date.now() + GRADING_LEASE_MS };
    r.revision++;
    await this.store.save(owner, r);
    try {
      await this.store.putCommand(owner, c.id, payload, "processing");
      const combined = s.followups
        ? `${s.answers[s.question]}\n\n补答：${answer}`
        : answer;
      const assessment = validateAssessment(
        await this.grade(spec, s.question, combined, (text) =>
          onFeedback?.({
            type: "feedback",
            session: s.id,
            turn: liveTurn(s),
            text,
          }),
        ),
        spec,
        s.question,
        combined,
      );
      const status = coverage(assessment);
      s.answers[s.question] = combined;
      s.feedback[s.question] = {
        topic: q.topic,
        status,
        summary: assessment.summary,
        criterion: q.criterion,
        path: `content/${chapter}/${q.path}`,
        anchor: q.anchor,
        answer: combined,
        missingPoints: assessment.points
          .filter((p) => p.status !== "met")
          .map((p) => p.id),
      };
      s.messages.push({
        id: `${c.id}-feedback`,
        role: "assistant",
        kind: "feedback",
        text: assessment.summary,
      });
      s.submissions.push(c.id);
      s.pending = undefined;
      s.phase = "active";
      const missing = assessment.points.find((p) => p.status !== "met");
      if (missing && s.followups < spec.followupLimit) {
        s.followups++;
        s.messages.push({
          id: `${s.id}-q${s.question}-f${s.followups}`,
          role: "assistant",
          text: q.points.find((p) => p.id === missing.id)!.followup,
        });
      } else if (s.question < spec.questions.length - 1) {
        s.question++;
        s.followups = 0;
        s.messages.push({
          id: `${s.id}-q${s.question}`,
          role: "assistant",
          text: spec.questions[s.question].text,
        });
      } else {
        const count = s.feedback.filter((f) => f.status === "met").length;
        r.score = Math.round((100 * count) / spec.questions.length);
        const critical = spec.questions.every(
          (question, index) =>
            !question.critical || s.feedback[index].status === "met",
        );
        s.phase = "completed";
        s.outcome =
          count === spec.questions.length
            ? "mastered"
            : critical && r.score >= spec.threshold
              ? "passed"
              : "failed";
      }
      r.revision++;
      r.grading = undefined;
      if (s.phase === "completed" && s.outcome !== "failed") {
        s.awarded = !r.state.rewards.includes(chapter);
        if (s.awarded) {
          r.state.balance += 2;
          r.state.rewards.push(chapter);
        }
        if (r.state.progress[chapter] !== "mastered") {
          r.state.progress[chapter] = s.outcome!;
          rememberChapterGaps(r.state, chapter, s);
        }
      }
      await this.store.save(owner, r);
      await this.store.putCommand(owner, c.id, payload, "done", assessment);
    } catch (error) {
      const stored = await this.store.get(owner);
      const session = stored.state.session;
      if (session?.id === c.session && session.submissions.includes(c.id)) {
        // 最终状态已保存，回执写入失败时沿用已提交结果。
        return this.view(owner);
      }
      if (stored.grading?.id !== gradingId || session?.pending?.id !== c.id)
        throw error;
      stored.grading = undefined;
      stored.error =
        providerErrors[error instanceof Error ? error.message : ""] ??
        "评分服务暂时未能完成，回答已保存，不计为答错。可稍后恢复。";
      session.phase = "paused";
      stored.revision++;
      await this.store.save(owner, stored);
      await this.store.putCommand(owner, c.id, payload, "retryable_error");
    }
    return this.view(owner);
  }
}
