#!/usr/bin/env python3
"""从唯一大纲生成关系图。仅使用 Python 标准库，无需 Node 或第三方包。"""

import argparse
import hashlib
import json
import os
import re
import tempfile
import threading
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = Path(__file__).with_name("knowledge_graph.template.html")
KINDS = {"study", "reference", "bonus"}
VERSION = 1


class GraphError(ValueError):
    pass


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def read_text(path):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise GraphError(f"无法读取 {path.name}：{exc}") from exc


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe_slug(value):
    return bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value))


def content_files(root, slug):
    folder = root / "content" / slug
    files = {}
    if folder.exists():
        if not folder.resolve().is_relative_to(root.resolve()):
            raise GraphError(f"内容目录不能指向项目外：{slug}")
        for path in sorted(folder.rglob("*")):
            relative = path.relative_to(folder)
            if any(p.startswith(".") or p == "__pycache__" for p in relative.parts):
                continue
            if path.is_file() and path.suffix in {".md", ".py"}:
                if not path.resolve().is_relative_to(root.resolve()):
                    raise GraphError(f"内容文件不能指向项目外：{path.name}")
                # 统一换行，避免操作系统差异制造正文变更。
                text = read_text(path).replace("\r\n", "\n")
                files[path.relative_to(root).as_posix()] = {
                    "hash": hashlib.sha256(text.encode()).hexdigest(),
                    "nonempty": bool(text.strip()),
                }
    return files


def ranks_for(nodes, edges):
    ranks = {}
    core = {n["id"] for n in nodes if n["kind"] == "core"}
    parents = {key: set() for key in core}
    for edge in edges:
        if edge["kind"] == "study":
            if edge["from"] not in core or edge["to"] not in core:
                raise GraphError("学习关系只能连接核心章节，Bonus 请使用拓展关系。")
            parents[edge["to"]].add(edge["from"])
    pending = set(core)
    while pending:
        ready = sorted(n for n in pending if parents[n].issubset(ranks))
        if not ready:
            raise GraphError("学习关系存在有向环：" + "、".join(sorted(pending)))
        for node_id in ready:
            ranks[node_id] = max((ranks[p] + 1 for p in parents[node_id]), default=0)
            pending.remove(node_id)
    bonus_rank = max(ranks.values(), default=0) + 1
    ranks.update({n["id"]: bonus_rank for n in nodes if n["kind"] == "bonus"})
    return ranks


def read_current(root):
    text = read_text(root / "outline.md")
    chapters = {}
    slugs = set()
    pattern = r"^### (\d{2,}) · (.*?) — `([^`]+)`\s*$"
    matches = list(re.finditer(pattern, text, re.M))
    if not matches:
        raise GraphError("没有找到章节标题，预期：### 05 · 标题 — `stable-slug`。")
    for index, match in enumerate(matches):
        number, title, slug = match.groups()
        alias = "C" + number
        if alias in chapters or slug in slugs or not safe_slug(slug):
            raise GraphError(f"章节编号或稳定 slug 重复／无效：{number} / {slug}")
        slugs.add(slug)
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[match.end():end].split("\n## ", 1)[0]
        goal = re.search(r"^学习目标：(.*)$", body, re.M)
        sections = []
        for line in body.splitlines():
            if re.match(r"^\| \d+ \|", line):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) != 4 or not re.fullmatch(r"`[a-z0-9-]+\.md`", cells[2]):
                    raise GraphError(f"{alias} section 格式无效：{line}")
                sections.append({"title": cells[1], "file": cells[2].strip("`"), "scope": cells[3]})
        if not goal or not sections:
            raise GraphError(f"{alias} 缺少学习目标或 section 表。")
        if len({s["file"] for s in sections}) != len(sections):
            raise GraphError(f"{alias} 的 section 文件名重复。")
        files = content_files(root, slug)
        written = sum(files.get(f"content/{slug}/{s['file']}", {}).get("nonempty", False) for s in sections)
        chapters[alias] = {
            "id": slug, "number": number, "title": title, "kind": "core",
            "goal": goal.group(1), "sections": sections, "files": files,
            "written": written, "total": len(sections),
        }

    content_root = root / "content"
    if content_root.exists():
        unknown = [p.name for p in content_root.iterdir()
                   if p.is_dir() and not p.name.startswith(".") and p.name not in slugs]
        if unknown:
            raise GraphError("content 中发现未列入大纲的章节目录，请先补充大纲：" + "、".join(sorted(unknown)))

    if text.count("<!-- graph-source:start -->") != 1 or text.count("<!-- graph-source:end -->") != 1:
        raise GraphError("大纲必须恰有一个 graph-source 标记区块。")
    block = text.split("<!-- graph-source:start -->", 1)[1].split("<!-- graph-source:end -->", 1)[0]
    definitions = {}
    raw_edges = []
    for line in block.splitlines():
        line = line.strip()
        if not line or line in {"```mermaid", "```", "flowchart TD"}:
            continue
        node = re.fullmatch(r'([CB]\d+)\["([^"\n]+)"\]', line)
        study = re.fullmatch(r"(C\d+) --> (C\d+)", line)
        relation = re.fullmatch(r"([CB]\d+) -\. (引用|拓展) \.-> ([CB]\d+)", line)
        if node:
            key, label = node.groups()
            if key in definitions:
                raise GraphError(f"Graph 节点重复：{key}")
            definitions[key] = label
        elif study:
            raw_edges.append((*study.groups(), "study"))
        elif relation:
            source, kind, target = relation.groups()
            raw_edges.append((source, target, "reference" if kind == "引用" else "bonus"))
        else:
            raise GraphError(f"不支持的 Graph 语法，请勿静默忽略：{line}")
    if {k for k in definitions if k.startswith("C")} != set(chapters):
        raise GraphError("Graph 中的核心节点必须与大纲章节一一对应。")

    bonuses = {}
    for line in text.splitlines():
        if re.match(r"^\| B\d+ \|", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) != 4 or cells[0] in bonuses:
                raise GraphError("Bonus 表格式无效或编号重复。")
            bonuses[cells[0]] = cells
    if {k for k in definitions if k.startswith("B")} != set(bonuses):
        raise GraphError("Graph 中的 Bonus 必须与 Bonus 表一一对应。")

    nodes = list(chapters.values())
    for alias, cells in bonuses.items():
        # B 标识为持久类别 ID；不得因显示顺序变化而重新编号。
        nodes.append({"id": "bonus:" + alias, "number": alias, "title": cells[1],
                      "kind": "bonus", "goal": cells[3], "sections": [], "files": {},
                      "written": 0, "total": 0})
    aliases = {key: value["id"] for key, value in chapters.items()}
    aliases.update({key: "bonus:" + key for key in bonuses})
    edges = []
    seen = set()
    for source, target, kind in raw_edges:
        if source not in aliases or target not in aliases:
            raise GraphError(f"连线指向未知节点：{source} → {target}")
        if source == target:
            raise GraphError(f"不允许节点连接自身：{source}")
        if kind == "bonus" and not (source.startswith("C") and target.startswith("B")):
            raise GraphError("拓展关系须由核心章指向 Bonus。")
        edge = {"from": aliases[source], "to": aliases[target], "kind": kind}
        key = edge_key(edge)
        if key in seen:
            raise GraphError(f"重复连线：{source} → {target} ({kind})")
        seen.add(key)
        edges.append(edge)
    nodes.sort(key=lambda n: (n["kind"] != "core", int(n["number"].lstrip("B"))))
    edges.sort(key=edge_key)
    ranks_for(nodes, edges)
    content = {"nodes": nodes, "edges": edges}
    return {"schema_version": VERSION, "label": "工作目录", "captured_at": timestamp(),
            "fingerprint": digest(content), **content}


def edge_key(edge):
    return (edge["from"], edge["to"], edge["kind"])


def read_baseline(root):
    path = root / "docs/graph/last.json"
    if not path.exists():
        return None
    try:
        value = json.loads(read_text(path))
        if value["schema_version"] != VERSION:
            raise GraphError("基线格式版本不支持。")
        nodes, edges = value["nodes"], value["edges"]
        if not isinstance(nodes, list) or not isinstance(edges, list):
            raise GraphError("基线 nodes／edges 必须为列表。")
        ids = {node["id"] for node in nodes}
        if len(ids) != len(nodes):
            raise GraphError("基线存在重复节点。")
        for node in nodes:
            for key in ("id", "number", "title", "kind", "goal", "sections", "files", "written", "total"):
                if key not in node:
                    raise GraphError(f"基线节点缺少字段：{key}")
        if any(e["from"] not in ids or e["to"] not in ids or e["kind"] not in KINDS for e in edges):
            raise GraphError("基线存在无效连线。")
        if value["fingerprint"] != digest({"nodes": nodes, "edges": edges}):
            raise GraphError("基线校验失败，请从 Git 恢复，勿手工编辑 last.json。")
        positions = value.get("positions", {})
        if set(positions) != ids or len({tuple(v) for v in positions.values()}) != len(ids):
            raise GraphError("基线布局缺失或位置重复。")
        for position in positions.values():
            if not isinstance(position, list) or len(position) != 2 or any(type(v) is not int or v < 0 for v in position):
                raise GraphError("基线位置必须为非负整数坐标。")
        ranks_for(nodes, edges)
        return value
    except (KeyError, TypeError, ValueError) as exc:
        raise GraphError(f"基线读取失败：{exc}") from exc


def layout(current, last):
    # 从 last 继承位置；当前增删边不移动旧节点，两版共用同一坐标系。
    positions = dict(last["positions"]) if last else {}
    ranks = ranks_for(current["nodes"], current["edges"])
    occupied = {tuple(p) for p in positions.values()}
    for node in current["nodes"]:
        if node["id"] in positions:
            continue
        col = ranks[node["id"]]
        row = 0
        while (col, row) in occupied:
            row += 1
        positions[node["id"]] = [col, row]
        occupied.add((col, row))
    return positions


def compare(current, last):
    old = {n["id"]: n for n in last["nodes"]} if last else {}
    new = {n["id"]: n for n in current["nodes"]}
    changes = {}
    for key in sorted(set(old) | set(new)):
        fields = []
        files = []
        if not last:
            status = "unchanged"
        elif key not in old:
            status = "added"
        elif key not in new:
            status = "removed"
        else:
            fields = [f for f in ("number", "title", "kind", "goal", "sections") if old[key][f] != new[key][f]]
            before, after = old[key]["files"], new[key]["files"]
            files = [{"path": p, "status": "added" if p not in before else "removed" if p not in after else "modified"}
                     for p in sorted(set(before) | set(after)) if before.get(p) != after.get(p)]
            status = "modified" if fields else "content" if files else "unchanged"
        changes[key] = {"status": status, "fields": fields, "files": files}
    old_edges = {edge_key(e) for e in last["edges"]} if last else set()
    new_edges = {edge_key(e) for e in current["edges"]}
    edges = []
    for key in sorted(old_edges | new_edges):
        status = "unchanged" if not last or key in old_edges & new_edges else "added" if key in new_edges else "removed"
        edges.append({"from": key[0], "to": key[1], "kind": key[2], "status": status})
    for key, change in changes.items():
        if key in old and key in new and any(e["status"] != "unchanged" and key in (e["from"], e["to"]) for e in edges):
            change["fields"].append("relations")
            change["status"] = "modified"
    return {"nodes": changes, "edges": edges}


def payload_for(root):
    current, last = read_current(root), read_baseline(root)
    version = digest([current["fingerprint"], last, TEMPLATE.read_text(encoding="utf-8")])
    return {"current": current, "last": last, "positions": layout(current, last),
            "diff": compare(current, last), "version": version}


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            name = handle.name
            handle.write(text)
        os.replace(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)


def render(payload, live=False):
    template = read_text(TEMPLATE)
    if template.count("__GRAPH_DATA__") != 1 or template.count("__GRAPH_LIVE__") != 1:
        raise GraphError("HTML 模板必须各有一个数据和预览模式占位符。")
    # 防止标题或正文元数据中的 </script> 结束 JSON 数据块。
    encoded = json.dumps(payload, ensure_ascii=False).replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return template.replace("__GRAPH_DATA__", encoded).replace("__GRAPH_LIVE__", "true" if live else "false")


def build(root):
    payload = payload_for(root)
    atomic_write(root / "docs/graph/index.html", render(payload))
    return payload


def baseline(root, label):
    current = read_current(root)
    last = read_baseline(root)
    current["positions"] = {key: value for key, value in layout(current, last).items()
                            if key in {n["id"] for n in current["nodes"]}}
    current["label"] = label
    atomic_write(root / "docs/graph/last.json", json.dumps(current, ensure_ascii=False, indent=2) + "\n")
    return build(root)


class GraphServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, handler):
        self.graph_lock = threading.Lock()
        self.version = None
        super().__init__(address, handler)


def make_handler(root):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            if len(args) > 1 and str(args[1]) not in {"200", "204"}:
                super().log_message(format, *args)

        def do_GET(self):
            allowed_hosts = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            if self.headers.get("Host") not in allowed_hosts:
                self.send_error(403, "Local host required")
                return
            route = urlsplit(self.path).path
            if route == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            if route not in {"/", "/index.html", "/api/graph"}:
                self.send_error(404)
                return
            try:
                with self.server.graph_lock:
                    payload = payload_for(root)
                    if self.server.version != payload["version"]:
                        atomic_write(root / "docs/graph/index.html", render(payload))
                        self.server.version = payload["version"]
                data = json.dumps(payload, ensure_ascii=False) if route == "/api/graph" else render(payload, live=route == "/")
                self.respond(200, data, "application/json" if route == "/api/graph" else "text/html")
            except (GraphError, OSError) as exc:
                self.respond(422, json.dumps({"error": str(exc)}, ensure_ascii=False), "application/json")

        def respond(self, code, data, content_type):
            raw = data.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src data:; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(raw)
    return Handler


def serve(root, port, open_browser):
    build(root)
    # 并发接收浏览器连接、串行更新文件；只提供图和图数据，不暴露项目目录。
    server = GraphServer(("127.0.0.1", port), make_handler(root))
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"关系图：{url}（文件更新后约 2 秒同步；Ctrl+C 停止）", flush=True)
    if open_browser:
        threading.Timer(0.2, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build", help="生成可双击打开的独立 HTML，不修改基线")
    base = sub.add_parser("baseline", help="明确将当前状态设为 last，并生成 HTML")
    base.add_argument("--label", required=True, help="基线名称，例如 首章样稿")
    preview = sub.add_parser("serve", help="本地预览并自动读取文件变化")
    preview.add_argument("--port", type=int, default=8765)
    preview.add_argument("--no-open", action="store_true", help="不自动打开默认浏览器")
    args = parser.parse_args()
    try:
        if args.command == "serve":
            serve(ROOT, args.port, not args.no_open)
        else:
            payload = baseline(ROOT, args.label) if args.command == "baseline" else build(ROOT)
            print(f"已生成 {ROOT / 'docs/graph/index.html'}")
            print(f"{len(payload['current']['nodes'])} 个节点，{len(payload['current']['edges'])} 条关系；"
                  + (f"last = {payload['last']['label']}" if payload["last"] else "尚无基线"))
    except (GraphError, OSError) as exc:
        parser.exit(1, f"失败：{exc}\n")


if __name__ == "__main__":
    main()
