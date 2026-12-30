"""关系图的文件、基线、差异和 HTTP 行为检查。"""

import copy
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import knowledge_graph as graph

OUTLINE = '''# 示例大纲
### 01 · 基础 — `foundation`

学习目标：学会基础。
| # | Section | 文件 | 内容边界 |
|---|---|---|---|
| 1 | 基础内容 | `basics.md` | 基础机制。 |

### 02 · 应用 — `application`

学习目标：组合能力。
| # | Section | 文件 | 内容边界 |
|---|---|---|---|
| 1 | 应用内容 | `practice.md` | 实践。 |

## Bonus
| # | 候选主题 | 关联核心章 | 范围与边界 |
|---|---|---|---|
| B1 | 拓展 | 02 | 兴趣阅读。 |
<!-- graph-source:start -->
```mermaid
flowchart TD
    C01["01 基础"]
    C02["02 应用"]
    B1["B1 拓展"]
    C01 --> C02
    C02 -. 拓展 .-> B1
```
<!-- graph-source:end -->
'''


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.outline = self.root / "outline.md"
        self.outline.write_text(OUTLINE)

    def checkpoint(self):
        graph.baseline(self.root, "测试基线")
        return graph.read_baseline(self.root)

    def test_initial_build_has_no_fabricated_baseline(self):
        data = graph.build(self.root)
        self.assertIsNone(data["last"])
        self.assertFalse((self.root / "docs/graph/last.json").exists())
        self.assertTrue(all(n["status"] == "unchanged" for n in data["diff"]["nodes"].values()))

    def test_refresh_never_overwrites_checkpoint(self):
        self.checkpoint()
        path = self.root / "docs/graph/last.json"
        saved = path.read_bytes()
        self.outline.write_text(OUTLINE.replace("学会基础。", "新的学习目标。"))
        first = graph.build(self.root)
        second = graph.build(self.root)
        self.assertEqual(saved, path.read_bytes())
        self.assertEqual(first["version"], second["version"])
        self.assertEqual(second["diff"]["nodes"]["foundation"]["fields"], ["goal"])

    def test_renumber_is_same_node_not_delete_and_add(self):
        old = self.checkpoint()
        self.outline.write_text(OUTLINE.replace("01 · 基础", "09 · 基础").replace("C01", "C09"))
        data = graph.payload_for(self.root)
        self.assertEqual(set(data["diff"]["nodes"]), {"foundation", "application", "bonus:B1"})
        self.assertEqual(data["diff"]["nodes"]["foundation"]["fields"], ["number"])
        self.assertEqual(data["positions"], old["positions"])
        self.assertTrue(all(e["status"] == "unchanged" for e in data["diff"]["edges"]))

    def test_body_change_is_not_structure_change(self):
        folder = self.root / "content/foundation"
        folder.mkdir(parents=True)
        (folder / "basics.md").write_text("原文")
        self.checkpoint()
        (folder / "basics.md").write_text("修改后的正文")
        data = graph.payload_for(self.root)
        self.assertEqual(data["diff"]["nodes"]["foundation"]["status"], "content")
        self.assertEqual(data["current"]["nodes"][0]["written"], 1)
        (folder / "basics.md").unlink()
        change = graph.payload_for(self.root)["diff"]["nodes"]["foundation"]
        self.assertEqual(change["files"][0]["status"], "removed")

    def test_empty_section_does_not_count_as_written(self):
        folder = self.root / "content/foundation"
        folder.mkdir(parents=True)
        (folder / "basics.md").write_text("  \n")
        self.assertEqual(graph.read_current(self.root)["nodes"][0]["written"], 0)

    def test_unlisted_chapter_folder_is_reported(self):
        (self.root / "content/unlisted").mkdir(parents=True)
        with self.assertRaisesRegex(graph.GraphError, "未列入大纲"):
            graph.read_current(self.root)

    def test_edge_type_change_is_removed_plus_added(self):
        old = self.checkpoint()
        self.outline.write_text(OUTLINE.replace("C01 --> C02", "C01 -. 引用 .-> C02"))
        data = graph.payload_for(self.root)
        changed = [(e["kind"], e["status"]) for e in data["diff"]["edges"] if e["from"] == "foundation"]
        self.assertCountEqual(changed, [("study", "removed"), ("reference", "added")])
        self.assertEqual(data["diff"]["nodes"]["foundation"]["fields"], ["relations"])
        self.assertEqual(data["positions"], old["positions"])

    def test_edge_reversal_can_compare_without_union_cycle(self):
        self.checkpoint()
        self.outline.write_text(OUTLINE.replace("C01 --> C02", "C02 --> C01"))
        data = graph.payload_for(self.root)
        self.assertEqual(sum(e["status"] != "unchanged" for e in data["diff"]["edges"]), 2)

    def test_cycle_unknown_node_duplicate_and_bad_syntax_fail_loudly(self):
        variants = [OUTLINE.replace("C01 --> C02", "C01 --> C02\n    C02 --> C01"),
                    OUTLINE.replace("C01 --> C02", "C01 --> C99"),
                    OUTLINE.replace("C01 --> C02", "C01 --> C02\n    C01 --> C02"),
                    OUTLINE.replace("C01 --> C02", "C01 ==> C02"),
                    OUTLINE.replace('    C02["02 应用"]', ''),
                    OUTLINE.replace("`application`", "`foundation`")]
        for source in variants:
            with self.subTest(source=source):
                self.outline.write_text(source)
                with self.assertRaises(graph.GraphError):
                    graph.read_current(self.root)

    def test_broken_edit_preserves_built_html(self):
        graph.build(self.root)
        path = self.root / "docs/graph/index.html"
        saved = path.read_bytes()
        self.outline.write_text("编辑进行中")
        with self.assertRaises(graph.GraphError):
            graph.build(self.root)
        self.assertEqual(saved, path.read_bytes())

    def test_changed_baseline_is_not_silently_accepted(self):
        self.checkpoint()
        path = self.root / "docs/graph/last.json"
        value = json.loads(path.read_text())
        value["nodes"][0]["title"] = "手工篡改"
        path.write_text(json.dumps(value))
        with self.assertRaises(graph.GraphError):
            graph.payload_for(self.root)

    def test_add_remove_and_layout_keep_common_positions(self):
        old = self.checkpoint()
        current = graph.read_current(self.root)
        current["nodes"] = [n for n in current["nodes"] if n["id"] != "bonus:B1"]
        current["edges"] = [e for e in current["edges"] if e["kind"] != "bonus"]
        extra = copy.deepcopy(current["nodes"][1])
        extra["id"], extra["number"] = "new-chapter", "03"
        current["nodes"].append(extra)
        current["edges"].append({"from": "foundation", "to": "new-chapter", "kind": "study"})
        diff = graph.compare(current, old)
        positions = graph.layout(current, old)
        self.assertEqual(diff["nodes"]["bonus:B1"]["status"], "removed")
        self.assertEqual(diff["nodes"]["new-chapter"]["status"], "added")
        self.assertTrue(all(positions[k] == v for k, v in old["positions"].items()))
        self.assertEqual(len(positions), len({tuple(p) for p in positions.values()}))

    def test_section_scope_change_is_visible(self):
        self.checkpoint()
        self.outline.write_text(OUTLINE.replace("基础机制。", "新增范围。"))
        change = graph.payload_for(self.root)["diff"]["nodes"]["foundation"]
        self.assertEqual(change["fields"], ["sections"])

    def test_script_tag_in_title_cannot_escape_embedded_json(self):
        self.outline.write_text(OUTLINE.replace("01 · 基础", "01 · </script><script>alert(1)</script>"))
        html = graph.render(graph.payload_for(self.root))
        self.assertNotIn("</script><script>alert(1)</script>", html)
        self.assertIn("\\u003c/script\\u003e", html)

    def test_standalone_has_no_live_polling(self):
        payload = graph.payload_for(self.root)
        self.assertIn("const live=false;", graph.render(payload))
        self.assertIn("const live=true;", graph.render(payload, live=True))

    def test_explicit_new_checkpoint_clears_diff(self):
        self.checkpoint()
        self.outline.write_text(OUTLINE.replace("学会基础。", "新的目标。"))
        result = graph.baseline(self.root, "第二版")
        self.assertEqual(result["last"]["label"], "第二版")
        self.assertTrue(all(c["status"] == "unchanged" for c in result["diff"]["nodes"].values()))

    def test_http_sync_errors_recovery_and_private_paths(self):
        self.checkpoint()
        server = graph.GraphServer(("127.0.0.1", 0), graph.make_handler(self.root))
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        url = f"http://127.0.0.1:{server.server_port}"
        try:
            with urlopen(url + "/api/graph") as response:
                original = json.load(response)
            for route, mode in (("/", "true"), ("/index.html", "false")):
                with urlopen(url + route) as response:
                    self.assertIn("const live=" + mode + ";", response.read().decode())
            with self.assertRaises(HTTPError) as error:
                urlopen(Request(url, headers={"Host": "untrusted.invalid"}))
            self.assertEqual(error.exception.code, 403)
            self.outline.write_text(OUTLINE.replace("学会基础。", "新的目标。"))
            with urlopen(url + "/api/graph") as response:
                updated = json.load(response)
                self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertNotEqual(original["version"], updated["version"])
            self.assertEqual(original["last"], updated["last"])
            self.outline.write_text("暂时损坏")
            with self.assertRaises(HTTPError) as error:
                urlopen(url + "/api/graph")
            self.assertEqual(error.exception.code, 422)
            self.outline.write_text(OUTLINE)
            with urlopen(url + "/api/graph") as response:
                self.assertEqual(json.load(response)["version"], original["version"])
            for path in ("/.git/config", "/.env", "/outline.md", "/../README.md"):
                with self.assertRaises(HTTPError) as error:
                    urlopen(url + path)
                self.assertEqual(error.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()
            worker.join()


if __name__ == "__main__":
    unittest.main()
