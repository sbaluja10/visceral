# Visceral

Visceral targets ISO 32000-1:2008 (PDF 1.7). Keep the parser in Blood. Python is for reference checks, orchestration and measurement. Use `blood guide` and `blood guide std` with the pinned compiler.

## Context management

- Delegate independent investigations that require reading large amounts of code or logs to subagents. Ask for concise findings with file and line references.
- Read only relevant file sections. Redirect verbose command output to a log, preserve the exit status, and bring only summaries and relevant failure details into the conversation.

## For every parser feature

1. Start with a clause and a failing example. Record the expected output by hand and preserve raw string bytes. Keep redistribution rights clear for new fixtures.
2. Add or extend an **independent** finite-state model in [tests/verification](tests/verification/README.md) wherever the feature has a meaningful finite abstraction. Derive its transitions from the standard. Keep it independent of parser helpers and fixture answers. If a property needs a different method, document why and how it will be checked.
3. State the input alphabet, bounds, resource policies, fairness assumptions, safety invariants and liveness obligations. Explore exact reachable states with deadlock checks. Require `assert_proved()` for every positive verification obligation. Never accept sampled, incomplete or unknown results as proofs.
4. Add an intentional fault. Check the violation identity and exact trace or repeating cycle. Reproduce any newly found failure before fixing it. Review state and transition counts before adjusting [the coverage manifest](tests/verification/report.py).
5. Once real parser code exists, test it separately using `Spec.try_refine_out` or equivalent and `assert_proved()`. Check both the projected state and per-step output. Track model proofs and implementation proofs separately in [the specification tracker](docs/specification.md).
6. Add a focused benchmark, include the feature in the complete parser workload when available, and follow [the benchmark skill](.agents/skills/pdf-benchmark/SKILL.md) for comparisons.
7. For observable behavior, extend the [browser playground](playground/README.md) in the same change. Show the real Blood output on an example, link it back to the input bytes and add a browser test. Keep the reference and proof suites independent. If the feature cannot run in WebAssembly, document the limitation.

## Before publishing

Run `blood pkg fetch` on a fresh checkout. Run `make test`, `make fuzz`, `make verify` and the independent reference suite as described in [README.md](README.md). Keep verification a distinct required CI job. Do not silently drop a failing test, raise an input bound or replace a baseline to make a change pass.

Run `make test-playground` for changes to the playground or the parser code it uses. Include the result separately in the PR testing evidence.

## Pull requests

Use [the PR description skill](.agents/skills/pr-description/SKILL.md) when drafting or updating a PR. Put context, the solution, testing evidence and AI review evidence in the body, in that order. Refresh evidence after each push.

Follow [the review workflow](.agents/skills/pr-multi-model-review/SKILL.md). Open PRs as drafts. Before pushing updates to a ready PR, return it to draft and confirm the change.

- Run fresh, independent read-only reviews with **Astra and Neon**. Both must approve the exact pushed head with at least 9.5/10 confidence each and zero blocking findings. A new head requires both reviews again.
- Validate the reports with [the review validator](.agents/skills/pr-multi-model-review/scripts/check_review_gate.py). Allow at most three rounds including rebuttals. If either reviewer is unavailable or consensus fails, keep the PR in draft and report the blocker.
- Before marking ready, publish the review summary, refresh the PR body and confirm the live head still matches the reviews and all required CI checks passed. Merge only when explicitly asked.
