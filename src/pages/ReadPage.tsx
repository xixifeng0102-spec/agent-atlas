import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Check,
  List,
  X,
} from "lucide-react";
import {
  bonusPath,
  chapterById,
  documentPath,
  hasDocument,
  previewPath,
} from "../catalog";
import { conceptDocument, conceptsForChapter } from "../concepts";
import { canReadBonus, eligibility, type Action } from "../demo";
import { loadChapterDocuments, type LessonDocuments } from "../lesson-content";
import { go, qoderLoginHref, readRoute } from "../routing";
import type { DemoState } from "../types";
import { LessonMarkdown } from "../components/LessonMarkdown";
import { Modal } from "../components/Modal";
import { ChapterDetail } from "../components/ChapterDetail";
import { assessmentFor } from "../chapter-assessments";
export function ReadPage({
  path,
  anchor,
  state,
  guest = false,
  canSignIn = false,
  dispatch,
}: {
  path: string;
  anchor: string;
  state: DemoState;
  guest?: boolean;
  canSignIn?: boolean;
  dispatch: (a: Action) => void;
}) {
  const [, directoryId, ...segments] = path.split("/");
  const file = segments.join("/");
  const bonusNumber =
    directoryId === "bonus" ? /^b(\d+)\.md$/.exec(file)?.[1] : undefined;
  const chapter = chapterById(
    bonusNumber ? `bonus:B${bonusNumber}` : directoryId,
  );
  const bonus = chapter?.kind === "bonus";
  const concepts = conceptsForChapter(chapter?.id ?? "");
  const [conceptId, setConceptId] = useState("");
  const [toc, setToc] = useState(false);
  const [anchorVisit, setAnchorVisit] = useState(0);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [material, setMaterial] = useState<{
    chapterId: string;
    documents: LessonDocuments | null;
  }>();
  const concept = concepts.find((c) => c.id === conceptId);
  const conceptChapter = concept && chapterById(concept.owner);
  const access = eligibility(chapter?.id || "", state);
  const allowed =
    bonus && chapter
      ? !guest && canReadBonus(chapter.id, state)
      : guest
        ? path === previewPath(chapter)
        : access.canEnter;
  const published =
    bonus && chapter ? !!bonusPath(chapter) : guest || access.published;
  const hasLesson = file.endsWith(".md") && hasDocument(path);
  const reference =
    /^content\/reference\/[\w-]+\.md$/.test(path) && hasDocument(path);
  const chapterId =
    reference || (allowed && published && hasLesson) ? directoryId : undefined;
  useEffect(() => {
    if (!chapterId) return;
    let active = true;
    loadChapterDocuments(chapterId).then(
      (documents) => {
        if (active) setMaterial({ chapterId, documents });
      },
      () => {
        if (active) setMaterial({ chapterId, documents: null });
      },
    );
    return () => {
      active = false;
    };
  }, [chapterId, loadAttempt]);
  const current = material?.chapterId === chapterId ? material : undefined;
  const source = current?.documents?.[path];
  useEffect(() => {
    setToc(false);
    setConceptId("");
    if (!source) return;
    const frame = requestAnimationFrame(() => {
      if (anchor) {
        const el = document.getElementById(anchor);
        el?.scrollIntoView({ block: "start" });
        if (el) {
          el.setAttribute("tabindex", "-1");
          el.focus({ preventScroll: true });
        }
      } else window.scrollTo(0, 0);
    });
    return () => cancelAnimationFrame(frame);
  }, [path, anchor, anchorVisit, source]);
  if (reference)
    return source ? (
      <main className="chapter-outline">
        <a className="back-link" href="#/map">
          <ArrowLeft size={15} /> 返回地图
        </a>
        <article className="lesson">
          <LessonMarkdown
            key={path}
            source={source}
            path={path}
            onConcept={setConceptId}
          />
        </article>
      </main>
    ) : (
      <main className="empty-page" aria-live="polite">
        <h1>{current ? "参考文档暂时无法加载" : "正在加载参考文档"}</h1>
        {current && (
          <button
            onClick={() => {
              setMaterial(undefined);
              setLoadAttempt((attempt) => attempt + 1);
            }}
          >
            重试
          </button>
        )}
      </main>
    );
  if (!chapter)
    return (
      <main className="empty-page">
        <h1>未找到章节</h1>
        <a href="#/map">返回地图</a>
      </main>
    );
  if (!allowed)
    return (
      <main className="gate-page">
        <a className="back-link" href={`#/map?chapter=${chapter.id}`}>
          <ArrowLeft size={15} /> 返回地图
        </a>
        <ChapterDetail chapter={chapter} state={state} guest={guest} />
      </main>
    );
  if (!published)
    return (
      <main className="chapter-outline">
        <a className="back-link" href={`#/map?chapter=${chapter.id}`}>
          <ArrowLeft size={15} /> 返回地图
        </a>
        <span className="eyebrow">章节 {chapter.number}</span>
        <h1>{chapter.label}</h1>
        <div className="tag-row">
          <span
            className={`tag ${state.progress[chapter.id] === "mastered" ? "green" : ""}`}
          >
            {state.progress[chapter.id] === "mastered"
              ? "已掌握"
              : state.progress[chapter.id] === "passed"
                ? "已通过 · 待补齐"
                : "已解锁"}
          </span>
          <span className="tag">教材待补充</span>
        </div>
        <p className="muted">{chapter.goal}</p>
        <h2>章节目录</h2>
        <p className="small muted">正文与考核待开放，以下为已有课程规划。</p>
        <ol>
          {chapter.sections.map((section) => (
            <li key={section.file}>
              <h3>{section.title}</h3>
              <p>{section.scope}</p>
            </li>
          ))}
        </ol>
      </main>
    );
  if (!hasLesson || (current?.documents && !source))
    return (
      <main className="empty-page">
        <h1>这一节尚未发布</h1>
        <a href={`#/map?chapter=${chapter.id}`}>查看章节</a>
      </main>
    );
  if (!source)
    return (
      <main className="empty-page" aria-live="polite">
        <h1>{current ? "教材暂时无法加载" : "正在加载教材"}</h1>
        {current && (
          <button
            onClick={() => {
              setMaterial(undefined);
              setLoadAttempt((attempt) => attempt + 1);
            }}
          >
            重试
          </button>
        )}
      </main>
    );
  if (bonus)
    return (
      <main className="chapter-outline">
        <a className="back-link" href={`#/map?chapter=${chapter.id}`}>
          <ArrowLeft size={15} /> 返回地图
        </a>
        <article className="lesson">
          <LessonMarkdown
            key={path}
            source={source}
            path={path}
            onConcept={setConceptId}
          />
        </article>
      </main>
    );
  const index = chapter.sections.findIndex((s) => s.file === file);
  const next = chapter.sections[index + 1];
  const directory = (
    <>
      <div className="eyebrow">章节 {chapter.number}</div>
      <h2>{chapter.label}</h2>
      <nav aria-label="章节目录">
        {(guest ? chapter.sections.slice(0, 1) : chapter.sections).map(
          (s, i) => (
            <a
              key={s.file}
              className={s.file === file ? "current" : ""}
              href={`#${readRoute(documentPath(chapter.id, s.file))}`}
            >
              <span className="section-index">
                {state.read.includes(documentPath(chapter.id, s.file)) ? (
                  <Check size={13} />
                ) : (
                  String(i + 1).padStart(2, "0")
                )}
              </span>
              <span>{s.title}</span>
            </a>
          ),
        )}
      </nav>
      {!guest && (
        <div className="toc-foot">
          <BookOpen size={14} />
          <span>
            {
              chapter.sections.filter((s) =>
                state.read.includes(documentPath(chapter.id, s.file)),
              ).length
            }{" "}
            / {chapter.total} 已读
          </span>
        </div>
      )}
    </>
  );
  return (
    <main className="reading-page">
      <aside className="reading-toc">{directory}</aside>
      <div className="reading-main">
        <div className="reading-bar">
          <a href={`#/map?chapter=${chapter.id}`}>
            <ArrowLeft size={14} /> 技能地图
          </a>
          <span>
            {chapter.number} /{" "}
            {index >= 0
              ? `${String(index + 1).padStart(2, "0")} · ${chapter.total} 节`
              : "章节导读"}
          </span>
          <button className="mobile-toc" onClick={() => setToc(true)}>
            <List size={16} />
            目录
          </button>
        </div>
        <article className="lesson">
          <LessonMarkdown
            key={path}
            source={source}
            path={path}
            onConcept={setConceptId}
          />
        </article>
        {(!guest || canSignIn) && (
          <div className="reading-actions">
            {guest ? (
              <a className="button primary" href={qoderLoginHref()}>
                登录后继续学习 <ArrowRight size={15} />
              </a>
            ) : (
              <>
                <button
                  className={state.read.includes(path) ? "" : "primary"}
                  onClick={() => dispatch({ type: "read", path })}
                >
                  {state.read.includes(path) ? (
                    <>
                      <Check size={16} /> 已读
                    </>
                  ) : (
                    "标记已读"
                  )}
                </button>
                {next ? (
                  <a
                    className="button"
                    href={`#${readRoute(documentPath(chapter.id, next.file))}`}
                  >
                    下一节 <ArrowRight size={15} />
                  </a>
                ) : assessmentFor(chapter.id) ? (
                  <a
                    className="button primary"
                    href={`#/interview?chapter=${chapter.id}`}
                  >
                    进入 AI 面试 <ArrowRight size={15} />
                  </a>
                ) : (
                  <span className="muted small">
                    本章考核待开放，暂不能取得后续章节的前置通行资格。
                  </span>
                )}
              </>
            )}
          </div>
        )}
      </div>
      <aside className="concept-rail">
        {concepts.length > 0 && (
          <>
            <span className="eyebrow">探索关联</span>
            <h3>把概念连起来</h3>
          </>
        )}
        {concepts.map((c) => (
          <button key={c.id} onClick={() => setConceptId(c.id)}>
            {c.name}
            <ArrowUpRight size={13} />
          </button>
        ))}
        {assessmentFor(chapter.id) && (
          <a
            className="button interview-shortcut"
            href={`#/interview?chapter=${chapter.id}`}
          >
            AI 面试 <ArrowRight size={14} />
          </a>
        )}
      </aside>
      {toc && (
        <Modal title="章节目录" onClose={() => setToc(false)}>
          <div className="drawer-toc">{directory}</div>
        </Modal>
      )}
      {concept && (
        <Modal
          title={concept.name}
          onClose={() => setConceptId("")}
          className="concept-modal"
        >
          <span className="eyebrow">概念关联</span>
          <p className="concept-definition">{concept.definition}</p>
          <h3>课程中的位置</h3>
          <button
            className="resource-link"
            onClick={() => {
              setConceptId("");
              if (
                path === conceptDocument(concept) &&
                anchor === concept.anchor
              ) {
                setAnchorVisit((visit) => visit + 1);
                return;
              }
              go(readRoute(conceptDocument(concept), concept.anchor));
            }}
          >
            {conceptChapter?.number} · {conceptChapter?.label}
            <ArrowUpRight size={16} />
          </button>
          <h3>继续探索</h3>
          <a
            className="resource-link"
            href={concept.resource}
            target="_blank"
            rel="noopener noreferrer"
          >
            {concept.resourceName}
            <ArrowUpRight size={16} />
          </a>
        </Modal>
      )}
    </main>
  );
}
