"""Check the hand-written examples against pypdf, independently of Visceral."""

import json
import unittest
from pathlib import Path

from pypdf import PdfReader
from pypdf.generic import ContentStream, DecodedStreamObject

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
PDFS = ROOT / "fixtures/synthetic"


def operand(value):
    if isinstance(value, bytes):
        return {"bytes": value.hex()}
    if isinstance(value, list):
        return [operand(item) for item in value]
    return value


def instructions(data):
    raw = DecodedStreamObject()
    raw.set_data(data)
    stream = ContentStream(raw, None, forced_encoding="bytes")
    return [[op.decode("ascii"), operand(args)] for args, op in stream.operations]


def page_bytes(pdf):
    reader = PdfReader(pdf, strict=True)
    if len(reader.pages) != 1:
        raise ValueError(f"{pdf} should have exactly one page")
    return reader.pages[0].get_contents().get_data()


class ReferenceTests(unittest.TestCase):
    def test_content_streams(self):
        self.assertTrue(CASES)
        self.assertEqual(len({case["id"] for case in CASES}), len(CASES))
        for case in CASES:
            with self.subTest(case=case["id"], clause=case["clause"]):
                actual = instructions(case["stream"].encode("latin-1"))
                # Compare the JSON representations to distinguish 2 from 2.0.
                self.assertEqual(json.dumps(actual), json.dumps(case["expect"]))

    def test_complete_files(self):
        covered = set()
        for case in CASES:
            for filename in case.get("pdfs", []):
                with self.subTest(pdf=filename):
                    data = page_bytes(PDFS / filename)
                    self.assertEqual(data, case["stream"].encode("latin-1"))
                    self.assertEqual(instructions(data), case["expect"])
                    covered.add(filename)
        self.assertTrue(covered)
        self.assertEqual(covered, {pdf.name for pdf in PDFS.glob("*.pdf")})


if __name__ == "__main__":
    print(f"pypdf reference checks for {len(CASES)} streams and {len(list(PDFS.glob('*.pdf')))} PDFs")
    unittest.main()
