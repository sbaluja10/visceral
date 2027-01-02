"""Read-only handoff from owner-directed work to T3's ready and merge actions."""
import argparse
import json
import re
import subprocess
import sys

from tests.ci import preflight, verify_merge

REPO = "sbaluja10/visceral"


def next_action(pr, head, branch, report):
    """Reject partial check summaries even if every reported required check passed."""
    url = f"https://github.com/{REPO}/pull/{pr['number']}"
    if (pr["repository"] != REPO or pr["url"] != url or pr["author"] != REPO.split("/")[0]
            or pr["state"] != "open" or pr["baseBranch"] != "main"
            or pr["headSha"] != head or pr["headBranch"] != branch or branch == "main"
            or pr["mergeability"] != "mergeable" or pr["unresolvedThreads"] != 0
            or pr.get("unresolvedThreadsTruncated") or type(pr["isDraft"]) is not bool):
        raise ValueError("Expected the owner's open, mergeable PR for this branch and head")
    checks = pr["checks"]
    runs = pr["checkRuns"]
    if (checks.get("incomplete") or checks.get("neutral") or checks.get("skipped")
            or checks["failed"] != [] or checks["pending"] != 0
            or checks["passed"] != len(runs)
            or any(run.get("placeholder") or run["status"] != "success" for run in runs)):
        raise ValueError("Wait for successful checks and read the complete check list")
    by_name = {run["name"]: run for run in runs}
    expected = verify_merge.CI_JOBS | {"Astra approval"}
    if len(by_name) != len(runs) or not expected.issubset(by_name):
        raise ValueError("Missing or ambiguous check results")
    if (not re.fullmatch(re.escape(url) + r"#issuecomment-[1-9][0-9]*", report)
            or by_name["Astra approval"]["url"] != report):
        raise ValueError("Astra approval must point to the verified owner report on this PR")
    return "ready" if pr["isDraft"] else "merge"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head", required=True, help="Full commit SHA from the review assignment")
    parser.add_argument("--report", required=True, help="URL of the published passing report")
    args = parser.parse_args()
    try:
        if (preflight.git("rev-parse", "HEAD").decode().strip() != args.head
                or preflight.git("status", "--porcelain")):
            raise ValueError("Expected the clean reviewed commit")
        branch = preflight.git("symbolic-ref", "--short", "HEAD").decode().strip()
        if preflight.git("rev-parse", "--verify", f"refs/remotes/origin/{branch}").decode().strip() != args.head:
            raise ValueError("Expected the reviewed head on the origin branch")
        if not preflight.in_scope(preflight.changed_paths("origin/main")):
            raise ValueError("No standing permission for this diff")
        print(next_action(json.load(sys.stdin), args.head, branch, args.report))
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Hold delivery: {error}")


if __name__ == "__main__":
    main()
