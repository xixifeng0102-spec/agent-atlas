"""第 06 章第二轮：补查成功回执缺少 data 的边界，全程离线。

python3 -B docs/content-reviews/06-review-round2-regressions.py -v
"""
import json
from pathlib import Path
import sys
import unittest

EXAMPLES = Path(__file__).resolve().parents[1] / "content-drafts/agent-loop/examples"
sys.path.insert(0, str(EXAMPLES))
import agent_loop as loop
import agent_loop_samples as samples


class SuccessReceiptTests(unittest.TestCase):
    def test_explicit_data_is_accepted(self):
        for data in (None, "", [], {}, {"paper_id": "paper-001"}):
            with self.subTest(data=data):
                receipt = loop.ok_result(data)
                self.assertEqual(loop.check_tool_result(receipt), receipt)

    def test_missing_data_is_not_a_valid_success_receipt(self):
        with self.assertRaises(loop.ToolContractError):
            loop.check_tool_result({"ok": True})

    def test_real_sample_handles_missing_data_as_tool_failure(self):
        original = samples.make_toolkit()
        handlers = {}
        for spec in original.tool_specs():
            name = spec["name"]
            handlers[name] = lambda _name=name, **args: original.invoke(_name, args)
        handlers["list_citations"] = lambda **args: {"ok": True}
        toolkit = loop.Toolkit(original.tool_specs(), handlers, original.initial_messages)
        result = loop.run_loop(samples.CitationWalkModel().chat, toolkit)
        receipts = [json.loads(m["content"]) for m in result.messages if m["role"] == "tool"]
        self.assertEqual(receipts[0]["error"]["code"], "TOOL_FAILED")
        self.assertEqual(result.stop_reason, "repeated_no_progress")
        self.assertEqual(toolkit.count_of("list_citations"), 1)
        self.assertTrue(result.tool_call_ids()["matched"])


if __name__ == "__main__":
    unittest.main()
