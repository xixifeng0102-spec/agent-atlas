from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import memory_demo as demo


class MemoryDemoTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "deletions.sqlite3"
        self.ledger = demo.open_deletion_ledger(self.path, initialize=True)
        self.addCleanup(self.ledger.close)
        self.store = demo.MemoryStore(self.ledger)
        self.key = demo.MemoryKey("alice", "review", "output_format")
        self.other_project = demo.MemoryKey("alice", "survey", "output_format")

    def write(self, key, value, *, source_id="message-1", now=1, confirmed=True):
        return self.store.write(
            key, value, source_id=source_id, purpose="report", now=now,
            expires_at=10, confirmed=confirmed,
        )

    def load(self, key, *, store=None, version=None, owner="alice", project="review",
             purpose="report", now=2):
        if store is None:
            store = self.store
        return store.load(
            key, owner=owner, project=project, purpose=purpose, now=now,
            indexed_version=version,
        )

    def test_unconfirmed_candidate_is_never_written(self):
        self.assertIsNone(self.write(self.key, "PDF", confirmed=False))
        self.assertIsNone(self.load(self.key))

    def test_correction_only_replaces_its_project_version(self):
        self.write(self.key, "Markdown")
        self.write(self.other_project, "PDF")
        self.write(self.key, "CSV", source_id="message-2", now=2)

        self.assertIsNone(self.load(self.key, version=1))
        self.assertEqual(self.load(self.key, version=2), "CSV")
        self.assertEqual(self.load(self.other_project, project="survey", version=1), "PDF")
        current = self.store.backup()[self.key]
        self.assertEqual((current.source_id, current.recorded_at, current.expires_at), ("message-2", 2, 10))

    def test_only_in_scope_effective_memory_can_be_read(self):
        self.write(self.key, "Markdown")
        self.assertEqual(self.load(self.key, now=9), "Markdown")
        missing = demo.MemoryKey("alice", "review", "other")
        for key, context in (
            (self.key, {"owner": "bo"}),
            (self.key, {"project": "survey"}),
            (self.key, {"purpose": "sharing"}),
            (self.key, {"now": 0}),
            (self.key, {"now": 10}),
            (missing, {}),
        ):
            with self.subTest(key=key, context=context):
                self.assertIsNone(self.load(key, **context))

    def test_deletion_has_a_separate_retryable_receipt(self):
        self.write(self.key, "Markdown")
        receipt = self.store.delete(self.key)
        self.assertEqual(receipt.status, "read_disabled")
        self.assertEqual(receipt.cleanup, "pending")
        self.assertEqual(self.store.delete(self.key), receipt)
        self.assertIsNone(self.load(self.key))
        self.assertIsNone(self.load(self.key, version=1))
        self.assertIsNone(self.write(self.key, "Markdown"))

    def test_retained_deletion_blocks_a_reader_with_an_old_primary(self):
        self.write(self.key, "Markdown")
        old_reader = demo.MemoryStore(self.ledger)
        old_reader.restore(self.store.backup())
        self.assertEqual(self.load(self.key, store=old_reader, version=1), "Markdown")

        self.store.delete(self.key)

        self.assertIsNone(self.load(self.key, store=old_reader, version=1))

    def test_restore_uses_retained_deletions_after_reopen(self):
        self.write(self.key, "Markdown")
        self.write(self.other_project, "PDF")
        old_backup = self.store.backup()
        self.store.delete(self.key)
        self.ledger.close()
        retained_ledger = demo.open_deletion_ledger(self.path)
        self.addCleanup(retained_ledger.close)
        restored = demo.MemoryStore(retained_ledger)
        restored.restore(old_backup)

        self.assertIn(self.key, old_backup)
        self.assertNotIn(self.key, restored.backup())
        self.assertIsNone(self.load(self.key, store=restored, version=1))
        self.assertIsNone(self.load(self.key, store=restored))
        self.assertEqual(self.load(self.other_project, store=restored, project="survey", version=1), "PDF")

    def test_failed_restore_keeps_reads_closed(self):
        self.write(self.key, "Markdown")
        backup = self.store.backup()
        self.ledger.close()

        with self.assertRaises(sqlite3.Error):
            self.store.restore(backup)
        self.assertIsNone(self.load(self.key, version=1))

    def test_restore_open_does_not_create_a_missing_ledger(self):
        missing = self.path.with_name("missing.sqlite3")
        with self.assertRaises(sqlite3.OperationalError):
            demo.open_deletion_ledger(missing)
        self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
