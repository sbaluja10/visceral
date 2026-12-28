"""Small generated regression gate and negative controls for the harness itself."""

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from pypdf import PdfReader

from .generate import Document, generate
from .runner import (FIELDS, MAX_BYTES, REFERENCE, build, classify, differences, local_cases,
                     run, worker)


class Corpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.blood = build(Path(tmp.name))

    def test_smoke(self):
        files = [generate(i) for i in range(16)]
        self.assertEqual(sha256(b"".join(files)).hexdigest(),
                         "38b9bd65de435a5708db7e82278b055c383ad325541ea41a9df12b8b41d4ad6e")
        report = run(enumerate(files), self.blood, 5, MAX_BYTES)
        self.assertEqual(report["failures"], [])
        self.assertEqual(report["totals"], {"match": 16})
        self.assertEqual(report["matched_pages"], 136)

    def test_generated_stream_boundaries(self):
        # Case zero repeats both a filtered and an unfiltered stream.
        page = PdfReader(BytesIO(generate(0)), strict=True).pages[0]
        streams = [ref.get_object().get_data() for ref in page["/Contents"]]
        self.assertEqual(len(streams), 4)
        self.assertEqual(streams[:2], streams[2:])
        self.assertTrue(all(data.endswith(b" Q ") for data in streams))
        self.assertEqual([op for _, op in page.get_contents().operations], [b"q", b"re", b"S", b"Q"] * 4)

    def test_latest_order_and_each_compared_field(self):
        data = generate(1)
        original = data[:data.index(b"%%EOF") + 6]
        status, before = worker(REFERENCE, original, 5)
        self.assertEqual(status, "ok")
        status, after = worker(self.blood, data, 5)
        self.assertEqual(status, "ok")
        self.assertEqual(len(after), 2)
        self.assertEqual(after, before[::-1])
        self.assertIn("order", differences(after, before))
        self.assertEqual(differences(after[:1], before), ["count"])
        for i, field in enumerate(FIELDS):
            changed = deepcopy(after)
            changed[0][i] = "different"
            self.assertEqual(differences(changed, after), [field])
        self.assertEqual(classify("ok", "ok", ["order"]), "wrong_output")

    def test_indirect_targets(self):
        stream = "<< /Length 4 >>\nstream\nq Q \nendstream"

        def document(target, resources=""):
            pdf = Document(1)
            catalog = pdf.add("<< /Type /Catalog /Pages 2 0 R >>")
            pdf.add("<< /Type /Pages /Kids [3 0 R] /Count 1 /Resources 6 0 R /MediaBox [0 0 300 400] >>")
            pdf.add(f"<< /Type /Page /Parent 2 0 R /Contents [4 0 R 5 0 R 4 0 R] {resources} >>")
            pdf.add(target)
            pdf.add(stream)
            pdf.add("<< >>")
            return pdf.render(catalog, None)

        # pypdf 6.21.4 cannot cache an indirect reference as an object body.
        # Visceral follows the alias. Never compare it against raw object 4.
        alias = document("5 0 R")
        status, rows = worker(self.blood, alias, 5)
        self.assertEqual(status, "ok")
        self.assertEqual(rows[0][-1], [[5, 0]] * 3)
        files = [alias, document("42"), document("null"), document(stream, "/Resources null"), document(stream)]
        report = run(enumerate(files), self.blood, 5, MAX_BYTES)
        self.assertEqual(report["totals"], {"reference_rejected": 2, "rejected": 2, "match": 1})
        self.assertEqual([f["case"] for f in report["failures"] if f["blood"] == "ok"], [0, 3])
        self.assertTrue(all(item["pypdf"] == "rejected" for item in report["failures"]))

    def test_strict_rejection_and_explicit_unsupported(self):
        data = generate(0)
        bad = data.replace(b"/Count 1", b"/Count 2")
        hybrid_marker = data.replace(b"/Size ", b"/XRefStm 1 /Size ")
        report = run(enumerate([bad, hybrid_marker, data]), self.blood, 5, MAX_BYTES)
        self.assertEqual(report["totals"], {"rejected": 1, "unsupported": 1, "match": 1})
        self.assertEqual(report["failures"][0]["pypdf"], "ok")

    def test_local_limits_and_redaction(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "secret.pdf").write_bytes(b"sensitive")
            (root / "a.PDF").write_bytes(b"x" * 11)
            (root / "link.pdf").symlink_to(root / "secret.pdf")
            os.mkfifo(root / "pipe.pdf")
            (root / "sub").mkdir()
            (root / "sub/nested.pdf").write_bytes(b"sensitive")
            report = run(local_cases(root, 10), self.blood, 5, 10)
        self.assertEqual(report["documents"], 4)
        self.assertEqual(report["totals"], {"input_limit": 1, "input_error": 2, "rejected": 1})
        self.assertEqual(report["failures"][0]["status"], "input_limit")
        for private in (tmp, "secret", "sensitive", ".pdf"):
            self.assertNotIn(private, json.dumps(report))

    def test_isolation(self):
        for code, expected in [
            ("raise SystemExit(7)", "crash"),
            ("import time; time.sleep(10)", "timeout"),
            ("print('sensitive')", "protocol_error"),
            ("print('[[0,0,0,0,0,0,0]]')", "protocol_error"),
            ("print('limit')", "limit"),
        ]:
            with self.subTest(expected=expected):
                timeout = 0.05 if expected == "timeout" else 5
                status, rows = worker([sys.executable, "-I", "-c", code], b"", timeout)
                self.assertIsNone(rows)
                self.assertEqual(status, expected)
                self.assertEqual(classify(status, "ok", []), expected)
                self.assertEqual(classify("ok", status, []), "reference_" + expected)
        self.assertEqual(classify("crash", "rejected", []), "crash")
