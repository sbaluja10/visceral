# Release checks and PDF coverage

## Merge a reviewed PR

1. Run the [focused preflight](../README.md#establish-a-baseline-or-prepare-a-push) and open a draft.
   GitHub tests the proposed merge and cancels older CI runs for the same PR.
   Request the independent [Astra review](../../.agents/skills/pr-multi-model-review/SKILL.md)
   in parallel. A new commit needs new evidence.
2. The repository owner posts the validator's passing Markdown as a new, standalone PR comment.
   The [review workflow](../../.github/workflows/review.yml) reads the latest owner report from GitHub.
   It requires an unedited approval for this PR and head, a score of at least 9.5/10,
   sufficient evidence and zero blockers. A report from a different author cannot pass.
   The owner verifies the independent reviewer and keeps the private report locally.
   GitHub checks the published decision. It cannot authenticate the model session itself.
3. Confirm **Astra approval**, **Blood tests**, **Reference examples** and **Formal verification**
   are green for the current head. Mark the PR ready and merge directly with a merge commit
   and an expected head SHA. For stacked work, merge one reviewed PR against `main` at a time.
   Recheck the next PR after GitHub updates its base. Never bypass branch rules.

The review workflow has permission to write commit statuses. It runs only the trusted base
code, reads PR metadata and treats comments as data. It rechecks the live decision on a new
head or changes to an owner report. Publish a new report to correct an invalid one.
GitHub statuses are tied to commits. Keep one open PR per head against `main` and check
the linked report's PR before merging. A workflow with repository write access is trusted.

## Check agent delivery

The coordinating agent uses the [standing permission](../../.agents/skills/pr-multi-model-review/SKILL.md#standing-permission)
for owner-requested, non-core work. It performs both transitions. GitHub auto-merge stays disabled.
The agent uses its existing access without adding PR write permissions to CI. The agent must be available to resume the task.

1. Fetch `origin/main` and the PR branch from `origin`. Keep the reviewed branch clean. Validate the saved report and check
   that the linked owner comment still contains that exact unedited report for this PR and head.
2. Use T3 `pull_request_read` with checks and threads. If it returns
   `passedAndSkippedRunsCursor`, follow that cursor for the same PR with checks and threads
   to obtain all checks. Use the complete structured response with no edits or invented fields.
3. Pass that JSON object on standard input to
   `python3 -m tests.ci.delivery --head "$HEAD_SHA" --report "$REPORT_URL"`.
   Use the assigned full SHA and the posted comment URL from the publication step.
   The command only reads local Git and the supplied snapshot. It does not authenticate
   a saved snapshot, replace review validation or write to GitHub.
4. Exit zero and a final line of `ready` permits marking the draft ready. Read again,
   confirm the head, report and saved PR body, then repeat the check. Only a fresh `merge`
   result permits the merge commit with `expectedHeadSha` set to the reviewed SHA.
   Confirm the merged state. Stop on conflicts, missing results or a new head.

### Repository settings

Keep the three required CI checks in **Visceral CI**. Once the review workflow is on
`main`, apply the separate [Astra ruleset](../../.github/review-ruleset.json) in repository
settings. It requires a PR, a merge commit and the **Astra approval** status from GitHub
Actions. It grants no bypass. When updating this rule, edit the existing ruleset.
To roll back the new requirement, disable only **Visceral Astra review**.

## Choose a runner

GitHub Actions sends the eleven read-only CI jobs and the full PDF measurement
to Boat for owner runs of `sbaluja10/visceral`. Both the original actor and
the person requesting a rerun must be the owner. Fork PRs and other actors use
GitHub-hosted Ubuntu 24.04. Keep the Boat app's public repository access limited
to the owner. A PR can change its workflow, so the app must enforce this limit.

GitHub hosts the **Blood tests** aggregate, signing, review, merge verification,
coverage selection and publication. Check names and required results stay the same.
If Boat is unavailable, set the repository Actions variable `VISCERAL_CI_RUNNER`
to `github` before starting a fresh run. Remove it to restore Boat. A queued
job cannot switch runners. Both paths depend on GitHub Actions dispatch.

## Reproduce a fuzz shard

Run `make fuzz-assurance` for exhaustive Flate and both Python differential checks.
CI runs these once on shard 1. Run `python3 tests/ci/fuzz.py 1 4` for its VM targets,
substituting 2, 3 or 4 for the other shards. Local `make fuzz` still runs the complete suite.

Each shard lists the same workspace, sorts the full test names and uses the same
[estimated costs](fuzz.py) to spread them over twelve processes. Three run per runner,
each with a separate Blood database to avoid the project lock. The estimates affect
only scheduling. Even names outside the fuzz directory go through the VM selector.
Each process checks its exact selection against Blood's results. Only unseeded tests
can be excluded, and every selected target must finish 1,000 candidates.
An empty worker fails the job. If the mix of seeded tests changes, rebalance using
the reported VM steps or reduce the worker count.

## Production and releases

[Verify main](../../.github/workflows/main.yml) builds the [complete playground site](../../playground/README.md#publish-on-vercel)
in a read-only job after validation. Only the serialized deploy job uses the GitHub environment
`playground-production`. Allow deployments from the branch `main` only. Set environment variables
`VERCEL_ORG_ID` and `VERCEL_PROJECT_ID` for the existing static project and environment secret
`VERCEL_TOKEN` with deployment access. The job checks the live branch before publishing.
Set the repository Actions variable `PLAYGROUND_DEPLOYMENT` to `paused` while provisioning
or rotating credentials. This keeps site builds and tests running and skips the deploy job.
Remove the variable when credentials are ready and rerun the entire workflow for the current tip.
After a transient failure, rerun the failed jobs for the current tip. If the site artifact
has expired, rerun the entire workflow.

[Wheel publication](../../docs/wheels.md) runs separately on new version tags.
Only its publish job can write releases. Neither publication job checks out the repository.

## Verify the merge

[CI](../../.github/workflows/ci.yml) runs eleven jobs on the PR. **Blood tests** requires
all eleven to succeed, including every fuzz shard. For same-repository PRs targeting
`main` the aggregate also signs a receipt with the repository ID, run ID, attempt,
PR merge ref, test merge SHA and both parents. Only this job in CI can sign.
It runs no PR code and has no checkout. GitHub's public attestation contains no source,
PDF data or credentials.

On a push to `main`, [Verify main](../../.github/workflows/main.yml) checks whether the
actual merge has the same Git tree and ordered parents as the tested merge.
The final commit SHA can differ because the commit message and timestamp can change.
The [verifier](verify_merge.py) checks the previous tip, merged PR, unchanged CI definition,
all twelve successful jobs from one attempt and the signed receipt. GitHub can clear a run's
PR list after merge. The commit API and signed PR ref must still identify that PR.
The run title only helps find a candidate. The verifier never executes a PR artifact.

Open the **Verify main** job summary to see the verified run and attempt or why
fresh validation was necessary. A receipt check alone is not another full suite.
If the proof matches, the PR results cover the push. If the base changed, a receipt is
unavailable, the workflow changed or any check is uncertain, GitHub runs full CI on
the actual push. This fallback happens after merge. Finish validation of every push, even if another merge lands. Investigate failures on `main`
immediately. Keep `CI_JOBS` in sync with the workflow when changing jobs.

## Follow coverage after each merge

[Full PDF coverage](https://github.com/sbaluja10/visceral/actions/workflows/full-corpus.yml)
checks the complete Git diff on each push to `main`. It measures only changes to the parser,
compiler, dependencies, fixtures, corpus tools or coverage workflow. Documentation and
license changes skip measurement and publication. The [filter](coverage_scope.py) includes
both sides of renames and measures when the baseline is unavailable. Measurements run
in order independently of merges. For a manual run select `main` and supply the full
merged SHA or leave it blank for the tip. Manual runs always measure.
Revisions from before character scoring use their original pinned reader dependencies.
They produce a downloadable artifact and leave the current report and badges unchanged.

- The [latest report](https://github.com/sbaluja10/visceral/tree/pdf-coverage)
  links the measured commit and its Actions run. It gives changes since the last
  successful report. The [branch history](https://github.com/sbaluja10/visceral/commits/pdf-coverage)
  retains previous summaries. The project README gives results for the linked parser
  revision. The report and SVG badges on `pdf-coverage` update after each successful
  measurement. The PDF and page badges count nonempty results
  over all PDFs or pages. The whole PDF badge divides complete matches to both
  references, ignoring only CR and LF, by the number of nonempty PDFs. With no
  nonempty results, that percentage is undefined and the badge shows `n/a`.
  The reference ceiling counts how many of those same PDFs yielded matching
  nonempty text from both readers. Two blank results cannot earn a match.
- A read-only job fetches [11 pinned Ubuntu TeX Live packages](packages.json)
  and 50 blocks of 100 pages from [DocLayNet 1.0.0](https://github.com/DS4SD/DocLayNet).
  It checks the SHA-256 of the sorted set of 11,597 document hashes (6,597 TeX Live,
  5,000 DocLayNet). Inputs remain subject to their original licenses. An incomplete
  sample, changed membership, wrong page count, process failure or failed control
  stops publication. GitHub retains the per-file and per-page counts, statuses and
  digests for 90 days. No PDF bytes or extracted text enter the report.
- The [128-file regression panel](../text_corpus/README.md) remains mandatory before merge.
  Both runs use tagged extraction with compact cross-reference support,
  [wide simple-font codespace repair](../../docs/page-fonts.md#wide-simple-font-codespace),
  [empty blocks in populated ToUnicode maps](../../docs/specification.md#empty-mapping-blocks),
  [StandardEncoding for bare Latin standard fonts](../../docs/page-text.md#standard-latin-type-1-fonts),
  [built-in Symbol and ZapfDingbats encodings](../../docs/page-text.md#standard-symbolic-type-1-fonts),
  [unmapped surrogate rows in complete BMP identity maps](../../docs/specification.md#complete-bmp-identity-maps),
  [legacy CIDSystemInfo headers](../../docs/specification.md#legacy-cidsysteminfo-headers),
  [wrapper capacities through 256](../../docs/specification.md#cmap-wrapper-capacity),
  [legacy CMap wrappers](../../docs/specification.md#legacy-cmap-wrappers),
  [font paths in CMapName](../../docs/specification.md#font-paths-in-cmapname),
  [explicit encoding for ToUnicode gaps](../../docs/page-text.md#tounicode-gaps),
  [the PSTricks bullet alias](../../docs/page-text.md#pstricks-bullet),
  [Adobe glyph sequences](../../docs/page-text.md#adobe-glyph-sequences),
  [Adobe CID maps for GB1 and Japan1](../../docs/page-text.md#adobe-cid-maps),
  [Type1C confirmation of explicit WinAnsi](../../docs/page-text.md#type1c),
  [missing descriptor Type support](../../docs/page-text.md#missing-descriptor-type),
  [pdfTeX TS1](../../docs/page-text.md#pdftex-ts1),
  [EC Typewriter](../../docs/page-text.md#ec-typewriter),
  [linearized tables including classic row starts](../../docs/document.md#linearized-classic-tables),
  [linearized streams](../../docs/document.md#linearized-streams),
  [hybrid indexes](../../docs/document.md#hybrid-indexes),
  [path recovery](../../docs/specification.md#path-recovery),
  and [counted Flate line endings](../../docs/file-reader.md#counted-flate-line-endings) (LF, CRLF or CR).
  **Flate LF before LF/CRLF** records the separate opt-in for an inside LF
  followed by an outside LF or CRLF in pages, Forms and ToUnicode maps.
  The report flags changes to these compatibility settings between runs. The full
  run allows a 64 MiB PDF, 1.5 GiB of worker address space and 120 seconds per PDF.
  It checks 34 small controls and 1,000 generated invoices separately. The full job
  measures coverage and reference agreement. It does not measure execution speed.
- A PDF counts as nonempty only if every page completes without a mapping miss and
  some text remains after whitespace removal. Each of 116,272 pages counts independently,
  including pages after a failure. Unopened files contribute no successful pages.
  Whole-document agreement keeps page boundaries. PDFium Unicode errors keep their page
  in the exact-match denominator and cannot earn a match. The references can disagree.
- **Character agreement** compares Visceral to PyMuPDF and PDFium separately. For
  each completed page, [the scorer](full_characters.py) counts insertions, deletions
  and substitutions of Unicode code points using Levenshtein distance. The character
  error rate (CER) divides the sum of these edits by the sum of reference characters.
  Agreement is 100% minus CER, floored at zero after summing. An empty denominator
  gives `n/a`. For example, one substitution in 10,000 characters gives 99.99% agreement.
  This measures consistency with each reader. Establishing accuracy requires verified text.
- The report scores verbatim text, text without CR and LF, and text without any
  whitespace (Python `str.split()`). The character badges use the last of these.
  Completed pages include blanks and pages after an error. A blank page opposite
  text still incurs edits. Extraction failures count against coverage and have no
  character score. A PDFium Unicode error excludes that page only from the PDFium
  character comparison. The report lists the number of pages compared per reader.
  Each artifact row keeps the numeric totals for that PDF in `characters`.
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

Run offline tests with `python3 -m unittest tests.ci.test_preflight tests.ci.test_delivery tests.ci.test_release tests.ci.test_fuzz tests.ci.test_verify_merge tests.ci.test_coverage tests.text_corpus.test_runner`.
To reproduce the full job on a Linux runner, install the pinned compiler, run
`blood pkg fetch`, then run `python -m pip install --require-hashes --only-binary=:all: -r tests/ci/full-requirements.txt`
with Python 3.12 to install the readers and RapidFuzz. Run `python -m tests.ci.full_corpus`. Allow space for
the public PDFs, one TeX package and a sparse DocLayNet ZIP.

## Checks against known text

These results are separate from the 11,597 public PDFs. The [invoice generator](full_corpus.py)
checks each page against the exact input rows after removing CR and LF. All 1,000 invoices
must still pass. The [other generated cases](full_truth.py) exercise tables drawn cell by
cell, Greek and Cyrillic text, Latin ligatures and mathematical symbols. For each of six fonts,
we save each layout with both PyMuPDF settings, `deflate=False` and `deflate=True`.
Streams may already be compressed before saving. The original text and
layouts are covered by the repository license. The embedded fonts supplied by PyMuPDF
retain their upstream licenses. The generated PDFs and embedded fonts stay in memory.

For [ten RFCs](rfc_sources.json), fetch the official HTML and PDF editions from the
[RFC Editor](https://www.rfc-editor.org/). The documents retain their original rights
and are never committed. Both files must match pinned SHA-256 digests. The expected text
comes from HTML abstract paragraphs, excluding paragraph links. On the first PDF page,
check the same words with PyMuPDF and require visible ink in each word box in a PDFium
render at 144 dpi. This catches empty or clipped regions. It cannot verify glyph shapes.
The expected text never comes from a PDF reader or a vision model.

Compare the complete section between the Abstract heading and the following metadata
(or the IESG Note in RFC 9239). Remove whitespace and expand Latin presentation ligatures
such as ﬁ to fi on both sides. If Visceral cannot open the file, read the page or find
both boundaries, every expected character counts as a deletion. A changed source, a failed
render check or a worker crash stops publication. The report keeps aggregate counts only.
Character accuracy uses the same edit rate as character agreement, with the known input
text as the denominator. These samples cannot estimate accuracy across the public corpus.
