---
name: pr-multi-model-review
description: Open or update a Visceral draft PR, obtain independent reviews with a Neon quota fallback, validate the exact commit, mark a PR ready or merge on explicit request.
---

# Visceral PR review and publication

Keep the PR in draft until both reviewers independently approve the same live head at **9.5/10 readiness or higher** with zero blocking findings and all required CI checks passing. Apply the threshold to each review separately. For a review-only request, report the findings and leave publication and status changes to the PR owner.

## Prepare the draft

1. Complete [validation](../../../tests/README.md) for the revision you intend to publish. For an existing ready PR, convert it back to draft and confirm that state **before pushing any new commits**.
2. Push the tested branch. Open new PRs as drafts. Use the [description skill](../pr-description/SKILL.md) when opening a PR and after every push.
3. Read the live PR URL, base and full head SHA. Fetch the base ref. Confirm `git status --porcelain` is empty and `git rev-parse HEAD` matches the pushed head. Use this exact commit throughout the round.

## Obtain independent reviews

Check `orchestrator_capabilities` before the first delegation in the thread. Start both reviewers in parallel as fresh `delegate_task` calls with `role: "review"`, `mode: "async"`, `isolation: "shared"` and the following targets, even if the author used one of these models.

| Reviewer | providerInstanceId | model | options |
| --- | --- | --- | --- |
| Astra | `codex` | `gpt-6.3-astra` | `{"reasoningEffort":"high"}` |
| Neon | `antigravity` | `gemini-4-neon` | `{"thought_level":"high"}` |

Send the contents of the [independent reviewer brief](reviewer.md) with the original task, checkout path, PR URL, base, full head SHA, assigned provider and model, and round. Include the Mac and Boat rules from AGENTS.md. Do not give reviewers the cutoff, other reviews, expected scores or the coordinator's preferred outcome. On recheck include prior issues, fixes and contrary evidence without attribution or votes. Leave the shared checkout untouched.

### Neon quota fallback

If the Neon task fails **before returning a verdict** and the provider explicitly reports exhausted quota, automatically assign a fresh second review to `codex` / `gpt-6.2-sol` with `{"reasoningEffort":"high"}` in the same round. Keep Astra's independent review. Use the identical brief and SHA. Verify the actual failure against the task result and keep it locally. Tell the author about the substitution. Try Neon first on each new round.

A timeout, generic rate limit, missing model, invalid response, low score or adverse verdict never permits substitution. Never drop a finding or request a third vote. If another required reviewer fails, including Sol, keep the draft and report the missing verdict. Follow each delegation's completion instructions and check the actual provider, executed model and SHA against every response.

## Validate the results

Save the two original JSON objects in `.reports/pr-<number>/review-round-<round>.json` using the shape `{"round": N, "pr": "PR_URL", "reviews": [ASTRA, NEON]}`. Keep numeric precision and duplicate keys intact for validation. Get `PR_URL`, `PR_NUMBER` and `HEAD_SHA` from the live PR independently of the report. Use the full HTTPS URL, the verified 40-character hash and the current `ROUND`. Historical confidence-only reports require fresh reviews.

Only for the quota fallback, use `[ASTRA, SOL]` and include this top-level `neon_failure` record with the actual failed assignment. The validator checks the record against the round and SHA. The coordinator is responsible for verifying the provider failure. Never publish the raw report or private task metadata.

```json
{"provider":"antigravity","model":"gemini-4-neon","status":"failed","reason":"quota_exhausted","task_id":"FAILED_TASK_ID","head_sha":"HEAD_SHA","round":1}
```

```sh
report=".reports/pr-$PR_NUMBER/review-round-$ROUND"
python3 .agents/skills/pr-multi-model-review/scripts/check_review_gate.py \
  --pr "$PR_URL" --head-sha "$HEAD_SHA" --round "$ROUND" --input "$report.json" --markdown-out "$report.md" --json
```

Only exit 0 passes. Exit 1 indicates failed review requirements. Exit 2 indicates a malformed report or command error. Never reuse old output after a failed command. Preserve the original verdicts and correct collection errors at their source.

### Start a new round

Compare conflicting judgements on the same input against the original contract. Reproduce the failure or trace it to a specific clause, test or invariant. Record the finding, evidence and decision locally. Fix valid issues or send a concrete rebuttal. Request missing evidence explicitly. Never average scores, edit a verdict, or ask for a higher score. Allow at most three rounds total, including rebuttals.

- If the head changed, [prepare the draft](#prepare-the-draft) again and repeat both reviews.
- For a rebuttal on the same commit, reuse a passing primary review and rerun the dissenting seat. A quota record expires after its round. When Sol reviewed, start the second seat with Neon again and give it any outstanding objections.
- If the round limit is reached without consensus, keep the PR in draft, update the body, post the unresolved findings and ask the maintainer to decide.

## Publish the evidence

Read the live PR head and required checks before finalizing. If the head changed, [start a new round](#start-a-new-round). Confirm the report names the same PR, the SHA matches the validated result and Blood tests, Reference examples, Formal verification and any other required checks succeeded on it.

Check the rendered Markdown for private details before posting it as a PR comment. Refresh the [PR description](../pr-description/SKILL.md) with the posted report and final results. Recheck the saved body, live head and CI immediately before marking the PR ready, then confirm the resulting state. If a push invalidates the evidence, return to draft. Merge only on explicit request.

## Check review quality

Use the [blind calibration and outcomes guide](../../../tests/review/README.md) when the models, rubric or reviewer instructions change. Record additional rounds and any confirmed defects found after merge. Keep exercise results separate from live approvals.
