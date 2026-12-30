"""Demonstrate rank fusion and bounded read-only follow-up searches."""

from collections import defaultdict
from dataclasses import dataclass
import unittest


def reciprocal_rank_fusion(rankings, constant=60):
    scores = defaultdict(float)
    for ranking in rankings:
        for position, record_id in enumerate(dict.fromkeys(ranking), start=1):
            scores[record_id] += 1 / (constant + position)
    return sorted(scores, key=lambda record_id: (-scores[record_id], record_id))


@dataclass(frozen=True)
class Hit:
    id: str
    fact: str
    scope: str
    current: bool = True


QUERIES = {
    "loan": "LT-42 访客 腕带 借期",
    "saturday": "LT-42 访客 腕带 周六 归还 前台 开放",
}
REQUIRED = ("loan", "saturday")
GUIDE = Hit("guide@2:4", "loan", "visitor")
HOURS = Hit("schedule@3:6", "saturday", "visitor")
OLD_HOURS = Hit("schedule@2:6", "saturday", "visitor", current=False)


def collect_evidence(search, required, budget=2):
    """Use an already authorized search function and a fixed visitor scope."""
    covered = {}
    if not required:
        return "ready_for_evidence_check", covered
    attempted = set()
    for _ in range(budget):
        missing = next(fact for fact in required if fact not in covered)
        query = QUERIES[missing]
        if query in attempted:
            return "no_new_evidence", covered
        attempted.add(query)
        for hit in search(query):
            if hit.current and hit.scope == "visitor" and hit.fact in required:
                covered.setdefault(hit.fact, hit.id)
        if all(fact in covered for fact in required):
            return "ready_for_evidence_check", covered
    return "budget_exhausted", covered


class StrategyTests(unittest.TestCase):
    def test_rank_fusion_combines_distinct_candidates(self):
        ranked = reciprocal_rank_fusion([["A", "C"], ["B", "C"]])
        self.assertEqual(ranked, ["C", "A", "B"])

    def test_searches_again_when_saturday_fact_missing(self):
        calls = []

        def search(query):
            calls.append(query)
            if query == QUERIES["loan"]:
                return [GUIDE, OLD_HOURS]
            return [HOURS]

        state, covered = collect_evidence(search, REQUIRED)
        self.assertEqual(state, "ready_for_evidence_check")
        self.assertEqual(covered, {"loan": GUIDE.id, "saturday": HOURS.id})
        self.assertEqual(calls, [QUERIES["loan"], QUERIES["saturday"]])

    def test_no_extra_call_when_first_result_covers_both(self):
        calls = []

        def search(query):
            calls.append(query)
            return [GUIDE, HOURS]

        self.assertEqual(collect_evidence(search, REQUIRED)[0], "ready_for_evidence_check")
        self.assertEqual(calls, [QUERIES["loan"]])

    def test_old_schedule_does_not_fill_missing_fact(self):
        state, covered = collect_evidence(lambda _: [GUIDE, OLD_HOURS], REQUIRED)
        self.assertEqual((state, covered), ("budget_exhausted", {"loan": GUIDE.id}))

    def test_unchanged_query_stops_without_retry(self):
        calls = []

        def search(query):
            calls.append(query)
            return []

        self.assertEqual(collect_evidence(search, REQUIRED)[0], "no_new_evidence")
        self.assertEqual(calls, [QUERIES["loan"]])


if __name__ == "__main__":
    unittest.main(verbosity=2)
