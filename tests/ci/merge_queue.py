"""Trusted controller for one maintainer-dispatched merge. Never check out PR code here."""
import json
import os
import re
import subprocess
import sys
import time


def api(path, *, method="GET", data=None):
    args = ["gh", "api", "--method", method, f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}"]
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
    base = pr["base"]["sha"]
    candidate = pr["merge_commit_sha"]
    if not candidate or api("git/ref/heads/main")["object"]["sha"] != base:
        raise ValueError("main moved or the test merge is unavailable. Queue the PR again")
    commit = api(f"git/commits/{candidate}")
    if [p["sha"] for p in commit["parents"]] != [base, head]:
        raise ValueError("Stale test merge. Queue the PR again")
    return {"base": base, "candidate": candidate, "tree": commit["tree"]["sha"]}


def merge(number, head, expected):
    current = snapshot(number, head)
    if current != expected:
        raise ValueError("The tested merge changed. Queue the PR again")
    # GitHub applies branch protections and atomically checks the PR head.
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
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            for key, value in item.items():
                print(f"{key}={value}", file=output)
        print(f"Testing #{number} at {head} with {item['base']} using {item['candidate']}")
    elif sys.argv[1:] == ["merge"]:
        merge(number, head, json.loads(os.environ["TESTED"]))
    else:
        raise ValueError("Expected prepare or merge")


if __name__ == "__main__":
    main()
