import {
  Children,
  isValidElement,
  useEffect,
  useId,
  useState,
  type ReactNode,
} from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeSlug from "rehype-slug";
import { hasDocument } from "../catalog";
import { conceptsForChapter } from "../concepts";
import { loadChapterDocuments } from "../lesson-content";
import { go, readRoute } from "../routing";
type MdNode = {
  type: string;
  value?: string;
  children?: MdNode[];
  data?: Record<string, unknown>;
};
// 仅放行教材已有的空锚点；其余 Markdown HTML 不参与渲染。
function stableAnchors() {
  return (tree: MdNode) => {
    const walk = (n: MdNode) => {
      const raw =
        n.type === "paragraph" && n.children?.every((c) => c.type === "html")
          ? n.children.map((c) => c.value).join("")
          : "";
      if (/^<a id="[\w-]+"><\/a>$/.test(raw)) {
        n.children = [{ type: "text", value: "\u200b" }];
        n.data = {
          hName: "span",
          hProperties: {
            id: raw.match(/id="([\w-]+)"/)![1],
            className: "lesson-anchor",
          },
        };
      } else n.children?.forEach(walk);
    };
    walk(tree);
  };
}
function Mermaid({ source }: { source: string }) {
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  const [svg, setSvg] = useState("");
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let live = true;
    import("mermaid")
      .then(async ({ default: m }) => {
        m.initialize({
          startOnLoad: false,
          securityLevel: "strict",
          theme: "dark",
          fontFamily: "system-ui",
        });
        const r = await m.render(`diagram${id}`, source);
        if (live) setSvg(r.svg);
      })
      .catch(() => {
        if (live) setFailed(true);
      });
    return () => {
      live = false;
    };
  }, [source, id]);
  return failed ? (
    <div className="diagram">
      <p>流程图未能加载，保留源码供阅读。</p>
      <pre>{source}</pre>
    </div>
  ) : svg ? (
    <div
      className="diagram"
      role="img"
      aria-label="工具调用的请求、执行和结果回传流程"
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  ) : (
    <div className="diagram muted">正在加载流程图…</div>
  );
}
function download(path: string, source: string) {
  const blob = new Blob([source], {
    type: "text/plain;charset=utf-8",
  });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = path.split("/").pop()!;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function LessonMarkdown({
  source,
  path,
  onConcept,
}: {
  source: string;
  path: string;
  onConcept: (id: string) => void;
}) {
  const concepts = conceptsForChapter(path.split("/")[1]);
  const [downloadFailed, setDownloadFailed] = useState(false);
  const downloadExample = async (target: string) => {
    setDownloadFailed(false);
    try {
      const documents = await loadChapterDocuments(target.split("/")[1]);
      const example = documents[target];
      if (typeof example !== "string") throw new Error("未找到示例文件");
      download(target, example);
    } catch {
      setDownloadFailed(true);
    }
  };
  return (
    <>
      {downloadFailed && <p role="alert">示例下载失败，请重试。</p>}
      <Markdown
        remarkPlugins={[remarkGfm, stableAnchors]}
        rehypePlugins={[rehypeSlug]}
        skipHtml
        components={{
          a: ({ href, children }) => {
            if (!href) return <span>{children}</span>;
            if (/^https?:\/\//.test(href))
              return (
                <a href={href} target="_blank" rel="noopener noreferrer">
                  {children}
                  <span className="sr-only">（新标签页）</span>
                </a>
              );
            const url = new URL(href, `https://lesson.local/${path}`);
            const target = decodeURIComponent(url.pathname.slice(1));
            const anchor = decodeURIComponent(url.hash.slice(1));
            if (target.endsWith(".py") && hasDocument(target))
              return (
                <button
                  className="inline-link"
                  onClick={() => void downloadExample(target)}
                >
                  {children} ↓
                </button>
              );
            if (target.startsWith("content/") && target.endsWith(".md"))
              return <a href={`#${readRoute(target, anchor)}`}>{children}</a>;
            return <a href="#/map">{children}</a>;
          },
          strong: ({ children }) => {
            const text = Children.toArray(children)
              .filter((c) => typeof c === "string")
              .join("");
            const concept = concepts.find((c) => c.aliases.includes(text));
            return concept ? (
              <button
                className="concept-word"
                onClick={() => onConcept(concept.id)}
              >
                {children}
              </button>
            ) : (
              <strong>{children}</strong>
            );
          },
          table: ({ children }) => (
            <div className="table-scroll">
              <table>{children}</table>
            </div>
          ),
          pre: ({ children }) => {
            const code = Children.toArray(children)[0];
            if (
              isValidElement<{ className?: string; children: ReactNode }>(
                code,
              ) &&
              code.props.className === "language-mermaid"
            )
              return <Mermaid source={String(code.props.children)} />;
            return <pre>{children}</pre>;
          },
        }}
      >
        {source}
      </Markdown>
    </>
  );
}
