"""Run with python -I against an installed wheel, outside the source import path."""
from importlib.resources import files
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from visceral_pdf import ExtractionError, extract_pages

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
from examples.layout_cases import LAYOUT_CASES
from tests.text_corpus.controls import mixed_fonts, two_pages


def cli(*args, data=b""):
    return subprocess.run(["visceral", *args], input=data, capture_output=True, timeout=40)


class Distribution(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("GITHUB_JOB") == "unit", "Publisher downloads run in the CI unit job")
    def test_publisher_documents(self):
        from python import check_documents as reading
        from tests.text_corpus.inputs import download

        cases = json.loads(reading.CASES.read_bytes())
        reading.validate(cases)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for case in cases:
                pdf = download(case["url"], 8 << 20, "--proto", "=https", "--retry-max-time", "60")
                (root / case["file"]).write_bytes(pdf)
            report, losses = reading.evaluate(root, cases)
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
            print("## Publisher reading checks", file=summary)
            for mode in ("default", "document"):
                print(f"\n**{mode}** {reading.summary(report, mode)}", file=summary)
            print("\n```json", json.dumps(report, indent=2), "```", sep="\n", file=summary)
        self.assertEqual(losses, [])

    def test_binary_redistribution_notices(self):
        package = files("visceral_pdf")
        for name in ("adobe-glyph-list.md", "adobe-cmaps.md", "fonttools.md"):
            with self.subTest(name=name):
                installed = package.joinpath("notices").joinpath(name)
                self.assertEqual(installed.read_bytes(), (ROOT / "docs" / name).read_bytes())
        self.assertEqual(package.joinpath("LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())
        for name in ("LICENSE", "THIRD-PARTY-NOTICES.md", "UNICODE-LICENSE.txt"):
            self.assertTrue(package.joinpath("blood").joinpath(name).read_bytes())

    def test_path_and_stdin(self):
        path = ROOT / "fixtures/synthetic/hello-flate.pdf"
        self.assertEqual(extract_pages(path.read_bytes()), ["Hello, Blood!"])
        self.assertEqual(cli(path).stdout, b"Hello, Blood!\n")
        result = cli("--json", "-", data=path.read_bytes())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"pages": ["Hello, Blood!"]})

    def test_page_boundaries_and_unicode(self):
        self.assertEqual(extract_pages(two_pages("")), ["A B", ""])
        self.assertEqual(cli("-", data=two_pages("")).stdout, b"A B\n\f\n\n")
        self.assertEqual(extract_pages(mixed_fonts()), ["ℏA、•⏐", "、"])

    def test_document_layout(self):
        for name, operators, raw, reading in LAYOUT_CASES:
            with self.subTest(name=name):
                pdf = two_pages("", last_content=operators)
                self.assertEqual(extract_pages(pdf), ["A B", raw])
                self.assertEqual(extract_pages(pdf, document=True), ["A B", reading])
                result = cli("--document", "--json", "-", data=pdf)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), {"pages": ["A B", reading]})
                self.assertEqual(cli("--document", "-", data=pdf).stdout,
                                 f"A B\n\f\n{reading}\n".encode())

    def test_failure_is_atomic(self):
        pdf = two_pages("", last_content="InvalidOperator")
        with self.assertRaisesRegex(ExtractionError, "unsupported_operator"):
            extract_pages(pdf)
        with self.assertRaisesRegex(ExtractionError, "unsupported_operator"):
            extract_pages(pdf, document=True)
        result = cli("--document", "-", data=pdf)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"unsupported_operator", result.stderr)
        for data in [pdf, b"", b"broken", b"x" * ((8 << 20) + 1)]:
            result = cli("--json", "-", data=data)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")
            self.assertTrue(result.stderr)
            self.assertNotIn(b"A B", result.stderr)
        self.assertNotEqual(cli(ROOT / "no-such.pdf").returncode, 0)

    def test_worker_protocol(self):
        for response in (b"[]", b"[[]]", b"[[true]]", b"[[55296]]", b"[[1114112]]", b"[[1],"):
            def worker(*args, **kwargs):
                kwargs["stdout"].write(response)

            with self.subTest(response=response), patch("visceral_pdf.subprocess.run", worker):
                with self.assertRaises(ExtractionError):
                    extract_pages(b"ignored")

    def test_timeout_and_missing_worker(self):
        for error in [subprocess.TimeoutExpired("worker", 30), FileNotFoundError()]:
            with patch("visceral_pdf.subprocess.run", side_effect=error):
                with self.assertRaises(ExtractionError):
                    extract_pages(b"broken")


if __name__ == "__main__":
    unittest.main()
