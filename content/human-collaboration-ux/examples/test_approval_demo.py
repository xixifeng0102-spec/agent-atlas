import unittest
from dataclasses import replace

import approval_demo as demo


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.target = demo.ShareTarget("summary-1", 2, "lab/team-a")
        self.pending = demo.Review(self.target, "bo", "alice")

    def approve(self):
        return demo.decide(self.pending, "alice", self.target, True)[0]

    def dispatch(self, review):
        return demo.begin_dispatch(review, self.target, "alice")

    def test_decide_rejects_every_non_boolean(self):
        for value in ("false", "no", 0, 1, None, []):
            with self.subTest(value=value):
                self.assertEqual(
                    demo.decide(self.pending, "alice", self.target, value),
                    (self.pending, "invalid_decision"),
                )

    def test_decision_must_match_plan_revision_and_scope(self):
        for target in (
            replace(self.target, plan_id="summary-2"),
            replace(self.target, revision=1),
            replace(self.target, scope="lab/team-b"),
        ):
            with self.subTest(target=target):
                self.assertEqual(
                    demo.decide(self.pending, "alice", target, True),
                    (self.pending, "stale"),
                )

    def test_check_identity_before_returning_plan_details(self):
        old_target = replace(self.target, revision=1)
        self.assertEqual(
            demo.decide(self.pending, "bo", old_target, True),
            (self.pending, "unauthorized"),
        )

    def test_draft_is_not_ready_for_approval(self):
        draft = replace(self.pending, state="draft")
        self.assertEqual(
            demo.decide(draft, "alice", self.target, True),
            (draft, "not_ready"),
        )

    def test_approval_keeps_a_decision_audit_record(self):
        approved, result = demo.decide(self.pending, "alice", self.target, True)
        self.assertEqual((approved.state, result), ("approved", "approved"))
        self.assertEqual(approved.target, self.target)
        self.assertEqual(approved.requested_by, "bo")
        self.assertEqual(approved.authorized_reviewer, "alice")
        self.assertEqual(approved.decision.decided_by, "alice")
        self.assertIs(approved.decision.approve, True)
        self.assertIsNotNone(approved.decision.decided_at)
        self.assertIsNone(approved.receipt)

    def test_rejection_stops_dispatch(self):
        rejected, result = demo.decide(self.pending, "alice", self.target, False)
        self.assertEqual((rejected.state, result), ("rejected", "rejected"))
        self.assertEqual(self.dispatch(rejected), (rejected, "not_ready"))

    def test_exact_repeat_keeps_decision_and_conflict_requires_action(self):
        for decision in (True, False):
            with self.subTest(decision=decision):
                decided, _ = demo.decide(self.pending, "alice", self.target, decision)
                self.assertEqual(
                    demo.decide(decided, "alice", self.target, decision),
                    (decided, "duplicate"),
                )
                self.assertEqual(
                    demo.decide(decided, "alice", self.target, not decision),
                    (decided, "conflicting_decision"),
                )

    def test_withdrawal_before_dispatch_blocks_sending(self):
        approved = self.approve()
        self.assertEqual(
            demo.withdraw(approved, "bo", self.target), (approved, "unauthorized")
        )
        withdrawn, result = demo.withdraw(approved, "alice", self.target)
        self.assertEqual((withdrawn.state, result), ("withdrawn", "withdrawn"))
        self.assertEqual(withdrawn.decision, approved.decision)
        self.assertIsNone(withdrawn.dispatch_id)
        self.assertEqual(self.dispatch(withdrawn), (withdrawn, "not_ready"))

    def test_dispatch_rechecks_target_and_current_authorization(self):
        approved = self.approve()
        self.assertEqual(
            demo.begin_dispatch(approved, self.target, None),
            (approved, "unauthorized"),
        )
        newer_target = replace(self.target, revision=3)
        self.assertEqual(
            demo.begin_dispatch(approved, newer_target, "alice"),
            (approved, "stale"),
        )

    def test_dispatch_requires_a_recorded_approval(self):
        unapproved = replace(self.pending, state="approved")
        self.assertEqual(self.dispatch(unapproved), (unapproved, "not_ready"))

    def test_dispatch_without_a_receipt_stays_pending(self):
        dispatched, result = self.dispatch(self.approve())
        self.assertEqual(
            (dispatched.state, result), ("pending_verification", "pending_verification")
        )
        self.assertTrue(dispatched.dispatch_id)
        self.assertEqual(self.dispatch(dispatched), (dispatched, "not_ready"))
        self.assertEqual(
            demo.record_delivery(dispatched, None),
            (dispatched, "pending_verification"),
        )
        self.assertEqual(
            demo.withdraw(dispatched, "alice", self.target),
            (dispatched, "verify_delivery"),
        )

    def test_delivery_requires_matching_success_evidence_for_a_started_dispatch(self):
        approved = self.approve()
        dispatched, _ = self.dispatch(approved)
        receipt = demo.Receipt("receipt-1", dispatched.dispatch_id, self.target, "delivered")
        self.assertEqual(demo.record_delivery(approved, receipt), (approved, "not_ready"))
        for invalid in (
            "delivered",
            replace(receipt, dispatch_id="different-dispatch"),
            replace(receipt, target=replace(self.target, plan_id="summary-2")),
            replace(receipt, target=replace(self.target, revision=1)),
            replace(receipt, target=replace(self.target, scope="lab/team-b")),
            replace(receipt, status="queued"),
            replace(receipt, receipt_id=None),
            replace(receipt, receipt_id=123),
            replace(receipt, receipt_id=""),
            replace(receipt, receipt_id="   "),
        ):
            with self.subTest(receipt=invalid):
                self.assertEqual(
                    demo.record_delivery(dispatched, invalid),
                    (dispatched, "receipt_mismatch"),
                )
        delivered, result = demo.record_delivery(dispatched, receipt)
        self.assertEqual((delivered.state, result), ("delivered", "delivered"))
        self.assertEqual(delivered.receipt, receipt)
        self.assertEqual(
            demo.withdraw(delivered, "alice", self.target),
            (delivered, "compensation_required"),
        )


if __name__ == "__main__":
    unittest.main()
