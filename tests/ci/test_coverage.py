"""Verify scoring and the badge branch without publishing any remote data."""
from contextlib import chdir
from copy import deepcopy
from hashlib import sha256
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from xml.etree import ElementTree

from tests.ci import coverage_scope, full_characters, full_corpus, full_inputs, publish
from tests.ci.publish import git
from tests.text_corpus import diagnostics, runner


def sample(revision):
    def totals(n):
        return {"total": n, "nonempty": 10, "blank": 1, "failed": n - 11, "unopened": 0,
                "both_lines": 1, "both_compact": 2}
    characters = full_characters.empty()
    for counts in characters.values():
        counts.update(pages=11, raw_reference=100, raw_output=100, raw_edits=5,
                      lines_reference=98, lines_output=98, lines_edits=4,
                      compact_reference=90, compact_output=90, compact_edits=1)
    return dict(revision=revision, run=1, membership=full_inputs.MEMBERSHIP,
                characters=characters, rapidfuzz=full_characters.VERSION,
                documents=totals(11597), pages=totals(116272),
                first_errors={"extract": 11586},
                failures=dict(first={"font_metadata": 11586}, pages={"font_metadata": 116261},
                              partial=diagnostics.empty()["partial"]),
                invoice_controls=1000, references=full_corpus.VERSIONS)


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
            confirmed = dict(new, allow_confirmed_winansi=True)
            self.assertIn("Type1C-confirmed WinAnsi", publish.report_md(confirmed))
            self.assertIn("profile changed", publish.report_md(confirmed, new))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, allow_confirmed_winansi=1))
            descriptor = dict(new, allow_missing_descriptor_type=True)
            self.assertIn("omitted descriptor Type", publish.report_md(descriptor))
            self.assertIn("profile changed", publish.report_md(descriptor, new))
            self.assertNotIn("profile changed", publish.report_md(descriptor, descriptor))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, allow_missing_descriptor_type=1))
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, wide_simple_codespace="false"))
            for option, label in (("bmp_identity_holes", "unmapped surrogate rows"),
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
    def test_relevant_inputs_and_unrelated_changes(self):
        for path in ("src/font.blood", "package.blood", "package.lock", "tests/text_corpus/adapter.blood.in",
                     "fixtures/synthetic/hello.pdf", "tests/corpus/runner.py", "tests/corpus/generate.py",
                     "tests/ci/packages.json", "tests/ci/full_corpus.py", "tests/ci/full_inputs.py",
                     "tests/ci/full_characters.py", "tests/ci/full-requirements.txt",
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
