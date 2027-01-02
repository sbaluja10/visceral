"""Offline tests. No API calls and no GitHub credentials."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
import re
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests.ci import verify_merge

REAL_API = verify_merge.api
HEAD, BASE, MERGE, TREE = ("a" * 40, "b" * 40, "c" * 40, "d" * 40)
PUSH = "e" * 40


class VerifyMerge(unittest.TestCase):
    def setUp(self):
        self.pr = dict(number=5, merged_at="2026-12-29", merge_commit_sha=PUSH,
                       base=dict(ref="main", repo={"id": 1}, sha=BASE), head=dict(sha=HEAD, repo={"id": 1}))
        self.pulls = [self.pr]
        self.commit = {"parents": [{"sha": BASE}, {"sha": HEAD}], "tree": {"sha": TREE}}
        self.actual = self.commit.copy()
        self.association = dict(number=5, base=dict(self.pr["base"]), head=dict(self.pr["head"]))
        self.run = dict(id=10, run_number=7, run_attempt=1, event="pull_request", head_sha=HEAD,
                        pull_requests=[self.association],
                        path=".github/workflows/ci.yml", repository={"id": 1}, head_repository={"id": 1},
                        display_title=f"PR #5 merge {MERGE} on {BASE}", status="completed", conclusion="success")
        self.runs = [self.run]
        workflow = (Path(__file__).resolve().parents[2] / verify_merge.CI).read_text()
        names = [line.split(": ", 1)[1] for line in workflow.splitlines() if line.startswith("    name: ")]
        matrix = json.loads(re.search(r"^        shard: (.*)$", workflow, re.M)[1])
        self.assertEqual(matrix, list(range(1, len(matrix) + 1)))
        names.remove("VM fuzz ${{ matrix.shard }}")
        names.extend(f"VM fuzz {i}" for i in matrix)
        self.jobs = [dict(name=name, status="completed", conclusion="success",
                          run_id=10, run_attempt=1, head_sha=HEAD) for name in names]
        self.cert = {
            "sourceRepositoryIdentifier": "1",
            "buildConfigURI": "https://github.com/demo/repo/.github/workflows/ci.yml@refs/pull/5/merge",
            "buildConfigDigest": MERGE,
            "buildTrigger": "pull_request",
            "runInvocationURI": "https://github.com/demo/repo/actions/runs/10/attempts/1",
        }
        self.receipts = []
        self.workflows = {PUSH: TREE, BASE: TREE}
        env = dict(GITHUB_STEP_SUMMARY="", GITHUB_SHA=PUSH, BEFORE=BASE,
                   GITHUB_REPOSITORY="demo/repo", GITHUB_REPOSITORY_ID="1")
        for fake in (patch.object(verify_merge, "api", self.api), patch.dict(os.environ, env),
                     patch.object(subprocess, "run", side_effect=self.verify)):
            fake.start()
            self.addCleanup(fake.stop)

    def verify(self, args, *, check, capture_output, timeout):
        self.assertEqual(args[:3], ["gh", "attestation", "verify"])
        self.assertTrue(check and capture_output and 0 < timeout < 60)
        self.receipts.append((Path(args[3]).read_bytes(), args[4:]))
        result = {"verificationResult": {"signature": {"certificate": self.cert}}}
        return subprocess.CompletedProcess(args, 0, json.dumps([result]).encode())

    def api(self, path):
        if path == f"commits/{PUSH}/pulls":
            return self.pulls
        if path == f"git/commits/{PUSH}":
            return self.actual
        if path == f"git/commits/{MERGE}":
            return self.commit
        if path.startswith("contents/.github/workflows/ci.yml?ref="):
            return {"sha": self.workflows[path.split("=")[1]]}
        if path == f"actions/workflows/ci.yml/runs?event=pull_request&head_sha={HEAD}&per_page=100":
            return {"workflow_runs": self.runs}
        if path == "actions/runs/10/jobs?filter=latest&per_page=100":
            return {"jobs": self.jobs, "total_count": len(self.jobs)}
        self.fail(path)

    def test_require_merged_pr_in_this_repository(self):
        for change in (dict(merge_commit_sha=MERGE), dict(merged_at=None), dict(number=4),
                       dict(base=dict(self.pr["base"], ref="other")), dict(head=dict(self.pr["head"], repo=None)),
                       dict(head=dict(self.pr["head"], sha=TREE)), dict(head=dict(self.pr["head"], repo={"id": 2}))):
            with self.subTest(change=change), patch.dict(self.pr, change):
                self.assertIsNone(verify_merge.tested_run(BASE, PUSH))
        for self.pulls in ([], [self.pr, self.pr]):
            self.assertIsNone(verify_merge.tested_run(BASE, PUSH))
        self.assertFalse(self.receipts)

    def test_missing_proof_or_api_failure_cannot_write_a_skip(self):
        with TemporaryDirectory() as directory:
            output = Path(directory, "output")
            summary = Path(directory, "summary")
            with patch.dict(os.environ, GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary)):
                with patch.object(verify_merge, "api", side_effect=ConnectionError()):
                    verify_merge.main()
                self.assertFalse(output.exists())
                self.run["pull_requests"] = []
                self.cert["buildTrigger"] = "push"
                verify_merge.main()
                self.assertFalse(output.exists())
                self.cert["buildTrigger"] = "pull_request"
                verify_merge.main()
                self.assertEqual(output.read_text(), "verified=10:1\n")
                self.assertIn("No verified receipt", summary.read_text())
                self.assertIn("Reusing verified PR run 10:1", summary.read_text())

    def test_unwritable_summary_does_not_change_receipt_decision(self):
        with TemporaryDirectory() as directory:
            output = Path(directory, "output")
            with patch.dict(os.environ, GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=directory):
                with patch.dict(self.run, conclusion="failure"):
                    verify_merge.main()
                self.assertFalse(output.exists())
                verify_merge.main()
                self.assertEqual(output.read_text(), "verified=10:1\n")

    def test_fallback_explains_why_a_second_run_is_needed(self):
        for target, change, reason in [
            (self.pr["head"], dict(repo={"id": 2}), "fork"),
            (self.workflows, {PUSH: HEAD}, "workflow changed"),
            (self.run, dict(display_title=f"PR #5 merge {MERGE} on {TREE}"), "base"),
            (self.jobs[0], dict(run_attempt=2), "attempt"),
        ]:
            with self.subTest(reason=reason), patch.dict(target, change), redirect_stdout(StringIO()) as out:
                self.assertIsNone(verify_merge.tested_run(BASE, PUSH))
                self.assertIn(reason, out.getvalue())
        self.assertFalse(self.receipts)

    def test_same_tree_requires_both_parents_and_exact_push_baseline(self):
        self.assertIsNone(verify_merge.tested_run(HEAD, PUSH))
        for commit in [self.actual, self.commit]:
            for change in (dict(parents=[{"sha": BASE}]), dict(parents=list(reversed(self.commit["parents"]))),
                           dict(parents=[{"sha": BASE}, {"sha": TREE}]), dict(tree={"sha": HEAD})):
                with self.subTest(change=change), patch.dict(commit, change):
                    self.assertIsNone(verify_merge.tested_run(BASE, PUSH))
        self.workflows[PUSH] = HEAD
        self.assertIsNone(verify_merge.tested_run(BASE, PUSH))
        self.assertFalse(self.receipts)

    def test_exact_pr_run_replaces_duplicate_ci(self):
        self.assertEqual(verify_merge.tested_run(BASE, PUSH), "10:1")
        receipt = f"visceral-ci-v1\n1\n10\n1\nrefs/pull/5/merge\n{MERGE}\n{BASE}\n{HEAD}\n".encode()
        policy = ["--repo", "demo/repo", "--cert-identity", self.cert["buildConfigURI"],
                  "--signer-digest", MERGE, "--source-ref", "refs/pull/5/merge", "--source-digest", MERGE,
                  "--deny-self-hosted-runners", "--format", "json"]
        self.assertEqual(self.receipts, [(receipt, policy)])

    def test_same_head_title_jobs_and_association_cannot_prove_another_pr(self):
        # The API can list #5 even though the run actually belongs to #6.
        other = self.cert["buildConfigURI"].replace("pull/5/", "pull/6/")
        with patch.dict(self.cert, buildConfigURI=other, buildConfigDigest=TREE):
            self.assertIsNone(verify_merge.tested_run(BASE, PUSH))

    def test_require_the_exact_calling_workflow_repository_event_and_attempt(self):
        workflow = self.cert["buildConfigURI"]
        invocation = self.cert["runInvocationURI"]
        for change in (dict(buildConfigDigest=HEAD), dict(buildConfigURI=workflow.replace("ci.yml", "other.yml")),
                       dict(buildConfigURI=workflow.replace("/5/", "/6/")), dict(sourceRepositoryIdentifier="2"),
                       dict(buildTrigger="workflow_dispatch"), dict(runInvocationURI=invocation[:-1] + "2"),
                       dict(runInvocationURI=invocation.replace("runs/10", "runs/11"))):
            with self.subTest(change=change), patch.dict(self.cert, change):
                self.assertIsNone(verify_merge.tested_run(BASE, PUSH))

    def test_missing_unverified_or_malformed_attestations_require_fresh_validation(self):
        for error in (FileNotFoundError(), subprocess.CalledProcessError(1, "gh"),
                      subprocess.TimeoutExpired("gh", 30)):
            with self.subTest(error=error), patch.object(subprocess, "run", side_effect=error):
                self.assertIsNone(verify_merge.tested_run(BASE, PUSH))
        for payload in (b"", b"null", b"[]", b"[{}]", b'[{"verificationResult":null}]',
                        json.dumps([{"statement": self.cert}]).encode()):
            with self.subTest(payload=payload), patch.object(subprocess, "run",
                    return_value=subprocess.CompletedProcess([], 0, payload)):
                self.assertIsNone(verify_merge.tested_run(BASE, PUSH))

    def test_partial_rerun_or_job_from_another_run_cannot_reuse_ci(self):
        for change in (dict(run_id=11), dict(run_attempt=2), dict(run_attempt=None), dict(head_sha=BASE)):
            with self.subTest(change=change), patch.dict(self.jobs[0], change):
                self.assertIsNone(verify_merge.tested_run(BASE, PUSH))
        with patch.dict(self.run, run_attempt=None):
            self.assertIsNone(verify_merge.tested_run(BASE, PUSH))
        self.assertFalse(self.receipts)

    def test_full_rerun_requires_its_own_receipt(self):
        self.run["run_attempt"] = 2
        for job in self.jobs:
            job["run_attempt"] = 2
        self.assertIsNone(verify_merge.tested_run(BASE, PUSH))
        self.cert["runInvocationURI"] = "https://github.com/demo/repo/actions/runs/10/attempts/2"
        self.assertEqual(verify_merge.tested_run(BASE, PUSH), "10:2")
        self.assertIn(b"\n10\n2\n", self.receipts[-1][0])

    def test_matching_title_needs_one_consistent_pr_association(self):
        pr = self.association
        for pulls in [None, [None], [pr, pr], [dict(pr, number=6)], [dict(pr, base=None)],
                      [dict(pr, base=dict(pr["base"], ref="other"))], [dict(pr, base=dict(pr["base"], sha=HEAD))],
                      [dict(pr, head=dict(pr["head"], sha=BASE))], [dict(pr, head=None)],
                      [dict(pr, base=dict(pr["base"], repo=None))], [dict(pr, head=dict(pr["head"], repo={"id": 7}))]]:
            with self.subTest(pulls=pulls), patch.dict(self.run, pull_requests=pulls):
                self.assertIsNone(verify_merge.tested_run(BASE, PUSH))
        del self.run["pull_requests"]
        self.assertIsNone(verify_merge.tested_run(BASE, PUSH))

    def test_ambiguous_newer_run_cannot_fall_back_to_older_green(self):
        self.runs.append(dict(self.run, run_number=8, id=11, pull_requests=[None]))
        self.assertIsNone(verify_merge.tested_run(BASE, PUSH))

    def test_other_runs_cannot_authorize_reuse(self):
        for change in [dict(event="push"), dict(path=".github/workflows/other.yml"),
                       dict(head_repository={"id": 7}), dict(repository={"id": 7}), dict(head_sha=BASE),
                       dict(display_title=f"PR #4 merge {MERGE} on {BASE}"),
                       dict(display_title=f"PR #5 merge bad on {BASE}"),
                       dict(display_title=f"PR #5 merge {MERGE} on {TREE}")]:
            with self.subTest(change=change), patch.dict(self.run, change):
                self.assertIsNone(verify_merge.tested_run(BASE, PUSH))
        self.runs.clear()
        self.assertIsNone(verify_merge.tested_run(BASE, PUSH))

    def test_never_fall_back_to_an_older_green_run(self):
        for result in ["failure", "cancelled", "skipped", None]:
            self.runs = [self.run, dict(self.run, run_number=8, id=11, conclusion=result)]
            with self.subTest(result=result):
                self.assertIsNone(verify_merge.tested_run(BASE, PUSH))

    def test_skip_failure_or_missing_job_blocks_reuse(self):
        for job in self.jobs:
            for result in ["skipped", "cancelled", "failure", "neutral", None]:
                with self.subTest(job=job["name"], result=result), patch.dict(job, conclusion=result):
                    self.assertIsNone(verify_merge.tested_run(BASE, PUSH))
        self.jobs.pop()
        self.assertIsNone(verify_merge.tested_run(BASE, PUSH))


class RunnerBoundary(unittest.TestCase):
    def test_only_read_only_workloads_use_boat(self):
        # Inspect the workflow declarations without requiring a YAML package in CI.
        workflows = Path(__file__).resolve().parents[2] / ".github/workflows"
        compute, signing = (workflows / "ci.yml").read_text().split("\n  tests:\n")
        scope, coverage = (workflows / "full-corpus.yml").read_text().split("\n  measure:\n")
        measure, publish = coverage.split("\n  publish:\n")
        self.assertEqual(compute.count("runs-on: &compute"), 1)
        self.assertEqual(compute.count("runs-on: *compute"), compute.count("\n    name: ") - 1)
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", compute)
        for jobs in (compute, measure):
            self.assertIn("github.repository == 'sbaluja10/visceral'", jobs)
            self.assertIn("github.actor == github.repository_owner", jobs)
            self.assertIn("github.triggering_actor == github.repository_owner", jobs)
            self.assertIn("vars.VISCERAL_CI_RUNNER != 'github'", jobs)
            self.assertIn("'boat' || 'ubuntu-24.04'", jobs)
            self.assertNotIn(": write", jobs)
            self.assertEqual(jobs.count("uses: actions/checkout@"), jobs.count("persist-credentials: false"))
        for job in (scope, publish, signing, (workflows / "review.yml").read_text(),
                    (workflows / "main.yml").read_text()):
            self.assertIn("runs-on: ubuntu-24.04", job)
            self.assertNotIn("boat", job)
            self.assertNotIn("*compute", job)
