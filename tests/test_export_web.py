import sys
import json
import os
import runpy
import tempfile
from unittest.mock import patch
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import export_web
from export_web import export_catalog
from test_knowledge_graph import OUTLINE

class ExportTests(unittest.TestCase):
    def test_real_curriculum_and_documents(self):
        data = export_catalog()
        self.assertEqual(sum(n['kind'] == 'core' for n in data['nodes']), 31)
        self.assertEqual(sum(e['kind'] == 'study' for e in data['edges']), 62)
        self.assertEqual(sum(n['written'] for n in data['nodes']), 145)
        for node in (n for n in data['nodes'] if n['kind'] == 'core'):
            prefix = f"content/{node['id']}/"
            with self.subTest(chapter=node['id']):
                self.assertEqual(node['written'], node['total'])
                self.assertIn(prefix + 'README.md', data['documents'])
                for section in node['sections']:
                    self.assertIn(prefix + section['file'], data['documents'])
        loop = next(n for n in data['nodes'] if n['id'] == 'agent-loop')
        self.assertEqual((loop['written'], loop['total']), (6, 6))
        workflows = next(n for n in data['nodes'] if n['id'] == 'state-machines-workflows')
        self.assertEqual((workflows['written'], workflows['total']), (4, 4))
        for name in ('state_machine.py', 'workflow_patterns.py', 'workflow_samples.py', 'test_workflow.py'):
            self.assertIn(f'content/state-machines-workflows/examples/{name}', data['documents'])
        self.assertIn('content/tool-calling/validation-and-results.md', data['documents'])
        self.assertIn('validation-layers', data['documents']['content/tool-calling/validation-and-results.md'])
        self.assertIn('content/prompt-design/README.md', data['documents'])
        self.assertIn('content/prompt-design/examples/test_prompt_design.py', data['documents'])
        self.assertIn('content/model-api-structured-output/README.md', data['documents'])
        chapter = next(n for n in data['nodes'] if n['id'] == 'model-api-structured-output')
        self.assertEqual(chapter['written'], 6)
        for name in ('api_samples.py', 'model_api_parsing.py', 'test_model_api.py'):
            self.assertIn(f'content/model-api-structured-output/examples/{name}', data['documents'])

    def test_exports_only_curriculum_and_code_examples(self):
        data = export_catalog()
        self.assertTrue(all(p.startswith('content/') and p.endswith(('.md', '.py')) for p in data['documents']))
        self.assertNotIn('STATUS.md', data['documents'])

    def test_seven_bonus_guides_are_exported_without_changing_core_count(self):
        data = export_catalog()
        self.assertEqual(sum(n['written'] for n in data['nodes'] if n['kind'] == 'core'), 145)
        for number in range(1, 8):
            with self.subTest(guide=number):
                guide = data['documents'][f'content/bonus/b{number}.md']
                self.assertTrue(guide.startswith(f'# B{number} · '))
        self.assertIn('](/content/retrieval-optimization/README.md)', data['documents']['content/bonus/b2.md'])

class ExportWriteTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / 'outline.md').write_text(OUTLINE, encoding='utf-8')
        folder = self.root / 'content/foundation'
        folder.mkdir(parents=True)
        self.lesson = folder / 'basics.md'
        self.lesson.write_text('第一版正文', encoding='utf-8')
        self.target = self.root / 'src/generated/catalog.json'
        self.chapter = self.target.parent / 'lessons/foundation.json'

    def run_export(self):
        with patch('knowledge_graph.ROOT', self.root):
            runpy.run_path(str(Path(export_web.__file__)), run_name='__main__')

    def test_repeated_export_preserves_bytes_and_mtime(self):
        self.run_export()
        before = self.target.read_bytes()
        os.utime(self.target, ns=(1_700_000_000_000_000_000,) * 2)
        stamp = self.target.stat().st_mtime_ns
        self.run_export()
        self.assertEqual(self.target.read_bytes(), before)
        self.assertEqual(self.target.stat().st_mtime_ns, stamp)

    def test_changed_lesson_replaces_old_export(self):
        self.run_export()
        first_catalog = self.target.read_bytes()
        first_stamp = self.target.stat().st_mtime_ns
        self.lesson.write_text('第二版正文', encoding='utf-8')
        self.run_export()
        self.assertEqual(json.loads(self.chapter.read_bytes()),
                         {'content/foundation/basics.md': '第二版正文'})
        self.assertEqual(self.target.read_bytes(), first_catalog)
        self.assertEqual(self.target.stat().st_mtime_ns, first_stamp)

    def test_removed_lesson_is_removed_from_web_export(self):
        self.run_export()
        self.lesson.unlink()
        self.run_export()
        self.assertFalse(self.chapter.exists())
        self.assertEqual(
            json.loads(self.target.read_bytes())['documentPaths'],
            ['content/reference/outline.md'],
        )

    def test_draft_is_not_published(self):
        draft = self.root / 'docs/content-drafts/application/practice.md'
        draft.parent.mkdir(parents=True)
        draft.write_text('未经审核的草稿', encoding='utf-8')
        self.run_export()
        data = json.loads(self.target.read_bytes())
        self.assertNotIn('documents', data)
        self.assertEqual(
            data['documentPaths'],
            ['content/foundation/basics.md', 'content/reference/outline.md'],
        )
        self.assertEqual(
            json.loads((self.target.parent / 'lessons/foundation.json').read_bytes()),
            {'content/foundation/basics.md': '第一版正文'},
        )
        self.assertEqual(
            json.loads((self.target.parent / 'lessons/reference.json').read_bytes()),
            {'content/reference/outline.md': OUTLINE},
        )
        application = next(n for n in data['nodes'] if n['id'] == 'application')
        self.assertEqual(application['written'], 0)

if __name__ == '__main__':
    unittest.main()
