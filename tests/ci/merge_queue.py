"""Trusted controller for one maintainer-dispatched merge. Never check out PR code here."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

CI = ".github/workflows/ci.yml"
CI_JOBS = {
    "Unit tests and lint", "Fuzz and exhaustive tests", "Playground browser tests",
    "Wasm performance", "Native benchmarks", "Full-document text extraction",
    "Reference examples", "Formal verification", "Blood tests",
}
RESERVATION = "visceral-queue-pending"
POLL_LIMIT = 120


def api(path, *, method="GET", data=None):
    args = ["gh", "api", "--method", method, "-H", "X-GitHub-Api-Version: 2026-03-10",
            f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}"]
    body = None
    if data is not None:
        args.extend(["--input", "-"])
        body = json.dumps(data)
    if method == "PUT" and path.endswith("/merge-async"):
        return submit_async(args, body)
    text = subprocess.check_output(args, text=True, input=body)
    return json.loads(text) if text else None


def submit_async(args, body):
    """gh exits nonzero on both immediate rejection and an existing request."""
    response = subprocess.run([*args, "--include"], input=body, text=True, stdout=subprocess.PIPE)
    # Text mode normalizes CRLF headers. Missing headers or invalid JSON must
    # leave the reservation in place, just like a transport failure.
    headers, _, payload = response.stdout.partition("\n\n")
    status = re.match(r"HTTP/\S+ (\d{3})\b", headers)
    if not status or not payload:
        raise RuntimeError("Missing asynchronous merge response")
    code = int(status[1])
    result = json.loads(payload)
    state, details = result.get("status"), result.get("details") or {}
    if response.returncode == 0 and ((code == 202 and state == "pending")
                                     or (code == 200 and state in {"merged", "enqueued"})):
        return result
    if (code == 400 and state == "failed" and set(details) == {"message"}
            and isinstance(details["message"], str) and details["message"]):
        return result
    if code == 409 and state == "pending":
        request_id = details.get("uuid")
        if isinstance(request_id, str) and re.fullmatch(r"[0-9a-fA-F-]{36}", request_id):
            raise RuntimeError(f"Existing asynchronous merge request {request_id}. Inspect it before retrying")
    raise RuntimeError(f"Unconfirmed asynchronous merge submission (HTTP {code})")


def snapshot(number, head):
    """Only queue ready, same-repository PRs explicitly approved for this exact revision."""
    if not re.fullmatch(r"[1-9][0-9]*", number) or not re.fullmatch(r"[0-9a-f]{40}", head):
        raise ValueError("Supply the PR number and full reviewed head SHA")
    # Check in both prepare and merge, including ordinary PRs and job retries.
    if api(f"git/matching-refs/tags/{RESERVATION}") != []:
        raise RuntimeError(f"Unresolved stack merge. Inspect refs/tags/{RESERVATION} before queuing another PR")
    for _ in range(8):
        pr = api(f"pulls/{number}")
        if (pr["state"] != "open" or pr["draft"] or pr["base"]["ref"] != "main"
                or pr["head"]["sha"] != head or not pr["head"]["repo"]
                or pr["head"]["repo"]["id"] != pr["base"]["repo"]["id"]):
            raise ValueError("The PR must still be ready, in this repository, against main at the reviewed SHA")
        if pr["mergeable"] is not None:
            break
        time.sleep(2)
    if not pr["mergeable"]:
        raise ValueError("GitHub cannot create a clean test merge")
    # The async API also merges every open PR below its target. Never authorize a batch.
    stack = pr.get("stack")
    if stack is not None and (stack.get("position") != 1 or stack["base"]["ref"] != "main"):
        raise ValueError("Only the bottom PR in a stack targeting main can enter the queue")
    base = pr["base"]["sha"]
    candidate = api(f"git/ref/pull/{number}/merge")["object"]["sha"]
    if not candidate or api("git/ref/heads/main")["object"]["sha"] != base:
        raise ValueError("main moved or the test merge is unavailable. Queue the PR again")
    commit = api(f"git/commits/{candidate}")
    if [p["sha"] for p in commit["parents"]] != [base, head]:
        raise ValueError("Stale test merge. Queue the PR again")
    # The Actions runner omits empty job outputs from needs.prepare.outputs.
    return {"base": base, "candidate": candidate, "tree": commit["tree"]["sha"],
            "stack": str(stack["id"]) if stack else "none"}


def associated_run(run, number, head, base):
    """Filter candidates. This association alone cannot identify the triggering PR."""
    pulls = run.get("pull_requests")
    if not isinstance(pulls, list) or len(pulls) != 1 or not isinstance(pulls[0], dict):
        return False
    pr = pulls[0]
    target, source = pr.get("base") or {}, pr.get("head") or {}
    repo_id = int(os.environ["GITHUB_REPOSITORY_ID"])
    repositories = (run.get("repository"), run.get("head_repository"), target.get("repo"), source.get("repo"))
    return (pr.get("number") == int(number) and target.get("ref") == "main"
            and target.get("sha") == base and source.get("sha") == head
            and all(isinstance(repo, dict) and repo.get("id") == repo_id for repo in repositories))


def verified_merge(number, head, item, run):
    """Verify a locally reconstructed receipt. Never download or execute a PR artifact."""
    repo = os.environ["GITHUB_REPOSITORY"]
    repo_id = os.environ["GITHUB_REPOSITORY_ID"]
    run_id, attempt = run["id"], run["run_attempt"]
    ref = f"refs/pull/{number}/merge"
    sha = item["candidate"]
    workflow = f"https://github.com/{repo}/{CI}@{ref}"
    fields = ("visceral-ci-v1", repo_id, str(run_id), str(attempt), ref, sha, item["base"], head)
    # gh checks the subject digest, signature and certificate against GitHub's
    # issuer, signer workflow, hosted runner, source ref and both commit SHAs.
    try:
        with TemporaryDirectory() as directory:
            receipt = Path(directory) / "visceral-ci.txt"
            receipt.write_bytes(("\n".join(fields) + "\n").encode("ascii"))
            result = subprocess.run([
                "gh", "attestation", "verify", str(receipt), "--repo", repo,
                "--cert-identity", workflow, "--signer-digest", sha,
                "--source-ref", ref, "--source-digest", sha,
                "--deny-self-hosted-runners", "--format", "json",
            ], check=True, capture_output=True, timeout=30)
        # Check GitHub-issued certificate fields, never a workflow-supplied predicate.
        # Require the calling workflow too, even if a different caller reused ci.yml.
        expected = {
            "sourceRepositoryIdentifier": repo_id,
            "buildConfigURI": workflow,
            "buildConfigDigest": sha,
            "buildTrigger": "pull_request",
            "runInvocationURI": f"https://github.com/{repo}/actions/runs/{run_id}/attempts/{attempt}",
        }
        for verified in json.loads(result.stdout):
            cert = verified["verificationResult"]["signature"]["certificate"]
            if all(cert[key] == value for key, value in expected.items()):
                return True
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        # A missing proof, verification error or unfamiliar response cannot authorize a skip.
        pass
    return False


def tested_run(number, head, item):
    """Return the exact successful Actions run and attempt, or request fresh validation."""
    base, candidate = item["base"], item["candidate"]
    # The called workflow is frozen at dispatch. A PR that changes CI must still
    # run the trusted version, even if its own workflow reports a green result.
    trusted = api(f"contents/{CI}?ref={base}")["sha"]
    dispatch = os.environ["GITHUB_SHA"]
    if dispatch != base and api(f"contents/{CI}?ref={dispatch}")["sha"] != trusted:
        raise ValueError("CI changed since dispatch. Queue the PR again from current main")
    if api(f"contents/{CI}?ref={candidate}")["sha"] != trusted:
        return "fresh"

    # A different PR with the same head can appear in pull_requests. The title
    # and association select a run to verify, never proof of what actually ran.
    title = f"PR #{number} merge {candidate} on {base}"
    runs = api(f"actions/workflows/ci.yml/runs?event=pull_request&head_sha={head}&per_page=100")
    matching = (run for run in runs["workflow_runs"]
                if run["event"] == "pull_request" and run["path"] == CI and run["head_sha"] == head
                and run["display_title"] == title)
    run = max(matching, key=lambda r: r["run_number"], default=None)
    if not run or not associated_run(run, number, head, base):
        return "fresh"
    if run["status"] != "completed" or run["conclusion"] != "success":
        raise ValueError(f"CI run {run['id']} has not passed for this merge. Check it before resubmitting")
    if any(type(run.get(key)) is not int or run[key] < 1 for key in ("id", "run_attempt")):
        return "fresh"
    result = api(f"actions/runs/{run['id']}/jobs?filter=latest&per_page=100")
    jobs = result["jobs"]
    if (result["total_count"] != len(jobs) or len(jobs) != len(CI_JOBS)
            or {job["name"] for job in jobs} != CI_JOBS
            or any(job["status"] != "completed" or job["conclusion"] != "success" for job in jobs)):
        raise ValueError(f"CI run {run['id']} has missing or unsuccessful jobs")
    # filter=latest can combine jobs from different attempts after a partial rerun.
    if any(job.get("run_id") != run["id"] or job.get("run_attempt") != run["run_attempt"]
           or job.get("head_sha") != head for job in jobs):
        return "fresh"
    if not verified_merge(number, head, item, run):
        print("No verified receipt for this PR merge and run attempt", flush=True)
        return "fresh"
    return f"{run['id']}:{run['run_attempt']}"


def reserve(number, head, expected):
    # One fixed ref makes creation exclusive. The annotated tag retains the
    # reviewed commit and recovery details even if the runner is cancelled.
    message = {"pr": number, "base": expected["base"], "tree": expected["tree"],
               "run": os.environ["GITHUB_RUN_ID"], "attempt": os.environ["GITHUB_RUN_ATTEMPT"]}
    tag = api("git/tags", method="POST",
              data={"tag": RESERVATION, "message": json.dumps(message), "type": "commit", "object": head})
    ref = f"refs/tags/{RESERVATION}"
    created = api("git/refs", method="POST", data={"ref": ref, "sha": tag["sha"]})
    if created["ref"] != ref or created["object"]["sha"] != tag["sha"]:
        raise RuntimeError("Could not confirm the stack merge reservation")
    return tag["sha"]


def release(tag):
    if api(f"git/ref/tags/{RESERVATION}")["object"]["sha"] != tag:
        raise RuntimeError("Stack merge reservation changed. Inspect it before retrying")
    api(f"git/refs/tags/{RESERVATION}", method="DELETE")


def merge_stack_bottom(number, head, tag):
    path = f"pulls/{number}/merge-async"
    result = api(path, method="PUT", data={"sha": head, "merge_method": "merge", "merge_action": "direct_merge"})
    request_id = None
    # Allow ten minutes of waiting plus time for API calls, verification and dispatch.
    for _ in range(POLL_LIMIT):
        if result["status"] != "pending":
            break
        pending = result["details"]
        if (pending["expected_head_sha"] != head or pending["merge_method"] != "merge"
                or pending["merge_action"] != "direct_merge" or pending.get("bypass_rules")
                or not pending["uuid"] or (request_id and pending["uuid"] != request_id)):
            raise RuntimeError("Unexpected pending merge request. Inspect the PR before retrying")
        if not request_id:
            request_id = pending["uuid"]
            print(f"Polling {path}/{request_id}", flush=True)
        time.sleep(5)
        result = api(f"{path}/{request_id}")
    if result["status"] == "failed":
        release(tag)
        raise RuntimeError(f"GitHub failed to merge PR #{number}")
    if result["status"] != "merged":
        raise RuntimeError(f"Merge not confirmed ({result['status']}). Inspect PR #{number} before retrying")
    sha = result["details"]["sha"]
    # The PR endpoint can briefly lag the async result.
    for _ in range(10):
        pr = api(f"pulls/{number}")
        if pr["merged"] is True:
            break
        time.sleep(2)
    # API 2026-03-10 omits merge_commit_sha. The async result supplies the
    # authoritative SHA whose parents and tree we verify below.
    if (not re.fullmatch(r"[0-9a-f]{40}", sha) or pr["merged"] is not True
            or pr["head"]["sha"] != head or pr["base"]["ref"] != "main"):
        raise RuntimeError(f"Cannot confirm the merge commit for PR #{number}")
    return sha


def merge(number, head, expected, ci_run="fresh"):
    if ci_run != "fresh" and tested_run(number, head, expected) != ci_run:
        raise ValueError("The successful PR run changed. Queue the PR again")
    current = snapshot(number, head)
    if current != expected:
        raise ValueError("The tested merge changed. Queue the PR again")
    # GitHub applies branch protections and atomically checks the PR head.
    if current["stack"] != "none":
        # Never release in a finally block. A lost response can hide a live merge.
        tag = reserve(number, head, expected)
        sha = merge_stack_bottom(number, head, tag)
    else:
        result = api(f"pulls/{number}/merge", method="PUT", data={"sha": head, "merge_method": "merge"})
        if not result["merged"]:
            raise RuntimeError("GitHub refused the merge")
        sha = result["sha"]
    print(f"Merged #{number} at {sha}", flush=True)
    actual = api(f"git/commits/{sha}")
    same = (actual["tree"]["sha"] == expected["tree"]
            and [p["sha"] for p in actual["parents"]] == [expected["base"], head])
    # A GITHUB_TOKEN merge suppresses push-triggered Actions. Dispatch explicitly.
    api("actions/workflows/full-corpus.yml/dispatches", method="POST",
        data={"ref": "main", "inputs": {"revision": sha}})
    if not same:
        raise RuntimeError(f"Already merged at {sha}, but main changed during merge. Inspect the commit immediately")
    if current["stack"] != "none":
        release(tag)


def main():
    number, head = os.environ["PR_NUMBER"], os.environ["REVIEWED_HEAD"]
    if os.environ["GITHUB_REF"] != "refs/heads/main":
        raise ValueError("Run the queue from main")
    if sys.argv[1:] == ["prepare"]:
        item = snapshot(number, head)
        item["ci_run"] = tested_run(number, head, item)
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            for key, value in item.items():
                print(f"{key}={value}", file=output)
        action = "Running fresh CI" if item["ci_run"] == "fresh" else f"Reusing CI {item['ci_run']}"
        print(f"{action} for #{number} at {head} with {item['base']} using {item['candidate']}")
    elif sys.argv[1:] == ["merge"]:
        expected = json.loads(os.environ["TESTED"])
        ci_run = expected.pop("ci_run")
        merge(number, head, expected, ci_run)
    else:
        raise ValueError("Expected prepare or merge")


if __name__ == "__main__":
    main()
