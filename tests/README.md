# Validate a change

Use the [project setup instructions](../docs/getting-started.md#run-the-checks) for the pinned compiler and Python reference dependencies. On a fresh checkout, run `blood pkg fetch` from the repository root.

## Establish a baseline or prepare a push

Use the passing hosted checks for the base revision as a baseline. If evidence is missing or a check fails, reproduce the affected target before changing the behaviour. Run the focused checks for your edit and, before each push, run

```sh
make preflight
```

Preflight compares the branch with its merge base against `origin/main` and also includes staged, unstaged and non-ignored untracked files. For another target, use `make preflight BASE=origin/release`. Fetch the target and enough history to identify a single merge base. Missing history or an unrecognised path stops preflight. Add a selection rule and test for a new area.

The command prints and reruns its selections every time. It checks links and inventories, compiles changed Python files and selects offline tests for CI, review, performance and text tooling. Parser changes add `blood --frozen check` and `blood --frozen lint`. Changed playground JavaScript needs Node for syntax checks. Run the affected behaviour tests separately, including [focused parser runs](../docs/feature-development.md#2-show-the-failure). Check the final commit in a clean worktree before attributing a pass to that commit.

Save the command, tested revision or patch, result, log and exit status. Report skipped or blocked checks. Reuse focused results only when the relevant sources, tests, dependencies, tools, inputs, settings and comparison base are unchanged. Cite the original run and explain why it still applies. Rerun affected checks when any of these change or applicability is uncertain.

## Reading quality

The unit job installs the wheel and checks the CLI and Python API on
[pinned publisher PDFs](../docs/wheels.md#check-reading-quality-on-publisher-pdfs).
Inspect the Publisher reading checks in the job summary for individual misses in each mode.
A successful parse alone earns no credit for a missing word or row.
Run `python -m unittest tests.ci.test_reading` for offline scorer tests.
Keep this check separate from tagged byte fidelity and reference agreement.

## Full validation

All required hosted jobs must pass before merge. A push needs no duplicate full run on a Mac or Boat. For broad investigations or a full local reproduction use `make ci PYTHON=.venv/bin/python` with the [Makefile](../Makefile) targets. Keep [Formal verification](../.github/workflows/ci.yml) a separate required CI job.

Use temporary Boat workers created with `--no-env` for heavy builds, full runs, fuzzing, proofs, benchmarks, browser suites and large PDF runs. Send only required files, including the patch under test. Follow the [worker and evidence instructions](../AGENTS.md#where-to-run-work).

For playground or parser changes, include the [browser test](../playground/README.md#test-the-page) result separately in the PR evidence. Use the hosted job or reproduce it with `make test-playground`.

Both `make ci` and the hosted **Unit tests and lint** job run the [whole-document smoke checks](corpus/README.md).
Run `make corpus-smoke PYTHON=.venv/bin/python` separately for the 16 generated PDFs and negative controls.

The separate [Full-document text extraction job](text_corpus/README.md)
compares 128 fixed public PDFs, all 973 pages and 34 separate controls
against the base on each PR and whenever main needs fresh validation. It checks later pages even
when an earlier page fails. Run `make text-corpus BASE=origin/main PYTHON=.venv/bin/python`
after installing the document reference engines. The first run downloads public inputs.

Separate **Wasm performance** and **Native benchmarks** jobs run [the performance comparisons](../benchmarks/README.md#release-wasm-regression-check).
With the browser test dependencies installed and full Git history, reproduce that step locally with
`make -k bench-wasm compare BASE=origin/main PYTHON=.venv/bin/python`. The local `make ci` target
includes the decision tests and native smoke run. Browser measurements are separate.

The required **Blood tests** check collects unit tests, fuzzing, browser tests, Wasm and native benchmarks,
reference examples, formal verification and the text regression panel. All eight must succeed.
See [direct merges and coverage](ci/README.md) for the required Astra status and signed CI evidence.

## Review checks

Run `make test-review-gate` for the review validator, benchmark registration, test discovery, document links and verification inventory. Both local and hosted `make test` include these checks. See the [review calibration guide](review/README.md) for blind historical exercises and post-merge outcomes.

## Investigate a failure

Reproduce the failure with the affected Make target before fixing it. For a failed proof, use the [verification commands](verification/README.md#reproduce-a-proof) to isolate the model or implementation. Keep the failing case. Never silently drop a test, raise an input bound or replace a baseline to obtain a pass. Rerun the failing case and affected checks after a fix. Confirm the full hosted suite passes on the updated change.
