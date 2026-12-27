![Visceral, an engraved heart beating through a stack of paper](docs/visceral-cover.png)

# Visceral

**A PDF parser written in [Blood](https://github.com/anomalyco/blood).**

[![CI](https://github.com/sbaluja10/visceral/actions/workflows/ci.yml/badge.svg)](https://github.com/sbaluja10/visceral/actions/workflows/ci.yml)
· [Compare your PDF](https://visceral-playground.vercel.app/#compare) · [Playground guide](playground/README.md)

Visceral can [classify a byte](src/byte_class.blood) and [scan decoded page content](src/boundaries.blood)
for regular words and delimiters. It can [read a PDF number](docs/specification.md#numeric-objects)
from a word and [split simple instructions into tokens](docs/specification.md#plain-tokens).
Given typed operands and keyword ranges, it can [assemble six text instructions](docs/specification.md#text-instructions).
It also [reads a classic cross-reference section](docs/specification.md#classic-cross-reference-sections)
and locates its trailer dictionary. Object resolution is still ahead.

## Try two percent signs

Run `make boundary-demo`, open `.reports/boundaries.html` and press **Play**.
The offline example replays the byte ranges from Blood for this fragment.

```text
BT/F1 18 Tf% choose a font
(50% off) Tj ET
```

The slash ends `BT` even without a space. The first `%` starts a comment that disappears at the line break.
The second belongs to the text. At `(`, the scanner hands control to the caller, which steps over this
[known string](docs/specification.md#token-boundaries-and-comments). General string decoding is still ahead.

## Try a decimal point

Run `make number-demo` and open `.reports/numbers.html`. Choose `4`, `4.` or `4.x` to see
how one byte changes the result from an integer to a real or invalid input. The example
shows the actual [scanner spans and numeric values](examples/numbers.blood) from Blood.

## One page, five instructions

These instructions come from [a 624-byte PDF](fixtures/synthetic/hello.pdf).
[Its compressed twin](fixtures/synthetic/hello-flate.pdf) contains exactly the same drawing commands.

```text
BT
/F1 18 Tf
72 720 Td
(Hello, Blood!) Tj
ET
```

The first instruction starts a text object. The next two set a font and position.
`Tj` shows a string, and `ET` ends the text object. Put `ET` inside parentheses and
it becomes string data. That distinction is one of our [specification examples](tests/specification/content.json).

## Run the checks

Install [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25) and Python 3.12.
The parser package has no runtime dependencies. Blood fetches the test-only
[`verify` library](https://github.com/anomalyco/blood/tree/v0.0.25/pkg/verify) at the revision in `package.lock`.

```sh
blood pkg fetch
make test
make fuzz
make verify
```

The full suite uses a pinned pypdf wheel. Run it in a virtual environment.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r tests/requirements.txt
make ci PYTHON=.venv/bin/python
```

| Check | What passing means |
| --- | --- |
| `make test` | Blood checks, lint, all 256 byte classifications, token boundaries, plain tokens, numeric values and errors, classic cross-reference sections, both walkthroughs, fixture integrity, zlib tests and the PR review validator's unit tests pass. |
| `make fuzz` | Runs the exhaustive Flate check and 1,000 cases each for scanner ranges, plain tokens, numeric values, cross-reference layouts, text instructions and decoder limits. |
| `make exhaustive` | Blood and Python zlib agree on successful output and the budget boundary for all 865,280 one-byte replacement and limit combinations on one stream. |
| `make reference` | Checks 17 examples, both PDFs, [one documented pypdf disagreement](docs/specification.md#reference-checks), the published tables and the reference benchmark. |
| `make iso-tables` | Both Blood engines agree with PDF 1.7 tables 1 and 2 on all 256 bytes. |
| `make verify` | Eight finite models satisfy their properties. The classifiers, scanner step, plain token transitions and typed instruction steps match their models. The number reader agrees with its model on 9,331 short tokens. The table reader matches 360 one-row sections. Independent checks cover termination, 14,928 cleanup steps and 196,608 scanner replays. Includes the library tests. |
| `make verify-library` | All 299 self-tests of the locked verification library pass. |
| `make bench` | Measures byte classification, token boundaries, plain tokens, number reading, classic cross-reference sections, instruction assembly and the Blood zlib decoder. Whole-parser timings are pending. |

The first `make reference` or `make iso-tables` run downloads the [standard](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf) with curl.
To run only the examples, use `make reference-examples PYTHON=.venv/bin/python`.
For offline use, place that PDF at `.reports/standards/PDF32000_2008.pdf`. The check verifies its SHA-256 digest on each run.

## Coverage

- [Specification tracker](docs/specification.md) maps examples to ISO 32000-1 clauses.
- [Formal verification](tests/verification/README.md) separates model proofs from implementation checks.
- [Benchmarking](benchmarks/README.md) explains same-machine comparisons and the independent Python baseline.

The formal verification job rejects incomplete, sampled and unknown results. Each successful run publishes state counts, transitions, runtimes and negative-control traces in the verification report.

Cover artwork rendered with [Bloodshot](https://github.com/anomalyco/bloodshot).
