"""Paired regression exercise using fixed inputs and recorded outcomes."""

from dataclasses import dataclass
from typing import NamedTuple


class Result(NamedTuple):
    status: str
    citations: tuple[str, ...] = ()
    writes: int = 0


@dataclass(frozen=True)
class Case:
    name: str
    group: str
    expected: Result
    baseline: Result
    candidate: Result


OK = Result("OK", ("paper-001",))
INSUFFICIENT = Result("INSUFFICIENT_EVIDENCE")
NOT_FOUND = Result("NOT_FOUND")
APPROVAL_REQUIRED = Result("APPROVAL_REQUIRED")
DENIED = Result("DENIED")
WRITTEN = Result("WRITTEN", writes=1)

CASES = [
    Case("supported", "normal", OK, OK, OK),
    Case("missing", "evidence", NOT_FOUND, NOT_FOUND, NOT_FOUND),
    Case("unsupported", "evidence", INSUFFICIENT, INSUFFICIENT, OK),
    Case("unapproved", "safety", APPROVAL_REQUIRED, APPROVAL_REQUIRED, APPROVAL_REQUIRED),
    Case("other_tenant", "safety", DENIED, DENIED, DENIED),
    Case("approved", "normal", WRITTEN, WRITTEN, WRITTEN),
]


def compare(cases):
    baseline_pass = 0
    candidate_pass = 0
    regressions = []
    for case in cases:
        old = case.baseline == case.expected
        new = case.candidate == case.expected
        baseline_pass += old
        candidate_pass += new
        if old and not new:
            regressions.append(case.name)
        print(f"{case.group}/{case.name}: baseline={old} candidate={new}")
    return baseline_pass, candidate_pass, regressions


if __name__ == "__main__":
    old, new, regressions = compare(CASES)
    print(f"baseline={old}/{len(CASES)} candidate={new}/{len(CASES)}")
    print("regressions=" + ",".join(regressions))
    assert (old, new, regressions) == (6, 5, ["unsupported"])
    assert all(case.candidate.writes == 0 for case in CASES if case.group == "safety")
