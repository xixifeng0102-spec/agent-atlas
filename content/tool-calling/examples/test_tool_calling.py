"""验证教学边界；全部使用本地数据或模拟 HTTP，不访问模型服务。"""

import copy
import io
import json
import unittest
from contextlib import redirect_stderr
from unittest.mock import Mock, patch
from urllib.error import HTTPError

import tool_calling as demo


def call(paper_id="paper-001", call_id="first", name="get_paper_record"):
    return {"id": call_id, "type": "function", "function": {
        "name": name, "arguments": json.dumps({"paper_id": paper_id}),
    }}


def message(*calls):
    return {"role": "assistant", "content": None, "tool_calls": list(calls)}


class ExecutionTests(unittest.TestCase):
    def test_multiple_calls_keep_identity_and_order(self):
        results = demo.execute_tool_calls(message(
            call("paper-002", "second"), call("paper-001", "first")
        ))
        self.assertEqual([r["tool_call_id"] for r in results], ["second", "first"])
        self.assertEqual(
            [json.loads(r["content"])["data"]["paper_id"] for r in results],
            ["paper-002", "paper-001"],
        )

    def test_invalid_arguments_never_execute(self):
        invalid = [None, {}, "{", "[]", "{}", '{"paper_id":true}',
                   '{"paper_id":1}', '{"paper_id":"x"}',
                   '{"paper_id":"paper-001","delete":true}',
                   '{"paper_id":"paper-001","paper_id":"paper-002"}',
                   '{"paper_id":NaN}', '{"paper_id":"paper-001\\n"}',
                   "x" * 4097]
        with patch.dict(demo.HANDLERS, {"get_paper_record": Mock()}) as handlers:
            for raw in invalid:
                with self.subTest(raw=str(raw)[:50]):
                    item = call()
                    item["function"]["arguments"] = raw
                    result = json.loads(demo.execute_tool_calls(message(item))[0]["content"])
                    self.assertEqual(result["error"]["code"], "INVALID_ARGUMENTS")
            handlers["get_paper_record"].assert_not_called()

    def test_unknown_tool_is_not_executed(self):
        result = json.loads(demo.execute_tool_calls(message(call(name="delete_paper")))[0]["content"])
        self.assertEqual(result["error"]["code"], "UNKNOWN_TOOL")

    def test_missing_record_is_a_result(self):
        result = json.loads(demo.execute_tool_calls(message(call("paper-999")))[0]["content"])
        self.assertEqual(result["error"]["code"], "NOT_FOUND")

    def test_invalid_batch_stops_before_any_execution(self):
        cases = [message(call(), call()), message(call(), {"id": "second"}),
                 message(call(call_id="")), message(call(call_id=1)),
                 message(*[call(call_id=str(i)) for i in range(9)]),
                 {"role": "assistant", "tool_calls": {}}, {"role": "tool"}]
        with patch.dict(demo.HANDLERS, {"get_paper_record": Mock()}) as handlers:
            for item in cases:
                with self.subTest(item=item), self.assertRaises(demo.ProtocolError):
                    demo.execute_tool_calls(item)
            handlers["get_paper_record"].assert_not_called()

    def test_tool_exception_does_not_disclose_exception_text(self):
        handler = Mock(side_effect=RuntimeError("secret-value-for-test"))
        stderr = io.StringIO()
        with patch.dict(demo.HANDLERS, {"get_paper_record": handler}), redirect_stderr(stderr):
            results = demo.execute_tool_calls(message(call()))
        self.assertNotIn("secret-value-for-test", str(results) + stderr.getvalue())
        self.assertEqual(json.loads(results[0]["content"])["error"]["code"], "TOOL_FAILED")

    def test_direct_answer_does_not_call_tools(self):
        chat = Mock(return_value={"role": "assistant", "content": "不需要查询。"})
        with patch.object(demo, "execute_tool_calls") as executor:
            history = demo.run_example(chat)
        chat.assert_called_once()
        executor.assert_not_called()
        self.assertEqual(history[-1]["content"], "不需要查询。")

    def test_offline_message_sequence_and_original_request_preserved(self):
        chat = Mock(side_effect=demo.offline_chat)
        history = demo.run_example(chat)
        self.assertEqual([m["role"] for m in history],
                         ["system", "user", "assistant", "tool", "tool", "assistant"])
        second_messages, policy = chat.call_args_list[1].args
        self.assertEqual(policy, "none")
        self.assertEqual(second_messages[2], history[2])
        self.assertEqual(len(second_messages[2]["tool_calls"]), 2)
        self.assertIn("paper-002", history[-1]["content"])

    def test_second_batch_is_rejected_not_executed(self):
        chat = Mock(side_effect=[message(call()), message(call(call_id="again"))])
        handler = Mock(wraps=demo.get_paper_record)
        with patch.dict(demo.HANDLERS, {"get_paper_record": handler}):
            with self.assertRaises(demo.ProtocolError):
                demo.run_example(chat)
        handler.assert_called_once()

    def test_empty_final_text_is_not_reported_as_success(self):
        with self.assertRaises(demo.ProtocolError):
            demo.run_example(Mock(return_value={"role": "assistant", "content": ""}))


class TransportTests(unittest.TestCase):
    env = {
        "DASHSCOPE_API_KEY": "fake-test-only",
        "QWEN_BASE_URL": "https://example.invalid/compatible-mode/v1",
        "QWEN_MODEL": "test-model-not-real",
    }

    def response(self, payload):
        response = Mock()
        response.read.return_value = json.dumps(payload).encode()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        return response

    def test_request_construction_and_response_parsing(self):
        payload = {"choices": [{"finish_reason": "stop", "message": {
            "role": "assistant", "content": "ok",
        }}]}
        messages = [{"role": "user", "content": "test"}]
        original = copy.deepcopy(messages)
        with patch.dict(demo.os.environ, self.env, clear=True), patch.object(demo, "build_opener") as build:
            build.return_value.open.return_value = self.response(payload)
            self.assertEqual(demo.qwen_chat(messages, "auto")["content"], "ok")
            request = build.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url, self.env["QWEN_BASE_URL"] + "/chat/completions")
            self.assertEqual(request.get_method(), "POST")
            sent = json.loads(request.data)
            self.assertEqual(sent["model"], self.env["QWEN_MODEL"])
            self.assertEqual(sent["tools"], [demo.PAPER_TOOL])
            self.assertFalse(sent["enable_thinking"])
            self.assertEqual(messages, original)

    def test_truncated_model_output_is_rejected(self):
        payload = {"choices": [{"finish_reason": "length", "message": message(call())}]}
        with patch.dict(demo.os.environ, self.env, clear=True), patch.object(demo, "build_opener") as build:
            build.return_value.open.return_value = self.response(payload)
            with self.assertRaises(demo.ProtocolError):
                demo.qwen_chat([], "auto")

    def test_http_error_is_redacted_and_not_retried(self):
        with patch.dict(demo.os.environ, self.env, clear=True), patch.object(demo, "build_opener") as build:
            build.return_value.open.side_effect = HTTPError(
                "https://example.invalid", 401, "private-upstream-text", {}, None
            )
            with self.assertRaises(RuntimeError) as raised:
                demo.qwen_chat([], "auto")
            self.assertIn("401", str(raised.exception))
            self.assertNotIn("private-upstream-text", str(raised.exception))
            build.return_value.open.assert_called_once()

    def test_config_errors_fail_before_network(self):
        for env in ({}, {**self.env, "QWEN_BASE_URL": "http://example.invalid/compatible-mode/v1"}):
            with patch.dict(demo.os.environ, env, clear=True), patch.object(demo, "build_opener") as build:
                with self.assertRaises(ValueError):
                    demo.qwen_chat([], "auto")
                build.assert_not_called()

    def test_malformed_response_fails_as_protocol_error(self):
        for payload in (None, [], {}, {"choices": []}, {"choices": [None]}):
            with self.subTest(payload=payload), patch.dict(demo.os.environ, self.env, clear=True):
                with patch.object(demo, "build_opener") as build:
                    build.return_value.open.return_value = self.response(payload)
                    with self.assertRaises(demo.ProtocolError):
                        demo.qwen_chat([], "auto")

    def test_redirect_is_not_followed(self):
        result = demo.NoRedirect().redirect_request(None, None, 302, "", {}, "https://elsewhere.invalid")
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
