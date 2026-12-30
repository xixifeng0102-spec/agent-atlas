"""Codex 首轮复核反例；只读草稿模块，离线，不读取凭据。

运行：python3 docs/content-reviews/04-review-regressions.py -v
允许教学 Schema 检查器明确拒绝不支持的形状，不要求完整实现 JSON Schema。
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs/content-drafts/model-api-structured-output/examples"))
import model_api_parsing as subject


class ReviewRegressions(unittest.TestCase):
    def test_valid_triage_control(self):
        raw = json.dumps(dict(category="bug", urgency="high", summary="无法登录", needs_human=True))
        self.assertEqual(subject.classify_output(raw), ("ok", []))

    def test_unterminated_done_is_not_dispatched(self):
        events, incomplete = subject.parse_sse_stream([b"data: [DONE]"])
        self.assertTrue(incomplete)
        self.assertEqual(events, [])

    def test_line_endings_across_byte_chunks(self):
        for newline in (b"\r\n", b"\r"):
            with self.subTest(newline=newline):
                raw = b"data: first" + newline * 2 + b"data: second" + newline * 2
                events, incomplete = subject.parse_sse_stream([raw[i:i+1] for i in range(len(raw))])
                self.assertFalse(incomplete)
                self.assertEqual([event["data"] for event in events], ["first", "second"])

    def test_data_spaces_preserved(self):
        events, incomplete = subject.parse_sse_stream([b"data:  hello  \n\n"])
        self.assertFalse(incomplete)
        self.assertEqual(events[0]["data"], " hello  ")

    def test_nonobject_json_is_schema_mismatch(self):
        for raw in ("[]", "null", "42", '"hello"'):
            with self.subTest(raw=raw):
                self.assertEqual(subject.classify_output(raw)[0], "schema_mismatch")

    def test_openai_nonobject_event_is_reported(self):
        _, info = subject.assemble_openai_stream([{"event": None, "data": "null"}])
        self.assertTrue(info["problems"])

    def test_anthropic_nonobject_event_is_reported(self):
        _, info = subject.assemble_anthropic_stream([{"event": None, "data": "[]"}])
        self.assertTrue(info["problems"])

    def test_openai_error_event_is_reported(self):
        events = [{"event": None, "data": json.dumps({"error": {"type": "server_error", "message": "fixture"}})},
                  {"event": None, "data": "[DONE]"}]
        _, info = subject.assemble_openai_stream(events)
        self.assertTrue(info["problems"])

    def test_choices_are_not_concatenated(self):
        event = {"event": None, "data": json.dumps({"choices": [
            {"index": 0, "delta": {"content": "A"}},
            {"index": 1, "delta": {"content": "B"}},
        ]})}
        try:
            text, info = subject.assemble_openai_stream([event])
        except ValueError:
            return  # 明确拒绝多候选，也符合教学边界。
        self.assertTrue(info["problems"] or text == "A", (text, info))

    def assert_checked_or_rejected(self, data, schema):
        try:
            problems = subject.validate_against_schema(data, schema)
        except ValueError:
            return
        self.assertTrue(problems, "不能在没有验证约束时返回合规")

    def test_nested_schema_is_checked_or_rejected(self):
        schema = {"type": "object", "properties": {"child": {
            "type": "object", "properties": {"name": {"type": "string"}},
            "required": ["name"], "additionalProperties": False,
        }}, "required": ["child"], "additionalProperties": False}
        self.assert_checked_or_rejected({"child": {}}, schema)

    def test_object_enum_is_checked_or_rejected(self):
        schema = {"type": "object", "properties": {"a": {"type": "string"}},
                  "enum": [{"a": "allowed"}], "additionalProperties": False}
        self.assert_checked_or_rejected({"a": "wrong"}, schema)

    def test_unsupported_absent_nested_schema_rejected(self):
        schema = {"type": "object", "properties": {"child": {
            "type": "object", "properties": {"name": {"type": "string", "minLength": 1}},
        }}}
        with self.assertRaises(ValueError):
            subject.validate_against_schema({}, schema)


if __name__ == "__main__":
    unittest.main()
