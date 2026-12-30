import { useState, type ReactNode } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  ChevronDown,
  CircleHelp,
  RotateCcw,
  X,
} from "lucide-react";
import type { Coverage, DemoState } from "../types";
import { chapterById } from "../catalog";
import { readRoute } from "../routing";
import type { LiveMeta } from "../live-types";
const labels: Record<Coverage, string> = {
  met: "已达标",
  unmet: "未达标",
  insufficient: "证据不足",
  unasked: "未考查",
};
export function ResultPage({
  state,
  live,
  resetAction,
}: {
  state: DemoState;
  live: LiveMeta;
  resetAction?: ReactNode;
}) {
  const [filter, setFilter] = useState("all");
  const s = state.session;
  const chapterId = s?.chapterId ?? "tool-calling";
  const chapter = chapterById(chapterId);
  if (!s || s.phase !== "completed")
    return (
      <main className="empty-page">
        <h1>反馈还未生成</h1>
        <a className="button primary" href={`#/interview?chapter=${chapterId}`}>
          继续面试 <ArrowRight size={15} />
        </a>
      </main>
    );
  const practice = s.scenario === "practice";
  const failed = s.outcome === "failed";
  const mastered = s.outcome === "mastered";
  const weak = s.feedback.find((f) => f.status !== "met");
  const title = practice
    ? failed
      ? "本次练习未通过"
      : mastered
        ? "本次练习全部达标"
        : "本次练习通过"
    : failed
      ? "未通过"
      : mastered
        ? "完全掌握"
        : "已通过 · 待补齐";
  return (
    <main className="result-page">
      <div className="result-topbar">
        <a className="back-link" href={`#/map?chapter=${chapterId}`}>
          <ArrowLeft size={15} /> 返回地图
        </a>
        {resetAction}
      </div>
      <div className="result-intro">
        <span className="eyebrow">
          {chapter?.number} / {practice ? "练习反馈" : "面试反馈"}
        </span>
        <div className="result-title">
          <h1>{chapter?.label}</h1>
          <span className={`tag result-badge ${failed ? "red" : "green"}`}>
            {failed ? <X size={13} /> : <Check size={13} />} {title}
          </span>
        </div>
        <p className="result-summary">
          {practice
            ? "练习仅用于复习，原有进度保留。"
            : failed
              ? "回顾薄弱点后，可免费再试。"
              : mastered
                ? "这一章已掌握，继续探索下一个节点。"
                : "已获得通行资格，继续补齐薄弱点。"}
        </p>
        {live && <p className="small muted">得分 {live.score ?? "—"} / 100</p>}
        <div className="result-actions">
          {weak ? (
            <a
              className="button primary"
              href={`#${readRoute(weak.path, weak.anchor)}`}
            >
              开始补学 <ArrowRight size={15} />
            </a>
          ) : (
            <a className="button primary" href={`#/map?chapter=${chapterId}`}>
              回到技能地图 <ArrowRight size={15} />
            </a>
          )}
          <a className="button" href={`#/interview?chapter=${chapterId}`}>
            <RotateCcw size={14} />
            {mastered || practice ? "自愿练习" : "再次面试"}
          </a>
        </div>
        {s.awarded && (
          <p className="reward-note">
            <Check size={13} /> 首次通过 · 奖励 +2 点已入账
          </p>
        )}
        {practice && (
          <p className="retained-note">
            长期进度：
            {state.progress[chapterId] === "mastered"
              ? "已掌握"
              : "已通过 · 待补齐"}{" "}
            · 保留已通过资格
          </p>
        )}
      </div>
      <section className="feedback-section">
        <div className="feedback-heading">
          <h2>
            考查反馈 <span>{s.feedback.length}</span>
          </h2>
          <label className="sr-only" htmlFor="coverage-filter">
            筛选考查状态
          </label>
          <select
            id="coverage-filter"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            <option value="all">全部状态</option>
            {Object.entries(labels).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </div>
        <div className="feedback-list">
          {s.feedback
            .filter((f) => filter === "all" || f.status === filter)
            .map((f) => (
              <details key={f.topic} className="feedback-row">
                <summary>
                  <span className={`coverage-badge ${f.status}`}>
                    {f.status === "met" ? (
                      <Check size={13} />
                    ) : f.status === "unmet" ? (
                      <X size={13} />
                    ) : (
                      <CircleHelp size={13} />
                    )}{" "}
                    {labels[f.status]}
                  </span>
                  <span className="feedback-topic">
                    <strong>{f.topic}</strong>
                    <span>{f.summary}</span>
                  </span>
                  <span className="detail-label">
                    详情 <ChevronDown size={13} />
                  </span>
                </summary>
                <div className="feedback-detail">
                  <div>
                    <h3>你的回答</h3>
                    <p className="quoted-answer">{f.answer || "尚无回答"}</p>
                  </div>
                  <div>
                    <h3>考查依据</h3>
                    <p>{f.criterion}</p>
                    <a href={`#${readRoute(f.path, f.anchor)}`}>
                      查看对应教材 <ArrowRight size={13} />
                    </a>
                  </div>
                </div>
              </details>
            ))}
          {!s.feedback.some((f) => filter === "all" || f.status === filter) && (
            <p className="empty-filter">
              本轮没有“{labels[filter as Coverage]}”记录。
            </p>
          )}
        </div>
      </section>
    </main>
  );
}
