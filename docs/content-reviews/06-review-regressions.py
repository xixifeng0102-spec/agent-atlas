"""06 章独立复核：断言应有行为，原始草稿预期失败；不修改教材或联网。

运行：python3 docs/content-reviews/06-review-regressions.py -v
修订者应保留这些反例；若调整公开结果结构，同步说明断言的等价迁移。
"""

import importlib.util
import json
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "content-drafts/agent-loop/examples/agent_loop.py"
SPEC = importlib.util.spec_from_file_location("reviewed_agent_loop", SOURCE)
loop = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(loop)


def final(content="已完成", usage=True):
    result = {"role": "assistant", "content": content, "tool_calls": []}
    if usage:
        result["usage"] = {"total_tokens": 1}
    return result


def request(call_id="c1"):
    return {
        "role": "assistant", "content": None, "usage": {"total_tokens": 1},
        "tool_calls": [{"id": call_id, "type": "function", "function": {
            "name": "work", "arguments": "{}",
        }}],
    }


def sequence(*turns):
    pending = iter(turns)
    return lambda messages, tools: next(pending)


def toolkit(handler=None, writing=False):
    spec = loop.build_tool_spec("work", "隔离内存测试工具", {}, side_effects=writing)
    return loop.Toolkit([spec], {"work": handler or (lambda: loop.ok_result("ok"))},
                        [{"role": "user", "content": "离线复核"}])


class PositiveControls(unittest.TestCase):
    def test_valid_final_answer(self):
        result = loop.run_loop(sequence(final()), toolkit())
        self.assertTrue(result.completed)
        self.assertEqual(result.model_calls, 1)

    def test_missing_usage_without_token_cap(self):
        result = loop.run_loop(sequence(final(usage=False)), toolkit())
        self.assertTrue(result.completed)
        self.assertTrue(result.budget.usage_unknown)

    def test_read_repeat_allowance(self):
        tools = toolkit()
        result = loop.run_loop(sequence(request(), request("c2"), final()), tools,
                               budget=loop.Budget(max_repeated_calls=1))
        self.assertEqual(tools.count_of(), 2)
        self.assertTrue(result.completed)
        self.assertTrue(result.tool_call_ids()["matched"])

    def test_default_blocks_duplicate_write(self):
        writes = []
        def write():
            writes.append("written")
            return loop.ok_result("ok")
        result = loop.run_loop(sequence(request(), request("c2"), final()),
                               toolkit(write, writing=True))
        self.assertEqual(len(writes), 1)
        self.assertEqual(result.stop_reason, "repeated_no_progress")


class ReviewRegressions(unittest.TestCase):
    def test_repeat_allowance_never_replays_write(self):
        writes = []
        def write():
            writes.append("written")
            return loop.ok_result("ok")
        loop.run_loop(sequence(request(), request("c2"), final()),
                      toolkit(write, writing=True), budget=loop.Budget(max_repeated_calls=1))
        self.assertEqual(writes, ["written"])

    def test_empty_call_list_requires_nonblank_answer(self):
        for content in (None, "", "  \n"):
            with self.subTest(content=content):
                result = loop.run_loop(sequence(final(content)), toolkit())
                self.assertEqual(result.stop_reason, "model_output_invalid")
                self.assertFalse(result.completed)

    def test_final_answer_respects_unknown_usage_policy(self):
        result = loop.run_loop(sequence(final(usage=False)), toolkit(),
                               budget=loop.Budget(max_total_tokens=100))
        self.assertEqual(result.stop_reason, "usage_unknown")
        self.assertFalse(result.completed)

    def test_cancel_during_model_call_not_reported_as_success(self):
        token = loop.CancelToken()
        def chat(messages, tools):
            token.cancel("用户停止")
            return final()
        result = loop.run_loop(chat, toolkit(), cancel=token)
        self.assertEqual(result.stop_reason, "cancelled")
        self.assertFalse(result.completed)

    def test_deadline_during_model_call_not_reported_as_success(self):
        clock = loop.ManualClock()
        def chat(messages, tools):
            clock.advance(40)
            return final()
        result = loop.run_loop(chat, toolkit(), clock=clock,
                               budget=loop.Budget(wall_clock_seconds=30))
        self.assertEqual(result.stop_reason, "wall_clock_deadline")
        self.assertFalse(result.completed)

    def assert_controlled_tool_failure(self, value):
        result = loop.run_loop(sequence(request(), final()), toolkit(lambda: value))
        results = [json.loads(m["content"]) for m in result.messages if m["role"] == "tool"]
        self.assertEqual(results[0]["error"]["code"], "TOOL_FAILED")
        self.assertTrue(result.tool_call_ids()["matched"])
        self.assertEqual(result.tool_calls_executed, 1)

    def test_malformed_error_becomes_tool_failed(self):
        self.assert_controlled_tool_failure({"ok": False})

    def test_non_json_results_become_tool_failed(self):
        for value in ({1, 2}, float("nan")):
            with self.subTest(value=repr(value)):
                self.assert_controlled_tool_failure(loop.ok_result(value))

    def test_model_exception_still_counts_attempt_and_unknown_usage(self):
        budget = loop.Budget()
        def chat(messages, tools):
            raise TimeoutError("模拟模型适配层超时")
        try:
            result = loop.run_loop(chat, toolkit(), budget=budget)
        except TimeoutError:
            pass  # 06.3 明确允许模型接口异常向上传播；仍须保留调用账目。
        else:
            self.assertFalse(result.completed)
        self.assertEqual(budget.model_calls, 1)
        self.assertTrue(budget.usage_unknown)

    def test_write_then_exception_preserves_effect_uncertainty(self):
        writes = []
        def write_then_raise():
            writes.append("committed")
            raise RuntimeError("写入后丢失回执")
        result = loop.run_loop(sequence(request(), final()), toolkit(write_then_raise, writing=True))
        self.assertEqual(writes, ["committed"])
        # 允许扩展为带状态的记录；不能用空清单暗示没有作用。
        self.assertTrue(result.pending_side_effects)

    def test_duration_starts_at_loop_entry(self):
        result = loop.run_loop(sequence(final()), toolkit(), clock=loop.ManualClock(start=100),
                               budget=loop.Budget(wall_clock_seconds=30))
        self.assertTrue(result.completed)
        self.assertEqual(result.model_calls, 1)

    def test_zero_per_turn_limit_cannot_fall_back_to_four(self):
        tools = toolkit()
        try:
            loop.run_loop(sequence(request(), final()), tools, max_calls_per_turn=0)
        except ValueError:
            pass  # 明确拒绝无效配置也可以，不能默默启用默认额度。
        self.assertEqual(tools.count_of(), 0)


if __name__ == "__main__":
    unittest.main()
