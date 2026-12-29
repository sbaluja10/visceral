"""Exercise the checked-in verification sources and mutations of them in memory."""

import re
import unittest
from pathlib import Path

from tests.review.verification import check_verification


ROOT = Path(__file__).resolve().parents[2]
PROOFS = ROOT / "tests/verification"


class VerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = {
            "summary": (ROOT / "docs/getting-started.md").read_text(encoding="utf-8"),
            "guide": (PROOFS / "README.md").read_text(encoding="utf-8"),
            "report": (PROOFS / "report.py").read_text(encoding="utf-8"),
            "crosscheck": (PROOFS / "crosscheck.py").read_text(encoding="utf-8"),
            "blood": {p.name: p.read_text(encoding="utf-8") for p in sorted(PROOFS.glob("*.blood"))},
        }

    def test_repository(self):
        check_verification(**self.sources)

    def test_separate_negative_controls(self):
        page = "page_text_model_tests.blood"
        self.reject(page, r'verify_model<.*', '', "tagged model")
        self.reject(page, r'witness\("repeat-replacement".*', '', "tagged model")
        self.reject(page, r'verify\.breaks\("repeat-replacement".*', '', "tagged model")
        self.reject(page, r'witness\("repeat-replacement"', 'witness("different"', "tagged model")
        self.reject(page, r'(verify_model<.*)', r'\1\n        \1', "tagged model")

    def reject(self, key, pattern, replacement, error):
        sources = self.sources.copy()
        sources["blood"] = sources["blood"].copy()
        target = sources["blood"] if key.endswith(".blood") else sources
        target[key], changes = re.subn(pattern, replacement, target[key], count=1, flags=re.M)
        self.assertEqual(changes, 1, f"Mutation missed {key}")
        with self.assertRaisesRegex(ValueError, error):
            check_verification(**sources)

    def test_totals_and_row_inventory(self):
        self.reject("guide", r"^\| \*\*Model totals.*", "| Model totals | | 0 | 0 | |",
                    "Model totals expected")
        self.reject("guide", r"^\| \*\*Model totals.*", "", "missing .*Model totals")
        self.reject("guide", r"^\| \[Progress\].*\n", "", "missing .*progress")
        self.reject("guide", r"^\| \[Progress\].*\n", r"\g<0>\g<0>", "duplicate .*progress")

    def test_wrong_row_with_unchanged_reported_totals(self):
        self.reject("guide", r"(lexical_tests\.blood\) \| [^|]+ \| )([\d,]+) \| ([\d,]+)",
                    r"\g<1>\3 | \2", "lexical expected")

    def test_wrong_inventories(self):
        self.reject("report", r'GRAPHS = \{', 'GRAPHS = {\n    "winansi": (1, 1),', "Duplicate key")
        self.reject("report", r'REFINEMENTS = \{', 'REFINEMENTS = {\n    "extra": (1, 1),', "missing .*extra")
        self.reject("crosscheck", '"lexical"', '"unknown"', "ACTIONS.*lexical")
        self.reject("crosscheck_tests.blood", '"plain-tokens"', '"other"', "graph exports.*plain-tokens")
        self.reject("lexical_tests.blood", '"lexical"', '"other"', "Blood models.*lexical")
        self.reject("byte_class_tests.blood", "REFINEMENT byte-classes", "REFINEMENT other",
                    "Blood refinements.*byte-classes")

    def test_refinement_coverage_and_links(self):
        self.reject("boundary_tests.blood", "assert states == [0-9]+", "assert states == 0", "boundary-step")
        self.reject("guide", "#scanner-refinement", "#byte-classification-refinement", "lexical refinements")
        self.reject("guide", "boundary_tests.blood", "missing.blood", "scanner-refinement")

    def test_summary_counts(self):
        self.reject("guide", "4 states and 772 transitions", "4 states and 1 transitions", "transitions")
        self.reject("summary", r"[\d,]+ scanner replays", "1 scanner replays", "scanner replays")
        self.reject("guide", r"\d+ separate proofs", "0 separate proofs", "separate proofs")
        self.reject("summary", r"[\d,]+ cleanup steps", "0 cleanup steps", "cleanup steps")
        self.reject("summary", r"\d+ finite models", "0 finite models", "finite models")
        self.reject("summary", r"\d+ implementation refinements", "0 implementation refinements",
                    "implementation refinements")
