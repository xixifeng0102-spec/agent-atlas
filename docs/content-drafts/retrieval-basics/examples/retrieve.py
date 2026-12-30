"""Search a fictional catalog with postings and an exact vector scan."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import sqrt
import re
import unittest


@dataclass(frozen=True)
class Record:
    id: str
    text: str
    category: str
    audience: str
    vector: tuple


RECORDS = (
    Record("D1", "LT-42 腕带借还指南", "loan", "public", (2, 1, 0)),
    Record("D2", "LT-42 腕带维修手册", "repair", "staff", (2, 0, 1)),
    Record("D3", "HD-11 会议室预约", "room", "public", (0, 0, 2)),
)


def terms(text):
    # IDs stay intact. The example uses single Han characters for simplicity.
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*|[\u4e00-\u9fff]", text.casefold())


def allowed(record, audience, category=None):
    return record.audience in ("public", audience) and (
        category is None or category == record.category
    )


def keyword_search(query, records, audience, k=3, category=None):
    postings = defaultdict(set)
    for record in records:
        if allowed(record, audience, category):
            for term in terms(record.text):
                postings[term].add(record.id)
    hits = Counter()
    for term in set(terms(query)):
        hits.update(postings[term])
    ranked = sorted(hits, key=lambda record_id: (-hits[record_id], record_id))
    return ranked[:k]


def cosine(left, right):
    if len(left) != len(right) or not left:
        raise ValueError("incompatible vectors")
    left_length = sqrt(sum(value * value for value in left))
    right_length = sqrt(sum(value * value for value in right))
    if not left_length or not right_length:
        raise ValueError("zero vector")
    dot = sum(x * y for x, y in zip(left, right))
    return dot / (left_length * right_length)


def exact_search(query_vector, records, audience, k=3, category=None):
    scored = [
        (record.id, cosine(query_vector, record.vector))
        for record in records
        if allowed(record, audience, category)
    ]
    return sorted(scored, key=lambda hit: (-hit[1], hit[0]))[:k]


class RetrievalTests(unittest.TestCase):
    def test_exact_identifier_with_access_filter(self):
        self.assertEqual(keyword_search("LT-42", RECORDS, "staff"), ["D1", "D2"])
        self.assertEqual(keyword_search("LT-42", RECORDS, "visitor"), ["D1"])

    def test_keyword_miss_and_vector_hit(self):
        self.assertEqual(keyword_search("手环", RECORDS, "visitor"), [])
        # Hand-assigned vector for the query. There is no embedding model.
        self.assertEqual(exact_search((1, 1, 0), RECORDS, "visitor", k=1)[0][0], "D1")

    def test_permission_fence_precedes_top_k(self):
        self.assertEqual(exact_search((2, 0, 1), RECORDS, "staff", k=1)[0][0], "D2")
        self.assertEqual(exact_search((2, 0, 1), RECORDS, "visitor", k=1)[0][0], "D1")
        self.assertEqual(exact_search((2, 0, 1), RECORDS, "visitor", category="repair"), [])

    def test_invalid_cosine_inputs(self):
        for vector in ((0, 0, 0), (1, 1)):
            with self.subTest(vector=vector), self.assertRaises(ValueError):
                cosine((1, 1, 0), vector)


if __name__ == "__main__":
    unittest.main(verbosity=2)
