"""Trusted controller for one maintainer-dispatched merge. Never check out PR code here."""
import json
import os
import re
import subprocess
import sys
import time

CI = ".github/workflows/ci.yml"
CI_JOBS = {
    "Unit tests and lint", "Fuzz and exhaustive tests", "Playground browser tests",
    "Wasm performance", "Native benchmarks", "Full-document text extraction",
    "Reference examples", "Formal verification", "Blood tests",
}


def api(path, *, method="GET", data=None):
    args = ["gh", "api", "--method", method, "-H", "X-GitHub-Api-Version: 2026-03-10",
            f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}"]
    body = None
    if data is not None:
        args.extend(["--input", "-"])
        body = json.dumps(data)
    text = subprocess.check_output(args, text=True, input=body)
    return json.loads(text) if text else None


def snapshot(number, head):
    """Only queue ready, same-repository PRs explicitly approved for this exact revision."""
    if not re.fullmatch(r"[1-9][0-9]*", number) or not re.fullmatch(r"[0-9a-f]{40}", head):
        raise ValueError("Supply the PR number and full reviewed head SHA")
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

    # head_sha alone misses base changes. The trusted run-name records both
    # github.sha (the merge ref) and the actual BASE used for comparisons.
    title = f"PR #{number} merge {candidate} on {base}"
    runs = api(f"actions/workflows/ci.yml/runs?event=pull_request&head_sha={head}&per_page=100")
    matching = (run for run in runs["workflow_runs"]
                if run["event"] == "pull_request" and run["path"] == CI and run["head_sha"] == head
                and run["head_repository"] and run["head_repository"]["id"] == run["repository"]["id"]
                and run["display_title"] == title)
    run = max(matching, key=lambda r: r["run_number"], default=None)
    if not run:
        return "fresh"
    if run["status"] != "completed" or run["conclusion"] != "success":
        raise ValueError(f"CI run {run['id']} has not passed for this merge. Check it before resubmitting")
    result = api(f"actions/runs/{run['id']}/jobs?filter=latest&per_page=100")
    jobs = result["jobs"]
    if (result["total_count"] != len(jobs) or len(jobs) != len(CI_JOBS)
            or {job["name"] for job in jobs} != CI_JOBS
            or any(job["status"] != "completed" or job["conclusion"] != "success" for job in jobs)):
        raise ValueError(f"CI run {run['id']} has missing or unsuccessful jobs")
    return f"{run['id']}:{run['run_attempt']}"


def merge_stack_bottom(number, head):
    path = f"pulls/{number}/merge-async"
    result = api(path, method="PUT", data={"sha": head, "merge_method": "merge", "merge_action": "direct_merge"})
    # Leave time in the three-minute job to verify the merge and start coverage.
    for _ in range(45):
        if result["status"] != "pending":
            break
        pending = result["details"]
        if (pending["expected_head_sha"] != head or pending["merge_method"] != "merge"
                or pending["merge_action"] != "direct_merge" or pending.get("bypass_rules")):
            raise RuntimeError("Unexpected pending merge request. Inspect the PR before retrying")
        time.sleep(2)
        result = api(f"{path}/{pending['uuid']}")
    if result["status"] != "merged":
        raise RuntimeError(f"Merge not confirmed ({result['status']}). Inspect PR #{number} before retrying")
    return result["details"]["sha"]


def merge(number, head, expected, ci_run="fresh"):
    if ci_run != "fresh" and tested_run(number, head, expected) != ci_run:
        raise ValueError("The successful PR run changed. Queue the PR again")
    current = snapshot(number, head)
    if current != expected:
        raise ValueError("The tested merge changed. Queue the PR again")
    # GitHub applies branch protections and atomically checks the PR head.
    if current["stack"] != "none":
        sha = merge_stack_bottom(number, head)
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
