"""Offline tests. No API calls and no GitHub credentials."""
import unittest
from unittest.mock import patch

from tests.ci import merge_queue as queue

HEAD, BASE, MERGE, TREE = ("a" * 40, "b" * 40, "c" * 40, "d" * 40)


class Queue(unittest.TestCase):
    def setUp(self):
        self.pr = dict(state="open", draft=False, base=dict(ref="main", repo={"id": 1}, sha=BASE),
                       head=dict(sha=HEAD, repo={"id": 1}), mergeable=True, merge_commit_sha=MERGE)
        self.commit = {"parents": [{"sha": BASE}, {"sha": HEAD}], "tree": {"sha": TREE}}
        self.tested = {"base": BASE, "candidate": MERGE, "tree": TREE}
        self.writes = []
        self.merged = True
        self.actual = self.commit
        fake = patch.object(queue, "api", self.api)
        fake.start()
        self.addCleanup(fake.stop)

    def api(self, path, *, method="GET", data=None):
        if method != "GET":
            self.writes.append((path, method, data))
            return {"merged": self.merged, "sha": "e" * 40}
        if path == "pulls/5":
            return self.pr
        if path == "git/ref/heads/main":
            return {"object": {"sha": BASE}}
        if path == "git/commits/" + MERGE:
            return self.commit
        if path == "git/commits/" + "e" * 40:
            return self.actual
        self.fail(path)

    def test_approved_head_and_exact_benchmark_revision(self):
        queue.merge("5", HEAD, self.tested)
        self.assertEqual(self.writes, [
            ("pulls/5/merge", "PUT", {"sha": HEAD, "merge_method": "merge"}),
            ("actions/workflows/full-corpus.yml/dispatches", "POST",
             {"ref": "main", "inputs": {"revision": "e" * 40}})])

    def test_branch_rules_refuse_merge(self):
        self.merged = False
        with self.assertRaisesRegex(RuntimeError, "refused"):
            queue.merge("5", HEAD, self.tested)
        self.assertEqual(len(self.writes), 1)

    def test_concurrent_merge_detected_and_actual_revision_measured(self):
        self.actual = dict(self.commit, tree={"sha": "f" * 40})
        with self.assertRaisesRegex(RuntimeError, "Already merged"):
            queue.merge("5", HEAD, self.tested)
        self.assertEqual(self.writes[-1][2]["inputs"]["revision"], "e" * 40)

    def test_reject_invalid_input(self):
        for pr, head in [("5/merge", HEAD), ("0", HEAD), ("5", HEAD[:8]), ("5", HEAD + " ")]:
            with self.assertRaises(ValueError):
                queue.snapshot(pr, head)
        self.assertFalse(self.writes)

    def test_draft_fork_closed_conflict_and_changed_head(self):
        for change in [dict(draft=True), dict(state="closed"), dict(mergeable=False),
                       dict(head=dict(sha=HEAD, repo={"id": 2})),
                       dict(head=dict(sha=BASE, repo={"id": 1})),
                       dict(base=dict(ref="other", repo={"id": 1}, sha=BASE))]:
            with patch.dict(self.pr, change), self.assertRaises(ValueError):
                queue.merge("5", HEAD, self.tested)
        self.assertFalse(self.writes)

    def test_reject_any_change_since_testing(self):
        for key in self.tested:
            with patch.dict(self.tested, {key: "f" * 40}), self.assertRaises(ValueError):
                queue.merge("5", HEAD, self.tested)
        self.assertFalse(self.writes)

    def test_stale_preview(self):
        self.commit["parents"].reverse()
        with self.assertRaises(ValueError):
            queue.merge("5", HEAD, self.tested)
        self.assertFalse(self.writes)

    def test_main_advanced(self):
        self.pr["base"]["sha"] = "f" * 40
        with self.assertRaises(ValueError):
            queue.merge("5", HEAD, self.tested)
        self.assertFalse(self.writes)
