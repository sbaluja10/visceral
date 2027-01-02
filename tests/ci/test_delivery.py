"""Agent handoff tests use local paths and a T3 pull_request_read snapshot."""
from contextlib import redirect_stdout
from io import StringIO
import json
import unittest
from unittest.mock import patch

from tests.ci import delivery, preflight, verify_merge

HEAD = "a" * 40
URL = "https://github.com/sbaluja10/visceral/pull/8"
REPORT = URL + "#issuecomment-42"


class Delivery(unittest.TestCase):
    def test_only_known_non_parser_paths(self):
        docs = ["README.md", "docs/crawler.md"]
        self.assertTrue(preflight.in_scope(docs))
        self.assertTrue(preflight.in_scope(["tests/ci/preflight.py", ".github/workflows/main.yml",
                                                "playground/style.css", "AGENTS.md", "python/README.md"]))
        self.assertFalse(preflight.in_scope([]))
        for path in ("src/reader.blood", "src/unexpected.md", "package.blood", "package.lock",
                     ".github/actions/blood/action.yml", "Makefile", "unknown", "docs/new.blood",
                     "tests/new.blood", "docs/../src/x", "docs/bad\npath", "python/hatch_build.py"):
            with self.subTest(path=path):
                self.assertFalse(preflight.in_scope(docs + [path]))

    def setUp(self):
        self.runs = [dict(name=name, status="success") for name in sorted(verify_merge.CI_JOBS)]
        self.runs.append(dict(name="Astra approval", status="success", url=REPORT))
        self.pr = dict(url=URL, number=8, repository="sbaluja10/visceral", author="sbaluja10",
                       headBranch="docs/a", baseBranch="main", state="open", isDraft=True,
                       headSha=HEAD, mergeability="mergeable", unresolvedThreads=0,
                       checks=dict(failed=[], pending=0, passed=len(self.runs)), checkRuns=self.runs)

    def decide(self, **changes):
        return delivery.next_action(self.pr | changes, HEAD, "docs/a", REPORT)

    def test_exact_report_and_all_jobs_required_on_every_transition(self):
        self.assertEqual(self.decide(), "ready")
        self.assertEqual(self.decide(isDraft=False), "merge")
        for change in [dict(author="other"), dict(headBranch="other"), dict(baseBranch="release"),
                       dict(repository="other/repo"), dict(url=URL+"1"), dict(headSha="b"*40),
                       dict(state="closed"), dict(mergeability="unknown"), dict(unresolvedThreads=1),
                       dict(checks=dict(self.pr["checks"], incomplete=True)),
                       dict(checks=dict(self.pr["checks"], pending=1)),
                       dict(checkRuns=self.runs[:-1] + [dict(self.runs[-1], url=REPORT+"1")]),
                       dict(checkRuns=self.runs[:-1] + [self.runs[0]]), dict(checkRuns=[])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.decide(**change)

    def test_cli_rechecks_local_state_and_paths(self):
        def invoke(paths, git):
            args = ["delivery", "--head", HEAD, "--report", REPORT]
            with patch("sys.argv", args), patch("sys.stdin", StringIO(json.dumps(self.pr))), \
                    patch.object(preflight, "git", side_effect=git), \
                    patch.object(preflight, "changed_paths", return_value=paths), redirect_stdout(StringIO()) as out:
                delivery.main()
                return out.getvalue()

        clean = [HEAD.encode(), b"", b"docs/a", HEAD.encode()]
        self.assertEqual(invoke(["README.md"], clean), "ready\n")
        for index, wrong in [(0, b"wrong"), (1, b" M README.md"), (3, b"wrong")]:
            with self.assertRaises(SystemExit):
                invoke(["README.md"], clean[:index] + [wrong] + clean[index+1:])
        with self.assertRaises(SystemExit):
            invoke(["README.md", "src/removed.blood"], clean)

    def test_early_required_check_notifications_are_not_authorization(self):
        for index in range(len(self.runs)):
            remaining = self.runs[:index] + self.runs[index+1:]
            for state in ("pending", "failure", "cancelled", "skipped", "neutral", None):
                with self.assertRaises(ValueError):
                    self.decide(checkRuns=remaining + [dict(self.runs[index], status=state)])
            with self.assertRaises(ValueError):
                self.decide(checkRuns=remaining, checks=dict(pending=0, failed=[], passed=len(remaining)))
