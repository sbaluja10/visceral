"""Reflect the repository owner's latest published Astra decision on the PR head."""
import json
import os
import subprocess

from check_review_gate import require_public_approval

CONTEXT = "Astra approval"


def decision(comments, owner_id, pr_url, head):
    reports = [c for c in comments if c["user"]["id"] == owner_id
               and c["body"].startswith("## Astra PR Review Gate:")]
    if not reports:
        return "pending", "Awaiting the owner's Astra report", pr_url
    latest = max(reports, key=lambda c: c["id"])
    try:
        if latest["created_at"] != latest["updated_at"]:
            raise ValueError("Edited report")
        require_public_approval(latest["body"].replace("\r\n", "\n").rstrip(), pr_url, head)
    except ValueError:
        return "failure", "A new passing Astra report is required for this head", latest["html_url"]
    return "success", "Astra approved this head with no blockers", latest["html_url"]


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    number = int(os.environ["PR_NUMBER"])
    api = ["gh", "api"]
    pr = json.loads(subprocess.check_output([*api, f"repos/{repo}/pulls/{number}"]))
    if pr["state"] != "open" or pr["base"]["ref"] != "main":
        return
    head = pr["head"]["sha"]
    pages = json.loads(subprocess.check_output([
        *api, "--paginate", "--slurp", f"repos/{repo}/issues/{number}/comments?per_page=100"]))
    state, description, url = decision(
        (comment for page in pages for comment in page), int(os.environ["GITHUB_REPOSITORY_OWNER_ID"]),
        pr["html_url"], head)
    subprocess.run([*api, "--method", "POST", f"repos/{repo}/statuses/{head}", "--silent", "--input", "-"],
                   check=True, text=True,
                   input=json.dumps(dict(context=CONTEXT, state=state, description=description, target_url=url)))
    print(f"PR #{number} at {head}: {state}")


if __name__ == "__main__":
    main()
