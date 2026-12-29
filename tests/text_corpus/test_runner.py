"""Offline tests of the gate. No compiler, downloads or native libraries needed."""

from hashlib import sha256
import json
import re
from itertools import product
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import diagnostics, inputs
from .__main__ import base_options, make_report, summary
from .controls import cases, controls
from .runner import FAILURES, adapter_source, agreements, compare, compare_file, counts, describe, worker


def tagged_capabilities():
    # Retain every combination of the 19 flags supported by the earlier
    # reader. EC Typewriter and hybrid indexes are absent from that reader.
    for flags in product((False, True), repeat=19):
        yield (*flags, False, False)

    # Cross each new combination with every other page_text and document
    # declaration. Repeat with the separate font and reader settings both
    # off and on. This exercises the same template and report assertions.
    for ec, hybrid in [(True, False), (False, True), (True, True)]:
        for common in (False, True):
            for flags in product((False, True), repeat=12):
                yield (*((common,) * 7), *flags, ec, hybrid)


class TextGate(unittest.TestCase):
    def setUp(self):
        self.text = describe(["abc", ""])
        self.refs = {"mupdf": self.text, "pdfium": describe(["a b c", ""])}
        self.blocked = dict(status="extract", pages=2, done=1)

    def test_panel_and_membership(self):
        self.assertEqual(sha256(inputs.PANEL.read_bytes()).hexdigest(),
                         "ebbd08912af05171bd48682d076d776fbf486fedfedf0969d23456f648dded94")
        cases = inputs.panel()
        self.assertEqual(len(cases), 128)
        self.assertLessEqual({"d", "Do", "cs", "CS", "sc", "BX", "sh", "blank", "lines",
                              "compact", "disagree"}, {r["stratum"] for r in cases})
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            row = cases[0]
            with self.assertRaises(ValueError):
                inputs.read(path, row)
            (path / (row["sha256"] + ".pdf")).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                inputs.read(path, row)

    def test_positive_controls_are_self_contained(self):
        samples = list(cases())
        self.assertEqual(len(samples), 26)
        self.assertEqual(len({data for _, data, _, _ in samples}), 26)
        for name, data, pages, _ in samples:
            self.assertTrue(data.startswith(b"%PDF-"), name)
            self.assertEqual(describe(pages)["status"], "nonempty")

    def test_linearized_and_path_controls_require_correct_text(self):
        for name, pages in (("hello-linearized", ["Hello, Blood!"]),
                            ("hello-linearized-stream", ["Hello, Blood!"]),
                            ("hello-linearized-row", ["Hello, Blood!"]),
                            ("path-order", ["A B", "C"])):
            expected = describe(pages)
            for result in (self.blocked, describe(["A B"]), expected):
                with patch("tests.text_corpus.controls.worker",
                           side_effect=lambda cmd, data: self.blocked if cmd == "base" else result):
                    rows = {row["name"]: row for row in controls("base", "head", tagged=True)}
                    self.assertEqual(rows[name]["failed"], result != expected)

    def test_wrapper_and_sequence_controls_require_the_full_text(self):
        for name, pages, wrong in (("wrapped-gap", ["π B", ""], ["A B", ""]),
                                   ("glyph-sequences", ["ffi fl", "flffi"], ["ffi fl", "fl"])):
            expected = describe(pages)
            for result in (self.blocked, describe(wrong), expected):
                with patch("tests.text_corpus.controls.worker",
                           side_effect=lambda cmd, data: self.blocked if cmd == "base" else result):
                    rows = {row["name"]: row for row in controls("base", "head", tagged=True)}
                    self.assertEqual(rows[name]["failed"], result != expected)

    def test_mixed_fonts_requires_both_pages_and_restored_simple_font(self):
        expected = describe(["ℏA、•⏐", "、"])
        for result in (self.blocked, describe(["ℏA、•", "、"]), describe(["ℏA、•⏐", ""]), expected):
            with patch("tests.text_corpus.controls.worker",
                       side_effect=lambda cmd, data: self.blocked if cmd == "base" else result):
                rows = controls("base", "head", tagged=True)
                mixed = next(row for row in rows if row["name"] == "mixed-fonts")
                self.assertEqual(mixed["failed"], result != expected)

    def test_counted_cr_requires_exact_greeting_and_padding_stays_invalid(self):
        rejected = describe([{"status": "decode", "reason": "flate"}])
        expected = describe(["Hello, Blood!"])
        for result in (rejected, describe(["Hello"]), expected):
            with patch("tests.text_corpus.controls.worker",
                       side_effect=lambda cmd, data: rejected if cmd == "base" else result):
                rows = {row["name"]: row for row in controls("base", "head", tagged=True)}
                self.assertEqual(rows["flate-counted-cr"]["failed"], result != expected)
                self.assertEqual(rows["flate-padding"]["failed"], result != rejected)

    def test_font_controls_require_correct_mapping_even_when_old_reader_rejected(self):
        expected = describe(["α β", ""])
        for result in (self.blocked, describe(["A B", ""]), expected):
            with patch("tests.text_corpus.controls.worker",
                       side_effect=lambda cmd, data: self.blocked if cmd == "base" else result):
                rows = controls("base", "head", tagged=True)
                for name in ("wide-simple", "empty-cmap-blocks", "padded-space"):
                    check = next(r for r in rows if r["name"] == name)
                    self.assertEqual(check["failed"], result != expected, name)

    def test_named_gap_controls_require_the_exact_page_or_rejection(self):
        expected = {
            "named-gap": describe(["fi ∑", ""]),
            "outside-gap": describe([{"status": "mapping", "reason": "outside_codespace"}, ""]),
            "unknown-gap": describe([{"status": "mapping", "reason": "unmapped"}, ""]),
        }
        for result in (*expected.values(), self.blocked, describe(["X B", ""])):
            with patch("tests.text_corpus.controls.worker", return_value=result):
                rows = {row["name"]: row for row in controls("base", "head", tagged=True)}
                for name, oracle in expected.items():
                    self.assertEqual(rows[name]["failed"], result != oracle, name)

    def test_tagged_options_follow_base_capabilities_independently(self):
        # Exercise the real template without rewriting files for each case.
        source = Path("base")
        template = Path(__file__).resolve().with_name("adapter.blood.in")
        files = {template: template.read_text(), source / "src/instructions.blood": ""}
        with patch.object(Path, "read_text", lambda path: files[path]):
            for (wide, empty, holes, legacy, path, capacity, counted, descriptor, standard,
                 symbolic, confirmed, gaps, dot, ts1, cid, sequences, linear, row, paths,
                 ec, hybrid) in tagged_capabilities():
                files[source / "src/document.blood"] = (
                    "pub allow_linearized: bool = false," * linear
                    + "pub allow_linearized_row_start: bool = false," * row
                    + "pub allow_hybrid: bool = false," * hybrid)
                files[source / "src/page_text.blood"] = (
                    "pub allow_missing_descriptor_type: bool = false," * descriptor
                    + "pub allow_standard_type1: bool = false," * standard
                    + "pub allow_standard_symbolic: bool = false," * symbolic
                    + "pub allow_confirmed_winansi: bool = false," * confirmed
                    + "pub allow_tounicode_gaps: bool = false," * gaps
                    + "pub allow_pstricks_bullet: bool = false," * dot
                    + "pub allow_ts1: bool = false," * ts1
                    + "pub allow_ec_typewriter: bool = false," * ec
                    + "pub allow_adobe_cid: bool = false," * cid
                    + "pub allow_glyph_sequences: bool = false," * sequences
                    + "pub allow_path_recovery: bool = false," * paths)
                files[source / "src/reader.blood"] = "flate_eol: visceral.filters.FlateEol" * counted
                files[source / "src/page_fonts.blood"] = (
                    "pub allow_wide_simple_codespace: bool = false,\n" * wide
                    + "pub allow_bmp_identity_holes: bool = false,\n" * holes
                    + "pub allow_legacy_cid_info: bool = false,\n" * legacy
                    + "pub allow_font_path_cmap_name: bool = false,\n" * path
                    + "pub allow_large_cmap_dict: bool = false,\n" * capacity
                    + "pub allow_empty_cmap_blocks: bool = false,\n" * empty)
                options = base_options(source, True)
                self.assertEqual(base_options(source, False), dict(
                    wide=False, empty_blocks=False, empty_pair=False, identity_holes=False,
                    legacy_info=False, font_path=False, large_dict=False, legacy_wrapper=False, supplementary_carry=False, counted_flate=False, flate_lf_before_eol=False, missing_type=False, standard_type1=False, standard_symbolic=False, confirmed_winansi=False,
                    tounicode_gaps=False, pstricks_bullet=False, ts1=False, ec_typewriter=False, short_mapsto=False, adobe_cid=False, glyph_sequences=False, linearized=False, row_start=False, path_recovery=False, hybrid=False))
                code = adapter_source(source, tagged=True, **options)
                self.assertEqual("allow_wide_simple_codespace: true" in code, wide)
                self.assertEqual("allow_bmp_identity_holes: true" in code, holes)
                self.assertEqual("allow_legacy_cid_info: true" in code, legacy)
                self.assertEqual("allow_font_path_cmap_name: true" in code, path)
                self.assertEqual("allow_large_cmap_dict: true" in code, capacity)
                self.assertEqual("allow_empty_cmap_blocks: true" in code, empty)
                self.assertEqual("decode: .{ flate_eol: .CountedEol }" in code, counted)
                self.assertEqual("allow_standard_type1: true" in code, standard)
                self.assertEqual("allow_standard_symbolic: true" in code, symbolic)
                self.assertEqual("allow_missing_descriptor_type: true" in code, descriptor)
                self.assertEqual("allow_ts1: true" in code, ts1)
                self.assertEqual("allow_ec_typewriter: true" in code, ec)
                self.assertEqual("allow_adobe_cid: true" in code, cid)
                self.assertEqual("allow_confirmed_winansi: true" in code, confirmed)
                self.assertEqual("allow_tounicode_gaps: true" in code, gaps)
                self.assertEqual("allow_pstricks_bullet: true" in code, dot)
                self.assertEqual("allow_glyph_sequences: true" in code, sequences)
                self.assertEqual("allow_path_recovery: true" in code, paths)
                self.assertEqual("allow_hybrid: true" in code, hybrid)
                self.assertEqual("allow_linearized: true" in code, linear)
                self.assertEqual("allow_linearized_row_start: true" in code, linear and row)
                self.assertIn("allow_compact_object_zero: true", code)
                self.assertIn("extract_tagged(", code)
                self.assertNotIn("allow_empty_cmap_blocks", adapter_source(source, tagged=True))
                report = make_report([], [], "a", "b", True, True, old_options=options)
                for label, present in (("wide simple-font repair", wide), ("empty ToUnicode blocks", empty),
                                       ("BMP identity holes", holes), ("legacy CIDSystemInfo", legacy),
                                       ("font path CMapName", path),
                                       ("large CMap wrapper", capacity),
                                       ("counted Flate LF/CRLF/CR", counted), ("omitted descriptor Type", descriptor),
                                       ("standard Latin Type 1", standard),
                                       ("standard Symbol and ZapfDingbats", symbolic),
                                       ("Type1C-confirmed WinAnsi", confirmed),
                                       ("explicit encoding for ToUnicode gaps", gaps), ("PSTricks bullet", dot),
                                       ("path recovery", paths), ("pdfTeX TS1", ts1), ("EC Typewriter", ec), ("Adobe CID maps", cid),
                                       ("Adobe glyph sequences", sequences),
                                       ("hybrid indexes", hybrid),
                                       ("linearized tables and streams", linear),
                                       ("classic /T at row start", linear and row)):
                    self.assertEqual(label in report["base_profile"], present)
                    self.assertIn(label, report["head_profile"])

    def test_flate_lf_before_eol_requires_both_capabilities(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp)
            (source / "src").mkdir()
            for name in ("page_text", "instructions", "page_fonts", "document"):
                (source / f"src/{name}.blood").touch()
            for counted, flag in product((False, True), repeat=2):
                (source / "src/reader.blood").write_text(
                    "pub flate_eol: visceral.filters.FlateEol = .Strict,\n" * counted
                    + "pub allow_flate_lf_before_eol: bool = false," * flag)
                options = base_options(source, True)
                code = adapter_source(source, tagged=True, **options)
                self.assertEqual("flate_eol: .CountedEol" in code, counted)
                self.assertEqual("allow_flate_lf_before_eol: true" in code, counted and flag)
                self.assertNotIn("allow_flate_lf_before_eol", adapter_source(source, tagged=False, **options))
                report = make_report([], [], "a", "b", True, True, old_options=options)
                self.assertEqual("Flate LF before LF/CRLF" in report["base_profile"], counted and flag)
                self.assertIn("Flate LF before LF/CRLF", report["head_profile"])

    def test_legacy_wrapper_follows_the_reader_independently(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp)
            (source / "src").mkdir()
            for name in ("page_text", "instructions", "reader", "document"):
                (source / f"src/{name}.blood").touch()
            for enabled in (False, True):
                (source / "src/page_fonts.blood").write_text("pub allow_legacy_cmap_wrapper: bool = false," * enabled)
                options = base_options(source, True)
                code = adapter_source(source, tagged=True, **options)
                self.assertEqual("allow_legacy_cmap_wrapper: true" in code, enabled)
                self.assertNotIn("allow_font_path_cmap_name", code)
                report = make_report([], [], "a", "b", True, True, old_options=options)
                self.assertEqual("legacy CMap wrapper" in report["base_profile"], enabled)
                self.assertIn("legacy CMap wrapper", report["head_profile"])

    def test_short_mapsto_follows_the_reader_independently(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp)
            (source / "src").mkdir()
            for name in ("page_fonts", "instructions", "reader", "document"):
                (source / f"src/{name}.blood").touch()
            for enabled in (False, True):
                (source / "src/page_text.blood").write_text("pub allow_short_mapsto: bool = false," * enabled)
                options = base_options(source, True)
                code = adapter_source(source, tagged=True, **options)
                self.assertEqual("allow_short_mapsto: true" in code, enabled)
                self.assertNotIn("allow_tounicode_gaps", code)
                report = make_report([], [], "a", "b", True, True, old_options=options)
                self.assertEqual("short mapsto" in report["base_profile"], enabled)
                self.assertIn("short mapsto", report["head_profile"])

    def test_supplementary_carry_follows_the_reader_independently(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp)
            (source / "src").mkdir()
            for name in ("page_text", "instructions", "reader", "document"):
                (source / f"src/{name}.blood").touch()
            for enabled in (False, True):
                (source / "src/page_fonts.blood").write_text("pub allow_supplementary_carry: bool = false," * enabled)
                options = base_options(source, True)
                code = adapter_source(source, tagged=True, **options)
                self.assertEqual("allow_supplementary_carry: true" in code, enabled)
                self.assertNotIn("allow_legacy_cmap_wrapper", code)
                report = make_report([], [], "a", "b", True, True, old_options=options)
                self.assertEqual("supplementary range carry" in report["base_profile"], enabled)
                self.assertIn("supplementary range carry", report["head_profile"])

    def test_empty_pair_is_independent_of_populated_empty_blocks(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp)
            (source / "src").mkdir()
            for name in ("page_text", "instructions", "reader", "document"):
                (source / f"src/{name}.blood").touch()
            for enabled in (False, True):
                (source / "src/page_fonts.blood").write_text(
                    "pub allow_empty_cmap_blocks: bool = false,\n" + "pub allow_empty_cmap_pair: bool = false," * enabled)
                options = base_options(source, True)
                code = adapter_source(source, tagged=True, **options)
                self.assertEqual("allow_empty_cmap_pair: true" in code, enabled)
                self.assertIn("allow_empty_cmap_blocks: true", code)
                report = make_report([], [], "a", "b", True, True, old_options=options)
                self.assertEqual("empty one-byte CMap pair" in report["base_profile"], enabled)
                self.assertIn("empty one-byte CMap pair", report["head_profile"])

    def test_descriptor_control_failures(self):
        mapped = describe(["B A", ""])
        rejected = describe([{"status": "extract", "reason": "font_metadata"}, ""])
        for result in (mapped, rejected, describe(["A B", ""])):
            with patch("tests.text_corpus.controls.worker", return_value=result):
                rows = {r["name"]: r for r in controls("base", "head", tagged=True)}
                self.assertEqual(rows["omitted-type"]["failed"], result != mapped)
                for name in ("wrong-type", "wrong-name", "bad-flags"):
                    self.assertEqual(rows[name]["failed"], result != rejected)

    def test_page_order_is_required_before_tagged_support(self):
        for result in (self.blocked, describe(["second", "A B"]), describe(["A B", ""])):
            with patch("tests.text_corpus.controls.worker", return_value=result):
                rows = controls("base", "head", tagged=False)
                self.assertTrue(next(r for r in rows if r["name"] == "page-order")["failed"])

    def test_empty_open_is_not_an_open_failure(self):
        def outcome(data):
            with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, data)):
                return worker("worker", b"")

        rejected = outcome(b"malformed_index")
        self.assertEqual(rejected["reason"], "malformed_index")
        empty = outcome(b"empty 0 0")
        self.assertEqual(compare(rejected, rejected, self.refs), "blocked")
        self.assertEqual(compare(rejected, empty, self.refs), "wrong_page_count")
        self.assertIn("wrong_page_count", FAILURES)

    def test_whitespace_page_boundaries_and_blanks(self):
        result = describe(["a b\nc", ""])
        self.assertEqual(agreements(result, self.refs), {"mupdf_compact", "pdfium_compact"})
        self.assertIn("mupdf_lines", agreements(describe(["a\nbc", ""]), self.refs))
        self.assertFalse(agreements(describe(["ab", "c"]), self.refs))
        blank = describe([" ", "\r\n"])
        self.assertEqual(blank["status"], "blank")
        self.assertFalse(agreements(blank, {"mupdf": blank}))

    def test_gain_cannot_cancel_a_loss(self):
        rows = [dict(base=a, head=b, **self.refs)
                for a, b in [(self.text, self.blocked), (self.blocked, self.text)]]
        self.assertEqual(counts(rows, "base"), counts(rows, "head"))
        self.assertEqual([compare(r["base"], r["head"], self.refs) for r in rows],
                         ["lost_document", "new_document"])
        self.assertIn("lost_document", FAILURES)
        self.assertEqual(compare(self.text, self.refs["pdfium"], self.refs), "lost_agreement")

    def test_progress_text_changes_and_wrong_success(self):
        self.assertEqual(compare(self.blocked, dict(self.blocked, done=0), self.refs), "lost_pages")
        self.assertEqual(compare(dict(self.blocked, done=0), self.blocked, self.refs), "advanced")
        self.assertEqual(compare(describe(["x", ""]), describe(["y", ""]), self.refs), "changed_text")
        self.assertEqual(compare(describe(["x", ""]), self.text, self.refs), "better_agreement")
        self.assertEqual(compare(self.blocked, describe(["", ""]), self.refs), "wrong_blank_status")
        self.assertEqual(compare(self.blocked, describe(["abc"]), self.refs), "wrong_page_count")

    def test_worker_protocol_and_failures(self):
        for data in [b"", b"[]", b"[[true]]", b"[[-1]]", b"[[55296]]", b"extract 1 1", b"bad 0 0"]:
            with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, data)):
                self.assertEqual(worker("worker", b"")["status"], "protocol_error")
        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("worker", 1)):
            self.assertEqual(worker("worker", b"")["status"], "timeout")
        with patch("subprocess.run", return_value=subprocess.CompletedProcess([], -11)):
            self.assertEqual(worker("worker", b"")["status"], "crash")
        for failure in ("crash", "timeout", "protocol_error"):
            self.assertIn(compare(self.blocked, dict(status=failure), self.refs), FAILURES)

    def test_worker_compares_pre_tagged_and_pre_form_readers(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp)
            (source / "src").mkdir()
            for paths, marked, forms in ((False, False, False), (True, False, False),
                                         (True, True, False), (True, True, True)):
                (source / "src/instructions.blood").write_text("PathScope" if paths else "")
                (source / "src/page_text.blood").write_text("Marked(" * marked + "XObject(" * forms)
                code = adapter_source(source, tagged=marked)
                self.assertNotIn("@", code)
                self.assertNotIn("flate_eol", code)
                self.assertIn('.Unsupported => "unsupported_operator"', code)
                self.assertEqual(".PathScope" in code, paths)
                for match in (".Marked(", ".ActualText(", "extract_tagged("):
                    self.assertEqual(match in code, marked)
                for match in (".XObject(", ".Form(", ".Cycle(", ".DepthLimit(", ".InvocationLimit("):
                    self.assertEqual(match in code, forms)

    def test_worker_reason_vocabulary(self):
        source = Path(__file__).with_name("adapter.blood.in").read_text()
        labels = set(re.findall(r'"([a-z_0-9]+)"', source))
        self.assertEqual(labels, diagnostics.STAGE.keys())
        for reason, stage in diagnostics.STAGE.items():
            payload = reason.encode() if stage == "open" else json.dumps([reason]).encode()
            with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, payload)):
                doc = worker("worker", b"")
            self.assertEqual((doc["status"], doc["reason"]), (stage, reason))

    def test_worker_continues_past_errors_without_returning_partial_text(self):
        output = b'[[65],"flate","font_metadata","missing_map",[66],[]]'
        with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, output)):
            doc = worker("worker", b"")
        self.assertEqual((doc["status"], doc["pages"], doc["done"]), ("decode", 6, 3))
        self.assertNotIn("raw", doc)
        self.assertEqual(doc["reason"], "flate")
        self.assertEqual([p["reason"] for p in doc["page_results"][1:4]], ["flate", "font_metadata", "missing_map"])
        self.assertEqual([p["status"] for p in doc["page_results"]],
                         ["nonempty", "decode", "extract", "mapping", "nonempty", "blank"])
        self.assertEqual(doc["page_results"][4]["raw"], describe(["B"])["raw"])
        self.assertNotIn('"B"', json.dumps(doc))
        for data in (b'["bogus"]', b'["open"]', b'["malformed_index"]', b"font_metadata", b'[null]', b'[1]', b'["flate",[true]]',
                     b'[[65],[55296]]', b"decode 4 2"):
            with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, data)):
                self.assertEqual(worker("worker", b"")["status"], "protocol_error")

    def test_page_loss_cannot_hide_behind_gain_on_same_document(self):
        refs = {name: describe(["xyz", "abc", ""]) for name in self.refs}
        error = {"status": "extract", "reason": "font_metadata"}
        old = describe([error, "abc", ""])
        new = describe(["xyz", error, ""])
        row = compare_file({"sha256": "c" * 64}, old, new, refs)
        self.assertEqual([p["change"] for p in row["pages"]], ["new_page", "lost_page", "unchanged"])
        report = make_report([row], [], "before", "after", False, False)
        self.assertTrue(report["failed"])
        self.assertEqual(report["page_totals"]["head"], report["page_totals"]["base"])
        self.assertEqual(report["page_totals"]["head"]["both_raw"], 1)
        self.assertEqual(report["page_totals"]["head"]["total"], 3)
        self.assertEqual(report["totals"]["head"]["nonempty"], 0)
        self.assertIn("1 (33.3%)", summary(report))
        self.assertIn("page 2", summary(report))
        self.assertIn("| extract | font metadata | 1 | +0 | 1 | +0 |", summary(report))
        self.assertEqual(report["failures"]["base"]["partial"]["after_error"], 1)
        self.assertEqual(report["failures"]["head"]["partial"]["after_error"], 0)
        self.assertNotIn("xyz", str(report))

    def test_partial_text_and_reference_changes_are_checked_by_page(self):
        error = {"status": "mapping", "reason": "unmapped"}

        def result(old, new):
            row = compare_file({}, describe([old, error]), describe([new, error]), self.refs)
            return row["pages"][0]["change"], make_report([row], [], "a", "b", True, True)["failed"]

        self.assertEqual(result("abc", "a b c"), ("lost_agreement", True))
        self.assertEqual(result("x", "y"), ("changed_text", True))
        self.assertEqual(result("x", "abc"), ("better_agreement", False))
        self.assertEqual(result(error, ""), ("wrong_blank_status", True))
        self.assertEqual(result(error, "abc"), ("new_page", False))

    def test_reference_denominator_includes_unopened_and_fatal_files(self):
        rejected = dict(status="open", reason="object_load", pages=0, done=0)
        for new in (rejected, {"status": "timeout"}, describe(["abc"])):
            row = compare_file({}, rejected, new, self.refs)
            report = make_report([row], [], "a", "b", False, False)
            self.assertEqual(report["failed"], new != rejected)
            self.assertEqual(report["page_totals"]["base"]["unopened"], 2)
            self.assertEqual(report["page_totals"]["head"]["failed"], 2)
            self.assertEqual(report["totals"]["head"]["failed"], 1)
            self.assertEqual(report["totals"]["head"].get("completed_pages", 0), 0)
            self.assertEqual(len(row["pages"]), 2)
        with self.assertRaises(ValueError):
            compare_file({}, rejected, rejected, dict(self.refs, pdfium=describe(["abc"])))
