import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, Send, MessageSquare } from "lucide-react";
import { chapterById } from "../catalog";
import { assessmentFor } from "../chapter-assessments";
import { eligibility } from "../demo";
import {
  liveTurn,
  MAX_ANSWER_LENGTH,
  type LiveCommand,
  type StreamingFeedback,
  type LiveView,
} from "../live-types";
import { go } from "../routing";
import { ResetInterviewButton } from "../components/ResetInterviewButton";

type SubmittedAnswer = { answer: string; turn: string; id: string };

export function LiveInterviewPage({
  view,
  busy,
  streaming,
  send,
  refresh,
  chapterId = "tool-calling",
}: {
  chapterId?: string;
  view: LiveView;
  busy: boolean;
  streaming?: StreamingFeedback;
  send: (c: LiveCommand) => Promise<LiveView>;
  refresh: () => Promise<void>;
}) {
  const s = view.state.session;
  const chapter = chapterById(chapterId);
  const definition = assessmentFor(chapterId);
  const key = `agent-atlas:live-draft:${s?.id ?? "none"}`;
  const [draft, setDraft] = useState("");
  const remaining = MAX_ANSWER_LENGTH - draft.length;
  const [draftTurn, setDraftTurn] = useState("");
  const request = useRef<SubmittedAnswer | undefined>(undefined);
  const [outgoing, setOutgoing] = useState<SubmittedAnswer>();
  const bottom = useRef<HTMLDivElement>(null);
  const followLatest = useRef(true);
  useEffect(() => {
    setDraft("");
    setDraftTurn("");
    request.current = undefined;
    setOutgoing(undefined);
    followLatest.current = true;
    try {
      const saved = JSON.parse(sessionStorage.getItem(key) ?? "null");
      if (
        saved &&
        typeof saved.answer === "string" &&
        typeof saved.id === "string" &&
        typeof saved.turn === "string"
      ) {
        if (!s?.submissions.includes(saved.id) && !s?.pending) {
          setDraft(saved.answer);
          setDraftTurn(saved.turn);
          request.current = saved;
        } else sessionStorage.removeItem(key);
      } else {
        setDraft("");
        request.current = undefined;
      }
    } catch {
      /* 草稿保存不可用时仍可在当前页作答。 */
    }
  }, [key]);
  useEffect(() => {
    const id = request.current?.id;
    if (id && (s?.submissions.includes(id) || s?.pending?.id === id)) {
      setDraft("");
      setDraftTurn("");
      request.current = undefined;
      setOutgoing(undefined);
      try {
        sessionStorage.removeItem(key);
      } catch {}
    }
  }, [key, s?.pending?.id, s?.submissions.join(",")]);
  useEffect(() => {
    const onScroll = () => {
      followLatest.current =
        !!bottom.current &&
        bottom.current.getBoundingClientRect().bottom <=
          window.innerHeight + 80;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [key]);
  useEffect(() => {
    if (!followLatest.current) return;
    const frame = requestAnimationFrame(() => {
      if (followLatest.current)
        bottom.current?.scrollIntoView({ block: "end", behavior: "instant" });
    });
    return () => cancelAnimationFrame(frame);
  }, [s?.messages.length, s?.id, outgoing?.id, busy, streaming?.text]);
  const submit = async () => {
    if (
      !s ||
      !draft.trim() ||
      remaining < 0 ||
      busy ||
      view.processing ||
      draftTurn !== liveTurn(s)
    )
      return;
    const turn = liveTurn(s);
    if (
      !request.current ||
      request.current.answer !== draft.trim() ||
      request.current.turn !== turn
    )
      request.current = { answer: draft.trim(), turn, id: crypto.randomUUID() };
    try {
      sessionStorage.setItem(key, JSON.stringify(request.current));
    } catch {}
    const submitted = request.current;
    followLatest.current = true;
    setOutgoing(submitted);
    setDraft("");
    setDraftTurn("");
    try {
      const result = await send({
        type: "answer",
        session: s.id,
        ...submitted,
      });
      setDraft("");
      setDraftTurn("");
      setOutgoing(undefined);
      request.current = undefined;
      try {
        sessionStorage.removeItem(key);
      } catch {}
      if (result.state.session?.phase === "completed") go("/result");
    } catch {
      setOutgoing(undefined);
      // 收到服务端回执后，回答已经在对话里；只有未确认的提交才退回草稿。
      if (request.current?.id === submitted.id) {
        setDraft(submitted.answer);
        setDraftTurn(submitted.turn);
      }
    }
  };
  if (!chapter || !definition)
    return (
      <main className="empty-page">
        <h1>本章考核待开放</h1>
        <a href={`#/map?chapter=${chapterId}`}>返回地图</a>
      </main>
    );
  if (
    s &&
    s.phase !== "completed" &&
    (s.chapterId ?? "tool-calling") !== chapterId
  )
    return (
      <main className="empty-page">
        <h1>先继续进行中的面试</h1>
        <p>
          尚有一场{chapterById(s.chapterId ?? "tool-calling")?.label}
          面试未结束。
        </p>
        <a
          className="button primary"
          href={`#/interview?chapter=${s.chapterId ?? "tool-calling"}`}
        >
          继续原面试
        </a>
      </main>
    );
  if (!eligibility(chapterId, view.state).canRead)
    return (
      <main className="empty-page">
        <h1>先开启{chapter.label}章节</h1>
        <p>阅读后，来这里检验自己的理解。</p>
        <a className="button primary" href={`#/map?chapter=${chapterId}`}>
          查看章节 <ArrowRight size={16} />
        </a>
      </main>
    );
  if (!s || s.phase === "completed")
    return (
      <main className="interview-intro">
        <a
          className="back-link"
          href={`#/read/${chapterId}/${chapter.sections[0].file}`}
        >
          <ArrowLeft size={15} />
          返回学习
        </a>
        <span className="eyebrow">
          {chapter.number} / {chapter.label}
        </span>
        <h1>把理解说清楚</h1>
        <p>{definition.summary}</p>
        <div className="intro-facts">
          <span>3 个主问题</span>
          <span>每题最多 1 次追问</span>
          <span>随时继续</span>
        </div>
        <details className="small-details">
          <summary>通过标准</summary>
          <p>
            {definition.questions
              .filter((_, i) => i !== 1)
              .map((q) => q.topic)
              .join("、")}
            须达标，至少 2/3 主题达标即通过
          </p>
        </details>
        {!view.configured && <p role="alert">面试暂不可用，请稍后再试</p>}
        <button
          className="primary"
          disabled={busy || !view.configured}
          onClick={() =>
            void send({
              type: "start",
              chapter: chapterId,
              id: crypto.randomUUID(),
            }).catch(() => {})
          }
        >
          {busy ? "正在开始…" : "开始面试"}
          <ArrowRight size={16} />
        </button>
        {s?.phase === "completed" && (
          <a className="text-button" href="#/result">
            查看上次反馈
          </a>
        )}
      </main>
    );
  const waiting = busy || view.processing;
  const showLimitHint = !waiting && remaining <= 300;
  const staleDraft = !!draft && draftTurn !== liveTurn(s);
  const messages =
    outgoing && !s.messages.some((m) => m.id === outgoing.id)
      ? [
          ...s.messages,
          { id: outgoing.id, role: "user" as const, text: outgoing.answer },
        ]
      : s.messages;
  return (
    <main className="interview-page">
      <div className="interview-heading">
        <a className="back-link" href={`#/map?chapter=${chapterId}`}>
          <ArrowLeft size={15} />
          地图
        </a>
        <span className="eyebrow">
          {chapter.number} / {chapter.label}
        </span>
        <ResetInterviewButton
          session={s.id}
          chapter={chapterId}
          disabled={waiting}
          send={send}
        />
      </div>
      <div className="session-status">
        <span>主问题 {s.question + 1} / 3</span>
        <span>本题剩余追问 {1 - s.followups} 次</span>
      </div>
      <div className="conversation" aria-label="面试对话" aria-live="polite">
        {messages.map((m) => (
          <div key={m.id} className={`message ${m.role} ${m.kind ?? ""}`}>
            <div className="message-avatar">
              {m.role === "assistant" ? <MessageSquare size={16} /> : "你"}
            </div>
            <div className="message-body">
              <span className="message-role">
                {m.role === "assistant" ? "面试官" : "你的回答"}
              </span>
              <p>{m.text}</p>
            </div>
          </div>
        ))}
        {busy && (!streaming || streaming.session === s.id) && (
          <div
            className="message assistant streaming"
            role="status"
            aria-label="面试官正在回复"
          >
            <div className="message-avatar">
              <MessageSquare size={16} />
            </div>
            <div className="message-body">
              <span className="message-role">面试官</span>
              <p>
                {streaming?.text || "正在思考…"}
                <span className="stream-cursor" aria-hidden="true" />
              </p>
            </div>
          </div>
        )}
        <div ref={bottom} className="conversation-end" aria-hidden="true" />
      </div>
      {s.pending && !waiting ? (
        <div className="pause-notice" role="status">
          <h2>{waiting ? "正在评估回答…" : "回答已保存"}</h2>
          <p>
            {waiting
              ? "可以离开页面，回来后继续核对。"
              : (view.error ??
                "评分尚未确认，可以恢复。若上次结果未保存，恢复可能重新调用模型。")}
          </p>
          <button
            className="primary"
            disabled={waiting}
            onClick={() =>
              void send({
                type: "resume",
                session: s.id,
                id: crypto.randomUUID(),
              })
                .then((v) => {
                  if (v.state.session?.phase === "completed") go("/result");
                })
                .catch(() => {})
            }
          >
            恢复面试
          </button>
          <button onClick={() => void refresh()}>核对状态</button>
        </div>
      ) : (
        <form
          className="answer-form"
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <label className="sr-only" htmlFor="live-answer">
            你的回答
          </label>
          {staleDraft && (
            <div role="alert">
              <p>题目已更新，这份草稿属于上一题。请核对后重新作答。</p>
              <button
                type="button"
                onClick={() => {
                  setDraft("");
                  setDraftTurn("");
                  request.current = undefined;
                  try {
                    sessionStorage.removeItem(key);
                  } catch {}
                }}
              >
                清除旧草稿
              </button>
            </div>
          )}
          <textarea
            id="live-answer"
            placeholder="用自己的话回答…"
            maxLength={MAX_ANSWER_LENGTH}
            value={draft}
            disabled={waiting || staleDraft}
            aria-describedby={showLimitHint ? "live-answer-hint" : undefined}
            onChange={(e) => {
              setDraft(e.target.value);
              setDraftTurn(liveTurn(s));
            }}
            onKeyDown={(e) => {
              if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
                e.preventDefault();
                void submit();
              }
            }}
          />
          <div className="answer-tools">
            <button
              type="button"
              className="text-button"
              onClick={() => void refresh()}
            >
              核对状态
            </button>
            <span
              className={showLimitHint ? "save-hint answer-limit" : "save-hint"}
              id="live-answer-hint"
            >
              {waiting
                ? "正在回复…"
                : remaining < 0
                  ? `超出 ${-remaining} 字，请删减`
                  : showLimitHint
                    ? `还可输入 ${remaining} 字`
                    : "⌘ / Ctrl + Enter"}
            </span>
            <button
              className="primary"
              type="submit"
              disabled={waiting || staleDraft || !draft.trim() || remaining < 0}
            >
              {waiting ? "评估中…" : "提交"}
              <Send size={14} />
            </button>
          </div>
        </form>
      )}
    </main>
  );
}
