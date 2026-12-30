"""从项目根目录运行 python3 -B docs/content-reviews/07-review-regressions.py。"""
import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

examples = Path(__file__).resolve().parents[2] / "content/state-machines-workflows/examples"
sys.path.insert(0, str(examples))

import workflow_patterns as patterns
import workflow_samples as samples


class Chapter07Review(unittest.TestCase):
    def test_partial_handler_list_cannot_mark_reviewed_with_missing_evidence(self):
        machine, table = samples.make_machine()
        handlers = samples.make_handlers()
        handlers["复核"] = lambda _: patterns.ok_result({"category": "复核", "required": ["paper-002"]})
        with patch.object(samples, "make_machine", return_value=(machine, table)), \
             patch.object(samples, "make_handlers", return_value=handlers), \
             contextlib.redirect_stdout(io.StringIO()):
            samples.demo_1_pipeline()
        if table.writes:
            self.assertEqual(set(table.rows["paper-001"]["evidence"]), {"paper-002", "paper-007"})

    def test_empty_citations_follow_a_defined_path(self):
        for citations in ([], ["paper-002", "paper-002"]):
            with self.subTest(citations=citations):
                record = {**samples.RECORDS["paper-001"], "citations": citations}
                machine, table = samples.make_machine(required=citations)
                with patch.dict(samples.RECORDS, {"paper-001": record}), \
                     patch.object(samples, "make_machine", return_value=(machine, table)), \
                     contextlib.redirect_stdout(io.StringIO()):
                    samples.demo_1_pipeline()
                self.assertEqual(machine.state, "failed")
                self.assertEqual(table.writes, [])

    def test_unknown_category_rejects_without_writing(self):
        machine, table = samples.make_machine()
        record = {**samples.RECORDS["paper-001"], "status": "已归档"}
        with patch.dict(samples.RECORDS, {"paper-001": record}), \
             patch.object(samples, "make_machine", return_value=(machine, table)), \
             contextlib.redirect_stdout(io.StringIO()):
            samples.demo_1_pipeline()
        self.assertEqual(machine.state, "rejected")
        self.assertEqual(table.writes, [])

    def test_accept_verdict_requires_a_gaps_list(self):
        result = patterns.evaluate_optimize(
            "起草", samples.RuleGenerator(), lambda *_: {"verdict": "accept"}, 1,
        )
        self.assertEqual(result.stop_reason, "evaluator_invalid")

    def test_synthesis_failure_is_visible(self):
        result = patterns.orchestrate(
            "核对状态", samples.RulePlanner(["paper-002"]), samples.RuleWorker(),
            lambda _: patterns.error_result("WORKER_FAILED", "综合失败"), 1,
        )
        self.assertNotEqual(result.stop_reason, "completed")
        self.assertIn("synthesize", result.ledger.failed())

    def test_generation_failure_does_not_count_an_evaluation(self):
        evaluator = Mock(return_value={"verdict": "accept", "gaps": []})
        result = patterns.evaluate_optimize(
            "起草", lambda *_: patterns.error_result("WORKER_FAILED", "没有草稿"), evaluator, 1,
        )
        evaluator.assert_not_called()
        self.assertEqual(result.model_calls, 1)
        self.assertIn("generate:1", result.ledger.failed())

    def test_invalid_handler_stops_before_classification(self):
        classifier = Mock(return_value={"category": "复核"})
        result = patterns.route({}, classifier, {"复核": None}, ("复核",))
        self.assertEqual(result.stop_reason, "routing_table_invalid")
        classifier.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
