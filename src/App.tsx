import { lazy, Suspense, useEffect, useState } from "react";
import { Compass } from "lucide-react";
import { createDemo, type Action } from "./demo";
import { chapterById } from "./catalog";
import { qoderLoginHref, useRoute } from "./routing";
import type { LearningPath } from "./learningOrder";
import { useLiveSession } from "./useLiveSession";
import { LiveInterviewPage } from "./pages/LiveInterviewPage";
import { ResultPage } from "./pages/ResultPage";
import { ResetInterviewButton } from "./components/ResetInterviewButton";
const MapPage = lazy(() =>
  import("./pages/MapPage").then((m) => ({ default: m.MapPage })),
);
const ReadPage = lazy(() =>
  import("./pages/ReadPage").then((m) => ({ default: m.ReadPage })),
);
const guestState = createDemo("fresh");

export default function App() {
  const live = useLiveSession();
  const readOnly = !live.view;
  const state = live.view?.state ?? guestState;
  const route = useRoute();
  const [recommendation, setRecommendation] = useState<LearningPath | null>(
    null,
  );
  const defaultChapter =
    state?.mode === "seeded" ? "tool-calling" : "llm-foundations";
  const bonusReading = route.path.startsWith("/read/bonus/");
  const referenceReading = route.path.startsWith("/read/reference/");
  const standaloneReading = bonusReading || referenceReading;
  const selectedChapter = route.params.get("chapter");
  const contextChapter =
    route.path.startsWith("/read/") && !standaloneReading
      ? route.path.split("/")[2]
      : (selectedChapter?.startsWith("bonus:") ? null : selectedChapter) ||
        state?.session?.chapterId ||
        defaultChapter;
  const contextNode = chapterById(contextChapter);
  const page = route.path.startsWith("/read/")
    ? "read"
    : route.path === "/interview"
      ? "interview"
      : route.path === "/result"
        ? "result"
        : "map";
  useEffect(() => {
    const target = document.querySelector<HTMLElement>("main h1");
    target?.setAttribute("tabindex", "-1");
    target?.focus({ preventScroll: true });
  }, [route.path, readOnly, live.guest]);
  const dispatch = (action: Action): void | Promise<void> => {
    if (!live.view) return;
    if (action.type !== "open" && action.type !== "read") return;
    const work = live
      .send({ ...action, id: crypto.randomUUID() })
      .then(() => {});
    return action.type === "read" ? work.catch(() => {}) : work;
  };
  return (
    <>
      <a
        className="skip-link"
        href="#main-content"
        onClick={(e) => {
          e.preventDefault();
          const main = document.querySelector("main");
          main?.setAttribute("tabindex", "-1");
          main?.focus();
        }}
      >
        跳到主要内容
      </a>
      <header className="site-header">
        <a className="brand" href="#/map">
          <span className="brand-mark">
            <Compass size={20} />
          </span>
          Agent<span>Atlas</span>
        </a>
        <nav className="top-nav" aria-label="主导航">
          <a className={page === "map" ? "current" : ""} href="#/map">
            技能地图
          </a>
          <a
            className={page === "read" ? "current" : ""}
            href={
              standaloneReading
                ? `#${route.path}`
                : `#/read/${contextChapter}/${contextNode?.sections[0]?.file ?? "README.md"}`
            }
          >
            学习空间
          </a>
          <a
            className={
              page === "interview" || page === "result" ? "current" : ""
            }
            href={`#/interview?chapter=${contextChapter}`}
          >
            AI 面试
          </a>
        </nav>
        <div className="header-right">
          {live.guest ? (
            <a className="button" href={qoderLoginHref()}>
              用 Qoder 登录
            </a>
          ) : live.view ? (
            <span className="balance" title="可用于解锁章节的技能点">
              <span>技能点</span>
              <strong>{state.balance}</strong>
            </span>
          ) : null}
        </div>
      </header>
      {live.error && (
        <div className="storage-warning" role="alert">
          <span>{live.error}</span>
          <button onClick={() => void live.refresh()}>核对状态</button>
        </div>
      )}
      <Suspense
        fallback={
          <main className="empty-page muted" aria-live="polite">
            正在打开学习空间…
          </main>
        }
      >
        {page === "map" ? (
          <MapPage
            path={recommendation}
            setPath={setRecommendation}
            unlockRequested={!readOnly && route.params.get("unlock") === "1"}
            state={state}
            guest={readOnly}
            dispatch={dispatch}
            selected={selectedChapter || defaultChapter}
          />
        ) : page === "read" ? (
          <ReadPage
            path={`content/${route.path.slice(6)}`}
            anchor={route.params.get("anchor") || ""}
            state={state}
            guest={readOnly}
            canSignIn={live.guest}
            dispatch={dispatch}
          />
        ) : live.guest ? (
          <main className="empty-page">
            <h1>
              {page === "result" ? "登录后查看面试结果" : "登录后开始 AI 面试"}
            </h1>
            <a className="button primary" href={qoderLoginHref()}>
              用 Qoder 登录
            </a>
          </main>
        ) : !live.view ? (
          <main className="empty-page">
            <h1>{live.error ? "暂时无法读取学习进度" : "正在加载学习进度"}</h1>
            {live.error && <a href="#/map">返回技能地图</a>}
          </main>
        ) : page === "interview" ? (
          <LiveInterviewPage
            chapterId={contextChapter}
            view={live.view}
            busy={live.busy}
            streaming={live.streaming}
            send={live.send}
            refresh={live.refresh}
          />
        ) : (
          <ResultPage
            state={state}
            live={live.view.meta}
            resetAction={
              state.session && (
                <ResetInterviewButton
                  session={state.session.id}
                  chapter={state.session.chapterId ?? "tool-calling"}
                  disabled={live.busy || live.view.processing}
                  send={live.send}
                />
              )
            }
          />
        )}
      </Suspense>
    </>
  );
}
