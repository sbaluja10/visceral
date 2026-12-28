"""Offline tests. No API calls and no GitHub credentials."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests.ci import merge_queue as queue

REAL_API = queue.api
HEAD, BASE, MERGE, TREE = ("a" * 40, "b" * 40, "c" * 40, "d" * 40)
TAG = "9" * 40
REF = f"tags/{queue.RESERVATION}"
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
        self.association = dict(number=5, base=dict(self.pr["base"]), head=dict(self.pr["head"]))
        self.run = dict(id=10, run_number=7, run_attempt=1, event="pull_request", head_sha=HEAD,
                        pull_requests=[self.association],
                        path=".github/workflows/ci.yml", repository={"id": 1}, head_repository={"id": 1},
                        display_title=f"PR #5 merge {MERGE} on {BASE}", status="completed", conclusion="success")
        self.runs = [self.run]
        workflow = (Path(__file__).resolve().parents[2] / queue.CI).read_text()
        names = [line.split(": ", 1)[1] for line in workflow.splitlines() if line.startswith("    name: ")]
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
        self.workflows = {MERGE: TREE, BASE: TREE}
        self.responses = [PENDING, {"status": "merged", "details": {"sha": "e" * 40}}]
        self.reservation = None
        self.confirmation = dict(self.pr, state="closed", merged=True)
        self.async_merged = False
        self.writes = []
        self.merged = True
        self.actual = self.commit
        env = dict(GITHUB_SHA=BASE, GITHUB_REPOSITORY="demo/repo", GITHUB_REPOSITORY_ID="1",
                   GITHUB_RUN_ID="27", GITHUB_RUN_ATTEMPT="2")
        for fake in (patch.object(queue, "api", self.api), patch.dict(os.environ, env),
                     patch.object(subprocess, "run", side_effect=self.verify),
                     patch.object(queue.time, "sleep")):
            fake.start()
            self.addCleanup(fake.stop)

    def verify(self, args, *, check, capture_output, timeout):
        self.assertEqual(args[:3], ["gh", "attestation", "verify"])
        self.assertTrue(check and capture_output and 0 < timeout < 60)
        self.receipts.append((Path(args[3]).read_bytes(), args[4:]))
        result = {"verificationResult": {"signature": {"certificate": self.cert}}}
        return subprocess.CompletedProcess(args, 0, json.dumps([result]).encode())

    def api(self, path, *, method="GET", data=None):
        if method != "GET":
            self.writes.append((path, method, data))
            if path == "git/tags":
                return {"sha": TAG}
            if path == "git/refs":
                self.assertIsNone(self.reservation)
                self.reservation = {"ref": data["ref"], "object": {"sha": data["sha"]}}
                return self.reservation
            if path == f"git/refs/{REF}" and method == "DELETE":
                self.reservation = None
                return None
            if path == "pulls/5/merge-async":
                self.assertIsNotNone(self.reservation)
                return self.async_response()
            return {"merged": self.merged, "sha": "e" * 40}
        if path == f"git/matching-refs/{REF}":
            return [self.reservation] if self.reservation else []
        if path == f"git/ref/{REF}":
            return self.reservation
        if path == f"pulls/5/merge-async/{UUID}":
            return self.async_response()
        if path == "pulls/5":
            return self.confirmation if self.async_merged else self.pr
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

    def async_response(self):
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        self.async_merged = response["status"] == "merged"
        return response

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
        receipt = f"visceral-ci-v1\n1\n10\n1\nrefs/pull/5/merge\n{MERGE}\n{BASE}\n{HEAD}\n".encode()
        policy = ["--repo", "demo/repo", "--cert-identity", self.cert["buildConfigURI"],
                  "--signer-digest", MERGE, "--source-ref", "refs/pull/5/merge", "--source-digest", MERGE,
                  "--deny-self-hosted-runners", "--format", "json"]
        self.assertEqual(self.receipts, [(receipt, policy), (receipt, policy)])

    def test_same_head_title_jobs_and_association_cannot_prove_another_pr(self):
        # The API can list #5 even though the run actually belongs to #6.
        other = self.cert["buildConfigURI"].replace("pull/5/", "pull/6/")
        with patch.dict(self.cert, buildConfigURI=other, buildConfigDigest=TREE):
            self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")
        self.assertFalse(self.writes)

    def test_require_the_exact_calling_workflow_repository_event_and_attempt(self):
        workflow = self.cert["buildConfigURI"]
        invocation = self.cert["runInvocationURI"]
        for change in (dict(buildConfigDigest=HEAD), dict(buildConfigURI=workflow.replace("ci.yml", "other.yml")),
                       dict(buildConfigURI=workflow.replace("/5/", "/6/")), dict(sourceRepositoryIdentifier="2"),
                       dict(buildTrigger="workflow_dispatch"), dict(runInvocationURI=invocation[:-1] + "2"),
                       dict(runInvocationURI=invocation.replace("runs/10", "runs/11"))):
            with self.subTest(change=change), patch.dict(self.cert, change):
                self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")

    def test_missing_unverified_or_malformed_attestations_require_fresh_validation(self):
        for error in (FileNotFoundError(), subprocess.CalledProcessError(1, "gh"),
                      subprocess.TimeoutExpired("gh", 30)):
            with self.subTest(error=error), patch.object(subprocess, "run", side_effect=error):
                self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")
        for payload in (b"", b"null", b"[]", b"[{}]", b'[{"verificationResult":null}]',
                        json.dumps([{"statement": self.cert}]).encode()):
            with self.subTest(payload=payload), patch.object(subprocess, "run",
                    return_value=subprocess.CompletedProcess([], 0, payload)):
                self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")

    def test_partial_rerun_or_job_from_another_run_cannot_reuse_ci(self):
        for change in (dict(run_id=11), dict(run_attempt=2), dict(run_attempt=None), dict(head_sha=BASE)):
            with self.subTest(change=change), patch.dict(self.jobs[0], change):
                self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")
        with patch.dict(self.run, run_attempt=None):
            self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")
        self.assertFalse(self.receipts)

    def test_full_rerun_requires_its_own_receipt(self):
        self.run["run_attempt"] = 2
        for job in self.jobs:
            job["run_attempt"] = 2
        self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")
        self.cert["runInvocationURI"] = "https://github.com/demo/repo/actions/runs/10/attempts/2"
        self.assertEqual(queue.tested_run("5", HEAD, self.tested), "10:2")
        self.assertIn(b"\n10\n2\n", self.receipts[-1][0])

    def test_lost_proof_after_prepare_cannot_merge(self):
        run = queue.tested_run("5", HEAD, self.tested)
        self.assertEqual(run, "10:1")
        with patch.object(subprocess, "run", side_effect=subprocess.CalledProcessError(1, "gh")), \
                self.assertRaisesRegex(ValueError, "successful PR run changed"):
            queue.merge("5", HEAD, self.tested, run)
        self.assertFalse(self.writes)

    def test_new_base_requires_its_own_preview_and_ci(self):
        new_base, new_preview = "f" * 40, "9" * 40
        self.workflows.update({new_base: TREE, new_preview: TREE})
        item = dict(self.tested, base=new_base, candidate=new_preview)
        self.assertEqual(queue.tested_run("5", HEAD, item), "fresh")
        self.run["display_title"] = f"PR #5 merge {new_preview} on {new_base}"
        self.assertEqual(queue.tested_run("5", HEAD, item), "fresh")
        self.association["base"]["sha"] = new_base
        self.assertEqual(queue.tested_run("5", HEAD, item), "fresh")
        self.cert["buildConfigDigest"] = new_preview
        self.assertEqual(queue.tested_run("5", HEAD, item), "10:1")

    def test_matching_title_needs_one_consistent_pr_association(self):
        pr = self.association
        for pulls in [None, [], [None], [pr, pr], [dict(pr, number=6)], [dict(pr, base=None)],
                      [dict(pr, base=dict(pr["base"], ref="other"))], [dict(pr, base=dict(pr["base"], sha=HEAD))],
                      [dict(pr, head=dict(pr["head"], sha=BASE))], [dict(pr, head=None)],
                      [dict(pr, base=dict(pr["base"], repo=None))], [dict(pr, head=dict(pr["head"], repo={"id": 7}))]]:
            with self.subTest(pulls=pulls), patch.dict(self.run, pull_requests=pulls):
                self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")
        del self.run["pull_requests"]
        self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")

    def test_ambiguous_newer_run_cannot_fall_back_to_older_green(self):
        self.runs.append(dict(self.run, run_number=8, id=11, pull_requests=[]))
        self.assertEqual(queue.tested_run("5", HEAD, self.tested), "fresh")

    def test_other_runs_cannot_authorize_reuse(self):
        for change in [dict(event="push"), dict(path=".github/workflows/other.yml"),
                       dict(head_repository={"id": 7}), dict(repository={"id": 7}), dict(head_sha=BASE),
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
                       dict(display_title="old merge"), dict(pull_requests=[])]:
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
        self.responses = [PENDING] * 60 + [self.responses[-1]]
        queue.merge("5", HEAD, dict(self.tested, stack="42"))
        self.assertEqual(self.writes[0][:2], ("git/tags", "POST"))
        tag = self.writes[0][2]
        self.assertEqual((tag["tag"], tag["type"], tag["object"]), (queue.RESERVATION, "commit", HEAD))
        self.assertEqual(json.loads(tag["message"]),
                         {"pr": "5", "base": BASE, "tree": TREE, "run": "27", "attempt": "2"})
        self.assertEqual(self.writes[1:], [
            ("git/refs", "POST", {"ref": f"refs/{REF}", "sha": TAG}),
            ("pulls/5/merge-async", "PUT", {"sha": HEAD, "merge_method": "merge", "merge_action": "direct_merge"}),
            ("actions/workflows/full-corpus.yml/dispatches", "POST",
             {"ref": "main", "inputs": {"revision": "e" * 40}}),
            (f"git/refs/{REF}", "DELETE", None)])
        self.assertIsNone(self.reservation)

    def assert_queue_blocked(self):
        self.assertIsNotNone(self.reservation)
        previous = self.writes.copy()
        # Both a new entry and a retry of the write job must see the durable ref.
        with self.assertRaisesRegex(RuntimeError, "Unresolved"):
            queue.snapshot("6", HEAD)
        for stack in ("none", "43"):
            with self.assertRaisesRegex(RuntimeError, "Unresolved"):
                queue.merge("6", HEAD, dict(self.tested, stack=stack))
        self.assertEqual(self.writes, previous)

    def test_stack_detects_a_different_merge_tree(self):
        self.pr["stack"] = STACK
        self.responses.pop(0)
        self.actual = dict(self.commit, tree={"sha": "f" * 40})
        with self.assertRaisesRegex(RuntimeError, "Already merged"):
            queue.merge("5", HEAD, dict(self.tested, stack="42"), "10:1")
        self.assertEqual(self.writes[-1][2]["inputs"]["revision"], "e" * 40)
        self.assert_queue_blocked()

    def test_lost_reservation_receipt_never_submits(self):
        self.pr["stack"] = STACK

        def lose_receipt(path, **kwargs):
            result = self.api(path, **kwargs)
            if path == "git/refs":
                raise ConnectionError()
            return result

        with patch.object(queue, "api", lose_receipt), self.assertRaises(ConnectionError):
            queue.merge("5", HEAD, dict(self.tested, stack="42"))
        self.assertEqual([path for path, _, _ in self.writes], ["git/tags", "git/refs"])
        self.assert_queue_blocked()

    def test_release_leaves_a_replacement_tag_in_place(self):
        self.reservation = {"ref": f"refs/{REF}", "object": {"sha": HEAD}}
        with self.assertRaisesRegex(RuntimeError, "reservation changed"):
            queue.release(TAG)
        self.assertFalse(self.writes)
        self.assert_queue_blocked()

    def test_terminal_failure_releases_reservation_without_dispatch(self):
        self.pr["stack"] = STACK
        self.responses = [PENDING, {"status": "failed", "details": {"message": "Conflict"}}]
        with self.assertRaisesRegex(RuntimeError, "failed"):
            queue.merge("5", HEAD, dict(self.tested, stack="42"))
        self.assertEqual([method for _, method, _ in self.writes], ["POST", "POST", "PUT", "DELETE"])
        self.assertIsNone(self.reservation)
        del self.pr["stack"]
        queue.merge("5", HEAD, self.tested)

    def submit_response(self, code, body, exit_code=1):
        self.pr["stack"] = STACK
        response = subprocess.CompletedProcess([], exit_code,
            f"HTTP/2.0 {code} Result\nContent-Type: application/json\n\n{json.dumps(body)}")

        def with_cli(path, **kwargs):
            if path == "pulls/5/merge-async":
                return REAL_API(path, **kwargs)
            return self.api(path, **kwargs)

        with patch.object(queue, "api", with_cli), patch.dict(os.environ, GITHUB_REPOSITORY="demo/repo"), \
                patch.object(subprocess, "run", return_value=response) as cli:
            try:
                queue.merge("5", HEAD, dict(self.tested, stack="42"))
            finally:
                self.assertIn("--include", cli.call_args.args[0])
                self.assertEqual(json.loads(cli.call_args.kwargs["input"])["sha"], HEAD)

    def test_cli_immediate_rejection_releases_reservation(self):
        with self.assertRaisesRegex(RuntimeError, "failed to merge"):
            self.submit_response(400, {"status": "failed", "details": {"message": "Pull request is closed."}})
        self.assertEqual([method for _, method, _ in self.writes], ["POST", "POST", "DELETE"])
        self.assertIsNone(self.reservation)

    def test_cli_conflict_reports_existing_request_without_adopting_it(self):
        with self.assertRaisesRegex(RuntimeError, UUID):
            self.submit_response(409, dict(PENDING, details=dict(PENDING["details"], merge_method="squash")))
        self.assert_queue_blocked()

    def test_cli_uncertain_response_keeps_reservation(self):
        failed = {"status": "failed", "details": {"message": "unknown"}}
        for code, result in ((400, {"message": "error"}), (400, {"status": "failed"}),
                             (409, failed), (502, failed), (202, PENDING)):
            with self.subTest(code=code, result=result):
                self.reservation = None
                with self.assertRaisesRegex(RuntimeError, "Unconfirmed"):
                    self.submit_response(code, result)
                self.assert_queue_blocked()

    def test_cli_accepted_request_polls_until_merged(self):
        self.responses.pop(0)
        self.submit_response(202, PENDING, exit_code=0)
        self.assertIsNone(self.reservation)
        self.assertTrue(self.async_merged)

    def test_ambiguous_result_or_lost_response_blocks_following_entries(self):
        self.pr["stack"] = STACK
        for responses in [[{"status": "enqueued", "details": {}}], [PENDING] * (queue.POLL_LIMIT + 1),
                          [ConnectionError()], [PENDING, ConnectionError()], [PENDING, KeyboardInterrupt()],
                          [PENDING, dict(PENDING, details=dict(PENDING["details"], uuid="other"))],
                          [dict(PENDING, details=dict(PENDING["details"], expected_head_sha=BASE))],
                          [dict(PENDING, details=dict(PENDING["details"], bypass_rules=True))],
                          [dict(PENDING, details=dict(PENDING["details"], merge_method="squash"))]]:
            with self.subTest(last=responses[-1]):
                self.responses = responses
                self.reservation = None
                self.writes.clear()
                with self.assertRaises((RuntimeError, ConnectionError, KeyboardInterrupt)):
                    queue.merge("5", HEAD, dict(self.tested, stack="42"))
                self.assertEqual([method for _, method, _ in self.writes], ["POST", "POST", "PUT"])
                self.assert_queue_blocked()

    def test_unconfirmed_merge_cannot_dispatch_or_release(self):
        self.pr["stack"] = STACK
        self.confirmation["merged"] = False
        with self.assertRaisesRegex(RuntimeError, "Cannot confirm"):
            queue.merge("5", HEAD, dict(self.tested, stack="42"))
        self.assertEqual(self.writes[-1][1], "PUT")
        self.assert_queue_blocked()

    def test_failed_dispatch_keeps_reservation_for_recovery(self):
        self.pr["stack"] = STACK

        def fail_dispatch(path, **kwargs):
            if path == "actions/workflows/full-corpus.yml/dispatches":
                raise ConnectionError()
            return self.api(path, **kwargs)

        with patch.object(queue, "api", fail_dispatch), self.assertRaises(ConnectionError):
            queue.merge("5", HEAD, dict(self.tested, stack="42"))
        self.assert_queue_blocked()
