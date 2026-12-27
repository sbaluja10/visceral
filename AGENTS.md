# Visceral

Visceral targets ISO 32000-1:2008 (PDF 1.7). Keep the parser in Blood. Python is for reference checks, orchestration and measurement. Use `blood guide` and `blood guide std` with the pinned compiler.

## For every parser feature

1. Start with a clause and a failing example. Record the expected output by hand and preserve raw string bytes. Keep redistribution rights clear for new fixtures.
2. Add or extend an **independent** finite-state model in [tests/verification](tests/verification/README.md) wherever the feature has a meaningful finite abstraction. Derive its transitions from the standard. Keep it independent of parser helpers and fixture answers. If a property needs a different method, document why and how it will be checked.
3. State the input alphabet, bounds, resource policies, fairness assumptions, safety invariants and liveness obligations. Explore exact reachable states with deadlock checks. Require `assert_proved()` for every positive verification obligation. Never accept sampled, incomplete or unknown results as proofs.
4. Add an intentional fault. Check the violation identity and exact trace or repeating cycle. Reproduce any newly found failure before fixing it. Review state and transition counts before adjusting [the coverage manifest](tests/verification/report.py).
5. Once real parser code exists, test it separately using `Spec.try_refine_out` or equivalent and `assert_proved()`. Check both the projected state and per-step output. Track model proofs and implementation proofs separately in [the specification tracker](docs/specification.md).
6. Add a focused benchmark, include the feature in the complete parser workload when available, and follow [the benchmark skill](.agents/skills/pdf-benchmark/SKILL.md) for comparisons.

## Before publishing

Run `blood pkg fetch` on a fresh checkout. Run `make test`, `make fuzz`, `make verify` and the independent reference suite as described in [README.md](README.md). Keep verification a distinct required CI job. Do not silently drop a failing test, raise an input bound or replace a baseline to make a change pass.

## Pull request review gate

Every pull request on Visceral must pass an independent 3-model review panel before it is finalized or marked ready for review. Follow [the multi-model PR review skill](.agents/skills/pr-multi-model-review/SKILL.md).

- **Required panel** (always run all 3 seats as fresh, independent read-only review delegates via `delegate_task`, guaranteeing at least 2 distinct other models plus a fresh independent review of the owning model's seat to reduce shared-context author bias):
  - **Astra**: `providerInstanceId: "codex"`, `model: "gpt-6.3-astra"` (`options: { "reasoningEffort": "high" }`)
  - **Neon**: `providerInstanceId: "antigravity"`, `model: "gemini-4-neon"` (`options: { "thought_level": "high" }`)
  - **Opus**: `providerInstanceId: "antigravity"`, `model: "claude-opus-5-5"` (`options: { "thought_level": "high" }`) — always route Opus through `antigravity`, never `claudeAgent`.
- **Draft first (and back to Draft before pushing updates)**: Open every new PR as a Draft (`draft: true` / `gh pr create --draft`). Before pushing new commits to an already-ready PR, convert it back to Draft (`ready: false` / `gh pr ready --undo`) and confirm the conversion succeeded before pushing so unreviewed commits are never exposed on a Ready PR. The thread owning the PR must not mark the PR ready for review, classify it as ready, or merge it until the gate passes.
- **Pass criteria**: All 3 panel models must independently review the exact current pushed `HEAD` commit SHA and return `verdict: "approve"`, `confidence >= 9.5` (out of `10.0`, one decimal place), and zero `blocking_findings`, validated by `.agents/skills/pr-multi-model-review/scripts/check_review_gate.py`. Immediately before marking the PR ready, re-verify the live remote PR `headRefOid` matches the validated SHA and all required CI checks passed on that exact commit.
- **Fixes and re-reviews**: If any model scores below `9.5`, requests changes, or reports a blocking finding, address the issues (or document concrete spec/code evidence for any false positive), push the new commit, and re-run fresh reviews against the new `HEAD` SHA (all 3 models whenever code changes). Cap automatic cycles at 3 total rounds (including rebuttal-only re-reviews); if consensus is still not reached, keep the PR as Draft and escalate to the user. Never lower the `9.5` threshold, skip a reviewer, or silently substitute another model.
