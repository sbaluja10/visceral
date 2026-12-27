---
name: pr-multi-model-review
description: >-
  Run Visceral's mandatory 3-model pull request review gate (Astra via Codex,
  Neon via Antigravity, and Opus via Antigravity) with a >= 9.5/10 confidence
  threshold before marking any PR ready for review or finalizing it.
---

# Visceral Multi-Model PR Review Gate

Use this skill whenever opening, updating, or finalizing a pull request on Visceral.
The thread owning the PR must keep the PR in **Draft** until all 3 panel models independently approve the exact live remote PR `HEAD` commit SHA with confidence **>= 9.5 / 10** (one decimal place), zero blocking findings, and green CI on that exact commit.

## Required Review Panel

Launch **all 3** seats as fresh, independent read-only review delegates in parallel via `delegate_task` (`role: "review"`, `mode: "async"`, `isolation: "shared"`):

| Seat | `providerInstanceId` | `model` | `options` |
| --- | --- | --- | --- |
| **Astra** | `codex` | `gpt-6.3-astra` | `{"reasoningEffort": "high"}` |
| **Neon** | `antigravity` | `gemini-4-neon` | `{"thought_level": "high"}` |
| **Opus** | `antigravity` | `claude-opus-5-5` | `{"thought_level": "high"}` |

Rules:
- Always route **Opus** through `antigravity` (`claude-opus-5-5`), never `claudeAgent`.
- Running all 3 seats as fresh delegates guarantees at least 2 distinct other models review the PR and reduces shared-context author bias on the owning model's seat.
- Call `orchestrator_capabilities` once per thread before the first `delegate_task` call to verify `codex` and `antigravity` and all 3 models are available. If any required provider or model is unavailable, stop, keep the PR in Draft, and ask the user — never skip a seat or silently substitute another model.

## Step-by-Step Workflow

1. **Ensure Draft status before pushing updates, run local checks, and push the branch.**
   - If updating an existing PR that is currently marked Ready, convert it back to **Draft** (`pull_request_update` with `ready: false`, or `gh pr ready --undo`) and confirm the conversion succeeded **before** pushing any new commits, so an unreviewed commit is never exposed as Ready.
   - Run `blood pkg fetch`, `make test`, `make fuzz`, `make verify`, `make test-review-gate`, and the reference suite (`make ci PYTHON=.venv/bin/python`), then push the branch.
2. **Open a new PR as Draft and record exact target metadata.**
   - For a new PR, create it as a Draft (`pull_request_create` with `draft: true`, or `gh pr create --draft`).
   - Ensure the working tree is clean (`git status --porcelain` is empty) and record:
     - `PR_URL` (HTTPS URL) and `PR_NUMBER`
     - `BASE_REF` (typically `origin/main`)
     - `HEAD_SHA=$(git rev-parse HEAD)` (full 40-character commit SHA matching the pushed remote PR head)
3. **Launch all 3 review delegates in parallel.**
   Send 3 async `delegate_task` calls (Astra, Neon, Opus) using the prompt template below. Do not edit files in the shared checkout while the reviews are running. Wait for all 3 delegates to complete (do not poll in a loop).
4. **Validate the gate deterministically.**
   Collect the 3 reviewer JSON objects into a file (e.g. `.reports/pr-review-round-1.json`) using the schema `{"round": 1, "pr": "<PR_URL>", "reviews": [...]}` (optionally recording each delegate's `task_id` on its review object for auditability) and run:
   ```sh
   python3 .agents/skills/pr-multi-model-review/scripts/check_review_gate.py \
     --head-sha "$HEAD_SHA" \
     --input .reports/pr-review-round-1.json \
     --markdown-out .reports/pr-review-summary.md
   ```
   The script rejects duplicate JSON keys, enforces all 3 required `(provider, model)` seats (rejecting any case/punctuation variant of `claudeAgent`), exact 40-char `head_sha` match, exact Decimal one-decimal-place `confidence >= 9.5`, `verdict == "approve"`, non-empty `summary`, valid string `non_blocking_notes`, empty `blocking_findings`, and `round <= 3`. It exits `0` only if the gate passes.
5. **Handle failures (fix and re-review).**
   If the gate exits non-zero:
   - Inspect every blocking finding across all 3 models.
   - Fix valid issues, re-run local checks, commit, and push a new `HEAD_SHA`.
   - If you believe a finding is a false positive, gather concrete code/ISO 32000-1 evidence rather than ignoring it.
   - Launch fresh `delegate_task` re-reviews including the original PR brief, prior findings, summary of fixes (and any evidence-backed objections), and the new `HEAD_SHA`. Whenever commits changed, re-run **all 3** models on the new `HEAD_SHA` so every model signs off on the exact final commit. If no commits changed (rebuttal only), re-run the dissenting model(s) and keep the approving reviews from the same `HEAD_SHA`.
   - **Maximum 3 total rounds** (Round 1 initial + up to 2 re-review rounds; every review or rebuttal-only re-review cycle increments `round`). If consensus `>= 9.5/10` is still not achieved after Round 3, leave the PR as **Draft**, post the summary and unresolved disagreements on the PR, and escalate to the user.
6. **Verify live remote state and finalize the PR (Draft -> Ready).**
   Immediately before posting the final summary and marking the PR ready:
   - Fetch the live remote PR state (`pull_request_read` with `include: ["checks"]`, or `gh pr view <PR_NUMBER> --json headRefOid,statusCheckRollup,isDraft`).
   - Verify that the live remote `headRefOid` **equals** `$HEAD_SHA` (the exact SHA validated by `check_review_gate.py`) and that all required GitHub CI checks (`Blood tests`, `Reference examples`, `Formal verification`) succeeded on that exact `headRefOid`.
   - If the remote PR head advanced (e.g., due to a concurrent push), **do not finalize** — sync locally and restart all 3 reviews against the new `headRefOid`.
   - Once the live remote SHA, CI checks, and `check_review_gate.py` (exit `0`) all match:
     - Post `.reports/pr-review-summary.md` as a comment on the PR (`pull_request_respond` or `gh pr comment`).
     - Mark the PR **Ready for review** (`pull_request_update` with `ready: true`, or `gh pr ready`).
     - Classify the PR as ready in your reply to the user. Never merge unless the user explicitly asked to merge.

## Testing the Gate Script

Run the validator unit tests with:
```sh
make test-review-gate
# or directly:
python3 -m unittest discover -s .agents/skills/pr-multi-model-review/scripts -p 'test_*.py' -v
```

## Confidence Scoring Rubric (`0.0` to `10.0`, one decimal place)

- **`9.5 – 10.0` (PASS / READY)**: No correctness bugs, no ISO 32000-1 specification violations, no formal-verification shortcuts (models remain independent of parser helpers, bounds/baselines are intact, negative controls and `assert_proved()` hold), no security/DoS/bounds hazards, and tests/benchmarks/docs accurately reflect the diff. Only trivial non-blocking polish notes (if any) remain.
- **`8.5 – 9.4` (CHANGES REQUESTED — localized gaps)**: Small edge case, missing test or proof obligation, imprecise specification/doc claim, or maintainability defect that should be fixed before marking ready.
- **`< 8.5` (CHANGES REQUESTED — significant issues)**: Correctness bug, spec mismatch, flawed formal model or missing counterexample, regression, or unsafe behavior.

Reviewers must calibrate honestly: never inflate a score to clear `9.5`, and never withhold `9.5+` solely over subjective formatting nits when correctness, verification, and clarity are solid.

## Reviewer Prompt Template

Pass this brief to each of the 3 `delegate_task` reviewers (substituting values in `<...>`):

```text
You are an independent read-only reviewer on Visceral's mandatory 3-model PR review panel.
Do NOT modify any files, do NOT run git write commands, and do NOT comment on or modify the PR on GitHub.

Target:
- Repository checkout: <REPO_PATH>
- PR: <PR_URL> (#<PR_NUMBER>)
- Base ref: <BASE_REF>
- Exact HEAD SHA to review: <HEAD_SHA>
- Assigned reviewer identity: provider="<PROVIDER>", model="<MODEL>"
- Round: <ROUND>
- Context / prior round findings & fixes (if round > 1): <PRIOR_CONTEXT_OR_NONE>

Instructions:
1. Verify `git -C <REPO_PATH> rev-parse HEAD` equals `<HEAD_SHA>` and `git -C <REPO_PATH> status --porcelain` is empty so files on disk match `<HEAD_SHA>`.
2. Inspect the full diff (`git -C <REPO_PATH> diff <BASE_REF>...<HEAD_SHA>`) and read every modified/added file in full (plus relevant neighbors like `AGENTS.md`, `docs/specification.md`, and CI workflows).
3. Review strictly for:
   - Correctness, edge cases, and Blood semantics (if Blood code changed)
   - ISO 32000-1 specification fidelity (if parser/spec/fixtures changed)
   - Formal verification integrity: independent models, `assert_proved()`, negative controls, no relaxed bounds or dropped tests (if verification changed)
   - Tests, fuzzing, benchmarks, scripts, CI, and documentation accuracy
   - Security, safety, and policy enforcement holes
4. Score your confidence that this exact commit is ready for review on a 0.0–10.0 scale with at most one decimal place. Pass threshold is 9.5/10 with zero blocking findings. Do not inflate scores to pass, and do not withhold 9.5+ for purely subjective nits.

Return ONLY a single JSON object (inside a ```json fenced block) with this exact schema:
{
  "provider": "<PROVIDER>",
  "model": "<MODEL>",
  "head_sha": "<HEAD_SHA>",
  "verdict": "approve" | "changes_requested",
  "confidence": 0.0,
  "summary": "1-3 sentence assessment of the PR.",
  "blocking_findings": [
    {
      "severity": "high" | "medium",
      "location": "path/to/file:line",
      "issue": "Clear description of the problem.",
      "suggested_fix": "Concrete fix."
    }
  ],
  "non_blocking_notes": ["Optional short polish note."]
}
```
