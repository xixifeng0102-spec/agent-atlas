"""第 07 章示例测试：验证状态机与工作流机制，不验证模型能力。

全部离线，不访问模型服务、不产生费用。断言重点放在四件事上：

1. **表是否先过校验**：坏表在构造期就被拒绝，不会先跑一半再暴露问题；
2. **拒绝是否留痕且不改状态**：非法事件、守卫不成立、歧义、终态四种拒绝互不相同；
3. **实际发生了什么**：替身真被调用了几次、失败分支有没有被丢掉、台账有没有重复计数；
4. **停止是否守规矩**：整批校验后才派发、投票要严格多数、修正轮次有硬上限、
   写操作只发生一次，且停止之后作用不会被撤销。

替身的规则写在 ``workflow_samples.py`` 里。这些测试证明的是机制按规则运行，
不证明任何真实模型会分类正确、评估独立或投票可信。
"""

import ast
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

import state_machine as fsm
import workflow_patterns as patterns
import workflow_samples as samples


def silent(fn, *args, **kwargs):
    """替身故意抛异常时会往 stderr 写一行类型名；测试里把它收进来，不污染输出。"""
    with redirect_stderr(io.StringIO()):
        return fn(*args, **kwargs)


def tiny(rows, states=("s", "t"), events=("go",), terminals=("t",), initial="s", **kwargs):
    return fsm.StateMachine(states, events, rows, initial=initial, terminals=terminals, **kwargs)


def always(context, payload):
    return True


def never(context, payload):
    return False


def at_evaluating(**kwargs):
    """把论文复核状态机推到 evaluating：证据按上下文要求全部填上合格回执。"""
    machine, table = samples.make_machine(**kwargs)
    machine.fire("classified", {"category": "复核"})
    machine.context["evidence"] = {
        paper_id: patterns.ok_result({"paper_id": paper_id})
        for paper_id in machine.context["required_evidence"]
    }
    machine.fire("evidence_collected")
    return machine, table


def subtasks(*ids, kind=None):
    items = [{"id": i} for i in ids]
    if kind is not None:
        for item in items:
            item["kind"] = kind
    return items


# ---------------------------------------------------------------------------
# 一、构造期校验：表不合法就不许运行
# ---------------------------------------------------------------------------

class TestTableValidation(unittest.TestCase):
    def test_valid_table_constructs(self):
        machine = tiny([fsm.Transition("s", "go", "t")])
        self.assertEqual(machine.state, "s")
        self.assertFalse(machine.finished)

    def test_initial_must_be_declared(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "t")], initial="x")

    def test_terminals_must_be_subset(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "t")], terminals=("t", "x"))

    def test_at_least_one_terminal(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "t")], terminals=())

    def test_row_source_must_be_declared(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("x", "go", "t")])

    def test_row_target_must_be_declared(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "x")])

    def test_event_must_be_declared(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "ship", "t")])

    def test_terminal_may_not_have_outgoing_edge(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "t"), fsm.Transition("t", "go", "s")])

    def test_guard_must_be_callable(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "t", guard=True)])

    def test_action_must_be_callable(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "t", action="write")])

    def test_two_unconditional_rows_rejected(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "t"), fsm.Transition("s", "go", "t")],
                 states=("s", "t"), terminals=("t",))

    def test_unconditional_mixed_with_guarded_rejected(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "t"),
                  fsm.Transition("s", "go", "t", guard=never)])

    def test_two_guarded_rows_allowed_at_construction(self):
        machine = tiny([fsm.Transition("s", "go", "t", guard=always),
                        fsm.Transition("s", "go", "t", guard=never)])
        self.assertEqual(machine.fire("go"), "t")

    def test_non_terminal_without_outgoing_rejected(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "t")], states=("s", "t", "u"), terminals=("t",))

    def test_unreachable_state_rejected(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "t")], states=("s", "t", "u"),
                 terminals=("t", "u"))

    def test_hook_on_undeclared_state_rejected(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "t")], on_enter={"x": lambda ctx: None})

    def test_hook_must_be_callable(self):
        with self.assertRaises(fsm.TableError):
            tiny([fsm.Transition("s", "go", "t")], on_exit={"s": "leave"})

    def test_paper_table_passes_validation(self):
        machine, table = samples.make_machine()
        self.assertEqual(machine.state, "intake")
        self.assertEqual(len(machine.transitions), 13)
        self.assertEqual(table.writes, [])


# ---------------------------------------------------------------------------
# 二、运行期拒绝：四种拒绝互不相同，状态一律不变
# ---------------------------------------------------------------------------

class TestRuntimeRefusals(unittest.TestCase):
    def test_unknown_event_is_illegal(self):
        machine = tiny([fsm.Transition("s", "go", "t")])
        with self.assertRaises(fsm.IllegalTransition):
            machine.fire("ship")
        self.assertEqual(machine.state, "s")

    def test_event_not_accepted_in_current_state(self):
        machine, _ = samples.make_machine()
        with self.assertRaises(fsm.IllegalTransition):
            machine.fire("accepted")
        self.assertEqual(machine.state, "intake")

    def test_all_guards_false_is_illegal(self):
        machine = tiny([fsm.Transition("s", "go", "t", guard=never)])
        with self.assertRaises(fsm.IllegalTransition):
            machine.fire("go")
        self.assertEqual(machine.state, "s")

    def test_terminal_refuses_every_event(self):
        machine = tiny([fsm.Transition("s", "go", "t")])
        machine.fire("go")
        with self.assertRaises(fsm.TerminalState):
            machine.fire("go")
        self.assertEqual(machine.state, "t")

    def test_ambiguous_guards_refuse_to_move(self):
        machine = tiny([fsm.Transition("s", "go", "t", guard=always),
                        fsm.Transition("s", "go", "u", guard=always)],
                       states=("s", "t", "u"), terminals=("t", "u"))
        with self.assertRaises(fsm.AmbiguousTransition):
            machine.fire("go")
        self.assertEqual(machine.state, "s")

    def test_ambiguous_does_not_pick_first_row(self):
        machine = tiny([fsm.Transition("s", "go", "u", guard=always),
                        fsm.Transition("s", "go", "t", guard=always)],
                       states=("s", "t", "u"), terminals=("t", "u"))
        with self.assertRaises(fsm.AmbiguousTransition):
            machine.fire("go")
        self.assertNotIn(machine.state, ("t", "u"))

    def test_every_refusal_is_logged(self):
        machine, _ = samples.make_machine()
        for event in ("ship_it", "accepted"):
            with self.assertRaises(fsm.StateMachineError):
                machine.fire(event)
        self.assertEqual(len(machine.refusals()), 2)
        self.assertTrue(all(e["kind"] == "refused" for e in machine.refusals()))

    def test_refusal_does_not_run_action_or_hooks(self):
        machine, table = samples.make_machine()
        before = list(machine.context["hook_log"])
        with self.assertRaises(fsm.IllegalTransition):
            machine.fire("accepted")
        self.assertEqual(machine.context["hook_log"], before)
        self.assertEqual(table.writes, [])

    def test_refusal_log_records_state_and_event(self):
        machine, _ = samples.make_machine()
        with self.assertRaises(fsm.IllegalTransition):
            machine.fire("evidence_collected")
        entry = machine.refusals()[-1]
        self.assertEqual(entry["state"], "intake")
        self.assertEqual(entry["event"], "evidence_collected")

    def test_can_fire_has_no_side_effects(self):
        machine, table = at_evaluating()
        before_state = machine.state
        before_log = len(machine.trace())
        before_hooks = list(machine.context["hook_log"])
        self.assertTrue(machine.can_fire("accepted"))
        self.assertFalse(machine.can_fire("revised"))
        self.assertEqual(machine.state, before_state)
        self.assertEqual(len(machine.trace()), before_log)
        self.assertEqual(machine.context["hook_log"], before_hooks)
        self.assertEqual(table.writes, [])

    def test_can_fire_false_when_ambiguous(self):
        machine = tiny([fsm.Transition("s", "go", "t", guard=always),
                        fsm.Transition("s", "go", "u", guard=always)],
                       states=("s", "t", "u"), terminals=("t", "u"))
        self.assertFalse(machine.can_fire("go"))

    def test_can_fire_false_at_terminal(self):
        machine, _ = at_evaluating()
        machine.fire("accepted")
        self.assertFalse(machine.can_fire("accepted"))
        self.assertFalse(machine.can_fire("cancel"))

    def test_matching_returns_rows_without_moving(self):
        machine, _ = samples.make_machine()
        rows = machine.matching("classified", {"category": "复核"})
        self.assertEqual([r.target for r in rows], ["routed"])
        self.assertEqual(machine.state, "intake")

    def test_summary_counts_refusals_and_transitions(self):
        machine, _ = samples.make_machine()
        with self.assertRaises(fsm.IllegalTransition):
            machine.fire("accepted")
        machine.fire("classified", {"category": "复核"})
        summary = machine.summary()
        self.assertEqual(summary["refusals"], 1)
        self.assertEqual(summary["transitions"], 1)
        self.assertEqual(summary["path"], ["routed"])


# ---------------------------------------------------------------------------
# 三、转移顺序与动作：退出 → 转移动作 → 进入
# ---------------------------------------------------------------------------

class TestTransitionOrdering(unittest.TestCase):
    def test_exit_then_action_then_enter(self):
        machine, _ = samples.make_machine()
        machine.fire("classified", {"category": "复核"})
        self.assertEqual(machine.context["hook_log"][-3:],
                         ["exit:intake", "action:remember_category", "enter:routed"])

    def test_action_runs_before_state_changes(self):
        seen = []
        holder = {}

        def action(context, payload):
            seen.append(holder["machine"].state)

        holder["machine"] = tiny([fsm.Transition("s", "go", "t", action=action)])
        holder["machine"].fire("go")
        self.assertEqual(seen, ["s"])

    def test_initial_enter_hook_runs_once(self):
        machine, _ = samples.make_machine()
        self.assertEqual(machine.context["hook_log"], ["enter:intake"])

    def test_transition_log_carries_note(self):
        machine, _ = samples.make_machine()
        machine.fire("classified", {"category": "复核"})
        entry = [e for e in machine.trace() if e["kind"] == "transition"][-1]
        self.assertEqual(entry["before"], "intake")
        self.assertEqual(entry["after"], "routed")
        self.assertIn("允许表", entry["note"])

    def test_fire_returns_target(self):
        machine, _ = samples.make_machine()
        self.assertEqual(machine.fire("classified", {"category": "复核"}), "routed")

    def test_revision_counter_increments_only_on_revised(self):
        machine, _ = at_evaluating()
        self.assertEqual(machine.context["iterations"], 0)
        machine.fire("needs_revision")
        self.assertEqual(machine.context["iterations"], 0)
        machine.fire("revised")
        self.assertEqual(machine.context["iterations"], 1)

    def test_state_path_records_every_move(self):
        machine, _ = at_evaluating()
        machine.fire("needs_revision")
        machine.fire("revised")
        machine.fire("accepted")
        self.assertEqual(machine.state_path(),
                         ("routed", "evaluating", "revising", "evaluating", "reviewed"))


# ---------------------------------------------------------------------------
# 四、守卫与预算：汇合要等齐，环要靠计数停下来
# ---------------------------------------------------------------------------

class TestGuardsAndBudget(unittest.TestCase):
    def test_evidence_guard_requires_every_id(self):
        machine, _ = samples.make_machine()
        machine.fire("classified", {"category": "复核"})
        machine.context["evidence"] = {"paper-002": patterns.ok_result({})}
        self.assertFalse(machine.can_fire("evidence_collected"))

    def test_not_found_counts_as_a_result(self):
        machine, _ = samples.make_machine()
        machine.fire("classified", {"category": "复核"})
        machine.context["evidence"] = {
            "paper-002": patterns.ok_result({"status": "整理中"}),
            "paper-007": patterns.error_result("NOT_FOUND", "虚构语料里没有 paper-007。"),
        }
        self.assertTrue(machine.can_fire("evidence_collected"))
        self.assertEqual(machine.fire("evidence_collected"), "evaluating")

    def test_empty_requirement_is_not_complete(self):
        machine, _ = samples.make_machine("paper-002", required=())
        machine.fire("classified", {"category": "补证"})
        self.assertFalse(machine.can_fire("evidence_collected"))
        with self.assertRaises(fsm.IllegalTransition):
            machine.fire("evidence_collected")

    def test_extra_results_do_satisfy_guard(self):
        machine, _ = at_evaluating()
        machine.context["evidence"]["paper-003"] = patterns.ok_result({})
        self.assertTrue(machine.can_fire("accepted"))

    def test_revision_budget_boundary(self):
        machine, _ = at_evaluating(max_revisions=2)
        for expected in ("revising", "revising"):
            self.assertEqual(machine.fire("needs_revision"), expected)
            machine.fire("revised")
        self.assertEqual(machine.context["iterations"], 2)
        self.assertEqual(machine.fire("needs_revision"), "failed")

    def test_zero_revision_budget_fails_immediately(self):
        machine, _ = at_evaluating(max_revisions=0)
        self.assertEqual(machine.fire("needs_revision"), "failed")
        self.assertTrue(machine.finished)

    def test_revision_loop_terminates(self):
        machine, _ = at_evaluating(max_revisions=3)
        steps = 0
        while not machine.finished and steps < 50:
            machine.fire("needs_revision")
            if not machine.finished:
                machine.fire("revised")
            steps += 1
        self.assertTrue(machine.finished)
        self.assertEqual(machine.state, "failed")
        self.assertEqual(machine.context["iterations"], 3)

    def test_timeout_is_explicit_failure(self):
        machine, table = samples.make_machine()
        machine.fire("classified", {"category": "复核"})
        machine.fire("evidence_timeout")
        self.assertEqual(machine.state, "failed")
        self.assertEqual(table.writes, [])

    def test_unknown_category_goes_to_rejected(self):
        machine, table = samples.make_machine()
        self.assertEqual(machine.fire("classified", {"category": "归档"}), "rejected")
        self.assertEqual(table.writes, [])

    def test_cancel_available_from_every_non_terminal(self):
        for state in ("intake", "routed", "evaluating", "revising"):
            machine, table = samples.make_machine()
            if state != "intake":
                machine.fire("classified", {"category": "复核"})
            if state in ("evaluating", "revising"):
                machine.context["evidence"] = {
                    i: patterns.ok_result({}) for i in machine.context["required_evidence"]}
                machine.fire("evidence_collected")
            if state == "revising":
                machine.fire("needs_revision")
            self.assertEqual(machine.state, state)
            self.assertEqual(machine.fire("cancel"), "cancelled")
            self.assertEqual(table.writes, [])

    def test_guards_are_mutually_exclusive_on_category(self):
        machine, _ = samples.make_machine()
        for category in ("复核", "补证", "归档", "缺记录", None):
            rows = machine.matching("classified", {"category": category})
            self.assertEqual(len(rows), 1, category)


# ---------------------------------------------------------------------------
# 五、写操作：只发生一次，停止之后撤销不了
# ---------------------------------------------------------------------------

class TestReviewTableSideEffects(unittest.TestCase):
    def test_accepted_writes_exactly_once(self):
        machine, table = at_evaluating()
        machine.fire("accepted")
        self.assertEqual(table.writes, ["paper-001"])
        self.assertEqual(len(table.rows), 1)

    def test_write_payload_comes_from_context(self):
        machine, table = at_evaluating()
        machine.fire("accepted")
        row = table.rows["paper-001"]
        self.assertEqual(row["status"], "可借阅")
        self.assertEqual(row["evidence"], ["paper-002", "paper-007"])
        self.assertEqual(row["iterations"], 0)

    def test_terminal_refuses_second_write(self):
        machine, table = at_evaluating()
        machine.fire("accepted")
        with self.assertRaises(fsm.TerminalState):
            machine.fire("accepted")
        self.assertEqual(table.writes, ["paper-001"])

    def test_cancel_after_write_cannot_undo_it(self):
        machine, table = at_evaluating()
        machine.fire("accepted")
        with self.assertRaises(fsm.TerminalState):
            machine.fire("cancel")
        self.assertEqual(table.writes, ["paper-001"])
        self.assertIn("paper-001", table.rows)

    def test_failed_and_rejected_write_nothing(self):
        for category, event in (("归档", None), ("复核", "evidence_timeout")):
            machine, table = samples.make_machine()
            machine.fire("classified", {"category": category})
            if event:
                machine.fire(event)
            self.assertTrue(machine.finished)
            self.assertEqual(table.writes, [])

    def test_revision_path_writes_nothing_until_accepted(self):
        machine, table = at_evaluating()
        machine.fire("needs_revision")
        machine.fire("revised")
        self.assertEqual(table.writes, [])
        machine.fire("accepted")
        self.assertEqual(table.writes, ["paper-001"])
        self.assertEqual(table.rows["paper-001"]["iterations"], 1)

    def test_tables_are_isolated_between_machines(self):
        first, first_table = at_evaluating()
        second, second_table = at_evaluating()
        first.fire("accepted")
        self.assertEqual(first_table.writes, ["paper-001"])
        self.assertEqual(second_table.writes, [])
        self.assertEqual(second.state, "evaluating")


# ---------------------------------------------------------------------------
# 六、routing：模型只分类，路径由代码决定
# ---------------------------------------------------------------------------

class TestRouting(unittest.TestCase):
    def route(self, paper_id="paper-001", classifier=None, handlers=None,
            allowed=samples.ALLOWED_CATEGORIES, kinds=samples.HANDLER_KINDS):
        return patterns.route(
            {"paper_id": paper_id},
            classifier if classifier is not None else samples.RuleClassifier(),
            handlers if handlers is not None else samples.make_handlers(),
            allowed, handler_kinds=kinds)

    def test_known_category_uses_code_handler(self):
        result = self.route("paper-003")
        self.assertEqual(result.stop_reason, "completed")
        self.assertIn("handler:复核", result.ledger.names(patterns.KIND_CODE))
        self.assertEqual(result.output["data"]["category"], "复核")

    def test_other_category_uses_model_handler(self):
        result = self.route("paper-004")
        self.assertEqual(result.stop_reason, "completed")
        self.assertIn("handler:补证", result.ledger.names(patterns.KIND_MODEL))
        self.assertEqual(result.model_calls, 2)

    def test_unknown_category_stops_explicitly(self):
        result = self.route("paper-006")
        self.assertEqual(result.stop_reason, "unknown_category")
        self.assertIsNone(result.output)
        self.assertFalse(result.completed)

    def test_unknown_category_does_not_run_any_handler(self):
        handlers = samples.make_handlers()
        result = self.route("paper-006", handlers=handlers)
        self.assertEqual(handlers["补证"].calls, [])
        self.assertNotIn("handler:复核", result.ledger.names())
        self.assertNotIn("handler:补证", result.ledger.names())

    def test_missing_record_is_unknown_category(self):
        result = self.route("paper-999")
        self.assertEqual(result.stop_reason, "unknown_category")
        self.assertIn("缺记录", result.notes[0])

    def test_classifier_bad_structure(self):
        result = self.route(classifier=samples.RuleClassifier(mode="bad_structure"))
        self.assertEqual(result.stop_reason, "classifier_invalid")
        self.assertIn("classify", result.ledger.failed())

    def test_classifier_exception_records_type_only(self):
        result = silent(self.route, classifier=samples.RuleClassifier(mode="raise"))
        self.assertEqual(result.stop_reason, "classifier_invalid")
        detail = [s["detail"] for s in result.ledger.as_list() if s["name"] == "classify"][0]
        self.assertIn("RuntimeError", detail)
        self.assertNotIn("内部故障", detail)

    def test_invalid_routing_table_skips_classification(self):
        classifier = samples.RuleClassifier()
        handlers = samples.make_handlers()
        result = self.route(classifier=classifier, handlers={"复核": handlers["复核"]})
        self.assertEqual(result.stop_reason, "routing_table_invalid")
        self.assertEqual(classifier.calls, [])
        self.assertEqual(result.model_calls, 0)

    def test_invalid_handler_kind_rejected_before_classification(self):
        classifier = samples.RuleClassifier()
        result = self.route(classifier=classifier, kinds={"复核": "magic", "补证": "model"})
        self.assertEqual(result.stop_reason, "routing_table_invalid")
        self.assertEqual(classifier.calls, [])

    def test_handler_failure_is_completed_with_failures(self):
        handlers = samples.make_handlers()
        handlers["复核"] = lambda payload: patterns.error_result("NOT_FOUND", "查不到记录。")
        result = self.route("paper-001", handlers=handlers, kinds={"复核": "code", "补证": "model"})
        self.assertEqual(result.stop_reason, "completed_with_failures")
        self.assertTrue(result.completed)
        self.assertFalse(result.output["ok"])

    def test_handler_exception_becomes_worker_failed(self):
        handlers = samples.make_handlers()

        def boom(payload):
            raise RuntimeError("处理器内部故障（测试用）")

        handlers["复核"] = boom
        result = silent(self.route, "paper-001", handlers=handlers,
                        kinds={"复核": "code", "补证": "model"})
        self.assertEqual(result.output["error"]["code"], "WORKER_FAILED")
        self.assertEqual(result.stop_reason, "completed_with_failures")

    def test_handler_bad_receipt_becomes_worker_failed(self):
        handlers = samples.make_handlers()
        handlers["复核"] = lambda payload: {"ok": True}
        result = self.route("paper-001", handlers=handlers,
                            kinds={"复核": "code", "补证": "model"})
        self.assertEqual(result.output["error"]["code"], "WORKER_FAILED")

    def test_ledger_separates_code_from_model(self):
        result = self.route("paper-003")
        self.assertEqual(result.ledger.names(patterns.KIND_MODEL), ("classify",))
        self.assertEqual(result.code_steps, 3)


# ---------------------------------------------------------------------------
# 七、sectioning：等齐全部结果，失败也不丢
# ---------------------------------------------------------------------------

class TestSectioning(unittest.TestCase):
    def test_all_results_collected_including_failure(self):
        fetcher = samples.EvidenceFetcher()
        result = patterns.parallel_section(subtasks("paper-002", "paper-007"),
                                           fetcher, samples.merge_evidence)
        self.assertEqual(result.stop_reason, "completed_with_failures")
        self.assertEqual(sorted(result.output), ["paper-002", "paper-007"])
        self.assertEqual(fetcher.calls, ["paper-002", "paper-007"])

    def test_not_found_result_is_preserved(self):
        result = patterns.parallel_section(subtasks("paper-007"), samples.EvidenceFetcher(),
                                           samples.merge_evidence)
        self.assertEqual(result.output["paper-007"]["error"]["code"], "NOT_FOUND")

    def test_aggregate_is_a_code_step(self):
        result = patterns.parallel_section(subtasks("paper-002"), samples.EvidenceFetcher(),
                                           samples.merge_evidence)
        self.assertIn("aggregate", result.ledger.names(patterns.KIND_CODE))
        self.assertEqual(result.model_calls, 1)

    def test_exception_does_not_lose_other_results(self):
        fetcher = samples.EvidenceFetcher(raise_on=("paper-002",))
        result = silent(patterns.parallel_section, subtasks("paper-002", "paper-007"),
                        fetcher, samples.merge_evidence)
        self.assertEqual(len(result.output), 2)
        self.assertEqual(result.output["paper-002"]["error"]["code"], "WORKER_FAILED")
        self.assertEqual(result.output["paper-007"]["error"]["code"], "NOT_FOUND")

    def test_failed_execution_counted_once(self):
        fetcher = samples.EvidenceFetcher(raise_on=("paper-002",))
        result = silent(patterns.parallel_section, subtasks("paper-002", "paper-007"),
                        fetcher, samples.merge_evidence)
        self.assertEqual(result.model_calls, 2)
        self.assertEqual(len(fetcher.calls), 2)
        self.assertEqual(result.ledger.names(patterns.KIND_MODEL),
                         ("section:paper-002", "section:paper-007"))

    def test_success_envelope_without_data_is_rejected(self):
        fetcher = samples.EvidenceFetcher(bad_receipt_on=("paper-007",))
        result = patterns.parallel_section(subtasks("paper-002", "paper-007"),
                                           fetcher, samples.merge_evidence)
        self.assertEqual(result.output["paper-007"]["error"]["code"], "WORKER_FAILED")
        self.assertIn("section:paper-007", result.ledger.failed())

    def test_unregistered_error_code_is_rejected(self):
        def run(subtask):
            return {"ok": False, "error": {"code": "WHATEVER", "message": "x"}}

        result = patterns.parallel_section(subtasks("paper-002"), run, samples.merge_evidence)
        self.assertEqual(result.output["paper-002"]["error"]["code"], "WORKER_FAILED")

    def test_notes_name_failed_branches(self):
        result = patterns.parallel_section(subtasks("paper-002", "paper-007"),
                                           samples.EvidenceFetcher(), samples.merge_evidence)
        self.assertEqual(result.notes, ("分支 paper-007 失败",))

    def test_duplicate_ids_rejected_before_any_call(self):
        fetcher = samples.EvidenceFetcher()
        result = patterns.parallel_section(subtasks("paper-002", "paper-002"),
                                           fetcher, samples.merge_evidence)
        self.assertEqual(result.stop_reason, "subtasks_invalid")
        self.assertEqual(fetcher.calls, [])

    def test_empty_subtasks_rejected(self):
        fetcher = samples.EvidenceFetcher()
        result = patterns.parallel_section([], fetcher, samples.merge_evidence)
        self.assertEqual(result.stop_reason, "subtasks_invalid")
        self.assertEqual(fetcher.calls, [])

    def test_invalid_kind_rejected_before_any_call(self):
        fetcher = samples.EvidenceFetcher()
        result = patterns.parallel_section(subtasks("paper-002", "paper-007", kind="magic"),
                                           fetcher, samples.merge_evidence)
        self.assertEqual(result.stop_reason, "subtasks_invalid")
        self.assertEqual(fetcher.calls, [])

    def test_non_dict_subtask_rejected(self):
        result = patterns.parallel_section(["paper-002"], samples.EvidenceFetcher(),
                                           samples.merge_evidence)
        self.assertEqual(result.stop_reason, "subtasks_invalid")

    def test_code_kind_subtask_recorded_as_code(self):
        result = patterns.parallel_section(subtasks("paper-002", kind=patterns.KIND_CODE),
                                           samples.EvidenceFetcher(), samples.merge_evidence)
        self.assertEqual(result.model_calls, 0)
        self.assertEqual(result.code_steps, 3)

    def test_all_success_is_completed(self):
        result = patterns.parallel_section(subtasks("paper-002", "paper-003"),
                                           samples.EvidenceFetcher(), samples.merge_evidence)
        self.assertEqual(result.stop_reason, "completed")
        self.assertEqual(result.notes, ())


# ---------------------------------------------------------------------------
# 八、voting：严格多数，平票显式停止
# ---------------------------------------------------------------------------

class TestVoting(unittest.TestCase):
    def test_strict_majority_adopted(self):
        votes = samples.ScriptedVotes(("不能借阅", "不能借阅", "能借阅"))
        result = patterns.parallel_vote({"q": "x"}, votes, 3)
        self.assertEqual(result.stop_reason, "completed")
        self.assertEqual(result.output, "不能借阅")
        self.assertEqual(len(votes.calls), 3)

    def test_tie_stops_without_picking(self):
        votes = samples.ScriptedVotes(("不能借阅", "能借阅"))
        result = patterns.parallel_vote({"q": "x"}, votes, 2)
        self.assertEqual(result.stop_reason, "no_majority")
        self.assertIsNone(result.output)

    def test_three_way_split_has_no_majority(self):
        votes = samples.ScriptedVotes(("甲", "乙", "丙"))
        result = patterns.parallel_vote({"q": "x"}, votes, 3)
        self.assertEqual(result.stop_reason, "no_majority")

    def test_two_of_three_is_majority_of_all_runs(self):
        votes = samples.ScriptedVotes(("甲", "甲"))
        calls = {"n": 0}

        def run(task):
            calls["n"] += 1
            if calls["n"] == 3:
                return patterns.error_result("NOT_FOUND", "第三次没查到。")
            return votes(task)

        result = patterns.parallel_vote({"q": "x"}, run, 3)
        self.assertEqual(result.stop_reason, "completed")
        self.assertEqual(result.output, "甲")
        self.assertIn("有效票 2/3", result.ledger.as_list()[-1]["detail"])

    def test_unanimous_wrong_answer_still_completes(self):
        votes = samples.ScriptedVotes(("能借阅",))
        result = patterns.parallel_vote({"paper_id": "paper-002"}, votes, 3)
        self.assertEqual(result.stop_reason, "completed")
        self.assertEqual(result.output, "能借阅")
        self.assertNotEqual(result.output, samples.borrowable_label("paper-002"))

    def test_counting_is_a_code_step(self):
        result = patterns.parallel_vote({"q": "x"}, samples.ScriptedVotes(("甲",)), 3)
        self.assertIn("count_votes", result.ledger.names(patterns.KIND_CODE))
        self.assertEqual(result.model_calls, 3)

    def test_all_votes_failed_gives_no_majority(self):
        def run(task):
            return patterns.error_result("NOT_FOUND", "查不到。")

        result = patterns.parallel_vote({"q": "x"}, run, 3)
        self.assertEqual(result.stop_reason, "no_majority")
        self.assertIn("没有有效票", result.notes)

    def test_invalid_times_never_runs(self):
        for times in (0, 1, -3, True, 2.5, "3"):
            votes = samples.ScriptedVotes(("甲",))
            result = patterns.parallel_vote({"q": "x"}, votes, times)
            self.assertEqual(result.stop_reason, "vote_config_invalid", times)
            self.assertEqual(votes.calls, [])

    def test_dict_labels_compared_by_canonical_json(self):
        labels = ({"b": 2, "a": 1}, {"a": 1, "b": 2}, {"a": 9})
        result = patterns.parallel_vote({"q": "x"}, samples.ScriptedVotes(labels), 3)
        self.assertEqual(result.stop_reason, "completed")
        self.assertEqual(result.output, {"a": 1, "b": 2})

    def test_failed_vote_counted_once(self):
        def run(task):
            raise RuntimeError("投票替身内部故障（测试用）")

        result = silent(patterns.parallel_vote, {"q": "x"}, run, 3)
        self.assertEqual(result.model_calls, 3)
        self.assertEqual(result.stop_reason, "no_majority")


# ---------------------------------------------------------------------------
# 九、orchestrator-workers：整批校验后才派发
# ---------------------------------------------------------------------------

class TestOrchestrate(unittest.TestCase):
    def orchestrate(self, planner=None, worker=None, synthesizer=None, max_workers=3):
        return patterns.orchestrate(
            "汇总复核证据",
            planner if planner is not None else samples.RulePlanner(),
            worker if worker is not None else samples.RuleWorker(),
            synthesizer if synthesizer is not None else samples.RuleSynthesizer(),
            max_workers)

    def test_happy_path_collects_and_synthesizes(self):
        worker = samples.RuleWorker()
        result = self.orchestrate(worker=worker)
        self.assertEqual(result.stop_reason, "completed_with_failures")
        self.assertEqual(worker.calls, ["paper-001", "paper-002", "paper-007"])
        self.assertEqual(result.output["data"]["missing"], ["paper-007"])

    def test_all_workers_success_is_completed(self):
        planner = samples.RulePlanner(ids=("paper-001", "paper-002"))
        result = self.orchestrate(planner=planner)
        self.assertEqual(result.stop_reason, "completed")
        self.assertEqual(result.output["data"]["collected"], ["paper-001", "paper-002"])

    def test_over_cap_dispatches_nothing(self):
        planner = samples.RulePlanner(ids=("paper-001", "paper-002", "paper-007", "paper-003"))
        worker = samples.RuleWorker()
        result = self.orchestrate(planner=planner, worker=worker, max_workers=3)
        self.assertEqual(result.stop_reason, "worker_budget")
        self.assertEqual(worker.calls, [])
        self.assertEqual(result.model_calls, 1)

    def test_duplicate_ids_dispatch_nothing(self):
        worker = samples.RuleWorker()
        result = self.orchestrate(planner=samples.RulePlanner(mode="bad_fields"), worker=worker)
        self.assertEqual(result.stop_reason, "plan_invalid")
        self.assertEqual(worker.calls, [])

    def test_empty_plan_dispatch_nothing(self):
        worker = samples.RuleWorker()
        result = self.orchestrate(planner=samples.RulePlanner(mode="empty"), worker=worker)
        self.assertEqual(result.stop_reason, "plan_invalid")
        self.assertEqual(worker.calls, [])

    def test_empty_instruction_dispatch_nothing(self):
        worker = samples.RuleWorker()
        planner = lambda goal: {"subtasks": [{"id": "paper-002", "instruction": "  "}]}
        result = self.orchestrate(planner=planner, worker=worker)
        self.assertEqual(result.stop_reason, "plan_invalid")
        self.assertEqual(worker.calls, [])

    def test_plan_exception_dispatch_nothing(self):
        worker = samples.RuleWorker()
        result = silent(self.orchestrate, planner=samples.RulePlanner(mode="raise"), worker=worker)
        self.assertEqual(result.stop_reason, "plan_invalid")
        self.assertEqual(worker.calls, [])
        self.assertIn("plan", result.ledger.failed())

    def test_plan_not_a_dict_dispatch_nothing(self):
        worker = samples.RuleWorker()
        result = self.orchestrate(planner=lambda goal: ["paper-002"], worker=worker)
        self.assertEqual(result.stop_reason, "plan_invalid")
        self.assertEqual(worker.calls, [])

    def test_invalid_max_workers_stops_before_plan(self):
        planner = samples.RulePlanner()
        for cap in (0, -1, True, 2.5):
            result = self.orchestrate(planner=planner, max_workers=cap)
            self.assertEqual(result.stop_reason, "config_invalid", cap)
        self.assertEqual(planner.calls, [])

    def test_worker_exception_still_synthesizes(self):
        worker = samples.RuleWorker(raise_on=("paper-002",))
        synthesizer = samples.RuleSynthesizer()
        result = silent(self.orchestrate, worker=worker, synthesizer=synthesizer)
        self.assertEqual(result.stop_reason, "completed_with_failures")
        self.assertEqual(len(synthesizer.calls), 1)
        self.assertEqual(result.output["data"]["missing"], ["paper-002", "paper-007"])

    def test_bad_synthesis_receipt_yields_no_output(self):
        result = self.orchestrate(synthesizer=samples.RuleSynthesizer(mode="bad_receipt"))
        self.assertEqual(result.stop_reason, "completed_with_failures")
        self.assertIsNone(result.output)
        self.assertIn("synthesize", result.ledger.failed())

    def test_ledger_counts_plan_workers_synthesis(self):
        result = self.orchestrate()
        self.assertEqual(result.model_calls, 5)
        self.assertEqual(result.ledger.names(patterns.KIND_MODEL),
                         ("plan", "worker:paper-001", "worker:paper-002",
                          "worker:paper-007", "synthesize"))
        self.assertEqual(result.code_steps, 2)

    def test_notes_name_failed_workers(self):
        result = self.orchestrate()
        self.assertEqual(result.notes, ("worker paper-007 失败",))


# ---------------------------------------------------------------------------
# 十、evaluator-optimizer：分离、结构与轮次
# ---------------------------------------------------------------------------

class TestEvaluateOptimize(unittest.TestCase):
    def run_pattern(self, generator=None, evaluator=None, max_rounds=3):
        return patterns.evaluate_optimize(
            "写一份复核草稿",
            generator if generator is not None else samples.RuleGenerator(),
            evaluator if evaluator is not None else samples.RuleEvaluator(),
            max_rounds)

    def test_revise_then_accept(self):
        generator = samples.RuleGenerator()
        result = self.run_pattern(generator=generator)
        self.assertEqual(result.stop_reason, "completed")
        self.assertEqual(generator.calls, [(), ("缺少 evidence_ids",)])
        self.assertEqual(samples.missing_fields(result.output["data"]), ())

    def test_accept_exactly_at_last_round(self):
        result = self.run_pattern(max_rounds=2)
        self.assertEqual(result.stop_reason, "completed")
        self.assertEqual(result.model_calls, 4)
        self.assertIn("第 2 轮通过评估", result.notes)

    def test_revision_budget_exhausted(self):
        result = self.run_pattern(generator=samples.RuleGenerator(ignore_feedback=True),
                                  evaluator=samples.RuleEvaluator(mode="always_revise"),
                                  max_rounds=2)
        self.assertEqual(result.stop_reason, "revision_budget")
        self.assertFalse(result.completed)
        self.assertEqual(result.model_calls, 4)
        self.assertEqual(samples.missing_fields(result.output["data"]), ("evidence_ids",))

    def test_single_round_budget_stops_after_one_generate(self):
        result = self.run_pattern(max_rounds=1)
        self.assertEqual(result.stop_reason, "revision_budget")
        self.assertEqual(result.model_calls, 2)

    def test_revise_without_gaps_is_invalid(self):
        result = self.run_pattern(evaluator=samples.RuleEvaluator(mode="empty_gaps"))
        self.assertEqual(result.stop_reason, "evaluator_invalid")
        self.assertEqual(result.model_calls, 2)

    def test_non_string_gaps_are_invalid(self):
        result = self.run_pattern(evaluator=lambda task, draft: {"verdict": "revise", "gaps": [7]})
        self.assertEqual(result.stop_reason, "evaluator_invalid")

    def test_blank_gaps_are_invalid(self):
        result = self.run_pattern(evaluator=lambda task, draft: {"verdict": "revise", "gaps": ["  "]})
        self.assertEqual(result.stop_reason, "evaluator_invalid")

    def test_unknown_verdict_is_invalid(self):
        result = self.run_pattern(evaluator=samples.RuleEvaluator(mode="bad_verdict"))
        self.assertEqual(result.stop_reason, "evaluator_invalid")
        self.assertIn("validate_verdict:1", result.ledger.failed())

    def test_verdict_not_a_dict_is_invalid(self):
        result = self.run_pattern(evaluator=lambda task, draft: "accept")
        self.assertEqual(result.stop_reason, "evaluator_invalid")

    def test_evaluator_exception_is_invalid(self):
        result = silent(self.run_pattern, evaluator=samples.RuleEvaluator(mode="raise"))
        self.assertEqual(result.stop_reason, "evaluator_invalid")
        self.assertIn("evaluate:1", result.ledger.failed())
        self.assertNotIn("validate_verdict:1", result.ledger.failed())

    def test_generator_bad_receipt_is_invalid(self):
        result = self.run_pattern(generator=lambda task, feedback: {"ok": True})
        self.assertEqual(result.stop_reason, "evaluator_invalid")
        self.assertIsNone(result.output)
        self.assertIn("generate:1", result.ledger.failed())

    def test_generator_exception_is_invalid(self):
        def boom(task, feedback):
            raise RuntimeError("生成替身内部故障（测试用）")

        result = silent(self.run_pattern, generator=boom)
        self.assertEqual(result.stop_reason, "evaluator_invalid")
        self.assertEqual(result.model_calls, 1)

    def test_invalid_max_rounds_stops_before_generate(self):
        generator = samples.RuleGenerator()
        for rounds in (0, -1, True, 1.5):
            result = self.run_pattern(generator=generator, max_rounds=rounds)
            self.assertEqual(result.stop_reason, "config_invalid", rounds)
        self.assertEqual(generator.calls, [])

    def test_self_evaluation_completes_but_draft_is_incomplete(self):
        generator = samples.RuleGenerator()
        result = self.run_pattern(generator=generator, evaluator=samples.self_approve)
        self.assertEqual(result.stop_reason, "completed")
        self.assertEqual(result.model_calls, 2)
        self.assertEqual(samples.missing_fields(result.output["data"]), ("evidence_ids",))
        self.assertEqual(generator.calls, [()])

    def test_independent_evaluator_rejects_same_draft(self):
        evaluator = samples.RuleEvaluator()
        result = self.run_pattern(evaluator=evaluator)
        self.assertEqual(evaluator.calls[0]["paper_id"], "paper-001")
        self.assertNotIn("evidence_ids", evaluator.calls[0])
        self.assertEqual(samples.missing_fields(result.output["data"]), ())

    def test_ledger_alternates_model_and_code(self):
        result = self.run_pattern()
        self.assertEqual(result.ledger.names(),
                         ("validate_rounds", "generate:1", "evaluate:1", "validate_verdict:1",
                          "generate:2", "evaluate:2", "validate_verdict:2"))
        self.assertEqual(result.model_calls, 4)
        self.assertEqual(result.code_steps, 3)


# ---------------------------------------------------------------------------
# 十一、回执契约与台账：与第 06 章同一套判据
# ---------------------------------------------------------------------------

class TestReceiptContract(unittest.TestCase):
    def test_success_with_empty_data_values_allowed(self):
        for data in (None, "", [], {}):
            receipt = patterns.ok_result(data)
            self.assertIs(patterns.check_receipt(receipt), receipt)

    def test_success_without_data_key_rejected(self):
        with self.assertRaises(patterns.WorkflowError):
            patterns.check_receipt({"ok": True})

    def test_non_bool_ok_rejected(self):
        for value in ("true", 1, None):
            with self.assertRaises(patterns.WorkflowError):
                patterns.check_receipt({"ok": value, "data": {}})

    def test_non_dict_receipt_rejected(self):
        for value in (None, [], "ok"):
            with self.assertRaises(patterns.WorkflowError):
                patterns.check_receipt(value)

    def test_failure_needs_registered_code(self):
        with self.assertRaises(patterns.WorkflowError):
            patterns.check_receipt({"ok": False, "error": {"code": "NOPE", "message": "x"}})

    def test_failure_needs_error_object(self):
        with self.assertRaises(patterns.WorkflowError):
            patterns.check_receipt({"ok": False})

    def test_failure_needs_non_empty_message(self):
        for message in ("", "   ", None, 7):
            with self.assertRaises(patterns.WorkflowError):
                patterns.check_receipt({"ok": False,
                                        "error": {"code": "NOT_FOUND", "message": message}})

    def test_unserializable_data_rejected(self):
        for data in ({1, 2}, float("nan"), float("inf")):
            with self.assertRaises(patterns.WorkflowError):
                patterns.check_receipt(patterns.ok_result(data))

    def test_error_result_rejects_unregistered_code(self):
        with self.assertRaises(patterns.WorkflowError):
            patterns.error_result("MADE_UP", "x")

    def test_registered_codes_are_the_declared_set(self):
        self.assertEqual(patterns.RESULT_ERROR_CODES, ("NOT_FOUND", "WORKER_FAILED"))
        for code in patterns.RESULT_ERROR_CODES:
            self.assertFalse(patterns.error_result(code, "说明")["ok"])

    def test_json_safe(self):
        self.assertTrue(patterns.json_safe({"a": [1, None, "中"]}))
        self.assertFalse(patterns.json_safe({"a": {1, 2}}))
        self.assertFalse(patterns.json_safe(float("nan")))


class TestLedger(unittest.TestCase):
    def test_record_rejects_unknown_kind(self):
        ledger = patterns.StepLedger()
        with self.assertRaises(patterns.WorkflowError):
            ledger.record("magic", "step")

    def test_index_is_sequential(self):
        ledger = patterns.StepLedger()
        for name in ("a", "b", "c"):
            ledger.record(patterns.KIND_CODE, name)
        self.assertEqual([s["index"] for s in ledger.as_list()], [1, 2, 3])

    def test_counts_and_failed(self):
        ledger = patterns.StepLedger()
        ledger.record(patterns.KIND_MODEL, "m1")
        ledger.record(patterns.KIND_MODEL, "m2", ok=False)
        ledger.record(patterns.KIND_CODE, "c1")
        self.assertEqual(ledger.count(), 3)
        self.assertEqual(ledger.count(patterns.KIND_MODEL), 2)
        self.assertEqual(ledger.failed(), ("m2",))
        self.assertEqual(ledger.names(patterns.KIND_CODE), ("c1",))

    def test_unregistered_stop_reason_rejected(self):
        with self.assertRaises(patterns.WorkflowError):
            patterns.PatternResult("routing", None, "because", patterns.StepLedger())

    def test_completed_only_for_two_reasons(self):
        for reason in patterns.STOP_REASONS:
            result = patterns.PatternResult("routing", None, reason, patterns.StepLedger())
            self.assertEqual(result.completed,
                             reason in ("completed", "completed_with_failures"), reason)

    def test_summary_fields(self):
        ledger = patterns.StepLedger()
        ledger.record(patterns.KIND_MODEL, "m")
        result = patterns.PatternResult("routing", None, "completed", ledger, ("说明",))
        self.assertEqual(result.summary(),
                         {"pattern": "routing", "stop_reason": "completed", "completed": True,
                          "model_calls": 1, "code_steps": 0, "notes": ["说明"]})

    def test_every_stop_reason_is_reachable(self):
        """声明的停止原因都要有真实场景，不留死常量。"""
        seen = set()

        def collect(result):
            seen.add(result.stop_reason)
            return result

        collect(patterns.route({"paper_id": "paper-003"}, samples.RuleClassifier(),
                               samples.make_handlers(), samples.ALLOWED_CATEGORIES,
                               handler_kinds=samples.HANDLER_KINDS))
        collect(patterns.parallel_section(subtasks("paper-002", "paper-007"),
                                          samples.EvidenceFetcher(), samples.merge_evidence))
        collect(patterns.route({"paper_id": "paper-006"}, samples.RuleClassifier(),
                               samples.make_handlers(), samples.ALLOWED_CATEGORIES))
        collect(patterns.route({"paper_id": "paper-001"},
                               samples.RuleClassifier(mode="bad_structure"),
                               samples.make_handlers(), samples.ALLOWED_CATEGORIES))
        collect(patterns.route({"paper_id": "paper-001"}, samples.RuleClassifier(),
                               {"复核": samples.make_handlers()["复核"]},
                               samples.ALLOWED_CATEGORIES))
        collect(patterns.parallel_section([], samples.EvidenceFetcher(), samples.merge_evidence))
        collect(patterns.parallel_vote({}, samples.ScriptedVotes(("甲",)), 1))
        collect(patterns.parallel_vote({}, samples.ScriptedVotes(("甲", "乙")), 2))
        collect(patterns.orchestrate("g", samples.RulePlanner(mode="empty"),
                                     samples.RuleWorker(), samples.RuleSynthesizer(), 3))
        collect(patterns.orchestrate("g", samples.RulePlanner(ids=("a", "b", "c", "d")),
                                     samples.RuleWorker(), samples.RuleSynthesizer(), 3))
        collect(patterns.evaluate_optimize("t", samples.RuleGenerator(),
                                           samples.RuleEvaluator(mode="empty_gaps"), 3))
        collect(patterns.evaluate_optimize("t", samples.RuleGenerator(ignore_feedback=True),
                                           samples.RuleEvaluator(mode="always_revise"), 1))
        collect(patterns.orchestrate("g", samples.RulePlanner(), samples.RuleWorker(),
                                     samples.RuleSynthesizer(), 0))
        self.assertEqual(seen, set(patterns.STOP_REASONS))


# ---------------------------------------------------------------------------
# 十二、离线构造与演示输出
# ---------------------------------------------------------------------------

class TestOfflineByConstruction(unittest.TestCase):
    def test_imports_are_stdlib_or_local(self):
        allowed = {"ast", "io", "json", "sys", "unittest", "contextlib",
                   "state_machine", "workflow_patterns", "workflow_samples"}
        for module in (fsm, patterns, samples):
            with open(module.__file__, encoding="utf-8") as handle:
                source = handle.read()
            imported = set()
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, ast.Import):
                    imported |= {alias.name.split(".")[0] for alias in node.names}
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module.split(".")[0])
            self.assertTrue(imported <= allowed, (module.__name__, imported))

    def test_no_network_or_secret_vocabulary(self):
        for module in (fsm, patterns, samples):
            with open(module.__file__, encoding="utf-8") as handle:
                source = handle.read().lower()
            for forbidden in ("urllib", "socket", "http", "environ",
                              "api_key", "subprocess", "requests"):
                self.assertNotIn(forbidden, source, (module.__name__, forbidden))

    def test_model_entries_are_injected_not_imported(self):
        """两个机制层只依赖标准库 json，不认识任何具体替身。"""
        for module in (fsm, patterns):
            with open(module.__file__, encoding="utf-8") as handle:
                tree = ast.parse(handle.read())
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported |= {alias.name for alias in node.names}
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module)
            self.assertEqual(imported, {"json"}, module.__name__)

    def test_all_demos_run_clean(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            for _, demo in samples.DEMOSTS:
                demo()
        text = out.getvalue()
        self.assertNotIn("Traceback", text)
        self.assertEqual(len(samples.DEMOSTS), 10)
        for title, _ in samples.DEMOSTS:
            self.assertIn(title[0], text)
        with open(samples.__file__, encoding="utf-8") as handle:
            self.assertIn("没有发送任何网络请求，没有调用任何模型", handle.read())

    def test_stderr_only_carries_exception_type_names(self):
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            for _, demo in samples.DEMOSTS:
                demo()
        lines = err.getvalue().splitlines()
        self.assertEqual(len(lines), 4)
        for line in lines:
            self.assertRegex(line, r"^替身内部错误类型：[A-Za-z_]+$")

    def test_demo_1_writes_once_and_ends_reviewed(self):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            samples.demo_1_pipeline()
        text = out.getvalue()
        self.assertIn("状态 = reviewed", text)
        self.assertIn("隔离复核表写入次数 = 1", text)
        self.assertIn("exit:evaluating → action:write_review → enter:reviewed", text)

    def test_demo_10_shows_separation_not_loop_shape(self):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            samples.demo_10_self_evaluation()
        text = out.getvalue()
        self.assertIn("missing_fields = ('evidence_ids',)", text)
        self.assertIn("停止原因 = completed", text)

    def test_canonical_payload_is_order_insensitive(self):
        self.assertEqual(fsm.canonical_payload({"b": 2, "a": 1}),
                         fsm.canonical_payload({"a": 1, "b": 2}))
        self.assertIn("中文", fsm.canonical_payload({"k": "中文"}))
        with self.assertRaises(ValueError):
            fsm.canonical_payload({"k": float("nan")})

    def test_transition_label_mentions_guard(self):
        row = fsm.Transition("s", "go", "t", guard=always)
        self.assertEqual(row.label(), "s --go［有守卫］--> t")
        self.assertEqual(fsm.Transition("s", "go", "t").label(), "s --go--> t")

    def test_table_text_lists_every_row(self):
        text = samples.table_text()
        self.assertEqual(len(text.splitlines()), 13)
        self.assertIn("evaluating --needs_revision［守卫］--> failed", text)

    def test_records_are_the_chapter06_corpus(self):
        self.assertEqual(sorted(samples.RECORDS), [f"paper-00{i}" for i in range(1, 7)])
        self.assertNotIn("paper-007", samples.RECORDS)
        self.assertEqual(samples.RECORDS["paper-001"]["citations"], ["paper-002", "paper-007"])
        self.assertEqual(json.loads(json.dumps(samples.RECORDS)), samples.RECORDS)


if __name__ == "__main__":
    unittest.main(verbosity=2)