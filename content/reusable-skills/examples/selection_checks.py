"""Compare two selection policies with small synthetic labeled tasks."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    name: str
    intent: str
    terms: frozenset[str]


@dataclass(frozen=True)
class Task:
    terms: frozenset[str]
    intent: str | None
    expected: str | None


SKILLS = [
    Skill("catalog-summary", "summarize", frozenset({"档案", "目录"})),
    Skill("catalog-review", "review", frozenset({"档案", "目录", "复核"})),
    Skill("catalog-locate", "locate", frozenset({"编号", "查询"})),
]

TASKS = [
    Task(frozenset({"目录"}), "review", "catalog-review"),
    Task(frozenset({"目录"}), "summarize", "catalog-summary"),
    Task(frozenset({"编号", "查询"}), "locate", "catalog-locate"),
    Task(frozenset({"目录"}), "translation", None),
    Task(frozenset({"复核"}), None, "catalog-review"),
]


def choose(task: Task, restrict_intent: bool) -> str | None:
    candidates = [
        skill
        for skill in SKILLS
        if not restrict_intent or skill.intent == task.intent
    ]
    best = max(candidates, key=lambda skill: len(skill.terms & task.terms), default=None)
    if best is None or not (best.terms & task.terms):
        return None
    return best.name


if __name__ == "__main__":
    baseline = [choose(task, restrict_intent=False) for task in TASKS]
    filtered = [choose(task, restrict_intent=True) for task in TASKS]
    expected = [task.expected for task in TASKS]
    assert baseline == [
        "catalog-summary", "catalog-summary", "catalog-locate", "catalog-summary", "catalog-review"
    ]
    assert filtered == ["catalog-review", "catalog-summary", "catalog-locate", None, None]
    for task, before, after in zip(TASKS, baseline, filtered):
        print(task.intent, "预期", task.expected, "全库", before, "过滤", after)
    print("全库命中", sum(a == b for a, b in zip(baseline, expected)), "/", len(TASKS))
    print("过滤命中", sum(a == b for a, b in zip(filtered, expected)), "/", len(TASKS))
