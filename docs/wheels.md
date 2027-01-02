# Build and test a release wheel

Use a clean checkout and the [pinned Blood compiler](getting-started.md).
Install the complete compiler archive including its license files. Use
Python 3.12, uv and the host C toolchain. Build on each target host.
The build hook compiles both native workers used by the [crawler](crawler.md#choose-the-text-mode).

```sh
blood pkg fetch
uv build --python 3.12 --wheel python -o "$PWD/build/wheels"
```

On Linux x86-64, install patchelf and check the libc requirement. Only
ship the repaired wheel if it satisfies the target. The initial release
targets glibc 2.36 or newer.

```sh
uv tool run auditwheel show build/wheels/*linux_x86_64.whl
uv tool run auditwheel repair --plat manylinux_2_36_x86_64 -w build/release build/wheels/*linux_x86_64.whl
```

On Apple Silicon, check the deployment target with
`otool -l build/crawler-worker build/document-worker`. Both binaries must
agree on the minimum macOS version for the wheel tag. Use the wheel in
`build/wheels` directly.

Install only the chosen wheel into a fresh environment. From the checkout
root, replace `WHEEL` with its path and exercise the installed entry point.

```sh
uv venv --python 3.12 build/wheel-test
uv pip install --python build/wheel-test/bin/python --no-index WHEEL
PATH="$PWD/build/wheel-test/bin:/usr/bin:/bin" build/wheel-test/bin/python -I python/test_installed.py -v
```

Keep the release commit, SHA-256 checksums and test logs with the build evidence.

## Check reading quality on publisher PDFs

The CI unit job downloads these files during the installed-package tests and
writes the scores to its job summary. Local installed-package tests skip
network access. To reproduce the checks, save the public files together under
the filenames below. The [check](../python/check_documents.py) verifies
the edition by SHA-256 before extraction. The publishers retain their rights.
Keep the PDFs outside Git.

- [ACL short paper 14](https://aclanthology.org/2025.acl-short.14.pdf) as `2025.acl-short.14.pdf`
- [ACL short paper 25](https://aclanthology.org/2025.acl-short.25.pdf) as `2025.acl-short.25.pdf`
- [IRS 2024 tax tables](https://www.irs.gov/pub/irs-prior/i1040tt--2024.pdf) as `i1040tt--2024.pdf`
- [Apple FY2024 second-quarter statements](https://www.apple.com/newsroom/pdfs/fy2024-q2/FY24_Q2_Consolidated_Financial_Statements.pdf) as `statement.pdf`
- [Federal Reserve September 2017 projections](https://www.federalreserve.gov/monetarypolicy/files/fomcprojtabl20170920.pdf) as `fomcprojtabl20170920.pdf`

With the wheel environment active, run the following from the checkout.

```sh
python -I python/check_documents.py /path/to/pdfs --report reading.json
```

The check runs the installed CLI and Python API in both modes. They must
agree on page text or reject the whole document. Results include per-file
outcomes and hashes. PDFs and extracted strings stay out of the report.

The [reading panel](../python/reading_cases.json) checks physical page
counts, phrases, reading sequences, title positions, retained proceedings
footers and complete rows. Each row must occupy its own line with the
expected cells. A row defaults to one occurrence. An optional fourth
element gives the exact positive count when the printed page repeats a row.
The spacing check normalizes whitespace and tests each phrase separately.
It catches joined words within a phrase. A missing space between two
phrases can pass, so include both words in one phrase when that boundary
matters. The order check ignores whitespace.

The document profile must pass every check except the Federal Reserve
GDP row. This document now yields all five pages, but its first table
still reads down columns. Keep the complete row in the denominator and
remove its `known_misses` entry once it passes. Both ACL papers must now
begin with the title and retain the proceedings text. Default output is
reported alongside these results and remains covered by the
[tagged regression panel](../tests/text_corpus/README.md).

### Test a new publisher

Treat these five PDFs as development cases. To test generalization,
choose new publishers and PDF generators before examining candidate
output. Transcribe the visible answers from rendered pages or original
publisher data. Have a second reader verify ambiguous headings and rows.
Freeze the files, hashes, generator families, checks and candidate revision
before the first run. Keep the manifest outside the tuning checkout.

Use the same JSON list format. Each check contains a kind, a one-based
page number and an expected string, or an ordered list of at least two
phrases for `sequence`. Use consistent lowercase publisher and generator
family IDs across editions. Record the authoring tool family without
version suffixes. Verify the metadata independently. The runner checks
declared identities and file hashes against the development and challenge manifests.
It cannot detect aliases or previous exposure in other collections.

```sh
python -I python/check_documents.py /path/to/new-pdfs --holdout frozen.json --report holdout.json
```

Holdouts allow no known misses. An unreadable document keeps all its
checks in the denominator. Report each publisher and generator separately
and distinguish simple pages from pages requiring reordering. Once a
failure informs a fix, keep it as a regression and use a new holdout for
the next estimate.

### Replay the original Apple check

The [frozen challenge](../python/reading_challenges.json) preserves the
first evaluation, when neither mode returned the three statement pages.
Replay it with `python -I python/check_documents.py /path/to/directory --challenges`.
The command still fails the original single-occurrence Services check.
The same figures appear under both net sales and net sales by category on
page 1. The CI panel requires both copies and checks the dollar signs on
the Products row. Score this correction as a development regression.
Do not revise the original holdout result.
