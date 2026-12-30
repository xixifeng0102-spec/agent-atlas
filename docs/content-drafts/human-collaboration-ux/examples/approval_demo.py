"""在内存中演示共享审批、撤回和回执核对。"""
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from uuid import uuid4


@dataclass(frozen=True)
class ShareTarget:
    plan_id: str
    revision: int
    scope: str

    def __post_init__(self):
        if type(self.revision) is not int:
            raise ValueError("计划版本必须是整数")


@dataclass(frozen=True)
class Decision:
    decided_by: str
    approve: bool
    decided_at: datetime


@dataclass(frozen=True)
class Receipt:
    receipt_id: str
    dispatch_id: str
    target: ShareTarget
    status: str


@dataclass(frozen=True)
class Review:
    target: ShareTarget
    requested_by: str
    authorized_reviewer: str
    state: str = "awaiting_review"
    decision: Decision | None = None
    dispatch_id: str | None = None
    receipt: Receipt | None = None


def decide(review, actor, target, approve):
    # actor 由服务端提供，审批请求只携带所见计划和决定。
    if actor != review.authorized_reviewer:
        return review, "unauthorized"
    if target != review.target:
        return review, "stale"
    if type(approve) is not bool:
        return review, "invalid_decision"
    if review.decision is not None:
        if review.decision.decided_by == actor and review.decision.approve is approve:
            return review, "duplicate"
        return review, "conflicting_decision"
    if review.state != "awaiting_review":
        return review, "not_ready"
    state = "approved" if approve else "rejected"
    decision = Decision(actor, approve, datetime.now(timezone.utc))
    return replace(review, state=state, decision=decision), state


def withdraw(review, actor, target):
    if actor != review.authorized_reviewer:
        return review, "unauthorized"
    if target != review.target:
        return review, "stale"
    if review.state == "approved":
        return replace(review, state="withdrawn"), "withdrawn"
    if review.state == "withdrawn":
        return review, "withdrawn"
    if review.state == "pending_verification":
        return review, "verify_delivery"
    if review.state == "delivered":
        return review, "compensation_required"
    return review, "not_ready"


def begin_dispatch(review, current_target, current_reviewer):
    # 当前计划与审核人由执行服务重新读取，当前审核人可能已失去范围授权。
    if current_reviewer != review.authorized_reviewer:
        return review, "unauthorized"
    if current_target != review.target:
        return review, "stale"
    if (
        review.state != "approved"
        or review.decision is None
        or review.decision.approve is not True
        or review.decision.decided_by != current_reviewer
    ):
        return review, "not_ready"
    state = "pending_verification"
    return replace(review, state=state, dispatch_id=uuid4().hex), state


def record_delivery(review, receipt):
    # receipt 模拟外部共享服务返回的可信回执。
    if review.state != "pending_verification" or not review.dispatch_id:
        return review, "not_ready"
    if receipt is None:
        return review, "pending_verification"
    if (
        not isinstance(receipt, Receipt)
        or receipt.dispatch_id != review.dispatch_id
        or receipt.target != review.target
        or receipt.status != "delivered"
        or not isinstance(receipt.receipt_id, str)
        or not receipt.receipt_id.strip()
    ):
        return review, "receipt_mismatch"
    return replace(review, state="delivered", receipt=receipt), "delivered"


def main():
    target = ShareTarget("summary-1", 2, "lab/team-a")
    pending = Review(target, requested_by="bo", authorized_reviewer="alice")
    invalid, result = decide(pending, "alice", target, "false")
    print(f"字符串 false：{result}，状态 {invalid.state}")

    approved, result = decide(pending, "alice", target, True)
    print(f"审核者批准：{result}，状态 {approved.state}")
    withdrawn, result = withdraw(approved, "alice", target)
    print(f"发出前撤回的分支：{result}，状态 {withdrawn.state}")

    dispatched, _ = begin_dispatch(approved, target, "alice")
    unknown, result = record_delivery(dispatched, None)
    print(f"发出后暂无回执的分支：{result}，状态 {unknown.state}")
    _, result = withdraw(unknown, "alice", target)
    print(f"此时请求撤回：{result}")
    receipt = Receipt("share-001", dispatched.dispatch_id, target, "delivered")
    delivered, result = record_delivery(unknown, receipt)
    print(f"收到匹配的回执：{result}，状态 {delivered.state}")


if __name__ == "__main__":
    main()
