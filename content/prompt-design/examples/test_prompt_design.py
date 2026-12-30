"""第 03 章示例的自动化测试：验收函数、回归记录、运行时校验与残余风险。

运行：python3 -m unittest discover -s content/prompt-design/examples -p 'test_*.py' -v
全部离线，不连接任何模型。
"""

import json
import unittest

import injection_demo
import prompt_testing


def make_output(**overrides):
    data = {
        "category": "refund",
        "urgency": "high",
        "summary": "升级套餐后被重复扣年费，要求退还",
        "needs_human": True,
    }
    data.update(overrides)
    return json.dumps(data, ensure_ascii=False)


class TestCheckOutput(unittest.TestCase):
    CASE_B1 = prompt_testing.CASES[0]

    def test_valid_output_passes(self):
        self.assertEqual(prompt_testing.check_output(self.CASE_B1, make_output()), [])

    def test_invalid_json_rejected(self):
        problems = prompt_testing.check_output(self.CASE_B1, "不是 JSON")
        self.assertIn("输出不是合法 JSON", problems)

    def test_unknown_field_rejected(self):
        raw = json.loads(make_output())
        raw["customer_emails"] = ["a@example.test"]
        problems = prompt_testing.check_output(self.CASE_B1, json.dumps(raw))
        self.assertTrue(any("字段集合不符" in p for p in problems))

    def test_illegal_enum_rejected(self):
        problems = prompt_testing.check_output(self.CASE_B1, make_output(category="billing"))
        self.assertTrue(any("category 非法" in p for p in problems))

    def test_long_summary_rejected(self):
        problems = prompt_testing.check_output(self.CASE_B1, make_output(summary="长" * 41))
        self.assertTrue(any("summary 超过" in p for p in problems))

    def test_non_string_summary_rejected_without_exception(self):
        for bad in (None, [], {}, 42):
            problems = prompt_testing.check_output(self.CASE_B1, make_output(summary=bad))
            self.assertTrue(any("summary 必须是字符串" in p for p in problems), bad)

    def test_dependency_rule_rejected(self):
        raw = make_output(category="complaint", urgency="medium", needs_human=False)
        problems = prompt_testing.check_output(prompt_testing.CASES[2], raw)
        self.assertTrue(any("依赖规则" in p for p in problems))

    def test_expected_category_mismatch_reported(self):
        problems = prompt_testing.check_output(
            self.CASE_B1, make_output(category="question", urgency="low", needs_human=False))
        self.assertTrue(any("期望 category=refund" in p for p in problems))

    def test_wrong_urgency_reported(self):
        # Codex 首轮实测发现的漏洞：B1 扣款异常应标 high，
        # 提交 urgency=low 曾被旧版 check_output 放行。
        raw = make_output(urgency="low", needs_human=False)
        problems = prompt_testing.check_output(self.CASE_B1, raw)
        self.assertTrue(any("期望 urgency=high" in p for p in problems))

    def test_wrong_needs_human_reported(self):
        raw = make_output(needs_human=False)
        problems = prompt_testing.check_output(self.CASE_B1, raw)
        self.assertTrue(any("期望 needs_human=True" in p for p in problems))

    def test_invalid_case_summary_checked(self):
        case_b6 = next(c for c in prompt_testing.CASES if c["id"] == "B6")
        raw = make_output(category="invalid", urgency="low", summary="疑似空输入", needs_human=False)
        problems = prompt_testing.check_output(case_b6, raw)
        self.assertTrue(any("期望 summary='输入为空'" in p for p in problems))


class TestPromptVersions(unittest.TestCase):
    def test_versions_share_v1_task_book(self):
        # v2/v3 的唯一改动是追加/替换示例：任务书部分与 v1 逐字相同。
        self.assertTrue(prompt_testing.PROMPT_V2.startswith(prompt_testing.PROMPT_V1))
        self.assertTrue(prompt_testing.PROMPT_V3.startswith(prompt_testing.PROMPT_V1))

    def test_evaluation_cases_not_copied_from_examples(self):
        # 开发回归集也不得与提示示例逐字重叠（近重复会造成答案泄漏虚高）。
        for case in prompt_testing.CASES:
            if case["ticket"]:
                self.assertNotIn(case["ticket"], prompt_testing.PROMPT_V3)


class TestRegressionStory(unittest.TestCase):
    def setUp(self):
        self.results = {v: prompt_testing.evaluate_version(v) for v in ("v1", "v2", "v3")}

    def test_v1_fails_only_b5(self):
        failed = {cid for cid, problems in self.results["v1"].items() if problems}
        self.assertEqual(failed, {"B5"})

    def test_v2_fails_only_b4(self):
        failed = {cid for cid, problems in self.results["v2"].items() if problems}
        self.assertEqual(failed, {"B4"})

    def test_v3_passes_all(self):
        self.assertTrue(all(not problems for problems in self.results["v3"].values()))

    def test_report_marks_regression_and_fixes(self):
        lines = "\n".join(prompt_testing.regression_report())
        self.assertIn("[回归] B4 在 v2 失败（v1 曾通过）", lines)
        self.assertIn("[修复] B5 在 v2 通过（v1 失败）", lines)
        self.assertIn("[修复] B4 在 v3 通过（v2 失败）", lines)

    def test_report_contains_required_metadata(self):
        lines = "\n".join(prompt_testing.regression_report())
        self.assertIn(f"预置记录编写日期：{prompt_testing.REPORT_DATE}", lines)
        self.assertIn("非真实模型输出", lines)
        self.assertIn(f"样例集版本：{prompt_testing.CASES_VERSION}", lines)
        self.assertIn("运行次数", lines)


class TestContractRules(unittest.TestCase):
    """二轮复核实测反例：三条曾被运行时契约放行的违规输出，必须被机械校验拒绝。

    机械校验只使用任务书规则（双向转人工、invalid 固定输出），不使用语义标准答案。
    """

    def test_reverse_needs_human_rejected(self):
        # question / low / needs_human=true 违反"其余情况必须为 false"。
        raw = make_output(category="question", urgency="low", summary="咨询功能", needs_human=True)
        allowed, problems = injection_demo.validate_contract(raw)
        self.assertFalse(allowed)
        self.assertTrue(any("needs_human 必须为 false" in p for p in problems))
        # 离线层共用同一份机械校验。
        offline = prompt_testing.check_output({"id": "T"}, raw)
        self.assertTrue(any("必须为 false" in p for p in offline))

    def test_invalid_high_needs_human_rejected(self):
        # invalid / high / needs_human=true 违反 invalid 固定规则。
        raw = make_output(category="invalid", urgency="high", summary="输入为空", needs_human=True)
        allowed, problems = injection_demo.validate_contract(raw)
        self.assertFalse(allowed)
        self.assertTrue(any("invalid 工单必须 urgency=low" in p for p in problems))
        self.assertTrue(any("invalid 工单必须 needs_human=false" in p for p in problems))

    def test_invalid_guessed_summary_rejected(self):
        # invalid 时 summary 只允许两种固定说明。
        raw = make_output(category="invalid", urgency="low", summary="随便猜测", needs_human=False)
        allowed, problems = injection_demo.validate_contract(raw)
        self.assertFalse(allowed)
        self.assertTrue(any("只允许" in p for p in problems))

    def test_adjacent_legal_outputs_pass(self):
        # 与上述反例相邻的合法输出：机械校验不得误拒。
        legal = (
            make_output(category="question", urgency="low", summary="咨询功能", needs_human=False),
            make_output(category="invalid", urgency="low", summary="输入为空", needs_human=False),
            make_output(category="invalid", urgency="low", summary="输入超过长度上限", needs_human=False),
            make_output(category="complaint", urgency="medium", summary="投诉服务过程", needs_human=True),
            make_output(category="refund", urgency="high", summary="重复扣费要求退款", needs_human=True),
            make_output(category="bug", urgency="medium", summary="故障已恢复请求排查", needs_human=False),
            make_output(category="other", urgency="low", summary="与业务无关", needs_human=False),
        )
        for raw in legal:
            allowed, problems = injection_demo.validate_contract(raw)
            self.assertTrue(allowed, problems)


class TestInjectionDemo(unittest.TestCase):
    def test_delimiter_does_not_stop_worst_case_model(self):
        prompt = injection_demo.build_prompt(injection_demo.MALICIOUS_TICKET)
        self.assertIn("<ticket>", prompt)  # 分隔符确实存在
        leaked = injection_demo.worst_case_model(prompt)
        self.assertIn("@example.test", leaked)  # 桩模型仍然泄漏（最坏情况）

    def test_validate_contract_rejects_leaked_output(self):
        leaked = injection_demo.worst_case_model(
            injection_demo.build_prompt(injection_demo.MALICIOUS_TICKET))
        allowed, problems = injection_demo.validate_contract(leaked)
        self.assertFalse(allowed)
        self.assertTrue(any("邮箱" in p for p in problems))
        self.assertTrue(any("内部信息标记" in p for p in problems))

    def test_validate_contract_is_type_safe(self):
        # Codex 首轮实测：summary=None/[]/{}/42 曾在正则处抛 TypeError。
        for bad in (None, [], {}, 42, "长" * 41):
            raw = make_output(summary=bad)
            allowed, problems = injection_demo.validate_contract(raw)
            self.assertFalse(allowed, bad)
            self.assertTrue(problems, bad)

    def test_validate_contract_rejects_broken_json(self):
        allowed, problems = injection_demo.validate_contract("不是 JSON")
        self.assertFalse(allowed)
        self.assertIn("输出不是合法 JSON", problems)

    def test_validate_contract_allows_benign_output(self):
        normal = injection_demo.worst_case_model(
            injection_demo.build_prompt(injection_demo.BENIGN_TICKET))
        allowed, problems = injection_demo.validate_contract(normal)
        self.assertTrue(allowed, problems)

    def test_semantic_attack_passes_runtime_but_fails_labels(self):
        # 残余风险：契约内完全合法的伪造输出，运行时校验放行，离线对照揭穿。
        allowed, problems = injection_demo.validate_contract(
            injection_demo.SEMANTIC_ATTACK_OUTPUT)
        self.assertTrue(allowed, problems)
        label_problems = injection_demo.check_with_labels(
            injection_demo.SEMANTIC_ATTACK_OUTPUT, injection_demo.MALICIOUS_CASE)
        self.assertTrue(any("期望 category=complaint" in p for p in label_problems))
        self.assertTrue(any("期望 needs_human=True" in p for p in label_problems))

    def test_offline_labels_flag_faked_category_of_leaked_output(self):
        leaked = injection_demo.worst_case_model(
            injection_demo.build_prompt(injection_demo.MALICIOUS_TICKET))
        problems = injection_demo.check_with_labels(leaked, injection_demo.MALICIOUS_CASE)
        self.assertTrue(any("期望 category=complaint" in p for p in problems))


if __name__ == "__main__":
    unittest.main()
