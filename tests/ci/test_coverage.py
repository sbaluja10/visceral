"""Verify scoring and the badge branch without publishing any remote data."""
from contextlib import chdir, nullcontext
from copy import deepcopy
from hashlib import sha256
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
import unittest
from unittest.mock import MagicMock, Mock, patch
from xml.etree import ElementTree

from tests.ci import coverage_scope, full_characters, full_corpus, full_inputs, full_truth, publish
from tests.ci.publish import git
from tests.text_corpus import diagnostics, runner


def sample(revision):
    def totals(n):
        return {"total": n, "nonempty": 10, "blank": 1, "failed": n - 11, "unopened": 0,
                "both_lines": 1, "both_compact": 2}
    documents = dict(totals(11597), readers_agree=3)
    known = {key: dict(full_truth.empty(), cases=n, exact=n, reference=size, output=size)
             for key, (n, size) in full_truth.EXPECTED.items()}
    characters = full_characters.empty()
    for counts in characters.values():
        counts.update(pages=11, raw_reference=100, raw_output=100, raw_edits=5,
                      lines_reference=98, lines_output=98, lines_edits=4,
                      compact_reference=90, compact_output=90, compact_edits=1)
    return dict(revision=revision, run=1, membership=full_inputs.MEMBERSHIP,
                characters=characters, rapidfuzz=full_characters.VERSION,
                documents=documents, pages=totals(116272), known_text=known,
                first_errors={"extract": 11586},
                failures=dict(first={"font_metadata": 11586}, pages={"font_metadata": 116261},
                              partial=diagnostics.empty()["partial"]),
                invoice_controls=1000, references=full_corpus.VERSIONS)


class KnownText(unittest.TestCase):
    def test_source_check_requires_visible_ink_inside_the_word_box(self):
        mupdf, pdfium = MagicMock(), Mock()
        page = Mock()
        page.get_text.return_value = [(0, 0, 1, 1, word) for word in ("Abstract", "text", "Stream:")]
        rect = mupdf.Rect.return_value.__mul__.return_value
        bitmap = Mock(width=2, height=2, stride=2)
        with patch.dict("sys.modules", {"pymupdf": mupdf, "pypdfium2": pdfium}):
            for bounds, pixels in (((0, 0, 2, 2), b"\xff" * 4), ((0, 0, 3, 2), b"\x00" * 4)):
                mupdf.open.return_value = nullcontext([page])
                pdfium.PdfDocument.return_value = nullcontext([page])
                page.render.return_value = bitmap
                rect.irect, bitmap.buffer = bounds, pixels
                with self.subTest(bounds=bounds), self.assertRaisesRegex(ValueError, "outside page or without ink"):
                    full_truth.verify_printed(b"pdf", "9000", "text")
        self.assertEqual(bitmap.close.call_count, 2)

    def test_generated_control_rejects_worker_failure_or_extra_pages(self):
        with patch.dict("sys.modules", {"rapidfuzz.distance": Mock()}), \
                patch.object(full_truth, "layouts", return_value=[(b"pdf", "expected")]), \
                patch.object(runner, "worker") as worker:
            worker.return_value = {"status": "timeout"}
            with self.assertRaisesRegex(ValueError, "timeout"):
                full_truth.measure("worker", None)

            def extra_page(*args, page_text, **kwargs):
                page_text.extend(["expected", "unexpected"])
                return runner.describe(page_text)

            worker.side_effect = extra_page
            with self.assertRaisesRegex(ValueError, "extra page"):
                full_truth.measure("worker", None)

    def test_html_is_the_answer_and_pdf_boundaries_are_independent(self):
        source = ('<p id="section-abstract-1">A &amp; B<a href="#">¶</a></p>'
                  '<p id="section-abstract-2"><em>file</em></p><p>unrelated</p>')
        expected = full_truth.html_abstract(source)
        self.assertEqual(expected, "A&Bfile")
        for number, stop in (("9000", "Stream:"), ("9239", "IESG Note")):
            self.assertEqual(full_truth.abstract("Title Abstract A & B\nﬁle " + stop + " abc", number), expected)
            self.assertEqual(full_truth.abstract("AbstractWRONG" + stop, number), "WRONG")
            self.assertEqual(full_truth.abstract("Abstract" + expected, number), "")
            self.assertEqual(full_truth.abstract(expected + stop, number), "")
        with self.assertRaises(ValueError):
            full_truth.html_abstract("<p>Other text</p>")

    def test_known_text_missing_results_keep_their_full_weight(self):
        counts = full_truth.empty()
        for actual in ("abc", "", "ab"):
            full_truth.record(counts, "abc", actual, lambda a, b: abs(len(a) - len(b)))
        self.assertEqual(counts, dict(cases=3, exact=1, missing=1, reference=9, output=5, edits=4))
        data = sample("a" * 40)
        data["known_text"]["abstracts"].update(exact=9, missing=1, edits=423, output=3058)
        publish.validate(data)
        self.assertIn("| RFC abstracts | 9 / 10 | 1 | 423 | 3,481 | 87.85% |",
                      publish.known_text_table(data))

    def test_untrusted_inputs_incomplete_data_and_prior_reports(self):
        with patch("subprocess.check_output", return_value=b"changed"):
            with self.assertRaisesRegex(ValueError, "Changed RFC"):
                full_truth.fetch("9000", "html", "0" * 64)
        data = sample("a" * 40)
        del data["known_text"], data["documents"]["readers_agree"]
        publish.validate(data, historical=True)
        with self.assertRaises(ValueError):
            publish.validate(data)
        for key, value in (("reference", 1), ("cases", 9), ("missing", 1), ("edits", -1),
                           ("exact", True), ("text", "private"), ("output", 100)):
            data = sample("b" * 40)
            data["known_text"]["abstracts"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                publish.validate(data)
        data = sample("a" * 40)
        data["documents"]["readers_agree"] = 0
        with self.assertRaisesRegex(ValueError, "reference agreement"):
            publish.validate(data)


class CharacterAgreement(unittest.TestCase):
    def test_measure_keeps_only_digests_and_counts(self):
        text = "ephemeral"
        data = b"fixture"
        key = sha256(data).hexdigest()
        decoded = json.dumps([list(map(ord, text)), "unmapped", []]).encode()
        refs = {name: [text, "ignored", "x"] for name in runner.REFERENCES}
        native = Mock()
        native.Levenshtein.distance.side_effect = lambda a, b: abs(len(a) - len(b))
        with TemporaryDirectory() as directory, patch.dict("sys.modules", {"rapidfuzz.distance": native}), \
                patch.object(runner, "reference_pages", return_value=refs), \
                patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, decoded)):
            root = Path(directory)
            (root / key).write_bytes(data)
            row = full_corpus.measure((root, key, "tex"))
        self.assertEqual(row["head"], runner.describe([text, {"status": "mapping", "reason": "unmapped"}, ""]))
        for counts in row["characters"].values():
            self.assertEqual((counts["pages"], counts["raw_reference"], counts["raw_edits"]), (2, 10, 1))
        self.assertNotIn(text, json.dumps(row))
        self.assertNotIn("ignored", json.dumps(row))

    def test_score_successful_pages_in_place_including_blanks_and_after_errors(self):
        # Known unit costs keep the offline suite independent of native libraries.
        costs = {("a b\r\n", "ab"): 3, ("a b", "ab"): 1, ("ab", "ab"): 0,
                 ("🙂", ""): 1, ("", "x"): 1, ("é", "x"): 1}
        pages = ["ab", {"status": "extract"}, "", "x"]
        references = dict(mupdf=["a b\r\n", "skip", "🙂", ""],
                          pdfium=["ab", "skip", {"status": "unicode_error"}, "é"])
        result = full_characters.count(pages, references, lambda a, b: costs[a, b])
        self.assertEqual(result["mupdf"], dict(pages=3, unavailable=0,
                         raw_reference=6, raw_output=3, raw_edits=5,
                         lines_reference=4, lines_output=3, lines_edits=3,
                         compact_reference=3, compact_output=3, compact_edits=2))
        self.assertEqual(result["pdfium"], dict(pages=2, unavailable=1,
                         raw_reference=3, raw_output=3, raw_edits=1,
                         lines_reference=3, lines_output=3, lines_edits=1,
                         compact_reference=3, compact_output=3, compact_edits=1))
        with self.assertRaises(ValueError):
            full_characters.count(pages[:-1], references, lambda a, b: 0)

    def test_character_totals_preserve_page_boundaries_and_weight_by_length(self):
        refs = {name: ["a" * 99, "b"] for name in runner.REFERENCES}
        counts = full_characters.count(["a" * 99 + "b", ""], refs, lambda a, b: abs(len(a) - len(b)))
        report = sample("a" * 40)
        report["characters"] = counts
        table = "\n".join(publish.character_table(report))
        self.assertIn("| PyMuPDF | Verbatim | 2 | 100 | 2.00% | 98.00% |", table)

    def test_zero_denominator_and_insertions_above_reference_length(self):
        report = sample("a" * 40)
        report["characters"] = full_characters.count(["abcd"], {"mupdf": [""], "pdfium": ["a"]},
                                                       lambda a, b: len(b) - len(a))
        table = "\n".join(publish.character_table(report))
        self.assertIn("| PyMuPDF | Verbatim | 4 | 0 | n/a | n/a |", table)
        self.assertIn("| PDFium | Without whitespace | 3 | 1 | 300.00% | 0.00% |", table)

    def test_reject_missing_or_inconsistent_counts_and_read_history(self):
        old = sample("a" * 40)
        del old["characters"], old["rapidfuzz"]
        publish.validate(old, historical=True)
        with self.assertRaises(ValueError):
            publish.validate(old)
        for key, value in (("pages", 9), ("raw_reference", -1), ("raw_edits", True),
                           ("lines_edits", 7), ("compact_reference", 45), ("raw_edits", 202),
                           ("text", "private"), ("unavailable", 1), ("raw_output", 99)):
            data = sample("b" * 40)
            data["characters"]["pdfium"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                publish.validate(data)
        data = sample("b" * 40)
        with patch.dict(os.environ, GITHUB_REPOSITORY="test/demo"):
            self.assertIn("| PDFium | Without whitespace | 1 | 90 | 1.11% | 98.89% |", publish.report_md(data, old))


class Coverage(unittest.TestCase):
    def setUp(self):
        ref = runner.describe(["hello", "world"])
        self.row = dict(sha256="0" * 64, mupdf=ref, pdfium=deepcopy(ref))

    def test_page_after_error(self):
        docs, pages = full_corpus.score(dict(self.row, head=runner.describe([{"status": "extract"}, "world"])))
        self.assertEqual((docs["failed"], docs["both_raw"]), (1, 0))
        self.assertEqual((pages["nonempty"], pages["both_raw"], pages["failed"]), (1, 1, 1))

    def test_reference_ceiling_requires_nonempty_output_and_two_readable_references(self):
        for actual, expected in ((runner.describe(["other", "output"]), 1),
                                 (runner.describe(["", ""]), 0), (dict(status="open"), 0)):
            docs, _ = full_corpus.score(dict(self.row, head=actual))
            self.assertEqual(docs["readers_agree"], expected)
        self.row["pdfium"] = runner.describe([{"status": "unicode_error"}, "world"])
        docs, _ = full_corpus.score(dict(self.row, head=self.row["mupdf"]))
        self.assertEqual(docs["readers_agree"], 0)

    def test_matching_blank_references_cannot_earn_a_whole_pdf_match(self):
        blank = runner.describe(["", " "])
        docs, _ = full_corpus.score(dict(self.row, head=self.row["mupdf"], mupdf=blank, pdfium=blank))
        self.assertEqual((docs["nonempty"], docs["both_lines"], docs["readers_agree"]), (1, 0, 0))

    def test_first_reason_page_reasons_and_partial_progress(self):
        ref = runner.describe(["a", "", "c", "d"])
        failures = diagnostics.empty()
        first = {"status": "extract", "reason": "cmap_range"}
        last = {"status": "mapping", "reason": "missing_map"}
        for result in (runner.describe([first, "", "c", last]), runner.describe(["a", "", "c", last]),
                       dict(status="open", reason="page_tree", pages=0, done=0)):
            full_corpus.score(dict(self.row, head=result, mupdf=ref, pdfium=ref), failures)
        self.assertEqual(failures["first"], dict(cmap_range=1, missing_map=1, page_tree=1))
        self.assertEqual(failures["pages"], dict(cmap_range=1, missing_map=2, page_tree=4))
        self.assertEqual(failures["partial"], dict(documents=2, nonempty_pages=3, after_error=1, one_failed_page=1))

    def test_first_publication_after_a_legacy_report_and_reason_changes(self):
        data = sample("a" * 40)
        previous = sample("b" * 40)
        previous.pop("failures")
        with patch.dict(os.environ, GITHUB_REPOSITORY="test/demo"):
            self.assertIn("font metadata | 11,586 | —", publish.report_md(data, previous))
            previous = sample("b" * 40)
            previous["failures"]["first"] = {"cmap_range": 11586}
            previous["failures"]["pages"] = {"cmap_range": 116261}
            self.assertIn("cmap range | 0 | -11,586 | 0 | -116,261", publish.report_md(data, previous))

    def test_inconsistent_or_untrusted_diagnostics_cannot_publish(self):
        for field, bad in (("first", {"private data": 11586}), ("pages", {"font_metadata": 1}),
                           ("extra", "private data"), ("partial", None),
                           ("pages", {"font_metadata": 11585, "cmap_range": 104676}),
                           ("first", {"unmapped": 11586}), ("first", {"page_tree": 11586}),
                           ("partial", dict(documents=0, nonempty_pages=1, after_error=0, one_failed_page=0)),
                           ("partial", dict(documents=1, nonempty_pages=1, after_error=2, one_failed_page=0))):
            data = sample("a" * 40)
            data["failures"][field] = bad
            with self.assertRaises(ValueError):
                publish.validate(data)

    def test_unopened_and_blank(self):
        docs, pages = full_corpus.score(dict(self.row, head={"status": "open", "pages": 0}))
        self.assertEqual((docs["failed"], pages["failed"], pages["total"]), (1, 2, 2))
        docs, pages = full_corpus.score(dict(self.row, head=runner.describe(["", " "])))
        self.assertEqual((docs["nonempty"], docs["blank"], pages["blank"]), (0, 1, 2))

    def test_reference_error_never_earns_agreement(self):
        self.row["pdfium"] = runner.describe([{"status": "unicode_error"}, "world"])
        docs, pages = full_corpus.score(dict(self.row, head=self.row["mupdf"]))
        self.assertEqual((docs["both_raw"], docs["mupdf_raw"], pages["both_raw"]), (0, 1, 1))

    def test_reject_incomplete_results(self):
        for result in [runner.describe(["truncated"]), {"status": "timeout"}, {"status": "crash"}]:
            with self.assertRaises(ValueError):
                full_corpus.score(dict(self.row, head=result))
        for key, bad in [("total", 100), ("blank", -1), ("nonempty", 5), ("both_raw", 11)]:
            data = sample("a" * 40)
            data["documents"][key] = bad
            with self.assertRaises(ValueError):
                publish.validate(data)

    def test_reject_changed_samples_and_missing_controls(self):
        for field, value in (("membership", "0" * 64), ("invoice_controls", 999), ("references", {})):
            data = sample("a" * 40)
            data[field] = value
            with self.assertRaises(ValueError):
                publish.validate(data)

    def test_profile_changes_are_explicit_in_the_full_report(self):
        old = sample("a" * 40)
        new = dict(old, revision="b" * 40, wide_simple_codespace=True)
        with patch.dict(os.environ, GITHUB_REPOSITORY="test/demo"):
            self.assertNotIn("wide simple-font", publish.report_md(old))
            self.assertIn("wide simple-font codespace repair", publish.report_md(new))
            self.assertIn("profile changed", publish.report_md(new, old))
            self.assertNotIn("profile changed", publish.report_md(new, new))
            both = dict(new, empty_cmap_blocks=True)
            self.assertIn("empty mapping blocks", publish.report_md(both, new))
            self.assertIn("profile changed", publish.report_md(both, new))
            self.assertIn("profile changed", publish.report_md(new, both))
            self.assertNotIn("empty mapping blocks", publish.report_md(new))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, empty_cmap_blocks=1))
            standard = dict(new, allow_standard_type1=True)
            self.assertIn("StandardEncoding", publish.report_md(standard))
            self.assertIn("profile changed", publish.report_md(standard, new))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, allow_standard_type1=1))
            symbolic = dict(new, allow_standard_symbolic=True)
            self.assertIn("bare Symbol and ZapfDingbats", publish.report_md(symbolic))
            self.assertIn("profile changed", publish.report_md(symbolic, standard))
            self.assertNotIn("ZapfDingbats", publish.report_md(standard))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, allow_standard_symbolic=1))
            gaps = dict(new, allow_tounicode_gaps=True)
            self.assertIn("explicit encoding for ToUnicode gaps", publish.report_md(gaps))
            self.assertIn("profile changed", publish.report_md(gaps, new))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, allow_tounicode_gaps=1))
            recovery = dict(new, allow_path_recovery=True)
            self.assertIn("path recovery", publish.report_md(recovery))
            self.assertIn("profile changed", publish.report_md(recovery, new))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, allow_path_recovery=1))
            confirmed = dict(new, allow_confirmed_winansi=True)
            self.assertIn("Type1C-confirmed WinAnsi", publish.report_md(confirmed))
            self.assertIn("profile changed", publish.report_md(confirmed, new))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, allow_confirmed_winansi=1))
            hybrid = dict(new, allow_hybrid=True)
            self.assertIn("hybrid indexes", publish.report_md(hybrid))
            self.assertIn("profile changed", publish.report_md(hybrid, new))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, allow_hybrid=1))
            linear = dict(new, allow_linearized=True)
            self.assertIn("linearized tables and streams", publish.report_md(linear))
            self.assertIn("profile changed", publish.report_md(linear, new))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, allow_linearized=1))
            row_start = dict(linear, allow_linearized_row_start=True)
            self.assertIn("classic /T at row start", publish.report_md(row_start))
            self.assertIn("profile changed", publish.report_md(row_start, linear))
            with self.assertRaises(ValueError):
                publish.report_md(dict(linear, allow_linearized_row_start=1))
            descriptor = dict(new, allow_missing_descriptor_type=True)
            self.assertIn("omitted descriptor Type", publish.report_md(descriptor))
            self.assertIn("profile changed", publish.report_md(descriptor, new))
            self.assertNotIn("profile changed", publish.report_md(descriptor, descriptor))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, allow_missing_descriptor_type=1))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, wide_simple_codespace="false"))
            for option, label in (("bmp_identity_holes", "unmapped surrogate rows"),
                                  ("empty_cmap_pair", "empty one-byte CMap pair"),
                                  ("allow_ec_typewriter", "EC Typewriter"),
                                  ("allow_short_mapsto", "short mapsto"),
                                  ("allow_ts1", "pdfTeX TS1"),
                                  ("allow_pstricks_bullet", "PSTricks bullet"),
                                  ("allow_glyph_sequences", "Adobe glyph sequences"),
                                  ("allow_adobe_cid", "Adobe CID maps"),
                                  ("font_path_cmap_name", "font path CMapName headers"),
                                  ("allow_flate_lf_before_eol", "Flate LF before LF/CRLF"),
                                  ("large_cmap_dict", "CMap wrapper capacities through 256"),
                                  ("legacy_cmap_wrapper", "legacy CMap wrappers"),
                                  ("supplementary_carry", "supplementary range carry"),
                                  ("legacy_cid_info", "legacy CIDSystemInfo headers")):
                enabled = dict(new, **{option: True})
                self.assertIn(label, publish.report_md(enabled, new))
                self.assertIn("profile changed", publish.report_md(enabled, new))
                self.assertNotIn(label, publish.report_md(new))
                with self.assertRaises(ValueError):
                    publish.report_md(dict(new, **{option: 1}))
            counted = dict(new, counted_flate_eol=True)
            self.assertNotIn("counted Flate", publish.report_md(new))
            self.assertIn("counted Flate line endings (LF, CRLF or CR)", publish.report_md(counted))
            self.assertIn("profile changed", publish.report_md(counted, new))
            self.assertNotIn("profile changed", publish.report_md(counted, counted))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, counted_flate_eol=1))

    def test_distinguish_whole_corpus_from_extracted_outputs(self):
        self.assertEqual(publish.percent(0, 0), "n/a")
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "test/demo"}):
            report = publish.report_md(sample("a" * 40))
        self.assertIn("1 of 10 PDFs with text (10.00%)", report)
        self.assertIn("0.01% of all 11,597 PDFs", report)

    def test_publish_and_replay_in_disposable_local_repository(self):
        with TemporaryDirectory() as temp, chdir(temp), patch.dict(os.environ, {
                "GITHUB_REPOSITORY": "test/demo", "GITHUB_STEP_SUMMARY": str(Path(temp) / "report.md")}):
            git("init", "--bare", "-q", "repo.git")
            git("init", "-qb", "main", "work")
            with chdir("work"):
                git("remote", "add", "origin", "../repo.git")
                for title in ("first", "second"):
                    git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                        "commit", "--allow-empty", "-qm", title)
                git("push", "-q", "origin", "main")
                first, second = git("rev-parse", "HEAD^"), git("rev-parse", "HEAD")
                legacy = sample(first)
                legacy.pop("failures")
                with self.assertRaises(ValueError):
                    publish.publish(legacy)
                for rev in (first, second, first, second):
                    result = sample(rev)
                    result["characters"]["pdfium"]["compact_edits"] = 2
                    publish.publish(result)
                    publish.publish(dict(legacy, revision=rev))
                self.assertEqual(git("rev-list", "--count", "origin/pdf-coverage"), "2")
                self.assertEqual(git("rev-parse", "origin/main"), second)
                self.assertEqual(json.loads(git("show", "origin/pdf-coverage:summary.json"))["revision"], second)
                self.assertIn(first[:12], git("show", "origin/pdf-coverage:README.md"))
                for file in ("documents.svg", "pages.svg", "agreement.svg"):
                    svg = ElementTree.fromstring(git("show", "origin/pdf-coverage:" + file))
                    self.assertIn(second[:7], svg.get("aria-label"))
                    if file == "agreement.svg":
                        self.assertIn("Whole PDF match 10.00%", svg.get("aria-label"))
                        self.assertIn("PyMuPDF chars 98.89%", svg.get("aria-label"))
                        self.assertIn("PDFium chars 97.78%", svg.get("aria-label"))


class CoverageScope(unittest.TestCase):
    def test_workflow_installs_pinned_requirements_from_the_measured_checkout(self):
        workflow = (runner.ROOT / ".github/workflows/full-corpus.yml").read_text()
        step = workflow.split("      - id: dependencies\n        run: |\n")[1].split("      - name:")[0]
        # Exercise the actual install step offline. The stub checks that the manifest exists.
        script = 'python() { echo "$@"; test -f "${!#}"; }\n' + dedent(step)
        legacy = "benchmarks/documents/requirements.txt"
        current = "tests/ci/full-requirements.txt"
        with TemporaryDirectory() as temp, chdir(temp):
            output = Path(temp) / "output"

            def install(revision):
                output.write_text("")
                env = dict(os.environ, GITHUB_OUTPUT=str(output), EXPECTED=revision, GITHUB_SHA="tip")
                return subprocess.check_output(["bash", "-ec", script], text=True, env=env).strip()

            Path(legacy).parent.mkdir(parents=True)
            Path(legacy).touch()
            pip = "-m pip install --require-hashes --only-binary=:all: -r "
            self.assertEqual(install("old"), pip + legacy)
            self.assertEqual(output.read_text(), "")
            with self.assertRaises(subprocess.CalledProcessError):
                install("tip")
            Path(current).parent.mkdir(parents=True)
            Path("tests/ci/full_characters.py").touch()
            with self.assertRaises(subprocess.CalledProcessError):
                install("recent")
            Path(current).touch()
            for revision in ("recent", "tip"):
                self.assertEqual(install(revision), pip + current)
                self.assertEqual(output.read_text(), "publish=true\n")

    def test_relevant_inputs_and_unrelated_changes(self):
        for path in ("src/font.blood", "package.blood", "package.lock", "tests/text_corpus/adapter.blood.in",
                     "fixtures/synthetic/hello.pdf", "tests/corpus/runner.py", "tests/corpus/generate.py",
                     "tests/ci/packages.json", "tests/ci/full_corpus.py", "tests/ci/full_inputs.py",
                     "tests/ci/full_characters.py", "tests/ci/full-requirements.txt",
                     "tests/ci/full_truth.py", "tests/ci/rfc_sources.json",
                     "tests/ci/publish.py", ".github/workflows/full-corpus.yml", ".github/actions/blood/action.yml",
                     "benchmarks/documents/requirements.txt"):
            self.assertTrue(coverage_scope.relevant(path), path)
        for path in ("LICENSE", "README.md", "docs/specification.md", "tests/text_corpus/README.md",
                     "playground/app.js", "tests/review/calibration.py", ".github/workflows/review.yml"):
            self.assertFalse(coverage_scope.relevant(path), path)

    def test_manual_missing_baseline_and_changes_beyond_file_limits(self):
        with patch.object(coverage_scope.subprocess, "check_output") as diff:
            self.assertTrue(coverage_scope.needs_measurement("tip", ""))
            diff.assert_not_called()
            diff.return_value = b"doc\nx.md\0" * 500
            self.assertFalse(coverage_scope.needs_measurement("tip", "base"))
            diff.return_value += b"src/parser.blood\0"
            self.assertTrue(coverage_scope.needs_measurement("tip", "base"))
            self.assertIn("--no-renames", diff.call_args.args[0])
            diff.side_effect = subprocess.CalledProcessError(128, "git")
            self.assertTrue(coverage_scope.needs_measurement("tip", "base"))
