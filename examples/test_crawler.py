"""Exercise the README command against the locally built Visceral worker."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.layout_cases import LAYOUT_CASES
from tests.text_corpus.controls import mixed_fonts, two_pages


class Crawler(unittest.TestCase):
    def run_pdf(self, pdf, code=0, *, document=False):
        options = ["--document"] if document else []
        proc = subprocess.run([sys.executable, "-IS", ROOT / "examples/crawler.py", *options],
                              input=pdf, capture_output=True, timeout=40)
        self.assertEqual(proc.returncode, code, proc.stderr)
        return json.loads(proc.stdout)

    def test_greeting(self):
        for name in ("hello", "hello-flate"):
            with self.subTest(name=name):
                pdf = (ROOT / f"fixtures/synthetic/{name}.pdf").read_bytes()
                self.assertEqual(self.run_pdf(pdf), {"pages": ["Hello, Blood!"]})

    def test_physical_pages(self):
        self.assertEqual(self.run_pdf(two_pages("")), {"pages": ["A B", ""]})
        self.assertEqual(self.run_pdf(mixed_fonts()), {"pages": ["ℏA、•⏐", "、"]})

    def test_document_layout(self):
        for name, operators, raw, reading in LAYOUT_CASES:
            with self.subTest(name=name):
                pdf = two_pages("", last_content=operators)
                self.assertEqual(self.run_pdf(pdf), {"pages": ["A B", raw]})
                self.assertEqual(self.run_pdf(pdf, document=True), {"pages": ["A B", reading]})

    def test_no_partial_index(self):
        for pdf in (two_pages("InvalidOperator", last_content="BT /F 9 Tf (second) Tj ET"),
                    two_pages("", last_content="InvalidOperator")):
            for document in (False, True):
                self.assertEqual(self.run_pdf(pdf, 1, document=document),
                                 {"error": "extract", "reason": "unsupported_operator"})

    def test_rejected_inputs(self):
        self.assertEqual(self.run_pdf(b"", 1), {"error": "empty_input"})
        self.assertEqual(self.run_pdf(b"x" * ((8 << 20) + 1), 1), {"error": "input_limit"})
        self.assertEqual(self.run_pdf(b"broken", 1)["error"], "open")


if __name__ == "__main__":
    unittest.main()
