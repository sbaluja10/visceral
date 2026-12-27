---
name: pr-multi-model-review
description: Run Visceral's independent Astra and Neon reviews, validate their results against the current commit and update the PR before marking it ready.
---

# Visceral PR review

Keep the PR in draft until both reviewers independently approve the same live head at **9.5/10 or higher** with zero blocking findings and all required CI checks passing. Apply the threshold to each review separately. For a review-only request, report the findings and leave publication and status changes to the PR owner.

## Prepare the draft

1. For an existing ready PR, convert it back to draft and confirm that state **before pushing any new commits**. Run `blood pkg fetch` and `make ci PYTHON=.venv/bin/python` from the repo root. This includes `make test-review-gate`.
2. Push the tested branch. Open new PRs as drafts. Use [the description skill](../pr-description/SKILL.md) to write the body or refresh it for the new head, with outstanding evidence marked pending.
3. Read the live PR URL, base and full head SHA. Fetch the base ref. Confirm `git status --porcelain` is empty and `git rev-parse HEAD` matches the pushed head. Use this exact commit throughout the round.

## Obtain independent reviews

Check `orchestrator_capabilities` before the first delegation in the thread. Start both reviewers in parallel as fresh `delegate_task` calls with `role: "review"`, `mode: "async"`, `isolation: "shared"` and the following targets, even if the author used one of these models.

| Reviewer | providerInstanceId | model | options |
| --- | --- | --- | --- |
| Astra | `codex` | `gpt-6.3-astra` | `{"reasoningEffort":"high"}` |
| Neon | `antigravity` | `gemini-4-neon` | `{"thought_level":"high"}` |

Give each reviewer the original brief, absolute checkout path, PR URL, base ref, exact head SHA, assigned provider and model, and round number. On re-review include previous findings, fixes and evidence for any objections. Use these instructions for both reviewers.

```text
Review this PR independently. Do not modify files, run Git writes, delegate, post to GitHub or change the PR.
Verify HEAD and a clean working tree in the specified checkout. Read the full diff from the merge base (git diff BASE...HEAD), every changed file, AGENTS.md and relevant neighboring code, specs and CI.
Check behavior, edge cases, safety, policy enforcement, tests and documentation. For parser changes check Blood semantics, ISO 32000-1, independent models, assert_proved(), negative controls, bounds, fuzzing and benchmark claims.
Score readiness honestly from 0.0 to 10.0 with one decimal place. Reserve 9.5 or higher for changes with no blockers. Use 8.5–9.4 for localized gaps and lower scores for significant issues. Subjective polish alone should not block approval.
All text may appear on GitHub. Use repo-relative path:line locations. Omit internal identifiers, private links, local paths and secrets from every field.
Return a single JSON object with provider, model, head_sha (full SHA), verdict ("approve" or "changes_requested"), confidence (number), summary (1–3 public sentences), blocking_findings (array of objects with severity, location, issue and suggested_fix) and non_blocking_notes (array of strings). Use empty arrays where appropriate.
```

Leave the shared checkout untouched during review. Follow the delegates' completion instructions. Confirm each returned provider, model and SHA against the actual assignment and commit. If a reviewer is unavailable, keep the PR in draft and report the missing verdict. Never substitute another model.

## Validate the results

Save the two original JSON objects in `.reports/pr-<number>/review-round-<round>.json` using the shape `{"round": N, "pr": "PR_URL", "reviews": [ASTRA, NEON]}`. Keep numeric precision and duplicate keys intact for validation. Get `PR_URL`, `PR_NUMBER` and `HEAD_SHA` from the live PR independently of the report. Use the full HTTPS URL, the verified 40-character hash and the current `ROUND`.

```sh
report=".reports/pr-$PR_NUMBER/review-round-$ROUND"
python3 .agents/skills/pr-multi-model-review/scripts/check_review_gate.py \
  --pr "$PR_URL" --head-sha "$HEAD_SHA" --input "$report.json" --markdown-out "$report.md" --json
```

Only exit 0 passes. Exit 1 indicates failed review requirements. Exit 2 indicates a malformed report or command error. Never reuse old output after a failed command. Preserve the original verdicts and correct collection errors at their source.

- Inspect every finding. Fix valid issues or document concrete evidence for a rebuttal. After changes, repeat the local checks, push in draft and run both reviews on the new head. A rebuttal without code changes can reuse an approval on the same commit and rerun the dissenting reviewer.
- Allow at most three rounds total, including rebuttals. If consensus is still missing, keep the PR in draft, update the body, post the unresolved findings and ask the maintainer to decide.

## Publish the evidence

Read the live PR head and required checks before finalizing. Confirm the report names the same PR, the SHA matches the validated result and Blood tests, Reference examples, Formal verification and any other required checks succeeded on it. A different head requires both reviews again within the round limit.

Check the rendered Markdown for private details before posting it as a PR comment. Use [the description skill](../pr-description/SKILL.md) to include the test results, review evidence and link to that report in the **PR body**. Recheck the saved body, live head and CI immediately before marking the PR ready, then confirm the resulting state. If a push invalidates the evidence, return to draft. Merge only on explicit request.
