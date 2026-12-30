"""Ground a narrow policy answer in fictional, vendor-independent evidence."""

from dataclasses import dataclass
import unittest


@dataclass(frozen=True)
class Evidence:
    id: str
    scope: str
    days: int
    location: str
    audience: str = "public"
    current: bool = True
    approved: bool = True


@dataclass(frozen=True)
class Claim:
    days: int
    source_id: str


VISITOR = Evidence("guide@2:4", "visitor", 7, "公开指南 v2 §4")
STAFF = Evidence("guide@2:5", "staff", 14, "公开指南 v2 §5")
ARCHIVE = Evidence("guide@1:4", "visitor", 5, "公开指南 v1 §4", current=False)
DRAFT = Evidence("draft@3:1", "visitor", 30, "未审核便签", approved=False)
CORPUS = (VISITOR, STAFF, ARCHIVE, DRAFT)


def select_evidence(candidates, scope, audience, limit):
    eligible = [
        item for item in candidates
        if item.approved and item.current
        and item.audience in ("public", audience)
        and item.scope == scope
    ]
    if len({item.days for item in eligible}) > 1:
        return "conflict", ()
    if not eligible:
        return "insufficient_evidence", ()
    return "ready", tuple(eligible[:limit])


def scripted_generator(evidence):
    excerpt = evidence[0]
    return Claim(excerpt.days, excerpt.id)


def answer(candidates, scope, audience, generate=scripted_generator):
    status, evidence = select_evidence(candidates, scope, audience, limit=2)
    if status != "ready":
        return status, None
    claim = generate(evidence)
    sources = {item.id: item for item in evidence}
    if not isinstance(claim, Claim) or not isinstance(claim.source_id, str):
        return "invalid_claim", None
    cited = sources.get(claim.source_id)
    if cited is None or type(claim.days) is not int or cited.days != claim.days:
        return "invalid_claim", None
    return "supported", f"{claim.days} 天 [{cited.location}]"


class RAGTests(unittest.TestCase):
    def test_current_rule_and_versioned_citation(self):
        self.assertEqual(
            answer(CORPUS, "visitor", "visitor"),
            ("supported", "7 天 [公开指南 v2 §4]"),
        )

    def test_unapproved_and_stale_excerpts_are_insufficient(self):
        self.assertEqual(
            answer((DRAFT, ARCHIVE, STAFF), "visitor", "visitor"),
            ("insufficient_evidence", None),
        )

    def test_same_scope_disagreement_stops_generation(self):
        conflicting = Evidence("notice@1:1", "visitor", 10, "公告 v1 §1")
        self.assertEqual(
            answer(CORPUS + (conflicting,), "visitor", "visitor"),
            ("conflict", None),
        )

    def test_invalid_id_and_wrong_claim_with_valid_id(self):
        for claim in (Claim(7, "unknown"), Claim(14, VISITOR.id), Claim(7, [])):
            with self.subTest(claim=claim):
                self.assertEqual(
                    answer(CORPUS, "visitor", "visitor", lambda evidence: claim),
                    ("invalid_claim", None),
                )

    def test_correct_material_is_not_equivalent_to_actual_retrieval(self):
        self.assertEqual(
            answer((STAFF,), "visitor", "visitor"),
            ("insufficient_evidence", None),
        )
        self.assertEqual(answer((VISITOR,), "visitor", "visitor")[0], "supported")

    def test_private_source_stays_out_of_context(self):
        private = Evidence("private@1:1", "visitor", 30, "馆员备忘 v1", audience="staff")
        self.assertEqual(
            answer((private,), "visitor", "visitor"),
            ("insufficient_evidence", None),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
