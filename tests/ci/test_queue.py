"""Offline tests. No API calls and no GitHub credentials."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests.ci import merge_queue as queue

HEAD, BASE, MERGE, TREE = ("a" * 40, "b" * 40, "c" * 40, "d" * 40)
STACK = {"id": 42, "position": 1, "base": {"ref": "main", "sha": BASE}}
UUID = "630b9d5e-3f2a-4f7e-8b0c-2d5f9a8c1e42"
PENDING = {"status": "pending", "details": {"uuid": UUID, "expected_head_sha": HEAD,
                                           "merge_method": "merge", "merge_action": "direct_merge"}}


class Queue(unittest.TestCase):
    def setUp(self):
        self.pr = dict(state="open", draft=False, base=dict(ref="main", repo={"id": 1}, sha=BASE),
                       head=dict(sha=HEAD, repo={"id": 1}), mergeable=True)
        self.commit = {"parents": [{"sha": BASE}, {"sha": HEAD}], "tree": {"sha": TREE}}
        self.tested = {"base": BASE, "candidate": MERGE, "tree": TREE, "stack": "none"}
        self.run = dict(id=10, run_number=7, run_attempt=1, event="pull_request", head_sha=HEAD,
                        path=".github/workflows/ci.yml", repository={"id": 1}, head_repository={"id": 1},
                        display_title=f"PR #5 merge {MERGE} on {BASE}", status="completed", conclusion="success")
        self.runs = [self.run]
        workflow = (Path(__file__).resolve().parents[2] / queue.CI).read_text()
        names = [line.split(": ", 1)[1] for line in workflow.splitlines() if line.startswith("    name: ")]
        self.jobs = [dict(name=name, status="completed", conclusion="success") for name in names]
        self.workflows = {MERGE: TREE, BASE: TREE}
        self.responses = [PENDING, {"status": "merged", "details": {"sha": "e" * 40}}]
        self.writes = []
        self.merged = True
        self.actual = self.commit
        for fake in (patch.object(queue, "api", self.api), patch.dict(os.environ, GITHUB_SHA=BASE),
                     patch.object(queue.time, "sleep")):
            fake.start()
            self.addCleanup(fake.stop)

    def api(self, path, *, method="GET", data=None):
        if method != "GET":
            self.writes.append((path, method, data))
            if path == "pulls/5/merge-async":
                return self.responses.pop(0)
            return {"merged": self.merged, "sha": "e" * 40}
        if path == f"pulls/5/merge-async/{UUID}":
            return self.responses.pop(0)
        if path == "pulls/5":
            return self.pr
        if path == "git/ref/pull/5/merge":
            return {"object": {"sha": MERGE}}
        if path.startswith("contents/.github/workflows/ci.yml?ref="):
            return {"sha": self.workflows[path.split("=")[1]]}
        if path == f"actions/workflows/ci.yml/runs?event=pull_request&head_sha={HEAD}&per_page=100":
            return {"workflow_runs": self.runs}
        if path == "actions/runs/10/jobs?filter=latest&per_page=100":
            return {"jobs": self.jobs, "total_count": len(self.jobs)}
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

    def test_exact_pr_run_replaces_queue_ci(self):
        run = queue.tested_run("5", HEAD, self.tested)
        self.assertEqual(run, "10:1")
        queue.merge("5", HEAD, self.tested, run)
        self.assertEqual(len(self.writes), 2)

    def test_new_base_requires_its_own_preview_and_ci(self):
        new_base, new_preview = "f" * 40, "9" * 40
        self.workflows.update({new_base: TREE, new_preview: TREE})
        item = dict(self.tested, base=new_base, candidate=new_preview)
        self.assertEqual(queue.tested_run("5", HEAD, item), "fresh")
        self.run["display_title"] = f"PR #5 merge {new_preview} on {new_base}"
        self.assertEqual(queue.tested_run("5", HEAD, item), "10:1")

    def test_other_runs_cannot_authorize_reuse(self):
        for change in [dict(event="push"), dict(path=".github/workflows/other.yml"),
                       dict(head_repository={"id": 7}), dict(head_sha=BASE),
                       dict(display_title=f"PR #4 merge {MERGE} on {BASE}"),
                       dict(display_title=f"PR #5 merge {TREE} on {BASE}"),
                       dict(display_title=f"PR #5 merge {MERGE} on {TREE}")]:
            with self.subTest(change=change), patch.dict(self.run, change):
                self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")
        self.runs.clear()
        self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")

    def test_pr_cannot_replace_ci_or_use_an_obsolete_queue_definition(self):
        self.workflows[MERGE] = HEAD
        self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")
        self.workflows[HEAD] = MERGE
        with patch.dict(os.environ, GITHUB_SHA=HEAD), self.assertRaisesRegex(ValueError, "dispatch"):
            queue.tested_run("5", HEAD, self.tested)

    def test_never_fall_back_to_an_older_green_run(self):
        for result in ["failure", "cancelled", "skipped", None]:
            self.runs = [self.run, dict(self.run, run_number=8, id=11, conclusion=result)]
            with self.subTest(result=result), self.assertRaises(ValueError):
                queue.tested_run("5", HEAD, self.tested)

    def test_skip_failure_or_missing_job_blocks_reuse(self):
        for i, result in [(0, "skipped"), (1, "cancelled"), (6, "failure"), (7, "neutral"), (8, None)]:
            with patch.dict(self.jobs[i], conclusion=result), self.assertRaises(ValueError):
                queue.tested_run("5", HEAD, self.tested)
        self.jobs.pop()
        with self.assertRaises(ValueError):
            queue.tested_run("5", HEAD, self.tested)

    def test_run_rechecked_before_merge(self):
        for change in [dict(run_attempt=2), dict(status="in_progress"), dict(conclusion="failure"),
                       dict(display_title="old merge")]:
            with patch.dict(self.run, change), self.assertRaises(ValueError):
                queue.merge("5", HEAD, self.tested, "10:1")
        self.assertFalse(self.writes)

    def test_prepare_outputs_round_trip_on_both_paths(self):
        for runs, expected in [([self.run], "10:1"), ([], "fresh")]:
            self.runs = runs
            self.writes.clear()
            with TemporaryDirectory() as directory:
                output = Path(directory) / "output"
                env = dict(GITHUB_OUTPUT=str(output), PR_NUMBER="5", REVIEWED_HEAD=HEAD, GITHUB_REF="refs/heads/main")
                with patch.dict(os.environ, env), patch.object(queue.sys, "argv", ["queue", "prepare"]):
                    queue.main()
                    values = dict(line.split("=", 1) for line in output.read_text().splitlines() if not line.endswith("="))
                    self.assertEqual(values, dict(self.tested, ci_run=expected))
                    self.assertFalse(self.writes)
                    os.environ["TESTED"] = json.dumps(values)
                    queue.sys.argv[1] = "merge"
                    queue.main()
                    self.assertEqual(len(self.writes), 2)

    def test_only_bottom_of_stack_can_merge(self):
        for stack in [dict(STACK, position=2), dict(STACK, base={"ref": "other"}), {}]:
            self.pr["stack"] = stack
            with self.assertRaises(ValueError):
                queue.snapshot("5", HEAD)
        self.pr["stack"] = STACK
        with self.assertRaises(ValueError):
            queue.merge("5", HEAD, self.tested)
        self.assertFalse(self.writes)

    def test_stack_waits_for_confirmed_merge_and_measures_only_that_commit(self):
        self.pr["stack"] = STACK
        self.responses.insert(0, PENDING)
        queue.merge("5", HEAD, dict(self.tested, stack="42"))
        self.assertEqual(self.writes, [
            ("pulls/5/merge-async", "PUT", {"sha": HEAD, "merge_method": "merge", "merge_action": "direct_merge"}),
            ("actions/workflows/full-corpus.yml/dispatches", "POST",
             {"ref": "main", "inputs": {"revision": "e" * 40}})])

    def test_stack_detects_a_different_merge_tree(self):
        self.pr["stack"] = STACK
        self.responses.pop(0)
        self.actual = dict(self.commit, tree={"sha": "f" * 40})
        with self.assertRaisesRegex(RuntimeError, "Already merged"):
            queue.merge("5", HEAD, dict(self.tested, stack="42"), "10:1")
        self.assertEqual(self.writes[-1][2]["inputs"]["revision"], "e" * 40)

    def test_async_failure_or_ambiguous_result_never_publishes(self):
        self.pr["stack"] = STACK
        for responses in [[PENDING, {"status": "failed", "details": {"message": "Conflict"}}],
                          [{"status": "enqueued", "details": {}}], [PENDING] * 100,
                          [dict(PENDING, details=dict(PENDING["details"], expected_head_sha=BASE))],
                          [dict(PENDING, details=dict(PENDING["details"], bypass_rules=True))],
                          [dict(PENDING, details=dict(PENDING["details"], merge_method="squash"))]]:
            self.responses = responses
            self.writes.clear()
            with self.assertRaises(RuntimeError):
                queue.merge("5", HEAD, dict(self.tested, stack="42"))
            self.assertEqual(len(self.writes), 1)
