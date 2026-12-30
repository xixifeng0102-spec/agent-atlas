"""Codex 二轮复核反例，离线虚构数据；不改写 Qoder 草稿。

运行：python3 docs/content-reviews/04-review-round2-regressions.py -v
额度错误字段来源见 04-codex-review-round2.md；不是真实 API 调用记录。
"""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs/content-drafts/model-api-structured-output/examples"))
import api_samples as samples
import model_api_parsing as subject


def event(payload):
    return {"event": payload["type"], "data": json.dumps(payload)}


class RoundTwoRegressions(unittest.TestCase):
    def normal_events(self):
        events, incomplete = subject.parse_sse_stream(
            samples.chunk_bytes(samples.ANTHROPIC_STREAM_TEXT, 7))
        self.assertFalse(incomplete)
        return events

    def test_normal_anthropic_stream_control(self):
        text, info = subject.assemble_anthropic_stream(self.normal_events())
        self.assertEqual(text, samples.TRIAGE_JSON)
        self.assertTrue(subject.anthropic_stream_ready(info, False)[0])

    def test_stop_reason_cannot_be_rewritten_after_message_stop(self):
        for original_reason in ("max_tokens", "refusal"):
            with self.subTest(original_reason=original_reason):
                events = self.normal_events()
                for item in events:
                    payload = json.loads(item["data"])
                    if payload["type"] == "message_delta":
                        payload["delta"]["stop_reason"] = original_reason
                        item["data"] = json.dumps(payload)
                events.append(event({"type": "message_delta", "delta": {"stop_reason": "end_turn"}}))
                text, info = subject.assemble_anthropic_stream(events)
                self.assertEqual(subject.classify_output(text)[0], "ok")
                self.assertFalse(subject.anthropic_stream_ready(info, False)[0], info)
                self.assertEqual(info["stop_reason"], original_reason)

    def test_usage_cannot_be_rewritten_after_message_stop(self):
        events = self.normal_events()
        _, original = subject.assemble_anthropic_stream(events)
        expected_usage = copy.deepcopy(original["usage"])
        events.append(event({"type": "message_delta", "delta": {}, "usage": {"output_tokens": 9999}}))
        _, info = subject.assemble_anthropic_stream(events)
        self.assertEqual(info["usage"], expected_usage)
        self.assertTrue(info["problems"])

    def test_anthropic_spend_cap_is_not_retryable(self):
        # 官方文档给出的判别字段；省略消息和 request_id 等无关内容。
        body = {"type": "error", "error": {
            "type": "rate_limit_error",
            "details": {"error_code": "enforced_spend_limit_reached"},
        }}
        kind = subject.classify_http_error(429, body)
        self.assertFalse(subject.should_retry(kind)[0], kind)
        self.assertEqual(kind, "quota_exceeded")

    def test_explicit_openai_quota_codes_are_classified(self):
        for code in ("credit_balance_exhausted", "organization_spend_limit_exceeded",
                     "project_spend_limit_exceeded", "organization_usage_limit_exceeded"):
            with self.subTest(code=code):
                kind = subject.classify_http_error(429, {"error": {"code": code}})
                self.assertEqual(kind, "quota_exceeded")
                self.assertFalse(subject.should_retry(kind)[0])

    def test_known_quota_and_transient_rate_controls(self):
        for code, expected, retry in (
            ("Throttling.AllocationQuota", "quota_exceeded", False),
            ("Throttling.RateQuota", "rate_limited", True),
        ):
            kind = subject.classify_http_error(429, {"code": code})
            self.assertEqual(kind, expected)
            self.assertEqual(subject.should_retry(kind)[0], retry)


if __name__ == "__main__":
    unittest.main()
