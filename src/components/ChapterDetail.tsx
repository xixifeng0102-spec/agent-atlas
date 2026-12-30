import { ArrowUpRight, Check, LockKeyhole, X } from "lucide-react";
import {
  bonusPath,
  bonusReferences,
  chapterById,
  prerequisites,
  documentPath,
  previewPath,
} from "../catalog";
import { canReadBonus, eligibility, isPassed } from "../demo";
import { conceptDocument, prerequisiteStudyHints } from "../concepts";
import { go, readRoute } from "../routing";
import type { Chapter, DemoState } from "../types";
export function ChapterDetail({
  chapter,
  state,
  guest = false,
  onUnlock,
  unlocking = false,
  onClose,
}: {
  chapter: Chapter;
  state: DemoState;
  guest?: boolean;
  onUnlock?: () => void;
  unlocking?: boolean;
  onClose?: () => void;
}) {
  const access = eligibility(chapter.id, state);
  const status = state.progress[chapter.id];
  const preview = guest ? previewPath(chapter) : undefined;
  const bonus = chapter.kind === "bonus";
  const guide = bonusPath(chapter);
  const references = bonus
    ? bonusReferences(chapter.id)
    : prerequisites(chapter.id);
  const bonusAvailable = !!guide && !guest && canReadBonus(chapter.id, state);
  const studyHints =
    guest || bonus ? [] : prerequisiteStudyHints(chapter.id, state);
  return (
    <>
      <div className="detail-top">
        <span className="eyebrow">章节 {chapter.number}</span>
        {onClose && (
          <button
            className="icon-button"
            aria-label="关闭章节详情"
            onClick={onClose}
          >
            <X size={18} />
          </button>
        )}
      </div>
      <h2>{chapter.label}</h2>
      <div className="tag-row">
        {bonus ? (
          <span className="tag">{bonusAvailable ? "可选读" : "拓展选读"}</span>
        ) : (
          !guest && (
            <span className={`tag ${status === "mastered" ? "green" : ""}`}>
              {status === "mastered"
                ? "已掌握"
                : status === "passed"
                  ? "已通过 · 待补齐"
                  : status === "learning"
                    ? "可学习"
                    : access.canOpen
                      ? "可解锁"
                      : "未解锁"}
            </span>
          )
        )}
        {chapter.written < chapter.total || (bonus && !guide) ? (
          <span className="tag">教材待补充</span>
        ) : null}
      </div>
      <p className="chapter-goal">{chapter.goal}</p>
      {references.length > 0 && (
        <div className="prereqs">
          <h3>{bonus ? "通过任一关联章" : "必要前置"}</h3>
          {references.map((id) => (
            <button
              className="prereq"
              key={id}
              onClick={() => go(`/map?chapter=${id}`)}
            >
              {guest ? null : isPassed(state.progress[id]) ? (
                <Check size={14} className="green-text" />
              ) : (
                <LockKeyhole size={13} />
              )}
              <span>
                {chapterById(id)?.number} · {chapterById(id)?.label}
              </span>
              <ArrowUpRight size={13} />
            </button>
          ))}
        </div>
      )}
      {!guest && !access.canEnter && chapter.kind === "core" && (
        <div className="unlock-conditions" aria-label="解锁条件">
          <div>
            <span>前置通行</span>
            <strong className={access.missing.length ? "" : "green-text"}>
              {access.missing.length
                ? `还缺 ${access.missing.length} 章`
                : "已满足"}
            </strong>
          </div>
          <div>
            <span>技能点</span>
            <strong
              className={state.balance >= access.cost ? "green-text" : ""}
            >
              需要 {access.cost} · 剩余 {state.balance}
            </strong>
          </div>
        </div>
      )}
      {!access.published && !bonus && (
        <p className="content-pending small muted">
          正文待补充，可先查看章节目录。
        </p>
      )}
      {!guest && access.reasons.length > 0 && (
        <p className="access-reasons">{access.reasons.join(" · ")}</p>
      )}
      {studyHints.length > 0 && (
        <div className="prereqs">
          <h3>建议补学</h3>
          {studyHints.map((concept) => (
            <a
              className="prereq"
              key={concept.id}
              href={`#${readRoute(conceptDocument(concept), concept.anchor)}`}
            >
              <span>{concept.name}</span>
              <ArrowUpRight size={13} />
            </a>
          ))}
        </div>
      )}
      {bonus ? (
        bonusAvailable &&
        guide && (
          <div className="detail-action">
            <a className="button primary" href={`#${readRoute(guide)}`}>
              阅读拓展 <ArrowUpRight size={16} />
            </a>
          </div>
        )
      ) : guest ? (
        preview && (
          <div className="detail-action">
            <a className="button primary" href={`#${readRoute(preview)}`}>
              预览教材 <ArrowUpRight size={16} />
            </a>
          </div>
        )
      ) : (
        <div className="detail-action">
          {access.canEnter ? (
            <button
              className="primary"
              disabled={unlocking}
              onClick={() =>
                go(
                  readRoute(documentPath(chapter.id, chapter.sections[0].file)),
                )
              }
            >
              {unlocking ? "解锁中…" : access.canRead ? "继续学习" : "进入章节"}{" "}
              <ArrowUpRight size={16} />
            </button>
          ) : (
            <button
              className="primary"
              disabled={!access.canOpen}
              onClick={() =>
                onUnlock
                  ? onUnlock()
                  : go(`/map?chapter=${chapter.id}&unlock=1`)
              }
            >
              {access.canOpen
                ? access.cost
                  ? `开启章节 · ${access.cost} 点`
                  : "免费开启"
                : "暂不可开启"}
            </button>
          )}
        </div>
      )}
      {!bonus && (
        <details className="chapter-catalog">
          <summary>
            章节目录 <span>{chapter.total} 节</span>
          </summary>
          <ol>
            {chapter.sections.map((s, i) => (
              <li key={s.file}>
                {access.canRead ||
                (guest && documentPath(chapter.id, s.file) === preview) ? (
                  <a href={`#${readRoute(documentPath(chapter.id, s.file))}`}>
                    {String(i + 1).padStart(2, "0")} {s.title}
                  </a>
                ) : (
                  <span>
                    {String(i + 1).padStart(2, "0")} {s.title}
                  </span>
                )}
              </li>
            ))}
          </ol>
        </details>
      )}
    </>
  );
}
