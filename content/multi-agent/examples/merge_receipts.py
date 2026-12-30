"""Exercise multi-agent coordination rules with deterministic teaching receipts."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class Receipt:
    run_id: str
    task_id: str
    revision: int
    outcome: Literal["ok", "timeout"]
    evidence_ref: str | None = None


@dataclass
class Review:
    run_id: str
    revision: int
    receipts: dict[str, Receipt] = field(default_factory=dict)

    def accept(self, receipt: Receipt) -> str:
        if receipt.run_id != self.run_id or receipt.revision != self.revision:
            return "wrong_run_or_revision"
        if receipt.task_id not in {"catalog", "policy"}:
            return "unknown_task"
        if receipt.outcome not in {"ok", "timeout"}:
            return "invalid_receipt"
        if (receipt.outcome == "ok") != bool(receipt.evidence_ref):
            return "invalid_receipt"

        existing = self.receipts.get(receipt.task_id)
        if existing == receipt:
            return "duplicate"
        if existing is not None:
            return "conflicting_receipt"
        self.receipts[receipt.task_id] = receipt
        return "accepted"

    def summarize(self) -> tuple[str, tuple[str, ...]]:
        gaps = tuple(
            task_id
            for task_id in ("catalog", "policy")
            if task_id not in self.receipts or self.receipts[task_id].outcome != "ok"
        )
        if "catalog" in gaps:
            return "blocked", gaps
        if gaps:
            return "partial", gaps
        return "ready_for_review", gaps


if __name__ == "__main__":
    review = Review(run_id="review-21", revision=4)
    catalog = Receipt("review-21", "catalog", 4, "ok", "catalog/paper-001")
    stale_policy = Receipt("review-21", "policy", 3, "ok", "rules/v3")
    policy_timeout = Receipt("review-21", "policy", 4, "timeout")
    policy = Receipt("review-21", "policy", 4, "ok", "rules/v4")
    unrelated = Receipt("other-review", "policy", 4, "ok", "rules/v4")
    malformed = Receipt("review-21", "policy", 4, "ok")

    assert review.summarize() == ("blocked", ("catalog", "policy"))
    assert review.accept(stale_policy) == "wrong_run_or_revision"
    assert review.accept(unrelated) == "wrong_run_or_revision"
    assert review.accept(malformed) == "invalid_receipt"

    assert review.accept(catalog) == "accepted"
    assert review.accept(catalog) == "duplicate"
    assert review.accept(policy_timeout) == "accepted"
    assert review.accept(policy) == "conflicting_receipt"
    assert review.summarize() == ("partial", ("policy",))
    print("政策分支超时", review.summarize())

    full = Review(run_id="review-21", revision=4)
    assert full.accept(policy) == "accepted"
    assert full.summarize() == ("blocked", ("catalog",))
    print("只有政策证据", full.summarize())
    assert full.accept(catalog) == "accepted"
    assert full.summarize() == ("ready_for_review", ())
    print("两份证据齐全", full.summarize())
