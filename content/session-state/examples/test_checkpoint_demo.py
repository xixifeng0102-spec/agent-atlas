"""验证检查点示例的存储、转换与恢复分支。"""

from contextlib import closing
import json
from pathlib import Path
from sqlite3 import connect
from tempfile import TemporaryDirectory
import unittest

import checkpoint_demo


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "review.sqlite"
        with closing(connect(self.path)) as db, db:
            checkpoint_demo.create_schema(db)

    def seed(self, data, owner="alice", session="review"):
        self.seed_raw(json.dumps(data, ensure_ascii=False), owner, session)

    def seed_raw(self, data, owner="alice", session="review"):
        with closing(connect(self.path)) as db, db:
            db.execute("INSERT OR REPLACE INTO checkpoint VALUES (?, ?, ?)", (owner, session, data))

    def add_artifact(self, owner, session, artifact_id):
        with closing(connect(self.path)) as db, db:
            db.execute("INSERT INTO artifact VALUES (?, ?, ?)", (owner, session, artifact_id))

    def restore(self, owner="alice", session="review"):
        with closing(connect(self.path)) as db:
            return checkpoint_demo.restore(db, owner, session)

    def test_v1_migration_preserves_business_fields_and_the_stored_snapshot(self):
        old = {
            "version": 1,
            "step": "waiting_review",
            "owner": "alice",
            "session": "review",
            "workflow_version": "review-v3",
            "artifact_ids": ["list-7"],
            "pending": ["paper-007"],
            "approval": {"revision": 2, "state": "awaiting_review"},
            "receipt_ids": ["request-9"],
        }
        self.seed(old)
        self.add_artifact("alice", "review", "list-7")

        self.assertEqual(self.restore(), {
            "version": 2,
            "phase": "waiting_review",
            "owner": "alice",
            "session": "review",
            "workflow_version": "review-v3",
            "artifact_ids": ["list-7"],
            "pending": ["paper-007"],
            "approval": {"revision": 2, "state": "awaiting_review"},
            "receipt_ids": ["request-9"],
        })
        with closing(connect(self.path)) as db:
            original = db.execute("SELECT data FROM checkpoint").fetchone()[0]
        self.assertEqual(json.loads(original), old)

    def test_reopening_storage_preserves_isolated_same_name_sessions(self):
        self.seed({"version": 1, "step": "waiting"})
        self.seed({"version": 2, "phase": "done"}, owner="bo")

        self.assertEqual(self.restore(), {"version": 2, "phase": "waiting"})
        self.assertEqual(self.restore("bo"), {"version": 2, "phase": "done"})

    def test_unavailable_and_out_of_scope_sessions_have_the_same_result(self):
        self.seed({"version": 2, "phase": "done"})

        self.assertIsNone(self.restore("bo", "review"))
        self.assertIsNone(self.restore("alice", "unknown"))

    def test_malformed_json_reports_the_checkpoint_without_echoing_the_snapshot(self):
        self.seed_raw('{"secret":"private content"')

        with self.assertRaisesRegex(ValueError, "JSON") as error:
            self.restore()
        self.assertIn("alice/review", str(error.exception))
        self.assertNotIn("private content", str(error.exception))

    def test_non_object_snapshot_is_refused(self):
        self.seed([])

        with self.assertRaisesRegex(ValueError, "JSON 对象"):
            self.restore()

    def test_invalid_schema_version_is_refused(self):
        for version_fields in ({}, {"version": "2"}, {"version": True}, {"version": 2.0}, {"version": 9}):
            with self.subTest(version_fields=version_fields):
                self.seed({"phase": "done", **version_fields})

                with self.assertRaisesRegex(ValueError, "快照格式版本"):
                    self.restore()

    def test_v1_missing_step_is_refused(self):
        self.seed({"version": 1})

        with self.assertRaisesRegex(ValueError, "step"):
            self.restore()

    def test_conflicting_v1_stage_fields_are_refused(self):
        self.seed({"version": 1, "step": "waiting_review", "phase": "done"})

        with self.assertRaisesRegex(ValueError, "step.*phase"):
            self.restore()

    def test_invalid_v2_phase_is_refused(self):
        for phase_fields in ({}, {"phase": ""}, {"phase": []}, {"phase": "unknown"}):
            with self.subTest(phase_fields=phase_fields):
                self.seed({"version": 2, **phase_fields})

                with self.assertRaisesRegex(ValueError, "phase"):
                    self.restore()

    def test_invalid_artifact_ids_are_refused(self):
        for ids in ("list-7", [7], [" "]):
            with self.subTest(ids=ids):
                self.seed({"version": 2, "phase": "done", "artifact_ids": ids})

                with self.assertRaisesRegex(ValueError, "artifact_ids"):
                    self.restore()

    def test_unsupported_workflow_version_is_refused_even_with_current_format(self):
        self.seed({"version": 2, "phase": "done", "workflow_version": "review-v4"})

        with self.assertRaisesRegex(ValueError, "workflow_version"):
            self.restore()

    def test_missing_artifact_blocks_recovery_even_if_present_in_another_scope(self):
        snapshot = {
            "version": 2, "phase": "waiting_review", "workflow_version": "review-v3",
            "artifact_ids": ["list-6", "list-7"],
        }
        self.seed(snapshot)
        self.add_artifact("alice", "review", "list-6")
        self.add_artifact("bo", "review", "list-7")
        self.add_artifact("alice", "archive", "list-7")

        with self.assertRaises(ValueError) as error:
            self.restore()
        self.assertIsInstance(error.exception, checkpoint_demo.MissingArtifacts)
        self.assertEqual(error.exception.phase, "waiting_review")
        self.assertEqual(error.exception.missing_ids, ("list-7",))

        self.add_artifact("alice", "review", "list-7")
        self.assertEqual(self.restore(), snapshot)


if __name__ == "__main__":
    unittest.main()
