# Release checks and PDF coverage

## Submit a reviewed PR

Keep the [review policy](../../.agents/skills/pr-multi-model-review/SKILL.md) in force. A maintainer
checks the evidence, marks the PR ready and submits the reviewed 40-character head SHA.
Use **Actions → [Merge queue](https://github.com/sbaluja10/visceral/actions/workflows/merge-queue.yml) → Run workflow**
on `main`. Enter the PR number and the commit from the review report. The equivalent CLI command is

```sh
gh workflow run merge-queue.yml --ref main -f pr=NUMBER -f reviewed_head=FULL_REVIEWED_SHA
```

Submitting a PR authorizes a merge if validation passes. The queue relies on the maintainer
to verify the AI reviews. GitHub still checks branch rules. No draft enters automatically.
Only same-repository PRs against `main` are eligible. Cancel a waiting run in Actions to
withdraw it. A new head requires a new review and submission.

The [Actions concurrency group](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)
runs one entry at a time with up to 100 pending entries in order of arrival at the group.
Each entry reads `refs/pull/NUMBER/merge` and verifies that its two parents are the
current `main` and the reviewed head, in that order.

| What the queue finds | What happens |
| --- | --- |
| All nine jobs passed on one attempt and the signed receipt verifies | Recheck the receipt, run ID, attempt and jobs immediately before merge. Skip duplicate validation. |
| New merge commit, no matching run, partial rerun, unverifiable receipt or a PR that edits `ci.yml` | Run the trusted eight jobs and their aggregate on the proposed merge. |
| Matching run pending, failed, cancelled or missing a job | Stop. Finish or fix the PR checks before resubmitting. |
| Reviewed head, preview, reused run or proof changes during validation | Stop. Check the new revision and resubmit. |

Two PRs can share one head commit. GitHub can associate a run with either PR
even when the other triggered it. The title and PR association narrow the search
to the newest matching run. The queue never falls back to an older green run.
If `ci.yml` changed on `main` since dispatch, resubmit from current `main`.

For a same-repository PR targeting `main`, **Blood tests** first requires all
eight jobs to pass. It then writes a short receipt with the repository ID, run ID,
attempt, PR merge ref, merge SHA and both parent SHAs. The aggregate runs no PR
code and has no checkout. Only this job in CI can request an identity token and
write a [GitHub artifact attestation](https://docs.github.com/en/actions/concepts/security/artifact-attestations).
The reusable caller must allow these permissions, but the eight jobs that check
out code retain only read access. Signing skips queue runs and forks. For public
repositories, Sigstore records the signing event in its public transparency log.
The receipt contains no source, PDF data or credentials.

The queue compares the CI definition with `main` and reconstructs the expected
receipt locally. It uses `gh attestation verify` to require a GitHub-hosted runner,
the exact PR merge ref, and the candidate SHA for both the source and signing
workflow. It checks the certificate's repository ID, calling workflow path and
revision, event, run ID and attempt. No PR artifact is executed. If signing or
verification is unavailable, the queue runs fresh CI. If a previously verified
receipt fails the final check, the queue stops before submitting a merge.

Keep `CI_JOBS` in [the controller](merge_queue.py) in sync with the workflow when
renaming or adding jobs. **Reference examples** and **Formal verification** remain
separate required checks.

The final job uses only the controller from `main`. It checks the PR, stack, base,
parents and tree again, then asks GitHub to merge the exact reviewed head.
For a [stack](https://docs.github.com/en/pull-requests/reference/stacked-pull-requests-apis-and-webhooks#merge-api),
submit only the bottom PR. GitHub's asynchronous endpoint also merges any open PRs
below the target, so the queue rejects higher positions. Wait for GitHub to update
the next PR and check its head again before submitting it separately.

This Actions queue is opt-in. Avoid direct merges during a run. The merge API
can require a head SHA but cannot lock the base SHA. The controller verifies the
actual parents and tree after merging and signals a failure on any discrepancy.
If the merge succeeded but the benchmark dispatch failed, run **Full PDF coverage**
manually with the merged commit. Do not submit the merged PR again.

The workflow files must reach `main` through the normal reviewed PR process before
their manual triggers are available. No GitHub App, external worker or personal token is needed.

### Recover an interrupted stack merge

Before submitting an asynchronous merge, the writer creates the annotated tag
`refs/tags/visceral-queue-pending` on the reviewed head. While it exists, **all**
queue entries stop, including ordinary PRs and retries. The writer polls up to
120 times at five-second intervals in a 15-minute job. It clears the tag only
on a terminal `failed` response or after confirming the PR's merge SHA, checking
the parents and tree, and dispatching coverage. Cancelling a run does not cancel
GitHub's merge request. An immediate HTTP 400 with a terminal failure clears
the tag. HTTP 409 reports the existing request UUID and keeps the tag, as
does a timeout or lost response.

If the tag remains, a maintainer should do the following.

1. Wait for the writer to stop. Inspect `GET /repos/OWNER/REPO/git/ref/tags/visceral-queue-pending`
   and look up its object SHA at `GET /repos/OWNER/REPO/git/tags/TAG_SHA`. The
   tag points to the reviewed head and records the PR, base, tree, run and attempt.
2. Check the run log for the request UUID and query
   `GET /repos/OWNER/REPO/pulls/NUMBER/merge-async/UUID`. GitHub retains this
   result for 24 hours after its last update. A later HTTP 404 cannot confirm
   whether the request succeeded. Leave the tag in place
   if the outcome is pending or unknown. An open PR alone cannot rule out a live
   request. If the UUID was lost, obtain confirmation from GitHub before clearing it.
3. Confirm terminal failure or verify the PR's merged commit on `main` against the
   recorded parents and tree. Investigate any discrepancy. For a completed merge,
   check whether **Full PDF coverage** started for that SHA and dispatch it if missing.
4. Only once resolved, verify the tag still has the inspected object SHA and delete
   that tag. Resubmit stopped entries individually after rechecking their heads.

## Follow coverage after each merge

[Full PDF coverage](https://github.com/sbaluja10/visceral/actions/workflows/full-corpus.yml)
runs on pushes to `main`. A merge made with the Actions token suppresses the usual push
event, so the queue explicitly dispatches the job for the merged SHA. Its separate
concurrency group keeps measurements in order without delaying the next merge.
For a manual retry select `main` and supply the full merged SHA or leave it blank for the tip.

- The [latest report](https://github.com/sbaluja10/visceral/tree/pdf-coverage)
  links the measured commit and its Actions run. It gives changes since the last
  successful report. The [branch history](https://github.com/sbaluja10/visceral/commits/pdf-coverage)
  retains previous summaries. README numbers show the last verified run and can lag
  the tip. The workflow badge shows run status. The numeric badges first appear
  after the first successful run. The PDF and page badges count nonempty results
  over all PDFs or pages. The agreement badge divides complete matches to both
  references, ignoring only CR and LF, by the number of nonempty PDFs. With no
  nonempty results, that percentage is undefined and the badge shows `n/a`.
- A read-only job fetches [11 pinned Ubuntu TeX Live packages](packages.json)
  and 50 blocks of 100 pages from [DocLayNet 1.0.0](https://github.com/DS4SD/DocLayNet).
  It checks the SHA-256 of the sorted set of 11,597 document hashes (6,597 TeX Live,
  5,000 DocLayNet). Inputs remain subject to their original licenses. An incomplete
  sample, changed membership, wrong page count, process failure or failed control
  stops publication. GitHub retains the per-file and per-page counts, statuses and
  digests for 90 days. No PDF bytes or extracted text enter the report.
- The [128-file regression panel](../text_corpus/README.md) remains mandatory before merge.
  Both runs use tagged extraction with compact cross-reference support and
  [wide simple-font codespace repair](../../docs/page-fonts.md#wide-simple-font-codespace).
  The report flags changes to the repair setting between runs. The full
  run allows a 64 MiB PDF, 1.5 GiB of worker address space and 120 seconds per PDF.
  It checks 15 small controls and 1,000 generated invoices separately. The full job
  measures coverage and reference agreement. It does not measure execution speed.
- A PDF counts as nonempty only if every page completes without a mapping miss and
  some text remains after whitespace removal. Each of 116,272 pages counts independently,
  including pages after a failure. Unopened files contribute no successful pages.
  Document agreement keeps page boundaries. PDFium Unicode errors keep their page
  in the denominator and cannot earn a match. The references can disagree.
- **Why PDFs failed** gives each incomplete document one reason at its first
  failed page. Each failed page also counts under its own reason. Unopened PDFs
  contribute all their pages under the opening reason. An incomplete PDF can
  still yield readable pages. The report counts these documents, their nonempty
  pages, those after an error and the documents with just one failed page.
  A drop in one error count may expose a later error.
- The artifact keeps the stage in `status` and a fixed label in `reason`.
  The summary keeps `first_errors` by stage and adds `failures.first` for
  documents, `failures.pages` for physical pages and `failures.partial` for
  partial progress. The first report after an older format shows no reason
  deltas. The writer checks both failure totals before updating the badges.
- A separate writer publishes only summary data and badges to `pdf-coverage`.
  A failed run keeps the earlier numbers. A retry of a published revision or an
  older commit cannot replace a newer report. The writer never commits to `main`.

Run offline tests with `python3 -m unittest tests.ci.test_queue tests.ci.test_coverage tests.text_corpus.test_runner`.
To reproduce the full job on a Linux runner, install the pinned compiler, run
`blood pkg fetch`, install [the reference engines](../../benchmarks/documents/requirements.txt)
with hashes in Python 3.12 and run `python -m tests.ci.full_corpus`. Allow space for
the public PDFs, one TeX package and a sparse DocLayNet ZIP.
