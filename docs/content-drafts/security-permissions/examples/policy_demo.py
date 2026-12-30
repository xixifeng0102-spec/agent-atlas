"""Local policy exercise using fictional identities and records."""

from dataclasses import dataclass, replace
import re


@dataclass(frozen=True)
class Principal:
    tenant: str
    roles: frozenset[str]


@dataclass(frozen=True)
class Action:
    tenant: str
    tool: str
    record_id: str
    operation_id: str


@dataclass(frozen=True)
class Approval:
    approver: Principal
    action: Action
    expires_at: int


def authorize(principal, action, records, approval, consumed, now):
    allowed_roles = {"read_status": "reader", "record_review": "reviewer"}
    role = allowed_roles.get(action.tool)
    if action.tenant != principal.tenant or role is None or role not in principal.roles:
        return "DENIED"
    if not re.fullmatch(r"paper-[0-9]{3}", action.record_id):
        return "INVALID_ID"
    if (principal.tenant, action.record_id) not in records:
        return "NOT_FOUND"
    if action.tool == "read_status":
        return "ALLOW"
    previous = consumed.get((action.tenant, action.operation_id))
    if previous is not None:
        return "ALREADY_DONE" if previous == action else "CONFLICT"
    if (
        approval is None
        or approval.action != action
        or approval.approver.tenant != principal.tenant
        or "approver" not in approval.approver.roles
        or now >= approval.expires_at
    ):
        return "APPROVAL_REQUIRED"
    return "ALLOW"


if __name__ == "__main__":
    reader = Principal("north", frozenset({"reader", "reviewer"}))
    approver = Principal("north", frozenset({"approver"}))
    records = {("north", "paper-001"), ("north", "paper-002"), ("south", "paper-001")}
    action = Action("north", "record_review", "paper-001", "op-1")
    approval = Approval(approver, action, expires_at=60)
    consumed = {}

    cases = [
        ("read", replace(action, tool="read_status"), None, 20, "ALLOW"),
        ("tenant", replace(action, tenant="south"), None, 20, "DENIED"),
        ("invalid_id", replace(action, record_id="oops"), None, 20, "INVALID_ID"),
        ("missing", replace(action, record_id="paper-007"), None, 20, "NOT_FOUND"),
        ("no_approval", action, None, 20, "APPROVAL_REQUIRED"),
        ("changed_target", replace(action, record_id="paper-002"), approval, 20, "APPROVAL_REQUIRED"),
        ("expired", action, approval, 60, "APPROVAL_REQUIRED"),
        ("approved", action, approval, 20, "ALLOW"),
        ("repeat", action, approval, 20, "ALREADY_DONE"),
    ]
    for label, proposed, grant, now, expected in cases:
        result = authorize(reader, proposed, records, grant, consumed, now)
        assert result == expected, (label, result, expected)
        if result == "ALLOW" and proposed.tool == "record_review":
            consumed[(proposed.tenant, proposed.operation_id)] = proposed
        print(f"{label}: {result}")
    assert consumed == {("north", "op-1"): action}

    changed_target = replace(action, record_id="paper-002")
    assert authorize(reader, changed_target, records, approval, consumed, 20) == "CONFLICT"
    south_reader = Principal("south", frozenset({"reviewer"}))
    south_approver = Principal("south", frozenset({"approver"}))
    south_action = replace(action, tenant="south")
    south_approval = Approval(south_approver, south_action, expires_at=60)
    assert authorize(south_reader, south_action, records, south_approval, consumed, 20) == "ALLOW"
    print("同馆同号改目标触发冲突，另一馆同号仍独立判定")
