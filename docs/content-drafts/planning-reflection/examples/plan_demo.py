"""离线演示。资料、运行结果和来源均为虚构。"""
from graphlib import CycleError, TopologicalSorter

PLAN = {
    "collect-a": (),
    "collect-b": (),
    "compare": ("collect-a", "collect-b"),
}
RECEIPTS = {
    "A-main": ("unavailable", None),
    "A-mirror": ("found", "v1"),
    "B-main": ("not_public", None),
}


def validate_plan(plan):
    missing = {dep for deps in plan.values() for dep in deps} - plan.keys()
    if missing:
        raise ValueError(f"缺少依赖：{sorted(missing)}")
    return tuple(TopologicalSorter(plan).static_order())


def collect(primary, mirror=None, expected_version="v1"):
    attempts = [(primary, *RECEIPTS[primary])]
    if attempts[-1][1] == "unavailable" and mirror:
        attempts.append((mirror, *RECEIPTS[mirror]))
    _, result, version = attempts[-1]
    status = "verified" if result == "found" and version == expected_version else "blocked"
    return status, attempts


if __name__ == "__main__":
    print("依赖顺序", validate_plan(PLAN))
    try:
        validate_plan({"a": ("b",), "b": ("a",)})
    except CycleError:
        print("拒绝循环依赖")
    mismatch = collect("A-main", "A-mirror", expected_version="v2")
    assert mismatch[0] == "blocked" and len(mismatch[1]) == 2
    print("A 要求 v2 时", mismatch)

    a = collect("A-main", "A-mirror")
    b = collect("B-main")
    assert a[0] == "verified" and len(a[1]) == 2
    assert b[0] == "blocked" and len(b[1]) == 1
    print("A", a)
    print("B", b)
    print("全量复现资料是否齐备", all(state == "verified" for state, _ in (a, b)))
