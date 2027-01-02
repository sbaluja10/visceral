"""Verify whether PR CI already covered the exact change pushed to main."""
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

CI = ".github/workflows/ci.yml"
CI_JOBS = {
    "Unit tests and lint", "Playground browser tests",
    "Wasm performance", "Native benchmarks", "Full-document text extraction",
    "VM fuzz 1", "VM fuzz 2", "VM fuzz 3", "VM fuzz 4",
    "Reference examples", "Formal verification", "Blood tests",
}


def api(path):
    # This API version includes merge_commit_sha on associated pull requests.
    return json.loads(subprocess.check_output([
        "gh", "api", "-H", "X-GitHub-Api-Version: 2022-11-28",
        f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}"], timeout=20))


def associated_run(run, number, head, base):
    """Filter candidates. This association alone cannot identify the triggering PR."""
    repo_id = int(os.environ["GITHUB_REPOSITORY_ID"])
    if any(not isinstance(repo, dict) or repo.get("id") != repo_id
           for repo in (run.get("repository"), run.get("head_repository"))):
        return False
    # GitHub clears this list after merge. We require the merged PR association
    # from the commit API and a signed PR-specific ref even when this hint exists.
    pulls = run.get("pull_requests")
    if pulls == []:
        return True
    if not isinstance(pulls, list) or len(pulls) != 1 or not isinstance(pulls[0], dict):
        return False
    pr = pulls[0]
    target, source = pr.get("base") or {}, pr.get("head") or {}
    repositories = (target.get("repo"), source.get("repo"))
    return (pr.get("number") == int(number) and target.get("ref") == "main"
            and target.get("sha") == base and source.get("sha") == head
            and all(isinstance(repo, dict) and repo.get("id") == repo_id for repo in repositories))


def verified_merge(number, head, base, sha, run):
    """Verify a locally reconstructed receipt. Never download or execute a PR artifact."""
    repo = os.environ["GITHUB_REPOSITORY"]
    repo_id = os.environ["GITHUB_REPOSITORY_ID"]
    run_id, attempt = run["id"], run["run_attempt"]
    ref = f"refs/pull/{number}/merge"
    workflow = f"https://github.com/{repo}/{CI}@{ref}"
    fields = ("visceral-ci-v1", repo_id, str(run_id), str(attempt), ref, sha, base, head)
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


def explain(message):
    # Only fixed reasons and verified numeric run identifiers belong in Markdown.
    print(message, flush=True)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        try:
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
                print(message, file=summary)
        except OSError:
            # Diagnostics must not invalidate an otherwise verified receipt.
            print("Could not write the job summary.", flush=True)


def tested_run(base, sha):
    """Return the exact verified PR run, or require a fresh run on main."""
    actual = api(f"git/commits/{sha}")
    parents = [p["sha"] for p in actual["parents"]]
    if len(parents) != 2 or parents[0] != base:
        explain("Fresh CI on main. The push is not a single merge on the previous tip.")
        return None
    head = parents[1]
    repo_id = int(os.environ["GITHUB_REPOSITORY_ID"])
    matches = [pr for pr in api(f"commits/{sha}/pulls")
               if pr["merged_at"] and pr["merge_commit_sha"] == sha and pr["base"]["ref"] == "main"
               and pr["head"]["sha"] == head and pr["base"]["repo"]["id"] == repo_id
               and (pr["head"]["repo"] or {}).get("id") == repo_id]
    if len(matches) != 1:
        explain("Fresh CI on main. Missing or ambiguous same-repository PR, including a possible fork.")
        return None
    number = matches[0]["number"]
    # A workflow change must be exercised on main as well.
    if api(f"contents/{CI}?ref={base}")["sha"] != api(f"contents/{CI}?ref={sha}")["sha"]:
        explain("Fresh CI on main. The CI workflow changed.")
        return None

    # Select the newest attempt. The title is untrusted until the attestation,
    # parents and complete Git tree all match the push.
    title = re.compile(rf"PR #{number} merge ([0-9a-f]{{40}}) on {base}")
    runs = api(f"actions/workflows/ci.yml/runs?event=pull_request&head_sha={head}&per_page=100")
    matching = (run for run in runs["workflow_runs"]
                if run["event"] == "pull_request" and run["path"] == CI and run["head_sha"] == head
                and title.fullmatch(run["display_title"]))
    run = max(matching, key=lambda r: r["run_number"], default=None)
    if not run or not associated_run(run, number, head, base):
        explain("Fresh CI on main. No matching PR run on this base or the association is uncertain.")
        return None
    if run["status"] != "completed" or run["conclusion"] != "success":
        explain("Fresh CI on main. The latest matching PR run did not finish successfully.")
        return None
    candidate = title.fullmatch(run["display_title"])[1]
    tested = api(f"git/commits/{candidate}")
    if [p["sha"] for p in tested["parents"]] != parents or tested["tree"]["sha"] != actual["tree"]["sha"]:
        explain("Fresh CI on main. The tested tree or ordered parents differ from the push.")
        return None
    if any(type(run.get(key)) is not int or run[key] < 1 for key in ("id", "run_attempt")):
        explain("Fresh CI on main. Missing run or attempt identifier.")
        return None
    result = api(f"actions/runs/{run['id']}/jobs?filter=latest&per_page=100")
    jobs = result["jobs"]
    if (result["total_count"] != len(jobs) or len(jobs) != len(CI_JOBS)
            or {job["name"] for job in jobs} != CI_JOBS
            or any(job["status"] != "completed" or job["conclusion"] != "success" for job in jobs)):
        explain("Fresh CI on main. Missing, extra or unsuccessful CI jobs.")
        return None
    # filter=latest can combine jobs from different attempts after a partial rerun.
    if any(job.get("run_id") != run["id"] or job.get("run_attempt") != run["run_attempt"]
           or job.get("head_sha") != head for job in jobs):
        explain("Fresh CI on main. Jobs do not share the exact run, attempt and head.")
        return None
    if not verified_merge(number, head, base, candidate, run):
        explain("Fresh CI on main. No verified receipt for this PR merge and run attempt.")
        return None
    return f"{run['id']}:{run['run_attempt']}"


def main():
    try:
        run = tested_run(os.environ["BEFORE"], os.environ["GITHUB_SHA"])
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, IndexError):
        explain("Unable to verify the PR run. Running CI on main.")
        return
    if run:
        explain(f"Reusing verified PR run {run}. Parents and tree match main.")
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            print(f"verified={run}", file=output)


if __name__ == "__main__":
    main()
