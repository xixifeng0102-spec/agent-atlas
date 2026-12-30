"""Local CSV intake with versioned, access-controlled source references."""

from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
import csv
import unittest


@dataclass(frozen=True)
class Source:
    document_id: str
    version: int
    origin: str
    audience: str

    @property
    def key(self):
        return (self.document_id, self.version)


@dataclass(frozen=True)
class Passage:
    source: Source
    record_id: str
    digest: str


def parse_rows(text):
    """Keep the record ID even when a quoted note spans physical lines."""
    reader = csv.DictReader(StringIO(text, newline=""), strict=True)
    if reader.fieldnames != ["record_id", "rule", "note"]:
        raise ValueError("bad header")
    seen = set()
    for row in reader:
        record_id = (row.get("record_id") or "").strip()
        rule = (row.get("rule") or "").strip()
        note = row.get("note")
        if None in row or not record_id or record_id in seen or not rule or note is None:
            raise ValueError("bad record")
        seen.add(record_id)
        yield record_id, rule + ("\n" + note.strip() if note.strip() else "")


class Catalog:
    def __init__(self):
        self.blobs = {}
        self.versions = {}
        self.active = {}

    def publish(self, source, csv_text):
        # Stage and validate the whole version before changing the active one.
        rows = list(parse_rows(csv_text))
        if not rows or source.key in self.versions:
            raise ValueError("empty or duplicate version")
        if source.version <= self.active.get(source.document_id, 0):
            raise ValueError("outdated version")
        blobs = {}
        passages = []
        for record_id, text in rows:
            digest = sha256(text.encode("utf-8")).hexdigest()
            blobs[digest] = text
            passages.append(Passage(source, record_id, digest))
        self.blobs.update(blobs)
        self.versions[source.key] = passages
        self.active[source.document_id] = source.version

    def visible(self, audience):
        for source_key in self.active.items():
            for passage in self.versions[source_key]:
                if passage.source.audience in ("public", audience):
                    yield passage, self.blobs[passage.digest]


HEADER = "record_id,rule,note\n"
V1 = HEADER + 'loan,腕带可借 7 天,"含节假日, 从领取日计"\n'
V2 = HEADER + "loan,腕带可借 14 天,适用普通馆员\n"


class IntakeTests(unittest.TestCase):
    def test_version_switch_preserves_original_coordinate(self):
        catalog = Catalog()
        original = Source("loans", 1, "借还规则.csv", "public")
        catalog.publish(original, V1)
        catalog.publish(Source("loans", 2, "借还规则.csv", "public"), V2)
        [(passage, text)] = catalog.visible("visitor")
        self.assertIn("14 天", text)
        self.assertEqual((passage.source.version, passage.record_id), (2, "loan"))
        self.assertEqual(catalog.versions[original.key][0].record_id, "loan")

    def test_shared_content_keeps_separate_access_rules(self):
        catalog = Catalog()
        catalog.publish(Source("private", 1, "部门备忘.csv", "staff"), V1)
        catalog.publish(Source("public", 1, "公开指南.csv", "public"), V1)
        self.assertEqual(len(catalog.blobs), 1)
        self.assertEqual(
            [p.source.document_id for p, _ in catalog.visible("visitor")],
            ["public"],
        )

    def test_invalid_version_does_not_replace_active_version(self):
        catalog = Catalog()
        catalog.publish(Source("loans", 1, "借还规则.csv", "public"), V1)
        with self.assertRaises(ValueError):
            catalog.publish(Source("loans", 2, "借还规则.csv", "public"), V2 + "bad,row\n")
        self.assertEqual(catalog.active["loans"], 1)
        self.assertEqual(len(catalog.blobs), 1)

    def test_quoted_field_spans_lines(self):
        entries = list(parse_rows(HEADER + 'r,借还规则,"按日,计算\n自领取日开始"\n'))
        self.assertEqual(entries, [("r", "借还规则\n按日,计算\n自领取日开始")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
