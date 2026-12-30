"""14–16 章独立复核探针：断言正文承诺的应有行为，当前教材预期部分失败。

运行：python3 -B docs/content-reviews/14-16-review-probes.py -v
不修改正式教材、不联网、不读写 .local/ 或任何用户数据；SQLite 只用临时目录。
修订者应保留这些反例；若调整公开结果结构，请在报告中说明断言的等价迁移。
"""

import dataclasses
import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

CONTENT = Path(__file__).resolve().parents[2] / "content"


def load_module(name, relpath):
    spec = importlib.util.spec_from_file_location(name, CONTENT / relpath)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checkpoint = load_module("reviewed_checkpoint", "session-state/examples/checkpoint_demo.py")
memory = load_module("reviewed_memory", "long-term-memory/examples/memory_demo.py")
approval = load_module("reviewed_approval", "human-collaboration-ux/examples/approval_demo.py")


class TestCheckpointRestore(unittest.TestCase):
    """14.3／14.4：迁移要保住已确认事实，坏快照要明确拒绝，越权要可区分。"""

    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.path = Path(self._folder.name) / "review.sqlite"
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE checkpoint (owner TEXT, session TEXT, data TEXT,"
                       " PRIMARY KEY(owner,session))")

    def seed(self, owner, session, data):
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT OR REPLACE INTO checkpoint VALUES (?,?,?)",
                       (owner, session, json.dumps(data, ensure_ascii=False)))

    def restore(self, owner, session):
        with sqlite3.connect(self.path) as db:
            return checkpoint.restore(db, owner, session)

    def raw(self, owner, session):
        with sqlite3.connect(self.path) as db:
            row = db.execute("SELECT data FROM checkpoint WHERE owner=? AND session=?",
                             (owner, session)).fetchone()
        return None if row is None else json.loads(row[0])

    # —— 当前通过：教材已经做到的部分 ——

    def test_unknown_version_is_refused(self):
        self.seed("alice", "unsupported", {"version": 9, "phase": "waiting"})
        with self.assertRaises(ValueError):
            self.restore("alice", "unsupported")

    def test_same_session_name_is_isolated_per_owner(self):
        self.seed("alice", "review", {"version": 2, "phase": "waiting"})
        self.seed("bo", "review", {"version": 2, "phase": "done"})
        self.assertEqual(self.restore("alice", "review")["phase"], "waiting")
        self.assertEqual(self.restore("bo", "review")["phase"], "done")

    def test_v1_migration_keeps_original_row_for_audit(self):
        self.seed("alice", "review", {"version": 1, "step": "waiting"})
        self.assertEqual(self.restore("alice", "review"), {"version": 2, "phase": "waiting"})
        self.assertEqual(self.raw("alice", "review"), {"version": 1, "step": "waiting"})

    def test_committed_rows_survive_reopen(self):
        self.seed("bo", "review", {"version": 2, "phase": "done"})
        self.assertEqual(self.restore("bo", "review"), {"version": 2, "phase": "done"})

    # —— 当前失败：正文承诺与示例行为不一致 ——

    def test_v1_migration_preserves_confirmed_artifacts_and_approval(self):
        """14.3 最小快照含已确认产物与对外回执；14.4 自检 2 问迁移是否改变审批状态。"""
        self.seed("alice", "review", {"version": 1, "step": "waiting_review",
                                      "artifact_ids": ["list-7"],
                                      "approval": {"revision": 2, "state": "awaiting_review"}})
        restored = self.restore("alice", "review")
        self.assertEqual(restored.get("artifact_ids"), ["list-7"])
        self.assertEqual(restored.get("approval"), {"revision": 2, "state": "awaiting_review"})

    def test_missing_version_is_explicitly_refused(self):
        """14.4 第 1 步要求检查状态字段；缺版本应是明确拒绝，而不是 KeyError。"""
        self.seed("alice", "review", {"phase": "waiting"})
        with self.assertRaises(ValueError):
            self.restore("alice", "review")

    def test_v1_missing_step_is_explicitly_refused(self):
        self.seed("alice", "review", {"version": 1})
        with self.assertRaises(ValueError):
            self.restore("alice", "review")

    def test_non_object_snapshot_is_explicitly_refused(self):
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT INTO checkpoint VALUES (?,?,?)", ("alice", "review", "[]"))
        with self.assertRaises(ValueError):
            self.restore("alice", "review")

    def test_v2_snapshot_missing_phase_is_refused(self):
        self.seed("alice", "review", {"version": 2})
        with self.assertRaises(ValueError):
            self.restore("alice", "review")

    def test_unauthorized_scope_is_distinguishable_from_missing_session(self):
        """14.2：缺少授权时返回明确的拒绝状态。不能与"会话不存在"同一个返回值。"""
        self.seed("alice", "review", {"version": 2, "phase": "done"})
        try:
            foreign = self.restore("other", "review")
        except Exception as exc:
            foreign = ("raised", type(exc).__name__)
        try:
            absent = self.restore("alice", "no-such-session")
        except Exception as exc:
            absent = ("raised", type(exc).__name__)
        self.assertNotEqual(foreign, absent)


class TestMemoryLoad(unittest.TestCase):
    """15.2／15.3／15.4：作用域、更正历史、删除后不可复活、读取结果可区分。"""

    def setUp(self):
        self.key = ("alice", "output_format")
        self.store = {self.key: memory.Memory(1, "Markdown")}

    # —— 当前通过 ——

    def test_stale_index_after_correction_is_rejected(self):
        self.store[self.key] = memory.Memory(2, "CSV")
        self.assertIsNone(memory.load(self.store, *self.key, 1))
        self.assertEqual(memory.load(self.store, *self.key, 2), "CSV")

    def test_late_index_after_deletion_is_rejected(self):
        self.store[self.key] = memory.Memory(3, None)
        self.assertIsNone(memory.load(self.store, *self.key, 1))
        self.assertIsNone(memory.load(self.store, *self.key, 2))
        self.assertIsNone(memory.load(self.store, *self.key, 3))

    def test_other_owner_cannot_read(self):
        self.assertIsNone(memory.load(self.store, "bo", "output_format", 1))

    # —— 当前失败 ——

    def test_correction_from_another_project_does_not_destroy_this_project(self):
        """15.3：若新信息来自另一项目，记录不同范围。键里没有项目维度，更正会覆盖。"""
        self.store[self.key] = memory.Memory(2, "CSV")  # 来自另一项目的更正
        self.assertEqual(memory.load(self.store, *self.key, 1), "Markdown")

    def test_deleted_memory_cannot_return_after_older_version_write(self):
        """15.4 自检 2：旧备份重新上线时已删数据不能回来。示例只比版本号，回写旧版即复活。"""
        self.store[self.key] = memory.Memory(3, None)  # 删除
        self.store[self.key] = memory.Memory(1, "Markdown")  # 从旧备份恢复主记录
        self.assertIsNone(memory.load(self.store, *self.key, 1))

    def test_missing_stale_and_deleted_are_distinguishable(self):
        """15.4：用户可见的删除回应要写清已停止使用与尚待完成的范围，三种情况不能同一返回值。"""
        self.store[self.key] = memory.Memory(3, None)
        outcomes = [
            memory.load(self.store, "alice", "no-such-key", 1),
            memory.load(self.store, *self.key, 1),
            memory.load(self.store, *self.key, 3),
        ]
        self.assertEqual(len({repr(o) for o in outcomes}), 3)

    def test_memory_record_carries_source_scope_and_expiry(self):
        """15.1：候选记忆附上来源 ID、范围、授权、时间和有效期。"""
        names = {f.name for f in dataclasses.fields(memory.Memory)}
        self.assertTrue({"source", "scope", "expires_at"} <= names,
                        f"Memory 只有 {sorted(names)}，无法表达来源／范围／有效期")


class TestApprovalDecide(unittest.TestCase):
    """16.1／16.2／16.5：决定要绑定计划与身份，非法输入与改决定不能被静默吞掉。"""

    def setUp(self):
        self.pending = approval.Review(2, "alice")

    # —— 当前通过 ——

    def test_stale_revision_is_refused(self):
        self.assertEqual(approval.decide(self.pending, "alice", 1, True),
                         (self.pending, "stale"))

    def test_unauthorized_actor_is_refused(self):
        self.assertEqual(approval.decide(self.pending, "bo", 2, True),
                         (self.pending, "unauthorized"))

    def test_unauthorized_is_checked_before_stale(self):
        self.assertEqual(approval.decide(self.pending, "bo", 1, True)[1], "unauthorized")

    def test_rejection_stops_the_action(self):
        rejected, reason = approval.decide(self.pending, "alice", 2, False)
        self.assertEqual((rejected.state, reason), ("rejected", "rejected"))
        self.assertEqual(approval.decide(rejected, "alice", 2, True),
                         (rejected, "already_decided"))

    def test_repeat_confirmation_is_idempotent(self):
        approved, _ = approval.decide(self.pending, "alice", 2, True)
        self.assertEqual(approval.decide(approved, "alice", 2, True),
                         (approved, "already_decided"))

    # —— 当前失败 ——

    def test_string_false_is_not_an_approval(self):
        """决定必须是明确的布尔意图；字符串 "false" 为真值，会被当成同意。"""
        result, reason = approval.decide(self.pending, "alice", 2, "false")
        self.assertNotEqual(result.state, "approved", f"实际返回 {reason}")

    def test_none_is_not_a_rejection(self):
        result, reason = approval.decide(self.pending, "alice", 2, None)
        self.assertNotEqual(result.state, "rejected", f"实际返回 {reason}")

    def test_changed_decision_is_not_reported_as_repeat_confirmation(self):
        """16.2 要求撤回路径；16.4 要求语言与实际状态匹配。改决定不能只回"已决定过"。"""
        approved, _ = approval.decide(self.pending, "alice", 2, True)
        result, reason = approval.decide(approved, "alice", 2, False)
        self.assertTrue(reason != "already_decided" or result.state != "approved",
                        "用户改成了拒绝，服务却回 already_decided 且状态仍是 approved")

    def test_draft_state_is_not_reported_as_already_decided(self):
        """16.1 状态表含 draft；未进入待审批的草稿不该被说成"已经决定过"。"""
        draft = approval.Review(2, "alice", "draft")
        _, reason = approval.decide(draft, "alice", 2, True)
        self.assertNotEqual(reason, "already_decided")

    def test_decision_records_actor_and_plan_identity(self):
        """16.1 要保存操作、计划版本、作用范围与用户决定；16.5 要区分提出／确认／执行。"""
        approved, _ = approval.decide(self.pending, "alice", 2, True)
        names = {f.name for f in dataclasses.fields(approved)}
        self.assertTrue({"decided_by", "plan_id"} <= names,
                        f"Review 只有 {sorted(names)}，无法记录实际决定人与计划标识")


class TestDemoVerification(unittest.TestCase):
    """三个示例的成功输出不得只依赖可被 python3 -O 移除的断言。"""

    DEMOS = (
        "session-state/examples/checkpoint_demo.py",
        "long-term-memory/examples/memory_demo.py",
        "human-collaboration-ux/examples/approval_demo.py",
    )

    def test_each_demo_has_a_check_that_survives_optimized_mode(self):
        for rel in self.DEMOS:
            with self.subTest(demo=rel):
                text = (CONTENT / rel).read_text(encoding="utf-8")
                survives = ("unittest" in text or "raise AssertionError" in text
                            or "sys.exit" in text)
                self.assertTrue(survives, f"{rel} 只用裸 assert，-O 下会无条件打印成功")


if __name__ == "__main__":
    unittest.main()