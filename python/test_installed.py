"""Run with python -I against an installed wheel, outside the source import path."""
from importlib.resources import files
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from visceral_pdf import ExtractionError, extract_pages

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
from playground.pdf_cases import double_bar_pdf, lasy_pdf, mapsto_pdf
from tests.text_corpus.controls import mixed_fonts, two_pages


def cli(*args, data=b""):
    return subprocess.run(["visceral", *args], input=data, capture_output=True, timeout=40)


class Distribution(unittest.TestCase):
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

    def test_document_spacing(self):
        pdf = two_pages("", last_content="BT /F 10 Tf [(north)-250(star)] TJ 0 -14 Td (south) Tj ET")
        pages = ["A B", "north star\nsouth"]
        self.assertEqual(extract_pages(pdf), pages)
        result = cli("--json", "-", data=pdf)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"pages": pages})

    def test_mapsto(self):
        prefix = b"BT /S 10 Tf 30 50 Td "
        for body in (b"<3721> Tj", b"<37> Tj <21> Tj", b"1 Tw <3721> Tj", b"1 Tc [<37> 100 <21>] TJ",
                     b"1 Tw 1 Tc (7) Tj [100] TJ (!) Tj", b"75 Tz -2 Tc (7) Tj [-200 () (!)] TJ"):
            with self.subTest(body=body):
                pdf = mapsto_pdf(prefix + body + b" ET")
                self.assertEqual(extract_pages(pdf), ["↦"])
                result = cli("--json", "-", data=pdf)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), {"pages": ["↦"]})
        split = prefix + b"(7) Tj (!) Tj ET"
        for pdf in (mapsto_pdf(split, width=100), mapsto_pdf(split, name=b"/CMSY100"),
                    mapsto_pdf(split, bar=b"unknown"), mapsto_pdf(prefix + b"1 Tc [<37> 90 <21>] TJ ET")):
            with self.assertRaisesRegex(ExtractionError, "unmapped"):
                extract_pages(pdf)
            result = cli("--json", "-", data=pdf)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")

    def test_assembly_rounding(self):
        def check(pdf, expected):
            result = cli("--json", "-", data=pdf)
            if expected is None:
                with self.assertRaisesRegex(ExtractionError, "unmapped"):
                    extract_pages(pdf)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b"")
            else:
                self.assertEqual(extract_pages(pdf), [expected])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), {"pages": [expected]})

        for scale in (b".33", b".34"):
            stream = b"BT /S 10 Tf 33 Tz 20 50 Td (7) Tj 100 Tz " + scale + b" 0 0 1 20 50 Tm (!) Tj ET"
            check(mapsto_pdf(stream), "↦" if scale == b".33" else None)
        for y in (10, 50):
            for drop in (b"5.74999", b"5.75", b"6.1", b"6.10001"):
                stream = b"BT /S 10 Tf 20 %d Td <0d> Tj 0 -%s Td <0d> Tj ET" % (y, drop)
                check(double_bar_pdf(stream), "‖" if drop in (b"5.75", b"6.1") else None)

    def test_wave_operators(self):
        prefix = b"BT /A 9 Tf 20 20 Td (ab) Tj /F 6 Tf 3 TL "
        for show in (b"T* (::) Tj", b"(::) '", b'0 0 (::) "', b'5 0 (::) "', b"T* 5 Tw [(::)] TJ",
                     b"T* 3 Tc [(:) 500 (:)] TJ", b"T* 3 Tc (:) Tj"):
            with self.subTest(show=show):
                pdf = lasy_pdf(prefix + show + b" ET")
                self.assertEqual(extract_pages(pdf), ["ab\ufe4f"])
                result = cli("--json", "-", data=pdf)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), {"pages": ["ab\ufe4f"]})
        for show in (b'0 3 (::) "', b"T* 3 Tc [(:) 499 (:)] TJ"):
            pdf = lasy_pdf(prefix + show + b" ET")
            with self.assertRaisesRegex(ExtractionError, "unmapped"):
                extract_pages(pdf)
            result = cli("--json", "-", data=pdf)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")

    def test_wave_evidence(self):
        prefix = b"BT /A 9 Tf 20 20 Td "
        for show in (b"[(a) 600] TJ", b"-5.4 Tc (a) Tj 0 Tc", b"-9 Tc [(a) -400] TJ 0 Tc"):
            pdf = lasy_pdf(prefix + show + b" /F 6 Tf -3 Ts (:) Tj ET")
            self.assertEqual(extract_pages(pdf), ["a\ufe4f"])
        stream = prefix + b"( ) Tj /F 6 Tf 0 -3 Td (:) Tj ET"
        for space in ("\u205f", "\u1680", "\x85", "\f", "\u205f \t"):
            pdf = lasy_pdf(stream, courier_space=space)
            with self.assertRaisesRegex(ExtractionError, "unmapped"):
                extract_pages(pdf)
            result = cli("--json", "-", data=pdf)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")
        self.assertEqual(extract_pages(lasy_pdf(stream, courier_space=" A")), [" A\ufe4f"])

    def test_larger_input(self):
        # A long PDF comment takes the input just over the previous 8 MiB cap.
        content = "%" + "x" * (8 << 20) + "\nBT /F 9 Tf (end) Tj ET"
        self.assertEqual(extract_pages(two_pages("", last_content=content)), ["A B", "end"])

    def test_page_boundaries_and_unicode(self):
        self.assertEqual(extract_pages(two_pages("")), ["A B", ""])
        self.assertEqual(cli("-", data=two_pages("")).stdout, b"A B\n\f\n\n")
        self.assertEqual(extract_pages(mixed_fonts()), ["ℏA、•⏐", "、"])

    def test_failure_is_atomic(self):
        pdf = two_pages("", last_content="InvalidOperator")
        with self.assertRaisesRegex(ExtractionError, "unsupported_operator"):
            extract_pages(pdf)
        for data in [pdf, b"", b"broken", b"x" * ((32 << 20) + 1)]:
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
