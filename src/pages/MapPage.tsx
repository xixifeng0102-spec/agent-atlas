import { FlowEdge } from "../components/FlowEdge";
import { ChapterDetail } from "../components/ChapterDetail";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type Dispatch,
  type SetStateAction,
} from "react";
import {
  ReactFlow,
  ReactFlowProvider,
  Controls,
  Handle,
  Position,
  MarkerType,
  useReactFlow,
  type NodeProps,
  type Node,
  type Edge,
} from "@xyflow/react";
import {
  layoutSkillTree,
  SKILL_WIDTH as NODE_WIDTH,
  SKILL_HEIGHT as NODE_HEIGHT,
  ORIGIN_ID,
} from "../skillTreeLayout";
import {
  BookOpen,
  BrainCircuit,
  Braces,
  Check,
  CircleDot,
  Code2,
  Compass,
  GitBranch,
  Layers,
  LockKeyhole,
  Maximize,
  Network,
  Search,
  ShieldCheck,
  Wrench,
  ArrowUpRight,
  Database,
  FileText,
  MessagesSquare,
  Plug,
  Server,
  Terminal,
  Users,
  AudioLines,
  Gauge,
  ScanSearch,
  Rocket,
  Route,
  Workflow,
  type LucideIcon,
} from "lucide-react";
import { catalog, chapters, chapterById, prerequisites } from "../catalog";
import {
  canReadBonus,
  eligibility,
  isPassed,
  nodeStatus,
  type Action,
} from "../demo";
import { go } from "../routing";
import { recommendLearningPath, type LearningPath } from "../learningOrder";
import type { Chapter, DemoState } from "../types";
import "@xyflow/react/dist/style.css";
import "./MapPage.css";
type SkillData = {
  chapter: Chapter;
  status: string;
  selected: boolean;
  unlocking: boolean;
  recommended: boolean;
  onUnlockEnd: () => void;
  choose: () => void;
};
const chapterIcons: Record<string, LucideIcon> = {
  "agent-overview": Compass,
  "llm-foundations": BrainCircuit,
  "prompt-design": Braces,
  "model-api-structured-output": Code2,
  "tool-calling": Wrench,
  "agent-loop": GitBranch,
  "state-machines-workflows": Workflow,
  "planning-reflection": Route,
  "context-engineering": Layers,
  "document-ingestion": FileText,
  "retrieval-basics": Search,
  rag: BookOpen,
  "retrieval-optimization": ScanSearch,
  "session-state": Database,
  "long-term-memory": BrainCircuit,
  "human-collaboration-ux": MessagesSquare,
  "agent-frameworks": Layers,
  "mcp-client": Plug,
  "mcp-server": Server,
  "reusable-skills": Wrench,
  "multi-agent": Users,
  "multimodal-realtime": AudioLines,
  "environment-execution": Terminal,
  "security-permissions": ShieldCheck,
  evaluation: Check,
  "tracing-debugging": ScanSearch,
  "reliable-execution": Workflow,
  deployment: Rocket,
  "cost-latency-model-strategy": Gauge,
  "capstone-build": Code2,
  "capstone-diagnose": ScanSearch,
  "bonus:B1": Layers,
  "bonus:B2": Network,
  "bonus:B3": Plug,
  "bonus:B4": Workflow,
  "bonus:B5": AudioLines,
  "bonus:B6": BrainCircuit,
  "bonus:B7": Server,
};
function SkillNode({ data }: NodeProps<Node<SkillData>>) {
  const Icon = chapterIcons[data.chapter.id] || BookOpen;
  const stateLabel =
    data.chapter.kind === "bonus"
      ? data.status === "learning"
        ? "可选读"
        : "待通过关联章"
      : data.status === "mastered"
        ? "已掌握"
        : data.status === "passed"
          ? "已通过，待补齐"
          : data.status === "learning"
            ? "可学习，已解锁"
            : data.status === "ready"
              ? "可解锁，尚未解锁"
              : data.status === "preview"
                ? "可预览"
                : "未解锁";
  return (
    <button
      className={`skill-node ${data.status} ${data.selected ? "selected" : ""} ${data.unlocking ? "unlocking" : ""} ${data.recommended ? "recommended" : ""}`}
      onClick={data.choose}
      aria-label={`${data.chapter.number} ${data.chapter.label}`}
      aria-pressed={data.selected}
      aria-description={`${stateLabel}${data.recommended ? "，推荐路径" : ""}`}
    >
      <Handle type="target" position={Position.Top} />
      <span className="node-number">{data.chapter.number}</span>
      <span
        className="node-orb"
        onAnimationEnd={(event) => {
          if (event.animationName === "node-unlock") data.onUnlockEnd();
        }}
      >
        <Icon size={24} strokeWidth={1.5} />
        {data.status === "mastered" ? (
          <span className="node-mark">
            <Check size={10} />
          </span>
        ) : data.status === "locked" ? (
          <span className="node-mark">
            <LockKeyhole size={9} />
          </span>
        ) : data.status === "ready" ? (
          <span className="node-ready-dot" aria-hidden="true" />
        ) : data.status === "learning" ? (
          <span className="node-mark">
            <CircleDot size={10} />
          </span>
        ) : null}
      </span>
      <span className="node-label">{data.chapter.label}</span>
      <Handle type="source" position={Position.Bottom} />
    </button>
  );
}
function OriginNode() {
  return (
    <div
      className="tree-origin"
      role="img"
      aria-label="学习起点，连接可独立进入的章节，不是解锁条件"
    >
      <span className="origin-symbol">
        <Compass size={24} strokeWidth={1.5} />
      </span>
      <span>学习起点</span>
      <Handle type="source" position={Position.Bottom} />
    </div>
  );
}
const nodeTypes = { skill: SkillNode, origin: OriginNode };
const edgeTypes = { flow: FlowEdge };

function Graph({
  state,
  guest = false,
  dispatch,
  selected,
  unlockRequested = false,
  path,
  setPath,
}: {
  state: DemoState;
  guest?: boolean;
  dispatch: (a: Action) => void | Promise<void>;
  selected: string;
  unlockRequested?: boolean;
  path: LearningPath | null;
  setPath: Dispatch<SetStateAction<LearningPath | null>>;
}) {
  const [search, setSearch] = useState("");
  const completedSignature = chapters
    .filter((c) => isPassed(state.progress[c.id]))
    .map((c) => c.id)
    .join(",");
  // 解锁、查看和缩放不换路线；只在通过章节或重置进度时向后补充。
  useEffect(() => {
    setPath((previous) =>
      previous &&
      previous.completionKey !== `${state.mode}:${completedSignature}`
        ? recommendLearningPath(
            chapters,
            catalog.edges,
            state,
            previous.anchor,
            true,
          )
        : previous,
    );
  }, [completedSignature, state.mode]);
  const [unlocking, setUnlocking] = useState("");
  const [announcement, setAnnouncement] = useState("");
  const unlockGuard = useRef(false);
  const requestHandled = useRef(false);
  const endUnlock = () => {
    unlockGuard.current = false;
    setUnlocking("");
  };
  const [relations, setRelations] = useState(false);
  const [bonus, setBonus] = useState(() => selected.startsWith("bonus:"));
  const [detail, setDetail] = useState(
    () => !window.matchMedia("(max-width: 760px)").matches,
  );
  const graphRef = useRef<HTMLElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const flow = useReactFlow();
  const viewRef = useRef<"start" | "current" | "all">("start");
  const chapter = chapterById(selected) || chapterById("tool-calling")!;
  const choose = (id: string) => {
    setSearch("");
    setDetail(true);
    go(`/map?chapter=${id}`);
  };
  const visible = bonus ? catalog.nodes : chapters;
  const { nodes, edges, ranks } = useMemo(() => {
    const layout = layoutSkillTree(visible, catalog.edges);
    const nodes: Node[] = visible.map((c) => {
      const p = layout.positions.get(c.id)!;
      return {
        id: c.id,
        type: "skill",
        width: NODE_WIDTH,
        height: NODE_HEIGHT,
        position: p,
        draggable: false,
        focusable: false,
        data: {
          chapter: c,
          status:
            c.kind === "bonus"
              ? !guest && canReadBonus(c.id, state)
                ? "learning"
                : "locked"
              : guest
                ? "preview"
                : nodeStatus(c.id, state),
          selected: c.id === chapter.id,
          unlocking: unlocking === c.id,
          recommended: path?.nodeIds.includes(c.id) ?? false,
          onUnlockEnd: endUnlock,
          choose: () => choose(c.id),
        },
      };
    });
    nodes.unshift({
      id: ORIGIN_ID,
      type: "origin",
      position: layout.positions.get(ORIGIN_ID)!,
      width: NODE_WIDTH,
      height: NODE_HEIGHT,
      data: {},
      draggable: false,
      focusable: false,
    });
    const ids = new Set(visible.map((c) => c.id));
    const edges: Edge[] = catalog.edges
      .filter(
        (e) =>
          ids.has(e.from) &&
          ids.has(e.to) &&
          (e.kind === "study" ||
            (e.kind === "bonus" && bonus) ||
            (e.kind === "reference" && relations)),
      )
      .map((e, i) => {
        const recommended =
          path?.edges.some(
            (edge) =>
              edge.from === e.from && edge.to === e.to && e.kind === "study",
          ) ?? false;
        const active = e.to === chapter.id || e.from === chapter.id;
        const spanning =
          layout.ranks.get(e.to)! - layout.ranks.get(e.from)! > 1;
        return {
          id: `${i}-${e.from}-${e.to}`,
          source: e.from,
          target: e.to,
          type: "flow",
          data: { recommended },
          className: recommended
            ? "flow-recommended"
            : active
              ? "flow-active"
              : spanning
                ? "flow-idle flow-distant"
                : "flow-idle",
          markerEnd: {
            type: MarkerType.ArrowClosed,
            width: 14,
            height: 14,
            color: recommended ? "#f477c4" : active ? "#b5c4ed" : "#606774",
          },
          style: {
            stroke: recommended ? "#f477c4" : active ? "#91a5cd" : "#454b56",
            strokeWidth: recommended ? 4 : active ? 1.5 : 1,
            strokeDasharray: e.kind === "study" ? undefined : "5 5",
            opacity: recommended || active ? 1 : spanning ? 0.22 : 0.65,
          },
          zIndex: active ? 1 : 0,
        };
      });
    layout.roots.forEach((id) =>
      edges.push({
        id: `entry-${id}`,
        source: ORIGIN_ID,
        target: id,
        type: "flow",
        className: "flow-entry",
        ariaLabel: "学习入口导航，不是章节前置",
        style: { stroke: "#75849c", strokeWidth: 1.5, opacity: 0.75 },
      }),
    );
    return { nodes, edges, ranks: layout.ranks };
  }, [state, guest, chapter.id, bonus, relations, path, unlocking]);
  const fit = (
    mode: "start" | "current" | "all" = "current",
    duration = 250,
  ) => {
    viewRef.current = mode;
    const mobile = window.matchMedia("(max-width: 760px)").matches;
    const ids = new Set([chapter.id]);
    let level = [chapter.id];
    for (let depth = 0; depth < (mobile ? 1 : 2); depth++) {
      level = level.flatMap(prerequisites);
      level.forEach((id) => ids.add(id));
    }
    const focus =
      mode === "all"
        ? nodes
        : mode === "start"
          ? nodes.filter(
              (n) =>
                n.id === ORIGIN_ID ||
                (mobile
                  ? ranks.get(n.id)! <= (window.innerHeight >= 800 ? 2 : 1) &&
                    Math.abs(n.position.x + NODE_WIDTH / 2) <= 208
                  : ranks.get(n.id)! <= 3),
            )
          : nodes.filter((n) => ids.has(n.id));
    const box = graphRef.current?.getBoundingClientRect();
    if (!box || !focus.length) return;
    const left = Math.min(...focus.map((n) => n.position.x));
    const right = Math.max(...focus.map((n) => n.position.x + NODE_WIDTH));
    const top = Math.min(...focus.map((n) => n.position.y));
    const bottom = Math.max(...focus.map((n) => n.position.y + NODE_HEIGHT));
    const header = mobile ? 160 : window.innerWidth <= 1150 ? 176 : 144;
    const footer = mobile ? 128 : 104;
    const zoom = Math.min(
      (box.width - (mobile ? 32 : 96)) / (right - left),
      Math.max(120, box.height - header - footer) / (bottom - top),
      mode === "all" ? 1 : 1.2,
    );
    void flow.setViewport(
      {
        zoom,
        x: box.width / 2 - ((left + right) / 2) * zoom,
        y:
          header +
          (box.height - header - footer) / 2 -
          ((top + bottom) / 2) * zoom,
      },
      {
        duration: matchMedia("(prefers-reduced-motion: reduce)").matches
          ? 0
          : duration,
      },
    );
  };
  const fitRef = useRef(fit);
  fitRef.current = fit;
  const unlockChapter = async () => {
    if (guest || unlockGuard.current || !eligibility(chapter.id, state).canOpen)
      return;
    unlockGuard.current = true;
    try {
      await dispatch({ type: "open", chapter: chapter.id });
    } catch {
      unlockGuard.current = false;
      return;
    }
    fitRef.current("current", 0);
    if (window.matchMedia("(max-width: 760px)").matches) setDetail(false);
    setUnlocking(chapter.id);
    setAnnouncement(`${chapter.label}已解锁，可学习`);
  };
  useEffect(() => {
    if (!unlocking) return;
    const timer = window.setTimeout(
      endUnlock,
      matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 1500,
    );
    return () => window.clearTimeout(timer);
  }, [unlocking]);
  useEffect(() => {
    if (!unlockRequested) {
      requestHandled.current = false;
      return;
    }
    if (!flow.viewportInitialized || requestHandled.current) return;
    requestHandled.current = true;
    unlockChapter();
    go(`/map?chapter=${chapter.id}`);
  }, [unlockRequested, flow.viewportInitialized, chapter.id]);
  useEffect(() => {
    if (!flow.viewportInitialized || !graphRef.current) return;
    let frame = 0;
    const recenter = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => fitRef.current(viewRef.current, 0));
    };
    // 仅响应窗口尺寸变化；选中章节及开关详情栏不重新取景。
    window.addEventListener("resize", recenter);
    recenter();
    return () => {
      window.removeEventListener("resize", recenter);
      cancelAnimationFrame(frame);
    };
  }, [flow.viewportInitialized, bonus]);
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (
        event.key !== "/" ||
        event.metaKey ||
        event.ctrlKey ||
        event.altKey ||
        target?.closest(
          "input, textarea, select, [contenteditable], [role='dialog']",
        )
      )
        return;
      event.preventDefault();
      searchRef.current?.focus();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  return (
    <main className={`map-page ${detail ? "has-detail" : ""}`}>
      <div className="map-announcement" role="status" aria-live="polite">
        {announcement}
      </div>
      <section ref={graphRef} className="graph-area" aria-label="技能地图">
        <div className="map-heading">
          <h1>技能地图</h1>
          <p>
            {chapters.length} 章
            {!guest && (
              <>
                {" "}
                <span aria-hidden="true">/</span>{" "}
                {
                  chapters.filter((c) => nodeStatus(c.id, state) === "mastered")
                    .length
                }{" "}
                已掌握
              </>
            )}
          </p>
        </div>
        {!guest && (
          <div className="legend" aria-label="节点状态图例">
            <span>
              <Check size={12} className="legend-mastered" aria-hidden="true" />
              已掌握
            </span>
            <span>
              <CircleDot
                size={12}
                className="legend-learning"
                aria-hidden="true"
              />
              可学习
            </span>
            <span>
              <i className="dot ready-dot" aria-hidden="true" />
              可解锁
            </span>
            <span>
              <LockKeyhole
                size={12}
                className="legend-locked"
                aria-hidden="true"
              />
              未解锁
            </span>
          </div>
        )}
        <div className="graph-toolbar">
          <label className="search">
            <Search size={16} />
            <input
              ref={searchRef}
              aria-label="搜索章节"
              placeholder="搜索章节"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <kbd>/</kbd>
          </label>
          {search && (
            <div className="search-results">
              {visible
                .filter((c) =>
                  `${c.number}${c.label}${c.title}`
                    .toLowerCase()
                    .includes(search.toLowerCase()),
                )
                .map((c) => (
                  <button key={c.id} onClick={() => choose(c.id)}>
                    {c.number} · {c.label}
                  </button>
                ))}
              {!visible.some((c) =>
                `${c.number}${c.label}${c.title}`
                  .toLowerCase()
                  .includes(search.toLowerCase()),
              ) && <p>没有匹配的章节</p>}
            </div>
          )}
        </div>
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          edgeTypes={edgeTypes}
          nodesConnectable={false}
          nodesDraggable={false}
          minZoom={0.12}
          maxZoom={1.8}
          aria-label="可缩放课程图谱"
        ></ReactFlow>
        <Controls
          showInteractive={false}
          showFitView={false}
          orientation="horizontal"
        />
        <button
          className="recommend-toggle"
          role="switch"
          aria-checked={path !== null}
          onClick={() => {
            if (path) {
              setPath(null);
            } else {
              setPath(
                recommendLearningPath(
                  chapters,
                  catalog.edges,
                  state,
                  chapter.id,
                ),
              );
            }
          }}
        >
          <span className="toggle-track" aria-hidden="true">
            <span />
          </span>
          推荐路径
        </button>
        <div className="graph-bottom">
          <div className="graph-options">
            <button
              className={relations ? "active" : ""}
              aria-pressed={relations}
              onClick={() => setRelations(!relations)}
            >
              知识关联
            </button>
            <button
              className={bonus ? "active" : ""}
              aria-pressed={bonus}
              onClick={() => setBonus(!bonus)}
            >
              Bonus
            </button>
            <button aria-label="查看全图" onClick={() => fit("all")}>
              <Maximize size={15} />
            </button>
            <button
              aria-label="回到起点"
              title="回到起点"
              onClick={() => fit("start")}
            >
              <Compass size={16} />
            </button>
            <button onClick={() => fit()}>定位当前</button>
          </div>
        </div>
        {!detail && (
          <button className="show-detail" onClick={() => setDetail(true)}>
            查看 {chapter.number} 章 <ArrowUpRight size={14} />
          </button>
        )}
      </section>
      {detail && (
        <aside className="chapter-detail" aria-label="章节详情">
          <ChapterDetail
            chapter={chapter}
            state={state}
            guest={guest}
            onUnlock={unlockChapter}
            unlocking={unlocking === chapter.id}
            onClose={() => {
              setDetail(false);
              document
                .querySelector<HTMLButtonElement>(".skill-node.selected")
                ?.focus();
            }}
          />
        </aside>
      )}
    </main>
  );
}
export function MapPage(props: {
  unlockRequested?: boolean;
  guest?: boolean;
  path: LearningPath | null;
  setPath: Dispatch<SetStateAction<LearningPath | null>>;
  state: DemoState;
  dispatch: (a: Action) => void | Promise<void>;
  selected: string;
}) {
  return (
    <ReactFlowProvider>
      <Graph {...props} />
    </ReactFlowProvider>
  );
}
