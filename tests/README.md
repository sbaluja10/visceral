# Validate a change

Use the [project setup instructions](../README.md) for the pinned compiler and Python reference dependencies. On a fresh checkout, run `blood pkg fetch` from the repository root.

## Establish a baseline or prepare a push

Run the full suite on the base revision when establishing a baseline. Before publishing a branch or pushing an update, run it on the revision you intend to push.

```sh
make ci PYTHON=.venv/bin/python
```

The [Makefile](../Makefile) defines the checks included in `ci`. Save the revision, exit status and results. Report skipped or blocked checks explicitly. Keep [Formal verification](../.github/workflows/ci.yml) a separate required CI job.

For the playground or parser code it uses, also run [the browser tests](../playground/README.md#test-the-page)
with `make test-playground`. Include the result separately in the PR testing evidence.

Both `make ci` and the hosted **Unit tests and lint** job run the [whole-document smoke checks](corpus/README.md).
Run `make corpus-smoke PYTHON=.venv/bin/python` separately for the 16 generated PDFs and negative controls.

The separate [Full-document text extraction job](text_corpus/README.md)
compares 128 fixed public PDFs, all 973 pages and 15 separate controls
against the base on each PR and push to main. It checks later pages even
when an earlier page fails. Run `make text-corpus BASE=origin/main PYTHON=.venv/bin/python`
after installing the document reference engines. The first run downloads public inputs.

Separate **Wasm performance** and **Native benchmarks** jobs run [the performance comparisons](../benchmarks/README.md#release-wasm-regression-check).
With the browser test dependencies installed and full Git history, reproduce that step locally with
`make -k bench-wasm compare BASE=origin/main PYTHON=.venv/bin/python`. The local `make ci` target
includes the decision tests and native smoke run. Browser measurements are separate.

The required **Blood tests** check collects unit tests, fuzzing, browser tests, Wasm and native benchmarks,
reference examples, formal verification and the text regression panel. All eight must succeed.
See [the merge queue and full coverage workflow](ci/README.md) for submission and post-merge results.

## Review checks

Run `make test-review-gate` for the review validator, benchmark registration, test discovery, document links and verification inventory. Both local and hosted `make test` include these checks. See the [review calibration guide](review/README.md) for blind historical exercises and post-merge outcomes.

## Investigate a failure

Reproduce the failure with the affected Make target before fixing it. For a failed proof, use the [verification commands](verification/README.md#reproduce-a-proof) to isolate the model or implementation. Keep the failing case. Never silently drop a test, raise an input bound or replace a baseline to obtain a pass. Rerun the full suite after a fix.
