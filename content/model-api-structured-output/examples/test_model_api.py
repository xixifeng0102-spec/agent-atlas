"""第 04 章示例测试：解析、流式拼装、完成门槛、三层判定与重试判定。

运行（项目根目录）：
    python3 -m unittest discover -s docs/content-drafts/model-api-structured-output/examples -p 'test_*.py' -v

测试样本全部为虚构教学数据；用例来自真实易错场景：
相邻合法输出、错误类型、缺字段/多字段、截断、字节分块边界、流中断、
非对象 payload、error 事件、多候选、同为 429 的不同原因。
其中"复核反例"一节逐条对应首轮复核报告 R1–R4、R6 与二轮复核 C1、C2
指出的输入（终止后改写结束原因/用量、官方消费上限与额度错误码），
检查器与演示共用 model_api_parsing.py 的同一套规则。
"""

import contextlib
import copy
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import api_samples
from model_api_parsing import (
    SUMMARY_MAX,
    TRIAGE_SCHEMA,
    anthropic_stream_ready,
    assemble_anthropic_stream,
    assemble_openai_stream,
    classify_http_error,
    classify_output,
    contract_problems,
    extract_anthropic_message,
    extract_openai_completion,
    openai_stream_ready,
    parse_sse_stream,
    should_retry,
    validate_against_schema,
)


def triage(**overrides):
    data = {
        "category": "bug",
        "urgency": "high",
        "summary": "无法登录，验证码持续报错",
        "needs_human": True,
    }
    data.update(overrides)
    return data


def run_openai_stream(text, size=9):
    """演示调用方的完整链路：字节块 → 事件 → 文本 → 门槛。"""
    events, incomplete = parse_sse_stream(api_samples.chunk_bytes(text, size))
    body, info = assemble_openai_stream(events)
    return events, body, info, incomplete


def run_anthropic_stream(text, size=7):
    events, incomplete = parse_sse_stream(api_samples.chunk_bytes(text, size))
    body, info = assemble_anthropic_stream(events)
    return events, body, info, incomplete


class TestSchemaValidator(unittest.TestCase):
    def test_valid_object_passes(self):
        self.assertEqual(validate_against_schema(triage(), TRIAGE_SCHEMA), [])

    def test_missing_required_field(self):
        data = triage()
        del data["needs_human"]
        problems = validate_against_schema(data, TRIAGE_SCHEMA)
        self.assertTrue(any("缺少必填字段：needs_human" in p for p in problems))

    def test_extra_field_rejected(self):
        problems = validate_against_schema(triage(confidence=0.9), TRIAGE_SCHEMA)
        self.assertTrue(any("契约外字段：confidence" in p for p in problems))

    def test_wrong_type_rejected(self):
        problems = validate_against_schema(triage(needs_human="true"), TRIAGE_SCHEMA)
        self.assertTrue(any("needs_human 类型应为 boolean" in p for p in problems))

    def test_enum_violation_rejected(self):
        problems = validate_against_schema(triage(category="urgent"), TRIAGE_SCHEMA)
        self.assertTrue(any("category 取值不在 enum 内" in p for p in problems))

    def test_non_object_top_level(self):
        for data in ([], None, 42, "hello", [{"category": "bug"}]):
            with self.subTest(data=data):
                problems = validate_against_schema(data, TRIAGE_SCHEMA)
                self.assertTrue(any("顶层类型应为 object" in p for p in problems))

    def test_unsupported_keyword_raises(self):
        bad_schema = {"type": "object", "properties": {"a": {"type": "string", "minLength": 1}},
                      "required": [], "additionalProperties": False}
        with self.assertRaises(ValueError):
            validate_against_schema({"a": "x"}, bad_schema)

    def test_adjacent_legal_outputs_pass(self):
        for data in (
            triage(category="other", urgency="low", summary="与产品无关的寒暄",
                   needs_human=False),
            triage(category="complaint", urgency="medium",
                   summary="多次反馈未解决，要求跟进", needs_human=True),
            triage(category="invalid", urgency="low", summary="输入为空",
                   needs_human=False),
            triage(category="question", urgency="low", summary="如何导出笔记",
                   needs_human=False),
            triage(category="refund", urgency="medium", summary="要求退还多扣年费",
                   needs_human=False),
        ):
            self.assertEqual(validate_against_schema(data, TRIAGE_SCHEMA), [],
                             msg=f"相邻合法输出被误拒：{data}")
            self.assertEqual(classify_output(json.dumps(data, ensure_ascii=False))[0],
                             "ok")

    # --- 复核 R2：支持范围必须白纸黑字执行，且与数据内容无关 -------------

    def _assert_checked_or_rejected(self, data, schema):
        """反例的统一期望：要么报出数据违规，要么明确拒绝这个 Schema。"""
        try:
            problems = validate_against_schema(data, schema)
        except ValueError:
            return  # 明确拒绝不支持的形状，同样符合教学边界
        self.assertTrue(problems, "不能在没有验证约束时返回合规")

    def test_nested_required_is_checked_or_rejected(self):
        schema = {"type": "object", "properties": {"child": {
            "type": "object", "properties": {"name": {"type": "string"}},
            "required": ["name"], "additionalProperties": False,
        }}, "required": ["child"], "additionalProperties": False}
        self._assert_checked_or_rejected({"child": {}}, schema)

    def test_object_root_enum_is_checked_or_rejected(self):
        schema = {"type": "object", "properties": {"a": {"type": "string"}},
                  "enum": [{"a": "allowed"}], "additionalProperties": False}
        self._assert_checked_or_rejected({"a": "wrong"}, schema)
        # 本检查器选择了收窄方案：根级 enum 属于明确拒绝的范围
        with self.assertRaises(ValueError):
            validate_against_schema({"a": "wrong"}, schema)

    def test_unsupported_keyword_rejected_even_without_that_field(self):
        # 数据 {} 里没有 child，但 Schema 声明了不支持的 minLength，
        # 必须先验证 Schema 形状再碰数据，不能静默返回"合规"
        schema = {"type": "object", "properties": {"child": {
            "type": "object", "properties": {"name": {"type": "string", "minLength": 1}},
        }}}
        with self.assertRaises(ValueError):
            validate_against_schema({}, schema)

    def test_flat_triage_shape_required(self):
        # 根 type 不是 object、additionalProperties 不是 false，都在拒绝范围内
        with self.assertRaises(ValueError):
            validate_against_schema({"a": "x"}, {"type": "string"})
        with self.assertRaises(ValueError):
            validate_against_schema(
                {"a": "x"},
                {"type": "object", "properties": {"a": {"type": "string"}},
                 "additionalProperties": True},
            )


class TestContractRules(unittest.TestCase):
    def test_complaint_requires_needs_human_true(self):
        data = triage(category="complaint", urgency="medium", needs_human=False)
        problems = contract_problems(data)
        self.assertTrue(any("needs_human 必须为 true" in p for p in problems))

    def test_high_requires_needs_human_true(self):
        data = triage(category="bug", urgency="high", needs_human=False)
        self.assertTrue(any("needs_human 必须为 true" in p
                            for p in contract_problems(data)))

    def test_low_question_requires_needs_human_false(self):
        data = triage(category="question", urgency="low", needs_human=True)
        self.assertTrue(any("needs_human 必须为 false" in p
                            for p in contract_problems(data)))

    def test_invalid_fixed_rules(self):
        problems = contract_problems(
            triage(category="invalid", urgency="high", summary="猜测的内容",
                   needs_human=True))
        self.assertTrue(any("urgency=low" in p for p in problems))
        self.assertTrue(any("needs_human=false" in p for p in problems))
        self.assertTrue(any("summary 只允许" in p for p in problems))

    def test_summary_length_limit(self):
        data = triage(category="question", urgency="low",
                      summary="问" * (SUMMARY_MAX + 1), needs_human=False)
        self.assertTrue(any(f"超过 {SUMMARY_MAX} 字" in p
                            for p in contract_problems(data)))


class TestClassifyOutput(unittest.TestCase):
    def test_layers_are_distinct(self):
        cases = [
            ("ok", json.dumps(triage(), ensure_ascii=False)),
            ("parse_error", '{"category": "bug", "urgency": "hi'),
            ("parse_error", "这不是 JSON"),
            ("schema_mismatch", "[]"),
            ("schema_mismatch", "null"),
            ("schema_mismatch", "42"),
            ("schema_mismatch", '"hello"'),
            ("schema_mismatch", json.dumps({"category": "bug"})),
            ("schema_mismatch", json.dumps(triage(needs_human="true"))),
            ("contract_mismatch", json.dumps(
                triage(category="complaint", urgency="medium",
                       needs_human=False), ensure_ascii=False)),
        ]
        for expected_layer, raw in cases:
            layer, _ = classify_output(raw)
            self.assertEqual(layer, expected_layer, msg=raw)

    def test_truncated_json_is_parse_error_not_ok(self):
        layer, problems = classify_output('{"category": "bug", "urgency": "hi')
        self.assertEqual(layer, "parse_error")
        self.assertTrue(problems)

    def test_legal_json_nonobject_is_schema_layer(self):
        # 复核 R6：[] / null / 42 / "hello" 都是合法 JSON，
        # 违反的是顶层 type，属于结构层而不是解析层
        for raw in ("[]", "null", "42", '"hello"'):
            with self.subTest(raw=raw):
                layer, problems = classify_output(raw)
                self.assertEqual(layer, "schema_mismatch")
                self.assertTrue(any("顶层类型应为 object" in p for p in problems))


class TestExtractResponses(unittest.TestCase):
    def test_openai_style_text(self):
        text, info = extract_openai_completion(api_samples.RESPONSE_OPENAI_OK)
        self.assertEqual(text, api_samples.TRIAGE_JSON)
        self.assertEqual(info["finish_reason"], "stop")
        self.assertFalse(info["truncated"])
        self.assertEqual(info["usage"]["total_tokens"], 353)

    def test_openai_reasoning_kept_separate(self):
        text, info = extract_openai_completion(
            api_samples.RESPONSE_OPENAI_WITH_REASONING)
        self.assertEqual(text, api_samples.TRIAGE_JSON)
        self.assertIsNotNone(info["reasoning"])
        self.assertNotIn(info["reasoning"], text)

    def test_openai_truncated_flag(self):
        text, info = extract_openai_completion(api_samples.RESPONSE_OPENAI_TRUNCATED)
        self.assertTrue(info["truncated"])
        self.assertEqual(classify_output(text)[0], "parse_error")

    def test_openai_tool_calls_content_null(self):
        text, info = extract_openai_completion(api_samples.RESPONSE_OPENAI_TOOLCALLS)
        self.assertIsNone(text)
        self.assertEqual(len(info["tool_calls"]), 1)
        self.assertTrue(any("第 05 章" in p for p in info["problems"]))

    def test_openai_missing_choices(self):
        text, info = extract_openai_completion({"id": "x"})
        self.assertIsNone(text)
        self.assertTrue(info["problems"])

    def test_anthropic_style_text_blocks(self):
        text, info = extract_anthropic_message(api_samples.RESPONSE_ANTHROPIC_OK)
        self.assertEqual(text, api_samples.TRIAGE_JSON)
        self.assertEqual(info["stop_reason"], "end_turn")
        self.assertEqual(info["usage"], {"input_tokens": 312, "output_tokens": 41})

    def test_anthropic_thinking_not_merged(self):
        text, info = extract_anthropic_message(
            api_samples.RESPONSE_ANTHROPIC_WITH_THINKING)
        self.assertEqual(text, api_samples.TRIAGE_JSON)
        self.assertEqual(info["thinking_blocks"], 1)

    def test_anthropic_refusal_flag(self):
        text, info = extract_anthropic_message(api_samples.RESPONSE_ANTHROPIC_REFUSAL)
        self.assertTrue(info["refused"])
        self.assertEqual(classify_output(text)[0], "parse_error")

    def test_anthropic_content_not_list(self):
        text, info = extract_anthropic_message({"content": "字符串"})
        self.assertIsNone(text)
        self.assertTrue(info["problems"])


class TestSseParsing(unittest.TestCase):
    """SSE 行状态机：任意字节切分下只派发被空行终止的完整事件。"""

    def test_byte_chunks_split_multibyte_characters(self):
        chunks = api_samples.chunk_bytes(api_samples.OPENAI_STREAM_TEXT, 9)
        broken = 0
        for chunk in chunks:
            try:
                chunk.decode("utf-8")
            except UnicodeDecodeError:
                broken += 1
        self.assertGreater(broken, 0, "示例应演示切进多字节字符的分块")

    def test_chunk_size_does_not_change_events(self):
        baseline, _ = parse_sse_stream(
            api_samples.chunk_bytes(api_samples.OPENAI_STREAM_TEXT, 9))
        for size in (1, 3, 9, 64, 4096):
            events, incomplete = parse_sse_stream(
                api_samples.chunk_bytes(api_samples.OPENAI_STREAM_TEXT, size))
            self.assertFalse(incomplete, msg=f"size={size}")
            self.assertEqual(events, baseline, msg=f"size={size}")
            self.assertEqual(len(events), 10)

    def test_split_multibyte_between_two_chunks(self):
        # "验"是 3 字节字符；刻意在字符中间切开
        raw = 'data: {"choices":[{"index":0,"delta":{"content":"验"}}]}\n\n'
        encoded = raw.encode("utf-8")
        cut = encoded.index("验".encode("utf-8")) + 1
        events, incomplete = parse_sse_stream([encoded[:cut], encoded[cut:]])
        self.assertFalse(incomplete)
        text, _ = assemble_openai_stream(events)
        self.assertEqual(text, "验")

    def test_incomplete_trailing_bytes_reported(self):
        # 流尾只剩半个中文字符：无法证明它是否完整，只能报中断；
        # 同时这一行没有行结束符，所以不派发事件
        raw = 'data: {"delta":{"content":"验"}}\n\n'.encode("utf-8")
        cut = raw.index("验".encode("utf-8")) + 1
        events, incomplete = parse_sse_stream([raw[:cut], raw[cut:cut + 1]])
        self.assertTrue(incomplete)
        self.assertEqual(events, [])

    def test_event_name_and_multiple_data_lines(self):
        raw = b"event: message_start\ndata: {\"a\":\ndata: 1}\n\n"
        events, incomplete = parse_sse_stream([raw])
        self.assertFalse(incomplete)
        self.assertEqual(events, [{"event": "message_start", "data": '{"a":\n1}'}])

    def test_comment_and_id_retry_lines_do_not_produce_events(self):
        # 注释行与 id/retry 字段不改变事件内容；重连语义不在本示例范围
        raw = b": keepalive\nid: 42\nretry: 1000\n\n"
        events, incomplete = parse_sse_stream([raw])
        self.assertEqual(events, [])
        self.assertFalse(incomplete)

    # --- 复核 R1 反例 ---------------------------------------------------

    def test_unterminated_done_is_not_dispatched(self):
        # 未收尾的残片不能被人为补两个换行伪装成完整事件
        events, incomplete = parse_sse_stream([b"data: [DONE]"])
        self.assertTrue(incomplete)
        self.assertEqual(events, [])

    def test_unterminated_event_not_dispatched(self):
        events, incomplete = parse_sse_stream([b"data: first\n\ndata: second\n"])
        self.assertTrue(incomplete)
        self.assertEqual([event["data"] for event in events], ["first"])

    def test_line_endings_across_byte_chunks(self):
        for newline in (b"\r\n", b"\r"):
            with self.subTest(newline=newline):
                raw = (b"data: first" + newline * 2
                       + b"data: second" + newline * 2)
                events, incomplete = parse_sse_stream(
                    [raw[i:i + 1] for i in range(len(raw))])
                self.assertFalse(incomplete)
                self.assertEqual([event["data"] for event in events],
                                 ["first", "second"])

    def test_cr_only_and_crlf_mixed_stream(self):
        # CR、CRLF、LF 三种行结束符混用，且每个空行都只由其中一种组成
        raw = (b"data: a\r\rdata: b\r\n\r\ndata: c\n\n")
        events, incomplete = parse_sse_stream(
            [raw[i:i + 1] for i in range(len(raw))])
        self.assertFalse(incomplete)
        self.assertEqual([event["data"] for event in events], ["a", "b", "c"])

    def test_data_spaces_preserved(self):
        # 冒号后只去掉一个可选空格，其余字符原样保留
        events, incomplete = parse_sse_stream([b"data:  hello  \n\n"])
        self.assertFalse(incomplete)
        self.assertEqual(events[0]["data"], " hello  ")

    def test_event_name_space_rule_matches_data(self):
        events, _ = parse_sse_stream([b"event:  ping \n\n"])
        self.assertEqual(events, [])  # 没有 data 行 → 不派发
        events, _ = parse_sse_stream([b"event:  ping \ndata: x\n\n"])
        self.assertEqual(events[0]["event"], " ping ")


class TestStreamingAssembly(unittest.TestCase):
    def test_openai_stream_round_trip(self):
        events, body, info, incomplete = run_openai_stream(
            api_samples.OPENAI_STREAM_TEXT)
        self.assertFalse(incomplete)
        self.assertEqual(body, api_samples.TRIAGE_JSON)
        self.assertTrue(info["done"])
        self.assertEqual(info["finish_reason"], "stop")
        self.assertFalse(info["truncated"])
        self.assertEqual(info["usage"]["total_tokens"], 353)
        self.assertEqual(info["problems"], [])
        self.assertEqual(classify_output(body)[0], "ok")

    def test_anthropic_stream_round_trip(self):
        events, body, info, incomplete = run_anthropic_stream(
            api_samples.ANTHROPIC_STREAM_TEXT)
        self.assertFalse(incomplete)
        self.assertEqual(body, api_samples.TRIAGE_JSON)
        self.assertTrue(info["started"])
        self.assertTrue(info["stopped"])
        self.assertEqual(info["stop_reason"], "end_turn")
        self.assertEqual(info["usage"], {"input_tokens": 312, "output_tokens": 41})

    def test_interrupted_stream_is_incomplete(self):
        chunks = api_samples.chunk_bytes(api_samples.OPENAI_STREAM_TEXT, 9)
        events, incomplete = parse_sse_stream(chunks[:14])
        self.assertTrue(incomplete)
        # 未被空行终止的残片不派发，[DONE] 也不会被伪造出来
        self.assertNotIn("[DONE]", [event["data"] for event in events])
        body, info = assemble_openai_stream(events)
        self.assertFalse(info["done"])
        self.assertNotEqual(body, api_samples.TRIAGE_JSON)
        accepted, blocking = openai_stream_ready(info, incomplete)
        self.assertFalse(accepted)
        self.assertTrue(any("残片" in p for p in blocking))

    def test_partial_json_delta_alone_is_unparseable(self):
        # 单个增量片段不是合法 JSON：只有拼装完成后才能解析
        with self.assertRaises(ValueError):
            json.loads('{"categ')

    def test_malformed_data_line_recorded_not_crash(self):
        raw = "data: {不是合法 JSON\n\ndata: [DONE]\n\n"
        events, incomplete = parse_sse_stream([raw.encode("utf-8")])
        text, info = assemble_openai_stream(events)
        self.assertEqual(text, "")
        self.assertTrue(info["problems"])
        self.assertTrue(info["done"])

    # --- 复核 R3 反例 ---------------------------------------------------

    def test_openai_nonobject_event_is_reported(self):
        text, info = assemble_openai_stream([{"event": None, "data": "null"}])
        self.assertEqual(text, "")
        self.assertTrue(info["problems"])
        for data in ("null", "[]", "42", '"hello"'):
            with self.subTest(data=data):
                _, probe = assemble_openai_stream([{"event": None, "data": data}])
                self.assertTrue(probe["problems"])

    def test_anthropic_nonobject_event_is_reported(self):
        for data in ("[]", "null", "42"):
            with self.subTest(data=data):
                text, info = assemble_anthropic_stream(
                    [{"event": None, "data": data}])
                self.assertEqual(text, "")
                self.assertTrue(info["problems"])

    def test_openai_error_event_is_reported(self):
        events = [
            {"event": None,
             "data": json.dumps({"error": {"type": "server_error",
                                           "message": "fixture"}})},
            {"event": None, "data": "[DONE]"},
        ]
        text, info = assemble_openai_stream(events)
        self.assertTrue(info["problems"])
        accepted, blocking = openai_stream_ready(info, False)
        self.assertFalse(accepted)
        self.assertTrue(any("error" in p for p in blocking))

    def test_choices_are_not_concatenated(self):
        event = {"event": None, "data": json.dumps({"choices": [
            {"index": 0, "delta": {"content": "A"}},
            {"index": 1, "delta": {"content": "B"}},
        ]})}
        text, info = assemble_openai_stream([event])
        self.assertNotEqual(text, "AB")
        self.assertEqual(text, "A")
        self.assertTrue(any("index" in p for p in info["problems"]))

    def test_data_after_done_is_not_appended(self):
        head = {"event": None, "data": json.dumps(
            {"choices": [{"index": 0, "delta": {"content": "前"}}]})}
        tail = {"event": None, "data": json.dumps(
            {"choices": [{"index": 0, "delta": {"content": "多余"}}],
             "usage": {"total_tokens": 999}})}
        events = [head, {"event": None, "data": "[DONE]"}, tail]
        text, info = assemble_openai_stream(events)
        self.assertEqual(text, "前")
        self.assertIsNone(info["usage"])
        self.assertTrue(info["problems"])

    # --- 二轮复核 C1 反例：message_stop 之后不能改写任何状态 -----------

    def _anthropic_events(self):
        events, _ = parse_sse_stream(
            api_samples.chunk_bytes(api_samples.ANTHROPIC_STREAM_TEXT, 7))
        return events

    def _set_anthropic_stop_reason(self, events, reason):
        for item in events:
            payload = json.loads(item["data"])
            if payload["type"] == "message_delta":
                payload["delta"]["stop_reason"] = reason
                item["data"] = json.dumps(payload)

    def _anthropic_event(self, payload):
        return {"event": payload["type"], "data": json.dumps(payload)}

    def test_stop_reason_cannot_be_rewritten_after_message_stop(self):
        # 截断/拒答不能被一条尾随的 message_delta "洗"成正常结束
        for original in ("max_tokens", "refusal"):
            with self.subTest(original=original):
                events = self._anthropic_events()
                self._set_anthropic_stop_reason(events, original)
                events.append(self._anthropic_event(
                    {"type": "message_delta", "delta": {"stop_reason": "end_turn"}}))
                text, info = assemble_anthropic_stream(events)
                self.assertEqual(classify_output(text)[0], "ok")  # 文本碰巧完整
                self.assertEqual(info["stop_reason"], original)
                self.assertFalse(anthropic_stream_ready(info, False)[0])

    def test_usage_cannot_be_rewritten_after_message_stop(self):
        events = self._anthropic_events()
        _, expected = assemble_anthropic_stream(events)
        expected_usage = copy.deepcopy(expected["usage"])
        events.append(self._anthropic_event(
            {"type": "message_delta", "delta": {},
             "usage": {"output_tokens": 9999}}))
        _, info = assemble_anthropic_stream(events)
        self.assertEqual(info["usage"], expected_usage)
        self.assertTrue(info["problems"])

    def test_message_start_after_stop_does_not_reopen(self):
        events = self._anthropic_events()
        events.append(self._anthropic_event(
            {"type": "message_start", "message": {"usage": {"input_tokens": 1}}}))
        _, info = assemble_anthropic_stream(events)
        self.assertEqual(info["usage"]["input_tokens"], 312)
        self.assertTrue(info["problems"])


class TestStreamReadinessGate(unittest.TestCase):
    """完成门槛：无残片 + 终止标记 + 允许完成的结束原因 + 无协议问题。"""

    def test_openai_all_four_conditions_pass(self):
        _, text, info, incomplete = run_openai_stream(
            api_samples.OPENAI_STREAM_TEXT)
        accepted, blocking = openai_stream_ready(info, incomplete)
        self.assertTrue(accepted, msg=str(blocking))
        self.assertEqual(blocking, [])
        self.assertEqual(classify_output(text)[0], "ok")

    def test_openai_missing_done_marker_blocks_even_if_text_complete(self):
        # 文本已完整且能解析，但终止标记没收到：门槛必须拒绝
        _, text, info, incomplete = run_openai_stream(
            api_samples.OPENAI_STREAM_NO_DONE_TEXT)
        self.assertEqual(text, api_samples.TRIAGE_JSON)
        self.assertEqual(classify_output(text)[0], "ok")
        accepted, blocking = openai_stream_ready(info, incomplete)
        self.assertFalse(accepted)
        self.assertTrue(any("[DONE]" in p for p in blocking))

    def test_openai_length_finish_reason_blocks(self):
        _, text, info, incomplete = run_openai_stream(
            api_samples.OPENAI_STREAM_LENGTH_TEXT)
        self.assertTrue(info["done"])
        self.assertEqual(info["finish_reason"], "length")
        accepted, blocking = openai_stream_ready(info, incomplete)
        self.assertFalse(accepted)
        self.assertTrue(any("length" in p for p in blocking))

    def test_openai_error_event_blocks(self):
        _, text, info, incomplete = run_openai_stream(
            api_samples.OPENAI_STREAM_ERROR_TEXT)
        self.assertTrue(info["done"])
        self.assertEqual(text, api_samples.TRIAGE_JSON)
        accepted, _ = openai_stream_ready(info, incomplete)
        self.assertFalse(accepted)

    def test_openai_tool_request_not_counted_as_triage_success(self):
        events = [{"event": None, "data": json.dumps({"choices": [{
            "index": 0, "finish_reason": "tool_calls",
            "delta": {"content": api_samples.TRIAGE_JSON}}]})},
            {"event": None, "data": "[DONE]"}]
        text, info = assemble_openai_stream(events)
        self.assertEqual(classify_output(text)[0], "ok")  # 文本碰巧能解析
        accepted, blocking = openai_stream_ready(info, False)
        self.assertFalse(accepted, msg=str(blocking))

    def test_anthropic_gate_requires_end_turn_and_message_stop(self):
        _, text, info, incomplete = run_anthropic_stream(
            api_samples.ANTHROPIC_STREAM_TEXT)
        self.assertTrue(anthropic_stream_ready(info, incomplete)[0])

        _, text, info, incomplete = run_anthropic_stream(
            api_samples.ANTHROPIC_STREAM_MAX_TOKENS_TEXT)
        self.assertTrue(info["stopped"])
        accepted, blocking = anthropic_stream_ready(info, incomplete)
        self.assertFalse(accepted)
        self.assertTrue(any("max_tokens" in p for p in blocking))

    def test_anthropic_gate_rejects_refusal_and_unterminated_stream(self):
        events = [{"event": None, "data": json.dumps(
            {"type": "message_start", "message": {"usage": {"input_tokens": 1}}})},
            {"event": None, "data": json.dumps(
                {"type": "message_delta", "delta": {"stop_reason": "refusal"}})}]
        _, info = assemble_anthropic_stream(events)
        accepted, blocking = anthropic_stream_ready(info, True)
        self.assertFalse(accepted)
        self.assertEqual(len(blocking), 3)  # 残片 + 未收到 message_stop + refusal


class TestErrorBranches(unittest.TestCase):
    def test_http_status_classification_without_body(self):
        for status, kind in ((400, "invalid_request"), (401, "invalid_api_key"),
                             (403, "access_denied"), (404, "not_found"),
                             (413, "request_too_large"),
                             (500, "server_error"), (529, "server_error"),
                             (418, "unknown")):
            self.assertEqual(classify_http_error(status), kind)

    def test_429_needs_the_body_to_tell_the_reason(self):
        # 同一个 429：读不出原因就是 unknown，不再自动判成瞬时限流
        self.assertEqual(classify_http_error(429), "unknown")
        self.assertEqual(classify_http_error(429, {}), "unknown")

    def test_429_rate_limited_bodies(self):
        for body in (api_samples.ERROR_429_ANTHROPIC_STYLE[1],
                     {"error": {"code": "rate_limit_exceeded"}},
                     {"code": "Throttling.RateQuota", "message": "虚构"}):
            with self.subTest(body=body):
                self.assertEqual(classify_http_error(429, body), "rate_limited")

    def test_429_quota_bodies(self):
        for body in (api_samples.ERROR_429_OPENAI_QUOTA[1],
                     {"code": "Throttling.AllocationQuota", "message": "虚构"},
                     {"code": "Arrearage", "message": "虚构"}):
            with self.subTest(body=body):
                self.assertEqual(classify_http_error(429, body), "quota_exceeded")

    # --- 二轮复核 C2 反例：官方的消费上限与额度错误码 -----------------

    def test_anthropic_spend_cap_is_not_retryable(self):
        # 官方判别字段在 error.details.error_code，与限速共用 rate_limit_error
        kind = classify_http_error(429, api_samples.ERROR_429_ANTHROPIC_SPEND_CAP[1])
        self.assertEqual(kind, "quota_exceeded")
        self.assertFalse(should_retry(kind)[0])

    def test_openai_explicit_quota_codes(self):
        for code in ("credit_balance_exhausted",
                     "organization_spend_limit_exceeded",
                     "project_spend_limit_exceeded",
                     "organization_usage_limit_exceeded"):
            with self.subTest(code=code):
                kind = classify_http_error(429, {"error": {"code": code}})
                self.assertEqual(kind, "quota_exceeded")
                self.assertFalse(should_retry(kind)[0])

    def test_bailian_top_level_code_still_split_by_reason(self):
        cases = (("Throttling.AllocationQuota", "quota_exceeded", False),
                 ("Throttling.RateQuota", "rate_limited", True))
        for code, expected, retry in cases:
            with self.subTest(code=code):
                kind = classify_http_error(429, {"code": code})
                self.assertEqual(kind, expected)
                self.assertEqual(should_retry(kind)[0], retry)

    def test_specific_quota_beats_generic_rate_limit_type(self):
        # 同一个错误体里既有 rate_limit_error 又有额度码：额度优先
        body = {"error": {"type": "rate_limit_error", "code": "insufficient_quota"}}
        self.assertEqual(classify_http_error(429, body), "quota_exceeded")

    def test_non_429_status_mapping_unchanged_by_body(self):
        self.assertEqual(classify_http_error(401, api_samples.ERROR_429_OPENAI_QUOTA[1]),
                         "invalid_api_key")

    def test_rejected_requests_not_retried(self):
        for kind in ("invalid_request", "invalid_api_key", "access_denied",
                     "not_found", "request_too_large"):
            retry, reason = should_retry(kind)
            self.assertFalse(retry, msg=kind)
            self.assertTrue(reason)

    def test_rate_limited_retryable(self):
        retry, reason = should_retry("rate_limited")
        self.assertTrue(retry)
        self.assertIn("有限", reason)

    def test_quota_exceeded_not_retryable(self):
        retry, reason = should_retry("quota_exceeded")
        self.assertFalse(retry)
        self.assertIn("余额", reason)
        self.assertIn("额度", reason)

    def test_unknown_kind_not_retried(self):
        for kind in ("unknown", "something_else"):
            retry, reason = should_retry(kind)
            self.assertFalse(retry, msg=kind)
            self.assertTrue(reason)

    def test_timeout_readonly_vs_side_effects(self):
        retry_read, _ = should_retry("timeout", side_effects=False)
        retry_write, reason = should_retry("timeout", side_effects=True)
        self.assertTrue(retry_read)
        self.assertFalse(retry_write)
        self.assertIn("确认状态", reason)

    def test_server_error_side_effects_not_auto_retried(self):
        retry, _ = should_retry("server_error", side_effects=True)
        self.assertFalse(retry)

    def test_same_429_different_actions(self):
        # 复核 R4/C2 验收：同为 429，四个样本的动作各不相同
        kinds = [classify_http_error(429, body)
                 for _, body in (api_samples.ERROR_429_ANTHROPIC_STYLE,
                                 api_samples.ERROR_429_OPENAI_QUOTA,
                                 api_samples.ERROR_429_ANTHROPIC_SPEND_CAP,
                                 api_samples.ERROR_429_UNKNOWN)]
        self.assertEqual(kinds, ["rate_limited", "quota_exceeded",
                                 "quota_exceeded", "unknown"])
        self.assertEqual([should_retry(kind)[0] for kind in kinds],
                         [True, False, False, False])


class TestDemoConsistency(unittest.TestCase):
    def test_request_schema_is_the_same_rule_source(self):
        # 请求体里的 Schema 不是手抄副本：它由 TRIAGE_SCHEMA 深拷贝而来，
        # 值必须完全相等；深拷贝只保证两边不会互相改写。
        request_schema = api_samples.REQUEST_OPENAI_STYLE["response_format"][
            "json_schema"]["schema"]
        self.assertEqual(request_schema, TRIAGE_SCHEMA)
        self.assertIsNot(request_schema, TRIAGE_SCHEMA)
        # 构造即同源：改动请求体里的 Schema 不会影响检查器用的常量
        request_schema["required"].append("confidence")
        try:
            self.assertNotIn("confidence", TRIAGE_SCHEMA["required"])
            self.assertNotIn("confidence", TRIAGE_SCHEMA["properties"])
        finally:
            request_schema["required"].remove("confidence")

    def test_checker_accepts_the_request_declared_schema(self):
        request_schema = api_samples.REQUEST_OPENAI_STYLE["response_format"][
            "json_schema"]["schema"]
        # 请求声明的 Schema 必须落在本地检查器的支持范围内
        self.assertEqual(validate_against_schema(triage(), request_schema), [])

    def test_expected_label_follows_contract(self):
        # 演示工单"账号进不去且仍在发生"→ bug/high/true（第 03 章规则）
        layer, problems = classify_output(api_samples.TRIAGE_JSON)
        self.assertEqual(layer, "ok", msg=str(problems))

    def test_stream_samples_agree_with_nonstream_sample(self):
        self.assertEqual(api_samples.TRIAGE_JSON,
                         json.dumps(triage(), ensure_ascii=False))

    def test_demo_runs_offline_and_reports_gate_rejections(self):
        # 五段演示必须能跑完，并且门槛拒绝的分支要被打印出来
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            api_samples.main()
        output = buffer.getvalue()
        self.assertIn("1. 请求体", output)
        self.assertIn("5. 接口错误分支", output)
        self.assertIn("完成门槛 accepted = True", output)
        self.assertIn("完成门槛 accepted = False", output)
        self.assertIn("quota_exceeded", output)
        self.assertNotIn("Traceback", output)


if __name__ == "__main__":
    unittest.main()
