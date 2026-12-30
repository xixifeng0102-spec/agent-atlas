import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  CornerDownLeft,
  MessageSquare,
  RotateCcw,
  Send,
  Sparkles,
} from "lucide-react";
import { eligibility, isPassed, type Action } from "../demo";
import { scenarioLabels } from "../interview-data";
import { assessmentFor, questionsFor } from "../chapter-assessments";
import { chapterById } from "../catalog";
import { go } from "../routing";
import type { DemoState, Scenario } from "../types";
import type { Fault } from "../components/DemoPanel";
export function InterviewPage({
  state,
  dispatch,
  scenario,
  fault,
  clearFault,
  saved,
  chapterId = "tool-calling",
}: {
  state: DemoState;
  dispatch: (a: Action) => void;
  scenario: Scenario;
  fault: Fault;
  clearFault: () => void;
  saved: boolean;
  chapterId?: string;
}) {
  const [draft, setDraft] = useState("");
  const bottom = useRef<HTMLDivElement>(null);
  const s = state.session;
  const chapter = chapterById(chapterId);
  const definition = assessmentFor(chapterId);
  const questions = questionsFor(chapterId);
  useEffect(() => {
    bottom.current?.scrollIntoView({
      block: "nearest",
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
  }, [s?.messages.length, s?.phase]);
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
  if (!eligibility(chapterId, state).canRead)
    return (
      <main className="empty-page">
        <WrenchPlaceholder />
        <h1>先开启{chapter.label}章节</h1>
        <p className="muted">阅读后，来这里检验自己的理解。</p>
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
          <ArrowLeft size={15} /> 返回学习
        </a>
        <div className="intro-icon">
          <MessageSquare size={28} />
        </div>
        <span className="eyebrow">{chapter.number} / 模拟面试</span>
        <h1>说说你的理解。</h1>
        <p>{definition.summary}</p>
        <div className="intro-facts">
          <span>3 个主问题</span>
          <span>文字作答</span>
          <span>可中途离开</span>
        </div>
        <p className="demo-disclosure">
          脚本演示 · 预设结果：{scenarioLabels[scenario]}
          <br />
          <span>不根据输入判分</span>
        </p>
        {scenario === "practice" && !isPassed(state.progress[chapterId]) ? (
          <p className="notice">
            自愿练习需先通过。可在演示设置载入已掌握示例。
          </p>
        ) : (
          <button
            className="primary"
            onClick={() =>
              dispatch({
                type: "start",
                scenario,
                chapter: chapterId,
                id: crypto.randomUUID(),
              })
            }
          >
            {scenario === "practice" ? "开始练习" : "开始模拟面试"}
            <ArrowRight size={16} />
          </button>
        )}
        {s?.phase === "completed" && (
          <a className="text-button" href="#/result">
            查看上次反馈
          </a>
        )}
      </main>
    );
  const paused = s.phase === "uncertain" || s.phase === "paused";
  const submit = () => {
    if (!draft.trim() || paused) return;
    dispatch({
      type: "answer",
      answer: draft,
      id: crypto.randomUUID(),
      fault: fault === "normal" ? undefined : fault,
    });
    clearFault();
    setDraft("");
  };
  return (
    <main className="interview-page">
      <div className="interview-heading">
        <a className="back-link" href={`#/map?chapter=${chapterId}`}>
          <ArrowLeft size={15} /> 地图
        </a>
        <span className="eyebrow">
          {chapter.number} / {chapter.label}
        </span>
        <span className="tag">模拟面试</span>
      </div>
      <div className="session-status">
        <span>
          主问题 {s.question + 1} / {questions.length}
        </span>
        <div className="progress-dashes">
          {questions.map((_, i) => (
            <i key={i} className={i <= s.question ? "filled" : ""} />
          ))}
        </div>
        <span>
          {s.question === 1 ? `本题剩余追问 ${1 - s.followups} 次` : "主问题"}
        </span>
      </div>
      <div className="conversation" aria-label="面试对话" aria-live="polite">
        {s.messages.map((m) => (
          <div key={m.id} className={`message ${m.role}`}>
            <div className="message-avatar">
              {m.role === "assistant" ? <Sparkles size={15} /> : "你"}
            </div>
            <div className="message-body">
              <span className="message-role">
                {m.role === "assistant" ? "面试官 · 脚本" : "你的回答"}
              </span>
              <p>{m.text}</p>
            </div>
          </div>
        ))}
        <div ref={bottom} />
      </div>
      {paused ? (
        <div className={`pause-notice ${s.phase}`} role="status">
          <h2>{s.phase === "uncertain" ? "保存待确认" : "面试已暂停"}</h2>
          <p>
            {s.phase === "uncertain"
              ? "回答已留在本地，尚未确认提交。"
              : "回答已留在本地，等待继续处理。"}
            {!saved && "浏览器存储不可用，刷新将丢失记录。"}
          </p>
          <button
            className="primary"
            onClick={() => dispatch({ type: "resume" })}
          >
            <RotateCcw size={15} />
            {s.phase === "uncertain" ? "核对并继续" : "恢复面试"}
          </button>
          <span className="small muted">模拟状态 · 恢复不会重复计次</span>
        </div>
      ) : (
        <form
          className="answer-form"
          onSubmit={(e) => {
            e.preventDefault();
            submit();
          }}
        >
          <label className="sr-only" htmlFor="answer">
            你的回答
          </label>
          <textarea
            id="answer"
            placeholder={s.followups ? "继续回答这个追问…" : "用自己的话回答…"}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
                e.preventDefault();
                submit();
              }
            }}
          />
          <div className="answer-tools">
            <button
              type="button"
              className="text-button"
              onClick={() => setDraft(definition.sampleAnswer)}
            >
              填入示例
            </button>
            <span className="save-hint">
              {saved ? (
                <>
                  <Check size={12} /> 已提交内容保存在本机
                </>
              ) : (
                "当前无法保存到本机"
              )}
            </span>
            <button type="submit" className="primary" disabled={!draft.trim()}>
              提交 <Send size={14} />
            </button>
          </div>
        </form>
      )}
    </main>
  );
}
function WrenchPlaceholder() {
  return <MessageSquare className="muted" size={32} />;
}
