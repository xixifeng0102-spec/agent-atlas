"""第 06 章示例测试：验证循环机制，不验证模型能力。

全部离线，不访问模型服务、不产生费用。断言重点放在三件事上：

1. **实际发生了什么**：工具真被调用了几次、哪些请求被拒绝但仍有对应结果；
2. **停止是否守规矩**：预算到边界后不再偷偷执行一步，取消只在检查点生效；
3. **失败是否被吞掉**：未知工具、坏参数、异常、无用量都不能变成空成功。

替身（``CitationWalkModel``）的选择规则写在 ``agent_loop_samples.py`` 里，
这些测试证明的是循环机制按规则运行，不证明任何真实模型会选对工具。
"""

import ast
import io
import json
import re
import unittest
from contextlib import redirect_stderr
from unittest import mock

import agent_loop as demo
import agent_loop_samples as samples


def call(name, args, index=1):
    return {"id": f"call_t{index}", "type": "function",
            "function": {"name": name,
                         "arguments": json.dumps(args, ensure_ascii=False)}}


def turn(content=None, calls=None, usage=None):
    reply = {"role": "assistant", "content": content, "tool_calls": calls}
    if usage is not None:
        reply["usage"] = usage
    return reply


class FixedModel:
    """按队列返回预先构造的返回；只用于测试循环分支，不代表模型策略。"""

    name = "FixedModel"

    def __init__(self, replies):
        self.replies = list(replies)
        self.seen_messages = []
        self.calls = 0

    def chat(self, messages, tools):
        self.calls += 1
        self.seen_messages.append(messages)
        if not self.replies:
            raise AssertionError("测试替身的返回已用尽：循环多走了一步")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def make_toolkit(**kwargs):
    return samples.make_toolkit(**kwargs)


def run(replies, model=None, **kwargs):
    toolkit = kwargs.pop("toolkit", None) or make_toolkit()
    if model is None:
        model = FixedModel(replies)
    chat = model.chat
    result = demo.run_loop(chat, toolkit, **kwargs)
    return result, toolkit, model


class SchemaSubsetTests(unittest.TestCase):
    """声明子集：超出范围要报错，不能静默放行。"""

    def test_string_field_is_accepted(self):
        spec = demo.build_tool_spec("t", "d", {"paper_id": {"type": "string"}})
        self.assertEqual(spec["schema"]["properties"], {"paper_id": {"type": "string"}})
        self.assertFalse(spec["side_effects"])
        self.assertTrue(spec["read_only"])

    def test_non_string_type_is_rejected(self):
        with self.assertRaises(demo.UnsupportedSchema):
            demo.build_tool_spec("t", "d", {"n": {"type": "integer"}})

    def test_unknown_declaration_is_rejected(self):
        with self.assertRaises(demo.UnsupportedSchema):
            demo.build_tool_spec("t", "d", {"a": {"type": "string", "enum": ["x"]}})

    def test_bad_pattern_is_rejected(self):
        with self.assertRaises(demo.UnsupportedSchema):
            demo.build_tool_spec("t", "d", {"a": {"type": "string", "pattern": "(("}})

    def test_required_field_must_be_declared(self):
        with self.assertRaises(demo.UnsupportedSchema):
            demo.build_tool_spec("t", "d", {"a": {"type": "string"}}, required=("b",))

    def test_read_only_and_side_effects_conflict(self):
        with self.assertRaises(demo.UnsupportedSchema):
            demo.build_tool_spec("t", "d", {"a": {"type": "string"}},
                                 side_effects=True, read_only=True)

    def test_definitions_and_validation_share_one_source(self):
        specs = samples.build_specs()
        definitions = demo.tool_definitions(specs)
        by_name = {d["function"]["name"]: d["function"] for d in definitions}
        for spec in specs:
            self.assertEqual(by_name[spec["name"]]["parameters"], spec["schema"])
            self.assertNotIn("max_length", json.dumps(by_name[spec["name"]]))
        # 同一条规则在执行端同样生效
        paper_spec = next(s for s in specs if s["name"] == "get_paper_record")
        with self.assertRaises(ValueError):
            demo.validate_arguments(paper_spec, '{"paper_id":"paper-1"}')

    def test_toolkit_requires_declaration_and_handler_to_match(self):
        with self.assertRaises(ValueError):
            demo.Toolkit(samples.build_specs(), {"get_paper_record": lambda **k: {}},
                         [{"role": "user", "content": "x"}])


class ArgumentValidationTests(unittest.TestCase):
    def setUp(self):
        self.spec = next(s for s in samples.build_specs()
                         if s["name"] == "get_paper_record")

    def valid(self, raw):
        return demo.validate_arguments(self.spec, raw)

    def test_valid_arguments_parse_to_dict(self):
        self.assertEqual(self.valid('{"paper_id":"paper-001"}'),
                         {"paper_id": "paper-001"})

    def test_rejected_payloads(self):
        cases = [
            ('{"paper_id":"paper-1"}', "必须符合"),
            ('{"paper_id":"PAPER-001"}', "必须符合"),
            ('{"paper_id":"paper-0001"}', "必须符合"),
            ('{"paper_id":1}', "字符串"),
            ('{"paper_id":true}', "字符串"),
            ('{"paper_id":null}', "字符串"),
            ('{"paper_id":"paper-001","extra":"x"}', "只接受"),
            ('{}', "缺少必填"),
            ('[]', "对象"),
            ('"paper-001"', "对象"),
            ('{"paper_id":"paper-001", "paper_id":"paper-002"}', "重复字段"),
            ('{"paper_id":NaN}', "有效 JSON"),
            ('{"paper_id":Infinity}', "有效 JSON"),
            ('not json at all', "有效 JSON"),
            ('', "有效 JSON"),
        ]
        for raw, fragment in cases:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError) as caught:
                    self.valid(raw)
                self.assertIn(fragment, str(caught.exception))

    def test_overlong_string_is_rejected_before_parsing(self):
        with self.assertRaises(ValueError):
            self.valid('{"paper_id":"' + "x" * 5000 + '"}')

    def test_non_string_raw_is_rejected(self):
        for raw in (None, {"paper_id": "paper-001"}, 42):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    self.valid(raw)

    def test_zero_argument_tool_rejects_any_field(self):
        spec = next(s for s in samples.build_specs() if s["name"] == "flaky_index")
        self.assertEqual(demo.validate_arguments(spec, "{}"), {})
        with self.assertRaises(ValueError):
            demo.validate_arguments(spec, '{"paper_id":"paper-001"}')

    def test_max_length_rule_is_enforced(self):
        spec = demo.build_tool_spec("note_tool", "d",
                                    {"note": {"type": "string", "max_length": 3}},
                                    required=("note",))
        self.assertEqual(demo.validate_arguments(spec, '{"note":"abc"}'),
                         {"note": "abc"})
        with self.assertRaises(ValueError):
            demo.validate_arguments(spec, '{"note":"abcd"}')


class ModelOutputJudgementTests(unittest.TestCase):
    def test_plain_answer_has_no_calls(self):
        normalized = demo.normalize_assistant_turn(turn(content="答案"))
        self.assertEqual(normalized["tool_calls"], [])

    def test_calls_and_content_both_kept(self):
        normalized = demo.normalize_assistant_turn(
            turn(content="我查一下", calls=[call("get_paper_record",
                                                 {"paper_id": "paper-001"})]))
        self.assertEqual(normalized["content"], "我查一下")
        self.assertEqual(len(normalized["tool_calls"]), 1)

    def test_empty_reply_is_not_success(self):
        for reply in (turn(), turn(content="   "), turn(content="")):
            with self.subTest(reply=reply):
                with self.assertRaises(demo.ModelOutputError):
                    demo.normalize_assistant_turn(reply)

    def test_structural_problems_raise(self):
        bad = ["字符串", {"role": "user", "content": "x"},
               {"role": "assistant", "content": 5},
               {"role": "assistant", "content": None, "tool_calls": "x"},
               {"role": "assistant", "content": "x", "usage": 1}]
        for item in bad:
            with self.subTest(item=item):
                with self.assertRaises((demo.ModelOutputError,)):
                    demo.normalize_assistant_turn(item)

    def test_batch_integrity_checks(self):
        with self.assertRaises(demo.ProtocolError):
            demo.check_call_batch([call("t", {}, 1), call("t", {}, 1)])  # 同 ID
        with self.assertRaises(demo.ProtocolError):
            demo.check_call_batch([{"id": "", "type": "function",
                                    "function": {"name": "t", "arguments": "{}"}}])
        with self.assertRaises(demo.ProtocolError):
            demo.check_call_batch([{"id": "a", "type": "custom",
                                    "function": {"name": "t", "arguments": "{}"}}])
        with self.assertRaises(demo.ProtocolError):
            demo.check_call_batch([{"id": "a", "type": "function",
                                    "function": {"name": "t", "arguments": {}}}])
        with self.assertRaises(demo.ProtocolError):
            demo.check_call_batch(["不是对象"])

    def test_valid_batch_passes_even_with_different_names(self):
        demo.check_call_batch([call("get_paper_record", {"paper_id": "paper-001"}, 1),
                               call("list_citations", {"paper_id": "paper-001"}, 2)])


class HappyPathTests(unittest.TestCase):
    def test_scripted_walk_completes(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock)
        model = samples.CitationWalkModel(clock=clock)
        result = demo.run_loop(model.chat, toolkit, demo.Budget(), clock)
        self.assertEqual(result.stop_reason, "final_answer")
        self.assertTrue(result.completed)
        self.assertEqual(result.model_calls, 3)
        self.assertEqual(result.tool_calls_executed, 3)
        self.assertEqual(result.budget.steps, 3)

    def test_request_and_result_correspond(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock)
        model = samples.CitationWalkModel(clock=clock)
        result = demo.run_loop(model.chat, toolkit, demo.Budget(), clock)
        ids = result.tool_call_ids()
        self.assertTrue(ids["matched"], ids)
        self.assertEqual(ids["missing"], [])
        self.assertEqual(ids["requested"], ids["returned"], 3)

    def test_original_assistant_request_is_preserved(self):
        replies = [turn(content="查一下", calls=[call("get_paper_record",
                                                     {"paper_id": "paper-001"})]),
                   turn(content="paper-001 可借阅")]
        result, toolkit, model = run(replies)
        assistant = [m for m in result.messages if m.get("tool_calls")]
        self.assertEqual(len(assistant), 1)
        self.assertEqual(assistant[0]["role"], "assistant")
        self.assertEqual(assistant[0]["tool_calls"][0]["id"], "call_t1")
        tool_messages = [m for m in result.messages if m["role"] == "tool"]
        self.assertEqual(tool_messages[0]["tool_call_id"], "call_t1")

    def test_answer_only_mentions_observed_ids(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock)
        result = demo.run_loop(samples.CitationWalkModel(clock=clock).chat, toolkit,
                               demo.Budget())
        mentioned = set(re.findall(r"paper-[0-9]{3}", result.answer))
        observed = set()
        for message in result.messages:
            if message["role"] == "tool":
                observed |= set(re.findall(r"paper-[0-9]{3}", message["content"]))
        self.assertTrue(mentioned <= observed, mentioned - observed)

    def test_transcript_ends_with_the_final_answer(self):
        toolkit = make_toolkit()
        result = demo.run_loop(samples.CitationWalkModel().chat, toolkit,
                               demo.Budget())
        self.assertEqual(result.stop_reason, "final_answer")
        self.assertEqual(result.messages[-1]["role"], "assistant")
        self.assertEqual(result.messages[-1]["content"], result.answer)
        self.assertIsNone(result.messages[-1].get("tool_calls"))

    def test_two_lookups_in_one_turn_are_both_executed(self):
        replies = [turn(content="一次两条", calls=[
            call("get_paper_record", {"paper_id": "paper-001"}, 1),
            call("get_paper_record", {"paper_id": "paper-002"}, 2)]),
            turn(content="都查到了")]
        result, toolkit, model = run(replies)
        self.assertEqual(toolkit.count_of("get_paper_record"), 2)
        self.assertEqual(toolkit.calls, [
            ("get_paper_record", '{"paper_id": "paper-001"}'),
            ("get_paper_record", '{"paper_id": "paper-002"}'),
        ])
        self.assertEqual(result.tool_call_ids()["requested"], 2)
        self.assertTrue(result.tool_call_ids()["matched"])

    def test_no_tool_run_is_normal_completion(self):
        toolkit = make_toolkit(task_text=samples.NO_TOOL_TEXT)
        result = demo.run_loop(samples.NoToolModel().chat, toolkit, demo.Budget())
        self.assertEqual(result.stop_reason, "final_answer")
        self.assertEqual(toolkit.count_of(), 0)
        self.assertEqual(result.model_calls, 1)

    def test_observation_changes_the_path(self):
        records = {k: dict(v) for k, v in samples.RECORDS.items()}
        records["paper-001"] = dict(records["paper-001"], citations=[])
        empty_root = make_toolkit(records=records)
        short = demo.run_loop(samples.CitationWalkModel().chat, empty_root,
                              demo.Budget())
        full_root = make_toolkit()
        long = demo.run_loop(samples.CitationWalkModel().chat, full_root,
                             demo.Budget())
        self.assertEqual(short.stop_reason, "final_answer")
        self.assertEqual(short.model_calls, 2)
        self.assertEqual(long.model_calls, 3)
        self.assertEqual(long.tool_calls_executed - short.tool_calls_executed, 2)
        self.assertIn("（没有引用）", short.answer)

    def test_missing_root_record_is_handed_back(self):
        records = {k: dict(v) for k, v in samples.RECORDS.items()}
        records.pop("paper-001")
        toolkit = make_toolkit(records=records)
        result = demo.run_loop(samples.CitationWalkModel().chat, toolkit,
                               demo.Budget())
        self.assertEqual(result.stop_reason, "final_answer")
        self.assertIn("需要你确认编号", result.answer)
        self.assertEqual(result.tool_calls_executed, 1)


class FailureBranchTests(unittest.TestCase):
    def test_unknown_tool_is_not_executed(self):
        replies = [turn(content="删掉它", calls=[call("delete_paper",
                                                     {"paper_id": "paper-001"})]),
                   turn(content="不能删")]
        result, toolkit, model = run(replies)
        self.assertEqual(toolkit.count_of(), 0)
        tool_message = [m for m in result.messages if m["role"] == "tool"][0]
        self.assertEqual(json.loads(tool_message["content"])["error"]["code"],
                         "UNKNOWN_TOOL")

    def test_invalid_arguments_never_reach_handler(self):
        replies = [turn(content="查", calls=[call("get_paper_record",
                                                  {"paper_id": "paper-1"})]),
                   turn(content="参数不对")]
        result, toolkit, model = run(replies)
        self.assertEqual(toolkit.count_of("get_paper_record"), 0)
        codes = [json.loads(m["content"])["error"]["code"]
                 for m in result.messages if m["role"] == "tool"]
        self.assertEqual(codes, ["INVALID_ARGUMENTS"])
        self.assertIn("必须符合", json.loads(
            [m for m in result.messages if m["role"] == "tool"][0]["content"]
        )["error"]["message"])

    def test_missing_record_is_a_result_not_a_crash(self):
        replies = [turn(content="查", calls=[call("get_paper_record",
                                                  {"paper_id": "paper-999"})]),
                   turn(content="没有这条")]
        result, toolkit, model = run(replies)
        payload = json.loads([m for m in result.messages
                              if m["role"] == "tool"][0]["content"])
        self.assertEqual(payload, {"ok": False, "error": {
            "code": "NOT_FOUND", "message": "样例库中没有该编号的记录。"}})
        self.assertEqual(toolkit.count_of("get_paper_record"), 1)

    def test_tool_exception_does_not_disclose_text(self):
        replies = [turn(content="试索引", calls=[call("flaky_index", {})]),
                   turn(content="索引坏了")]
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result, toolkit, model = run(replies)
        dumped = json.dumps(result.messages, ensure_ascii=False)
        self.assertNotIn("虚构索引不可用", dumped)
        self.assertNotIn("RuntimeError", dumped)
        self.assertIn("TOOL_FAILED", dumped)
        self.assertIn("RuntimeError", stderr.getvalue())

    def test_duplicate_read_is_refused_and_stops(self):
        one = call("get_paper_record", {"paper_id": "paper-001"}, 1)
        again = call("get_paper_record", {"paper_id": "paper-001"}, 2)
        replies = [turn(content="查", calls=[one]),
                   turn(content="再查一次", calls=[copy_call(again)]),
                   turn(content="应该轮不到这里")]
        result, toolkit, model = run(replies)
        self.assertEqual(result.stop_reason, "repeated_no_progress")
        self.assertEqual(toolkit.count_of("get_paper_record"), 1)
        self.assertEqual(model.calls, 2, "判定为无进展后立刻停止，不再请求第三次")

    def test_duplicate_write_is_refused(self):
        first = call("mark_reviewed", {"paper_id": "paper-002"}, 1)
        replies = [turn(content="标一次", calls=[first]),
                   turn(content="再标一次", calls=[copy_call(first)]),
                   turn(content="不该到这里")]
        toolkit = make_toolkit()
        result = demo.run_loop(FixedModel(replies).chat, toolkit, demo.Budget())
        self.assertEqual(result.stop_reason, "repeated_no_progress")
        self.assertEqual(toolkit.count_of("mark_reviewed"), 1)
        self.assertEqual(toolkit.reviewed, {"paper-002": "reviewed"})
        dumped = json.dumps(result.messages, ensure_ascii=False)
        self.assertIn("NOT_EXECUTED_DUPLICATE_WRITE", dumped)

    def test_one_duplicate_allowed_when_budget_allows_it(self):
        one = call("get_paper_record", {"paper_id": "paper-001"}, 1)
        replies = [turn(content="查", calls=[one]),
                   turn(content="再查一次", calls=[copy_call(one)]),
                   turn(content="够了", calls=None)]
        toolkit = make_toolkit()
        result = demo.run_loop(FixedModel(replies).chat, toolkit,
                               demo.Budget(max_repeated_calls=1))
        self.assertEqual(result.stop_reason, "final_answer")
        self.assertEqual(toolkit.count_of("get_paper_record"), 2)
        self.assertEqual(result.budget.repeated_calls, 1)

    def test_broken_batch_stops_before_any_execution(self):
        replies = [turn(content="两条", calls=[
            call("get_paper_record", {"paper_id": "paper-001"}, 1),
            {"id": "call_t1", "type": "function",
             "function": {"name": "list_citations",
                          "arguments": '{"paper_id":"paper-001"}'}}])]
        result, toolkit, model = run(replies)
        self.assertEqual(result.stop_reason, "protocol_error")
        self.assertEqual(toolkit.count_of(), 0)

    def test_model_that_raises_is_reported_not_swallowed(self):
        model = FixedModel([RuntimeError("替身崩了")])
        toolkit = make_toolkit()
        with self.assertRaises(RuntimeError):
            demo.run_loop(model.chat, toolkit, demo.Budget())

    def test_model_return_without_anything_stops_as_invalid(self):
        replies = [turn(content="   ")]
        result, toolkit, model = run(replies)
        self.assertEqual(result.stop_reason, "model_output_invalid")
        self.assertEqual(toolkit.count_of(), 0)

    def test_scripted_model_recovers_from_unknown_tool(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock)
        result = demo.run_loop(
            samples.CitationWalkModel(unknown_first=True, clock=clock).chat,
            toolkit, demo.Budget(max_steps=8))
        self.assertEqual(result.stop_reason, "final_answer")
        self.assertEqual(result.model_calls, 4)
        dumped = json.dumps(result.messages, ensure_ascii=False)
        self.assertIn("UNKNOWN_TOOL", dumped)
        self.assertEqual(toolkit.count_of("delete_paper"), 0)


def copy_call(item):
    return json.loads(json.dumps(item))


class BudgetBoundaryTests(unittest.TestCase):
    def test_zero_model_budget_executes_nothing(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock)
        result = demo.run_loop(samples.CitationWalkModel(clock=clock).chat, toolkit,
                               demo.Budget(max_model_calls=0), clock)
        self.assertEqual(result.stop_reason, "max_model_calls")
        self.assertEqual(result.model_calls, 0)
        self.assertEqual(toolkit.calls, [])
        self.assertEqual(result.messages, toolkit.initial_messages)

    def test_step_budget_stops_at_boundary(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock)
        result = demo.run_loop(samples.CitationWalkModel(clock=clock).chat, toolkit,
                               demo.Budget(max_steps=1, max_model_calls=8), clock)
        self.assertEqual(result.stop_reason, "max_steps")
        self.assertEqual(result.model_calls, 1)
        self.assertEqual(result.budget.steps, 1)

    def test_tool_budget_refuses_rest_but_answers_them(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock)
        result = demo.run_loop(samples.CitationWalkModel(clock=clock).chat, toolkit,
                               demo.Budget(max_steps=8, max_tool_calls=1), clock)
        self.assertEqual(result.stop_reason, "max_tool_calls")
        self.assertEqual(result.tool_calls_executed, 1)
        ids = result.tool_call_ids()
        self.assertTrue(ids["matched"], ids)
        self.assertEqual(ids["missing"], [])
        dumped = json.dumps(result.messages, ensure_ascii=False)
        self.assertIn("BUDGET_EXCEEDED", dumped)

    def test_counts_never_exceed_their_caps(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock)
        model = samples.CitationWalkModel(all_at_once=True, clock=clock)
        budget = demo.Budget(max_steps=3, max_model_calls=3, max_tool_calls=2)
        result = demo.run_loop(model.chat, toolkit, budget, clock)
        self.assertLessEqual(budget.steps, budget.max_steps)
        self.assertLessEqual(budget.model_calls, budget.max_model_calls)
        self.assertLessEqual(budget.tool_calls, budget.max_tool_calls)
        self.assertEqual(toolkit.count_of(), budget.tool_calls)

    def test_over_per_turn_limit_is_refused_not_dropped(self):
        records = {k: dict(v) for k, v in samples.RECORDS.items()}
        records["paper-001"] = dict(records["paper-001"],
                                    citations=["paper-002", "paper-003",
                                               "paper-004", "paper-005"])
        toolkit = make_toolkit(records=records)
        model = samples.CitationWalkModel(all_at_once=True)
        result = demo.run_loop(model.chat, toolkit,
                               demo.Budget(max_steps=8, max_tool_calls=20),
                               max_calls_per_turn=2)
        self.assertEqual(result.stop_reason, "final_answer")
        ids = result.tool_call_ids()
        # 回合 2 一次提出 4 条：前 2 条执行，后 2 条拒绝但都有结果消息
        self.assertEqual((ids["requested"], ids["returned"]), (7, 7))
        self.assertTrue(ids["matched"])
        self.assertEqual(result.tool_calls_executed, 5)
        refused = json.dumps(result.messages, ensure_ascii=False).count(
            "BUDGET_EXCEEDED")
        self.assertEqual(refused, 2)
        self.assertEqual(toolkit.count_of("get_paper_record"), 4)

    def test_token_cap_blocks_tools_but_usage_is_charged_after(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock)
        budget = demo.Budget(max_steps=8, max_total_tokens=900)
        result = demo.run_loop(samples.CitationWalkModel(clock=clock).chat, toolkit,
                               budget, clock)
        self.assertEqual(result.stop_reason, "max_tokens")
        # 用量只有调用返回后才知道：允许账被打超，但之后不再执行任何工具
        self.assertGreater(budget.tokens_total, budget.max_total_tokens)
        self.assertEqual(result.tool_calls_executed, 1)
        self.assertEqual(result.tokens()["provider"], budget.tokens_total)

    def test_tiny_token_cap_blocks_before_first_tool(self):
        toolkit = make_toolkit()
        result = demo.run_loop(samples.CitationWalkModel().chat, toolkit,
                               demo.Budget(max_steps=8, max_total_tokens=120))
        self.assertEqual(result.stop_reason, "max_tokens")
        self.assertEqual(result.tool_calls_executed, 0)
        self.assertEqual(toolkit.calls, [])

    def test_missing_usage_with_token_cap_stops_instead_of_counting_zero(self):
        toolkit = make_toolkit()
        budget = demo.Budget(max_steps=8, max_total_tokens=900)
        result = demo.run_loop(samples.CitationWalkModel(usage_mode="missing").chat,
                               toolkit, budget)
        self.assertEqual(result.stop_reason, "usage_unknown")
        self.assertEqual(result.tokens()["missing"], 1)
        self.assertEqual(budget.tokens_total, 0)
        self.assertEqual(toolkit.calls, [])

    def test_missing_usage_without_cap_is_recorded_not_hidden(self):
        toolkit = make_toolkit()
        result = demo.run_loop(samples.CitationWalkModel(usage_mode="missing").chat,
                               toolkit, demo.Budget(max_steps=8))
        self.assertEqual(result.stop_reason, "final_answer")
        self.assertGreater(result.tokens()["missing"], 0)
        self.assertFalse(result.budget.fail_on_usage_unknown)

    def test_estimate_is_not_used_for_accounting(self):
        # 估算只用于显示量级：同一个字符串两次估算必须一致，且不进入账本
        value = demo.estimate_tokens("纸面记录 paper-001")
        self.assertEqual(value, demo.estimate_tokens("纸面记录 paper-001"))
        toolkit = make_toolkit()
        result = demo.run_loop(samples.CitationWalkModel().chat, toolkit,
                               demo.Budget())
        self.assertEqual(result.tokens()["estimated"], 0)
        with self.assertRaises(ValueError):
            demo.estimate_tokens(42)

    def test_usage_validation_rejects_weird_numbers(self):
        budget = demo.Budget(max_total_tokens=100)
        for usage in (None, "12", {}, {"total_tokens": -5}, {"total_tokens": "5"},
                      {"total_tokens": True}):
            with self.subTest(usage=usage):
                budget.charge_model_call(usage, source=demo.USAGE_PROVIDER)
                self.assertEqual(budget.tokens_total, 0)
                self.assertGreater(budget.tokens_from[demo.USAGE_MISSING], 0)


class ClockAndCancelTests(unittest.TestCase):
    def test_manual_clock_only_moves_when_asked(self):
        clock = demo.ManualClock()
        self.assertEqual(clock.now(), 0.0)
        clock.advance(2.5)
        self.assertEqual(clock.now(), 2.5)

    def test_deadline_stops_before_next_model_call(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock)
        # 慢模型：每次响应推进 0.6s；截止 1.0s —— 第二次调用返回后越过截止
        model = samples.CitationWalkModel(clock=clock, slow_turn_seconds=0.6)
        budget = demo.Budget(max_steps=8, wall_clock_seconds=1.0)
        result = demo.run_loop(model.chat, toolkit, budget, clock)
        self.assertEqual(result.stop_reason, "wall_clock_deadline")
        # 已经发出的调用不能靠截止时间"退回"：两次模型调用都真实发生过
        self.assertEqual(result.model_calls, 2)
        self.assertGreaterEqual(clock.now(), budget.deadline)

    def test_deadline_blocks_the_rest_of_the_batch(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock, review_latency=25.0)
        # 同一个回合里两条请求：慢写工具先跑完（推进到 25s），
        # 第二条只能在下一个检查点被拒绝——检查发生在每条请求之前。
        replies = [turn(content="先写再查", calls=[
            call("mark_reviewed", {"paper_id": "paper-002"}, 1),
            call("get_paper_record", {"paper_id": "paper-001"}, 2)]),
            turn(content="不该走到这里")]
        model = FixedModel(replies)
        budget = demo.Budget(max_steps=8, wall_clock_seconds=20.0)
        result = demo.run_loop(model.chat, toolkit, budget, clock)
        self.assertEqual(result.stop_reason, "wall_clock_deadline")
        self.assertEqual(toolkit.count_of("mark_reviewed"), 1)
        self.assertEqual(toolkit.count_of("get_paper_record"), 0)
        self.assertEqual(len(result.pending_side_effects), 1)
        dumped = json.dumps(result.messages, ensure_ascii=False)
        self.assertIn("NOT_EXECUTED_DEADLINE", dumped)
        ids = result.tool_call_ids()
        self.assertTrue(ids["matched"], ids)
        self.assertEqual(model.calls, 1, "截止之后不应再请求模型")

    def test_slow_side_effect_survives_the_stop(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock, review_latency=40.0)
        model = samples.CitationWalkModel(mark_at_end=True, clock=clock)
        budget = demo.Budget(max_steps=8, wall_clock_seconds=30.0)
        result = demo.run_loop(model.chat, toolkit, budget, clock)
        self.assertEqual(result.stop_reason, "wall_clock_deadline")
        self.assertEqual(toolkit.reviewed, {"paper-002": "reviewed"})
        self.assertEqual(len(result.pending_side_effects), 1)
        self.assertIn("mark_reviewed", result.pending_side_effects[0])
        # 停止之后循环再没有调用过任何工具
        self.assertEqual(toolkit.count_of("mark_reviewed"), 1)

    def test_cancel_before_first_call_does_nothing(self):
        token = demo.CancelToken()
        token.cancel("测试开始前已取消")
        toolkit = make_toolkit()
        result = demo.run_loop(samples.CitationWalkModel().chat, toolkit,
                               demo.Budget(), cancel=token)
        self.assertEqual(result.stop_reason, "cancelled")
        self.assertEqual(result.model_calls, 0)
        self.assertEqual(toolkit.calls, [])

    def test_cancel_mid_batch_refuses_remaining_but_answers_them(self):
        token = demo.CancelToken()
        toolkit = make_toolkit(midflight_cancel=token)
        result = demo.run_loop(samples.CitationWalkModel().chat, toolkit,
                               demo.Budget(max_steps=8), cancel=token)
        self.assertEqual(result.stop_reason, "cancelled")
        # 第一条照样执行完（正在运行的函数不能被打断），第二条只在检查点被拒绝
        self.assertEqual(toolkit.count_of("get_paper_record"), 1)
        ids = result.tool_call_ids()
        self.assertTrue(ids["matched"], ids)
        dumped = json.dumps(result.messages, ensure_ascii=False)
        self.assertIn("NOT_EXECUTED_CANCELLED", dumped)

    def test_cancel_after_turn_stops_at_next_checkpoint(self):
        token = demo.CancelToken()
        toolkit = make_toolkit()
        model = samples.CitationWalkModel(cancel_token=token, cancel_after_turn=2)
        result = demo.run_loop(model.chat, toolkit, demo.Budget(max_steps=8),
                               cancel=token)
        self.assertEqual(result.stop_reason, "cancelled")
        self.assertEqual(result.model_calls, 2)
        self.assertEqual(toolkit.calls, [("list_citations",
                                          '{"paper_id": "paper-001"}')])
        ids = result.tool_call_ids()
        self.assertTrue(ids["matched"], ids)

    def test_checkpoint_reports_where_it_stopped(self):
        token = demo.CancelToken()
        token.cancel("用户点了停止")
        with self.assertRaises(demo.Cancelled) as caught:
            token.checkpoint("回合 2 的模型调用之前")
        self.assertIn("回合 2 的模型调用之前", str(caught.exception))
        self.assertEqual(token.reason, "用户点了停止")


class RunRecordTests(unittest.TestCase):
    def test_record_has_steps_and_stop_reason(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock)
        result = demo.run_loop(samples.CitationWalkModel(clock=clock).chat, toolkit,
                               demo.Budget(), clock)
        self.assertEqual(len(result.record.steps), 3)
        self.assertEqual(result.record.steps[-1]["stop_reason"], "final_answer")
        table = result.record.table()
        self.assertIn("call_s1_1 list_citations", table)
        self.assertIn("NOT_FOUND", table)

    def test_record_notes_visible_text_as_non_evidence(self):
        clock = demo.ManualClock()
        toolkit = make_toolkit(clock=clock)
        result = demo.run_loop(samples.CitationWalkModel(clock=clock).chat, toolkit,
                               demo.Budget(), clock)
        notes = " ".join(result.record.notes)
        self.assertIn("说明，不是执行证据", notes)

    def test_record_carries_no_secrets_or_exception_text(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            toolkit = make_toolkit()
            result = demo.run_loop(
                samples.CitationWalkModel(broken_first=True).chat, toolkit,
                demo.Budget(max_steps=8))
        dumped = json.dumps(
            [{"step": s["decision"], "calls": s["calls"]} for s in result.record.steps],
            ensure_ascii=False)
        self.assertNotIn("虚构索引不可用", dumped)
        self.assertNotIn("RuntimeError", dumped)

    def test_error_result_codes_are_all_registered(self):
        for code in demo.RESULT_ERROR_CODES:
            with self.subTest(code=code):
                self.assertIn("ok", demo.error_result(code, "x"))
        with self.assertRaises(ValueError):
            demo.error_result("MY_MYSTERY", "x")

    def test_stop_reasons_cover_refusal_codes(self):
        for reason, code in demo._REFUSAL_CODES.items():
            with self.subTest(reason=reason):
                self.assertIn(reason, demo.STOP_REASONS)
                self.assertIn(code, demo.RESULT_ERROR_CODES)


class DemoScenarioTests(unittest.TestCase):
    """十段演示的停止原因必须与正文引用一致——防止文档与代码漂移。"""

    EXPECTED = {
        "demo_1_normal": "final_answer",
        "demo_2_observation_changes_path": "final_answer",
        "demo_3_no_tool": "final_answer",
        "demo_4_unknown_then_fix": "final_answer",
        "demo_5_no_progress": "repeated_no_progress",
        "demo_6_tool_exception": "repeated_no_progress",
    }

    def capture(self, function):
        buffer = io.StringIO()
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            with mock.patch("sys.stdout", buffer):
                function()
        return buffer.getvalue(), stderr.getvalue()

    def test_named_scenarios_stop_where_documented(self):
        for name, reason in self.EXPECTED.items():
            with self.subTest(demo=name):
                out, _ = self.capture(getattr(samples, name))
                self.assertIn(f"停止原因 = {reason}", out)

    def test_budget_demo_reports_each_boundary(self):
        out, _ = self.capture(samples.demo_7_budget_boundaries)
        for fragment in ("max_model_calls", "max_steps", "max_tool_calls",
                         "单轮上限 2 条", "悬空 []"):
            self.assertIn(fragment, out)

    def test_token_demo_shows_three_usage_sources(self):
        out, _ = self.capture(samples.demo_8_token_budget)
        for fragment in ("max_tokens", "usage_unknown",
                         "不能按 0 记账", "事前可挡、事后才记"):
            self.assertIn(fragment, out)

    def test_deadline_demo_shows_surviving_effect(self):
        out, _ = self.capture(samples.demo_9_deadline_with_effect)
        self.assertIn("wall_clock_deadline", out)
        self.assertIn("mark_reviewed", out)
        self.assertIn("复核表里已经写入的编号 = ['paper-002']", out)

    def test_cancel_demo_shows_both_checkpoint_kinds(self):
        out, _ = self.capture(samples.demo_10_cancel_checkpoints)
        self.assertIn("NOT_EXECUTED_CANCELLED", out)
        self.assertIn("工具执行期间点停止", out)

    def test_all_demo_entrypoints_run(self):
        self.assertEqual(len(samples.DEMOSTS), 10)
        for label, function in samples.DEMOSTS:
            with self.subTest(label=label):
                out, _ = self.capture(function)
                self.assertIn("停止原因", out)

    def test_examples_are_offline_by_construction(self):
        """只用标准库的固定集合：出现网络/环境相关导入就是越界。"""
        allowed = {"copy", "io", "json", "re", "sys", "time", "unittest",
                   "contextlib", "agent_loop", "agent_loop_samples"}
        for module in (demo, samples):
            with open(module.__file__, encoding="utf-8") as handle:
                source = handle.read()
            imported = set()
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, ast.Import):
                    imported |= {alias.name.split(".")[0] for alias in node.names}
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module.split(".")[0])
            self.assertTrue(imported <= allowed, (module.__name__, imported))
            for forbidden in ("urllib", "socket", "http", "environ",
                              "api_key", "subprocess"):
                self.assertNotIn(forbidden, source.lower(), module.__name__)


# ---------------------------------------------------------------------------
# 复核回归（R1–R7）：下面六组测试钉住的是机制层应有的行为——重复额度的适用范围、
# 最后一条响应的接纳检查、工具回执契约、写作用的状态、模型尝试的记账，
# 以及时长起点与配置校验。与上面按分支组织的测试互补。
# ---------------------------------------------------------------------------

def solo_spec(name="work", writing=False):
    return demo.build_tool_spec(name, "隔离内存测试工具", {}, side_effects=writing)


def solo_toolkit(handler=None, writing=False):
    return demo.Toolkit([solo_spec(writing=writing)],
                        {"work": handler or (lambda: demo.ok_result("ok"))},
                        [{"role": "user", "content": "离线复核"}])


def pair_toolkit(first=None, second=None):
    """两个无参数工具：用来断言同批里前面失败时，后面仍然拿到结果。"""
    return demo.Toolkit([solo_spec("first"), solo_spec("second")],
                        {"first": first or (lambda: demo.ok_result("first")),
                         "second": second or (lambda: demo.ok_result("second"))},
                        [{"role": "user", "content": "离线复核"}])


def solo_call(name="work", call_id="c1"):
    return {"id": call_id, "type": "function",
            "function": {"name": name, "arguments": "{}"}}


def solo_final(content="已完成", usage=True):
    reply = {"role": "assistant", "content": content, "tool_calls": []}
    if usage:
        reply["usage"] = {"total_tokens": 1}
    return reply


def solo_request(call_id="c1", name="work", usage=True):
    reply = {"role": "assistant", "content": None,
             "tool_calls": [solo_call(name, call_id)]}
    if usage:
        reply["usage"] = {"total_tokens": 1}
    return reply


def solo_batch(*calls, content="两条"):
    return {"role": "assistant", "content": content,
            "usage": {"total_tokens": 1}, "tool_calls": list(calls)}


def scripted(*turns):
    """按队列吐出**原始返回对象**（不预先规整），用于结构边界的反例。"""
    pending = list(turns)

    def chat(messages, tool_specs):
        if not pending:
            raise AssertionError("测试替身的返回已用尽：循环多走了一步")
        return pending.pop(0)

    return chat


def tool_payloads(result):
    return [json.loads(m["content"]) for m in result.messages
            if m["role"] == "tool"]


def codes_of(result):
    return ["ok" if p["ok"] else p["error"]["code"] for p in tool_payloads(result)]


class RepeatAllowanceTests(unittest.TestCase):
    """重复额度买到的是"再读一次"，不是"再写一次"（06.6）。"""

    def test_allowance_never_replays_a_write(self):
        writes = []

        def write():
            writes.append("written")
            return demo.ok_result("ok")

        tools = solo_toolkit(write, writing=True)
        result = demo.run_loop(
            scripted(solo_request("c1"), solo_request("c2"), solo_final()), tools,
            budget=demo.Budget(max_repeated_calls=1))
        self.assertEqual(writes, ["written"], "额度若放松写，就是第二次副作用")
        self.assertEqual(tools.count_of(), 1)
        self.assertEqual(result.tool_calls_executed, 1)
        self.assertEqual(result.stop_reason, "repeated_no_progress")
        dumped = json.dumps(result.messages, ensure_ascii=False)
        self.assertIn("NOT_EXECUTED_DUPLICATE_WRITE", dumped)
        self.assertIn("重复额度只放松读请求", dumped)
        self.assertTrue(result.tool_call_ids()["matched"], result.tool_call_ids())
        self.assertEqual(len(result.confirmed_side_effects), 1)
        self.assertEqual(result.unknown_side_effects, ())

    def test_allowance_relaxes_reads_once_and_spends_itself(self):
        reads = []

        def read():
            reads.append(1)
            return demo.ok_result(len(reads))

        tools = solo_toolkit(read)
        result = demo.run_loop(
            scripted(solo_request("c1"), solo_request("c2"), solo_request("c3"),
                     solo_final()), tools,
            budget=demo.Budget(max_repeated_calls=1))
        self.assertEqual(len(reads), 2, "额度只放行一次重复：第三次仍然拒绝")
        self.assertEqual(result.budget.repeated_calls, 1)
        self.assertEqual(codes_of(result)[-1], "NOT_EXECUTED_NO_PROGRESS")
        self.assertTrue(result.tool_call_ids()["matched"], result.tool_call_ids())
        self.assertIn("允许一次重复（读工具）", "\n".join(result.record.notes))
        self.assertEqual(result.stop_reason, "repeated_no_progress")


class FinalAnswerAcceptanceTests(unittest.TestCase):
    """最后一条响应走"接纳"检查，而不是"还能不能再发一次"的检查（06.5）。"""

    def test_blank_text_with_empty_call_list_is_not_completion(self):
        for content in (None, "", "  \n"):
            with self.subTest(content=content):
                result = demo.run_loop(scripted(solo_final(content)), solo_toolkit())
                self.assertEqual(result.stop_reason, "model_output_invalid")
                self.assertFalse(result.completed)

    def test_missing_list_and_empty_list_are_one_representation(self):
        for calls in (None, []):
            with self.subTest(calls=calls):
                normalized = demo.normalize_assistant_turn(
                    {"role": "assistant", "content": "答案", "tool_calls": calls})
                self.assertEqual(normalized["tool_calls"], [])

    def test_legal_text_with_empty_list_completes(self):
        result = demo.run_loop(scripted(solo_final("查完了")), solo_toolkit())
        self.assertTrue(result.completed)
        self.assertEqual(result.detail, "模型给出文本回答且没有新的工具请求")

    def test_cancel_during_the_model_call_is_not_completion(self):
        token = demo.CancelToken()

        def chat(messages, tool_specs):
            token.cancel("用户点了停止")
            return solo_final()

        result = demo.run_loop(chat, solo_toolkit(), cancel=token)
        self.assertEqual(result.stop_reason, "cancelled")
        self.assertFalse(result.completed)
        self.assertEqual(result.answer, "已完成", "文本保留供检查")
        self.assertIn("接纳策略拒绝这条最终回答：cancelled", result.record.notes)
        assistants = [m for m in result.messages if m["role"] == "assistant"]
        self.assertEqual(assistants[-1]["content"], "已完成")

    def test_deadline_crossed_during_the_model_call_is_not_completion(self):
        clock = demo.ManualClock()

        def chat(messages, tool_specs):
            clock.advance(40.0)
            return solo_final()

        result = demo.run_loop(chat, solo_toolkit(), clock=clock,
                               budget=demo.Budget(wall_clock_seconds=30))
        self.assertEqual(result.stop_reason, "wall_clock_deadline")
        self.assertFalse(result.completed)
        self.assertEqual(result.answer, "已完成")
        self.assertIn("接纳策略拒绝这条最终回答：wall_clock_deadline",
                      result.record.notes)

    def test_missing_usage_with_a_token_cap_rejects_the_final_answer(self):
        result = demo.run_loop(scripted(solo_final(usage=False)), solo_toolkit(),
                               budget=demo.Budget(max_total_tokens=100))
        self.assertEqual(result.stop_reason, "usage_unknown")
        self.assertFalse(result.completed)
        self.assertIn("无法证明仍在 token 预算内", result.detail)

    def test_missing_usage_without_a_token_cap_still_completes(self):
        result = demo.run_loop(scripted(solo_final(usage=False)), solo_toolkit())
        self.assertTrue(result.completed)
        self.assertTrue(result.budget.usage_unknown)

    def test_exhausted_model_calls_do_not_reject_a_final_answer(self):
        # 这条是"不能拿 check_model_call 判最终回答"的反例：
        # 次数恰好用完，但任务本身已经完成。
        result = demo.run_loop(scripted(solo_final()), solo_toolkit(),
                               budget=demo.Budget(max_model_calls=1, max_steps=1))
        self.assertTrue(result.completed)
        self.assertEqual(result.model_calls, 1)

    def test_declared_token_cap_is_not_retro_failing_the_last_call(self):
        big = {"role": "assistant", "content": "已完成", "tool_calls": [],
               "usage": {"total_tokens": 500}}
        result = demo.run_loop(scripted(big), solo_toolkit(),
                               budget=demo.Budget(max_total_tokens=100))
        self.assertTrue(result.completed, "已付掉的花费撤不回来：06.5 的软上限")
        self.assertEqual(result.budget.tokens_total, 500)

    def test_cancel_wins_over_the_deadline_in_the_acceptance_check(self):
        token = demo.CancelToken()
        clock = demo.ManualClock()

        def chat(messages, tool_specs):
            clock.advance(40.0)
            token.cancel("用户点了停止")
            return solo_final()

        result = demo.run_loop(chat, solo_toolkit(), clock=clock, cancel=token,
                               budget=demo.Budget(wall_clock_seconds=30))
        self.assertEqual(result.stop_reason, "cancelled")


class ToolResultContractTests(unittest.TestCase):
    """执行、契约检查与安全编码在同一道边界内（06.6）。"""

    def assert_receipt_is_controlled(self, value, leaked=None):
        calls = []

        def handler():
            calls.append(1)
            return value

        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result = demo.run_loop(scripted(solo_request(), solo_final()),
                                   solo_toolkit(handler))
        dumped = json.dumps(result.messages, ensure_ascii=False)
        self.assertEqual(codes_of(result), ["TOOL_FAILED"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(result.tool_calls_executed, 1, "执行过就记一次账")
        self.assertTrue(result.tool_call_ids()["matched"], result.tool_call_ids())
        self.assertTrue(result.completed)
        self.assertNotIn("ToolContractError", dumped)
        self.assertIn("ToolContractError", stderr.getvalue())
        if leaked:
            self.assertNotIn(leaked, dumped)
        return result

    def test_error_receipt_without_the_error_object(self):
        self.assert_receipt_is_controlled({"ok": False})

    def test_receipt_with_a_non_boolean_ok(self):
        self.assert_receipt_is_controlled({"ok": "false"})

    def test_error_receipt_with_an_unregistered_code(self):
        self.assert_receipt_is_controlled(
            {"ok": False, "error": {"code": "OOPS", "message": "不在登记表里"}})

    def test_error_receipt_with_a_blank_message(self):
        self.assert_receipt_is_controlled(
            {"ok": False, "error": {"code": "NOT_FOUND", "message": "   "}})

    def test_success_receipt_that_cannot_be_encoded(self):
        for value in ({1, 2}, float("nan"), float("inf")):
            with self.subTest(value=repr(value)):
                self.assert_receipt_is_controlled(demo.ok_result(value))

    def test_self_referential_receipt(self):
        circular = {}
        circular["self"] = circular
        self.assert_receipt_is_controlled(demo.ok_result(circular))

    def test_receipt_that_is_not_an_object(self):
        self.assert_receipt_is_controlled(["ok"])

    def test_success_receipt_without_the_data_field(self):
        self.assert_receipt_is_controlled({"ok": True})

    def test_explicit_empty_data_is_a_valid_success(self):
        # 只查键在不在，不查值真不真：显式空值是合法的成功数据。
        for data in (None, "", [], {}, {"paper_id": "paper-001"}):
            with self.subTest(data=repr(data)):
                receipt = demo.ok_result(data)
                self.assertEqual(demo.check_tool_result(receipt), receipt)

    def test_missing_data_receipt_never_reaches_the_model(self):
        """缺 data 的成功信封在执行端就变成 TOOL_FAILED，不会喂给替身。

        反面实现（只查 ok 布尔 + 可序列化）会把 ``{"ok": true}`` 原样写进
        消息表，替身下一回合读 ``o["data"]["paper_id"]`` 时抛 TypeError，
        受控失败路径被绕开。
        """
        base = samples.make_toolkit()
        handlers = {}
        for spec in base.tool_specs():
            name = spec["name"]
            handlers[name] = lambda _name=name, **args: base.invoke(_name, args)
        handlers["list_citations"] = lambda **args: {"ok": True}
        toolkit = demo.Toolkit(base.tool_specs(), handlers, base.initial_messages)
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result = demo.run_loop(samples.CitationWalkModel().chat, toolkit)
        receipts = [json.loads(m["content"]) for m in result.messages
                    if m["role"] == "tool"]
        self.assertEqual(receipts[0]["error"]["code"], "TOOL_FAILED")
        for receipt in receipts:
            if receipt.get("ok"):
                self.assertIn("data", receipt, "不允许没有 data 的成功回执入表")
        self.assertEqual(result.stop_reason, "repeated_no_progress")
        self.assertEqual(toolkit.count_of("list_citations"), 1)
        self.assertTrue(result.tool_call_ids()["matched"], result.tool_call_ids())

    def test_bad_receipt_does_not_orphan_the_next_request_in_one_batch(self):
        second = []
        tools = pair_toolkit(first=lambda: {"ok": False},
                             second=lambda: (second.append(1),
                                             demo.ok_result("done"))[1])
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result = demo.run_loop(
                scripted(solo_batch(solo_call("first", "c1"),
                                    solo_call("second", "c2")), solo_final()), tools)
        self.assertEqual(codes_of(result), ["TOOL_FAILED", "ok"])
        self.assertEqual(second, [1], "同批后面的请求不能被一条坏回执带走")
        self.assertEqual(result.tool_calls_executed, 2)
        self.assertTrue(result.tool_call_ids()["matched"], result.tool_call_ids())
        self.assertTrue(result.completed)

    def test_handler_exception_text_stays_out_of_the_messages(self):
        def handler():
            raise RuntimeError("内部路径 /etc/secret 不可读")

        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result = demo.run_loop(scripted(solo_request(), solo_final()),
                                   solo_toolkit(handler))
        dumped = json.dumps(result.messages, ensure_ascii=False)
        self.assertNotIn("/etc/secret", dumped)
        self.assertNotIn("RuntimeError", dumped)
        self.assertIn("RuntimeError", stderr.getvalue())


class SideEffectStatusTests(unittest.TestCase):
    """写操作分"确认成功"与"已发起、结果未知"（06.5／06.6）。"""

    def test_write_then_exception_keeps_the_effect_unknown(self):
        writes = []

        def write_then_raise():
            writes.append("committed")
            raise RuntimeError("写入已提交，但回执在返回途中丢失")

        tools = solo_toolkit(write_then_raise, writing=True)
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result = demo.run_loop(
                scripted(solo_request("c1"), solo_request("c2"), solo_final()), tools)
        self.assertEqual(writes, ["committed"], "异常不证明没写，也不允许再来一次")
        self.assertEqual(tools.count_of(), 1)
        self.assertEqual(result.tool_calls_executed, 1)
        self.assertEqual(len(result.unknown_side_effects), 1)
        self.assertEqual(result.confirmed_side_effects, ())
        self.assertIn("结果未知", result.pending_side_effects[0])
        self.assertIn("#c1", result.pending_side_effects[0])
        dumped = json.dumps(result.messages, ensure_ascii=False)
        self.assertIn("NOT_EXECUTED_DUPLICATE_WRITE", dumped)
        self.assertNotIn("回执在返回途中丢失", dumped)
        self.assertTrue(result.tool_call_ids()["matched"], result.tool_call_ids())

    def test_confirmed_write_is_labeled_as_confirmed(self):
        tools = solo_toolkit(writing=True)
        result = demo.run_loop(scripted(solo_request(), solo_final()), tools)
        self.assertEqual(len(result.confirmed_side_effects), 1)
        self.assertEqual(result.unknown_side_effects, ())
        self.assertIn("已确认", result.pending_side_effects[0])

    def test_read_only_failure_never_enters_the_effect_list(self):
        def boom():
            raise RuntimeError("只读工具崩了")

        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result = demo.run_loop(scripted(solo_request(), solo_final()),
                                   solo_toolkit(boom))
        self.assertEqual(result.pending_side_effects, ())
        self.assertTrue(result.completed)


class ModelAttemptAccountingTests(unittest.TestCase):
    """模型入口的异常可以向上传播，但这次尝试必须记账（06.3）。"""

    def test_model_exception_charges_the_attempt(self):
        budget = demo.Budget()
        tools = solo_toolkit()

        def chat(messages, tool_specs):
            raise TimeoutError("模型适配层超时")

        with self.assertRaises(TimeoutError):
            demo.run_loop(chat, tools, budget=budget)
        self.assertEqual(budget.model_calls, 1, "调用已经发出，花费不能凭空抹掉")
        self.assertTrue(budget.usage_unknown)
        self.assertEqual(budget.tokens_from[demo.USAGE_MISSING], 1)
        self.assertEqual(tools.count_of(), 0)

    def test_unusable_reply_is_charged_too(self):
        budget = demo.Budget()
        result = demo.run_loop(scripted(solo_final("   ", usage=False)),
                               solo_toolkit(), budget=budget)
        self.assertEqual(result.stop_reason, "model_output_invalid")
        self.assertEqual(budget.model_calls, 1)
        self.assertTrue(budget.usage_unknown)


class ClockSemanticsTests(unittest.TestCase):
    """``wall_clock_seconds`` 是时长，起点在循环入口；配置错误不静默降级（06.5）。"""

    def test_deadline_is_measured_from_loop_entry_not_from_zero(self):
        clock = demo.ManualClock(start=100.0)
        budget = demo.Budget(wall_clock_seconds=30)
        result = demo.run_loop(scripted(solo_request(), solo_final()),
                               solo_toolkit(), budget=budget, clock=clock)
        self.assertTrue(result.completed, "把时长当绝对时刻，这里会一进门就超时")
        self.assertEqual(budget.deadline, 130.0)
        self.assertEqual(clock.now(), 100.0)

    def test_deadline_fires_relative_to_a_non_zero_origin(self):
        clock = demo.ManualClock(start=100.0)
        turns = iter([solo_request("c1"), solo_request("c2"), solo_request("c3")])

        def chat(messages, tool_specs):
            clock.advance(10.0)
            return next(turns)

        budget = demo.Budget(wall_clock_seconds=20)
        result = demo.run_loop(chat, solo_toolkit(), budget=budget, clock=clock)
        self.assertEqual(budget.deadline, 120.0)
        self.assertEqual(result.stop_reason, "wall_clock_deadline")
        self.assertEqual(result.model_calls, 2)
        self.assertGreaterEqual(clock.now(), budget.deadline)
        self.assertEqual(codes_of(result), ["ok", "NOT_EXECUTED_DEADLINE"])

    def test_zero_duration_stops_before_the_first_model_call(self):
        clock = demo.ManualClock(start=100.0)
        result = demo.run_loop(scripted(solo_final()), solo_toolkit(),
                               budget=demo.Budget(wall_clock_seconds=0.0), clock=clock)
        self.assertEqual(result.stop_reason, "wall_clock_deadline")
        self.assertEqual(result.model_calls, 0)

    def test_remaining_reports_an_absolute_deadline_not_seconds_left(self):
        clock = demo.ManualClock(start=100.0)
        budget = demo.Budget(wall_clock_seconds=30)
        demo.run_loop(scripted(solo_final()), solo_toolkit(), budget=budget,
                      clock=clock)
        self.assertEqual(budget.remaining()["deadline_at"], 130.0)

    def test_invalid_per_turn_limit_is_rejected_before_any_work(self):
        for value in (0, -1, True, "2", 1.5):
            with self.subTest(value=value):
                tools = solo_toolkit()
                with self.assertRaises(ValueError):
                    demo.run_loop(scripted(solo_request(), solo_final()), tools,
                                  max_calls_per_turn=value)
                self.assertEqual(tools.count_of(), 0)

    def test_per_turn_one_is_honored_instead_of_the_default_four(self):
        tools = pair_toolkit()
        result = demo.run_loop(
            scripted(solo_batch(solo_call("first", "c1"), solo_call("second", "c2")),
                     solo_final()), tools, max_calls_per_turn=1)
        self.assertEqual(codes_of(result), ["ok", "BUDGET_EXCEEDED"])
        self.assertEqual(result.tool_calls_executed, 1, "默认 4 条时这里会是 2")
        self.assertTrue(result.tool_call_ids()["matched"], result.tool_call_ids())
        self.assertIn("超过上限 1", "\n".join(result.record.notes))


if __name__ == "__main__":
    unittest.main(verbosity=2)
