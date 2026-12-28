"""Verify scoring and the badge branch without publishing any remote data."""
from contextlib import chdir
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from tests.ci import full_corpus, full_inputs, publish
from tests.ci.publish import git
from tests.text_corpus import runner


def sample(revision):
    def totals(n):
        return {"total": n, "nonempty": 10, "blank": 1, "failed": n - 11, "both_lines": 1, "both_compact": 2}
    return dict(revision=revision, run=1, membership=full_inputs.MEMBERSHIP,
                documents=totals(11597), pages=totals(116272),
                invoice_controls=1000, references=full_corpus.VERSIONS)


class Coverage(unittest.TestCase):
    def setUp(self):
        ref = runner.describe(["hello", "world"])
        self.row = dict(sha256="0" * 64, mupdf=ref, pdfium=deepcopy(ref))

    def test_page_after_error(self):
        docs, pages = full_corpus.score(dict(self.row, head=runner.describe([{"status": "extract"}, "world"])))
        self.assertEqual((docs["failed"], docs["both_raw"]), (1, 0))
        self.assertEqual((pages["nonempty"], pages["both_raw"], pages["failed"]), (1, 1, 1))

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
            with self.assertRaises(ValueError):
                publish.report_md(dict(new, wide_simple_codespace="false"))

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
                for rev in (first, second, first, second):
                    publish.publish(sample(rev))
                self.assertEqual(git("rev-list", "--count", "origin/pdf-coverage"), "2")
                self.assertEqual(git("rev-parse", "origin/main"), second)
                self.assertEqual(json.loads(git("show", "origin/pdf-coverage:summary.json"))["revision"], second)
                self.assertIn(first[:12], git("show", "origin/pdf-coverage:README.md"))
                for file in ("documents.svg", "pages.svg", "agreement.svg"):
                    svg = ElementTree.fromstring(git("show", "origin/pdf-coverage:" + file))
                    self.assertIn(second[:7], svg.get("aria-label"))
                    if file == "agreement.svg":
                        self.assertIn("10.00%", svg.get("aria-label"))
