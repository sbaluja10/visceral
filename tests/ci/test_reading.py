"""Offline checks for the installed-product reading scorecard."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from python import check_documents as reading


def example():
    return dict(file="example.pdf", publisher="example", generator="typesetter",
                pages=2, sha256=sha256(b"pdf").hexdigest(),
                checks=[["sequence", 1, ["First words", "Second line"]],
                        ["row", 2, "June 12 34"], ["title", 1, "Title"]])


class Reading(unittest.TestCase):
    def test_pinned_regressions(self):
        cases = json.loads(reading.CASES.read_bytes())
        reading.validate(cases)
        self.assertEqual({case["file"]: case["known_misses"] for case in cases if case.get("known_misses")},
                         {"fomcprojtabl20170920.pdf": ["row-6"]})
        counts = [len(reading.score(case, [])) for case in cases]
        self.assertEqual(counts, [10, 10, 6, 13, 7])

    def test_independent_spacing_order_and_title(self):
        pages = ["Footer Title Firstwords Second\nline", "June\t12 34"]
        result = reading.score(example(), pages)
        self.assertFalse(result["title-3"])
        self.assertTrue(result["order-1"])
        self.assertFalse(result["spacing-1-1"])
        self.assertTrue(result["spacing-1-2"])
        self.assertTrue(result["row-2"])
        reordered = reading.score(example(), ["Title Second line First words", pages[1]])
        self.assertTrue(reordered["title-3"])
        self.assertTrue(reordered["spacing-1-1"])
        self.assertFalse(reordered["order-1"])

    def test_rows_are_complete_and_unique(self):
        for row in ("June 12\n34", "June 1234", "LabelJune 12 34", "June 12 34 5",
                    "June 12 34\nJune 12 34", "June 34 12"):
            with self.subTest(row=row):
                self.assertFalse(reading.score(example(), ["Title", row])["row-2"])

    def test_repeated_rows_require_exact_counts(self):
        case = example()
        case["checks"][1].append(2)
        reading.validate([case])
        for count in (0, 1, 2, 3):
            result = reading.score(case, ["Title", "June 12 34\n" * count])
            self.assertEqual(result["row-2"], count == 2)
        for kind, counts in [("title", [2]), ("row", [0]), ("row", [True]), ("row", [2, 3])]:
            case["checks"] = [[kind, 2, "June 12 34", *counts]]
            with self.assertRaisesRegex(ValueError, "row count"):
                reading.validate([case])

    def test_incomplete_never_earns_page_credit(self):
        for pages in ([], ["Title First words Second line"], [" ", ""]):
            self.assertFalse(any(reading.score(example(), pages).values()))

    def test_holdout_is_disjoint(self):
        dev = json.loads(reading.CASES.read_bytes())
        observed = json.loads(reading.CHALLENGES.read_bytes())
        reading.validate(observed)
        with self.assertRaisesRegex(ValueError, "overlaps"):
            reading.validate(observed, dev + observed)
        reading.validate([example()], dev)
        for field in ("publisher", "generator", "sha256"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                reading.validate([{**example(), field: dev[0][field]}], dev)
        with self.assertRaises(ValueError):
            reading.validate([{**example(), "known_misses": ["title-3"]}], dev)
        with self.assertRaises(ValueError):
            reading.validate([example(), example()])

    def test_known_miss_cannot_hide_a_different_loss(self):
        case = dict(example(), known_misses=["title-3"])
        with TemporaryDirectory() as directory, patch.object(reading, "extract") as extract:
            path = Path(directory) / case["file"]
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                reading.evaluate(path.parent, [case])
            extract.assert_not_called()
            path.write_bytes(b"pdf")
            extract.return_value = ["Title First words Second line", "June 1234"]
            report, losses = reading.evaluate(path.parent, [case])
            self.assertEqual(losses, ["example.pdf/row-2"])
            self.assertNotIn("First words", json.dumps(report))
