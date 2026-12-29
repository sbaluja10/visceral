# Calibrate independent reviews

Run `make test-review-gate` for the policy tests and the checkout checks. They inspect local Markdown links, benchmark names and namespaces, test selections and coverage floors, verification manifests, proof totals and refinement links. They use Python's standard library and Make dry runs to verify the standard and fuzz selections and required assurance runners. These checks cannot establish that a proof or benchmark passed.

## Blind historical exercise

Use a full clone. The [case manifest](cases.json) pins 10 correctness defects, 5 test or verification gaps, 5 minor issues and 10 clean controls. Each exercise covers the paths in its diff. A clean label means no known blocker in that scope. Historical fixes and prior approvals are evidence for provisional labels. Have an independent maintainer check the labels against the original contract before using scores to change policy. Freeze the key before evaluating a reviewer.

1. Run `python3 -m tests.review.calibration prepare /tmp/visceral-review-packets` with a new directory outside the repository. The exporter reads Git objects locally. Each packet contains the [brief](../../.agents/skills/pr-multi-model-review/reviewer.md), a scoped diff, the resulting files and selected supporting sources from the same revision. It omits commit history, votes, labels and future fixes.
2. Give a fresh reviewer just one packet at a time, with the assigned provider and model. Isolate it from the checkout and other packets. Use the opaque case ID as `head_sha`. Keep its original JSON as `RUN/c01.json`, etc. Store separate runs per model, effort and brief revision. Record those settings and the manifest revision alongside the results. Never submit exercise results to the live gate.
3. After all responses are frozen, have an independent adjudicator compare them to the key. Record `RUN/adjudications.json` with one entry per case. For example, if only the second finding is valid and identifies the target, use this entry.

```json
{
  "c01": {"confirmed": [2], "match": 2, "reason": "The second trace reproduces the target. The first assumes an unsupported feature."}
}
```

   Use one-based indices into `blocking_findings`. List each confirmed blocker once, excluding duplicate claims. A target mentioned only as a note counts as missed. Set `match` to null for a miss, a minor issue or a clean control. Record a reason even for no findings. If a control reveals a genuine new defect, adjudicate and version the changed key, then rerun affected comparisons.
4. Run `python3 -m tests.review.calibration score RUN`. Scoring rejects responses that violate the live evidence contract. It accepts the exercise ID in place of a commit SHA and leaves the live readiness cutoff out of the scoring. Compare runs on identical cases. Report sample sizes, missed targets, unnecessary blocks and abstentions. Repeat after model, rubric or prompt changes. Keep raw responses and labels separate from publications.

The initial diagnostic targets are 100% critical and 95% high detection, 90% confirmed blockers, at most 5% blocked clean changes and 85% severity agreement with the key on matched blockers. These are exploratory targets for larger samples. A null percentage means there were no examples to measure. In a ten-case clean set, a single false block moves the rate by ten percentage points.

## Monitor merged changes

Keep an audit file outside the checkout or in the ignored `.reports/` directory. Use one record per observed merged PR. Start with every PR in a chosen period, including those without failures. Use a common follow-up window, for example 30 days after merge. Confirm each escape against the merged revision and link the regression test or corrective change. Count an extra round as avoidable only if evidence shows it was triggered solely by a false blocker, cosmetic concern or scoring inconsistency. Exclude substantive fixes and required repeats after unrelated pushes from that numerator.

```json
[
  {
    "pr": 123,
    "merged_sha": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "observed_through": "2026-12-28",
    "rounds": 2,
    "avoidable_rounds": ["Round 2 only corrected prose. See the first report."],
    "escaped_defects": []
  }
]
```

Run `python3 -m tests.review.calibration outcomes .reports/review-outcomes.json` to count affected PRs, confirmed escaped defects, and avoidable rounds as a share of all extra rounds. A missing observation is unknown. Do not enter an empty defect list for an unaudited PR.
