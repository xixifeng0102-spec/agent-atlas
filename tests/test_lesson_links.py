"""教材内部链接回归：所有相对链接必须有导出目标，章号引用落到章节入口。"""
import re
import posixpath
import unittest
from pathlib import Path
from export_web import export_catalog

LINK = re.compile(r'(?<!!)\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)')

def resolve(doc_path: str, href: str) -> str:
    base = posixpath.dirname(doc_path)
    href_path = href.split('#', 1)[0]
    if href_path.startswith('/'):
        return href_path.lstrip('/')
    return posixpath.normpath(posixpath.join(base, href_path))

class LessonLinkTests(unittest.TestCase):
    def setUp(self):
        self.data = export_catalog()
        self.docs = self.data['documents']

    def test_every_relative_link_resolves_to_an_exported_document(self):
        failures = []
        for path, source in self.docs.items():
            if not path.endswith('.md'):
                continue
            for label, href in LINK.findall(source):
                if href.startswith(('http://', 'https://', 'mailto:', '#')):
                    continue
                target = resolve(path, href)
                if target not in self.docs:
                    failures.append(f"{path}: [{label}]({href}) -> {target}")
        self.assertEqual(failures, [], "以下相对链接无导出目标:\n" + "\n".join(failures))

    def test_no_content_file_still_points_to_outline(self):
        leftovers = [
            p for p, s in self.docs.items()
            if p.startswith('content/') and '](../../outline.md)' in s
        ]
        self.assertEqual(leftovers, [], "仍有内容文件指向通用大纲: " + str(leftovers))

    def test_chapter_04_5_reaches_06_and_27(self):
        source = self.docs['content/model-api-structured-output/validation-and-errors.md']
        self.assertIn('[第 06 章](../agent-loop/README.md)', source)
        self.assertIn('[第 27 章](../reliable-execution/README.md)', source)

    def test_multi_chapter_reference_splits_into_two_targets(self):
        source = self.docs['content/llm-foundations/reasoning-vs-visible-output.md']
        self.assertIn('[第 03 章提示设计](../prompt-design/README.md)', source)
        self.assertIn('[第 04 章模型接口](../model-api-structured-output/README.md)', source)

    def test_decomposition_prompts_reaches_07_and_08(self):
        source = self.docs['content/prompt-design/decomposition-prompts.md']
        self.assertIn('[第 07 章](../state-machines-workflows/README.md)', source)
        self.assertIn('[第 08 章](../planning-reflection/README.md)', source)

    def test_outline_and_rules_references_have_dedicated_targets(self):
        source = self.docs['content/agent-overview/README.md']
        self.assertIn('[大纲](../reference/outline.md)', source)
        rules = self.docs['content/state-machines-workflows/README.md']
        self.assertIn('[解锁规则](../reference/unlock-rules.md)', rules)
        self.assertIn('content/reference/outline.md', self.docs)
        self.assertIn('content/reference/unlock-rules.md', self.docs)

    def test_outline_links_to_rules_reach_the_exported_rules_page(self):
        source = self.docs['content/reference/outline.md']
        self.assertIn('[规则 v0.2](/content/reference/unlock-rules.md)', source)
        self.assertIn('[解锁规则 v0.2](/content/reference/unlock-rules.md)', source)

    def test_reference_pages_link_to_each_other(self):
        rules = self.docs['content/reference/unlock-rules.md']
        self.assertIn('[outline.md](/content/reference/outline.md)', rules)

    def test_internal_records_are_plain_text_in_reference_pages(self):
        for path in ('content/reference/outline.md', 'content/reference/unlock-rules.md'):
            with self.subTest(reference=path):
                source = self.docs[path]
                self.assertNotIn('outline-review.md)', source)
                self.assertNotIn('STATUS.md)', source)
        self.assertIn('评审过程与共识见共享评审记录', self.docs['content/reference/outline.md'])

    def test_unlock_rules_internal_outline_link_resolves(self):
        source = self.docs['content/reference/unlock-rules.md']
        self.assertIn('](/content/reference/outline.md)', source)
        self.assertIn('content/reference/outline.md', self.docs)

if __name__ == '__main__':
    unittest.main()
