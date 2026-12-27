![Visceral, an engraved heart beating through a stack of paper](docs/visceral-cover.png)

# Visceral

**A PDF parser written in [Blood](https://github.com/anomalyco/blood).**

[![CI](https://github.com/sbaluja10/visceral/actions/workflows/ci.yml/badge.svg)](https://github.com/sbaluja10/visceral/actions/workflows/ci.yml)
· [Play the PDF walkthrough and live token race](playground/README.md)

Visceral can [classify a byte](src/byte_class.blood) and [split simple page instructions into tokens](docs/specification.md#plain-tokens).
General PDF tokenization, object resolution and instruction parsing are still ahead.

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
| `make test` | Blood checks, lint, all 256 byte classifications, plain tokens, fixture integrity, zlib tests and the PR review validator's unit tests pass. |
| `make fuzz` | Runs the exhaustive check and 1,000 cases each for the decoder and plain token scanner. |
| `make exhaustive` | Blood and Python zlib agree on successful output and the budget boundary for all 865,280 one-byte replacement and limit combinations on one stream. |
| `make reference` | Checks 13 examples, both PDFs, [one documented pypdf disagreement](docs/specification.md#reference-checks), the published tables and the reference benchmark. |
| `make iso-tables` | Both Blood engines agree with PDF 1.7 tables 1 and 2 on all 256 bytes. |
| `make verify` | Six finite models satisfy their properties. Checks the byte classifiers and plain token transitions against their models. An independent traversal checks termination and 5,597 cleanup steps. Includes the library tests. |
| `make verify-library` | All 299 self-tests of the locked verification library pass. |
| `make bench` | Measures byte classification, simple tokenization and the Blood zlib decoder. Whole-parser timings are pending. |

The first `make reference` or `make iso-tables` run downloads the [standard](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf) with curl.
To run only the examples, use `make reference-examples PYTHON=.venv/bin/python`.
For offline use, place that PDF at `.reports/standards/PDF32000_2008.pdf`. The check verifies its SHA-256 digest on each run.

## Coverage

- [Specification tracker](docs/specification.md) maps examples to ISO 32000-1 clauses.
- [Formal verification](tests/verification/README.md) separates the six model proofs from implementation checks for byte classification and plain token transitions.
- [Benchmarking](benchmarks/README.md) explains same-machine comparisons and the independent Python baseline.

The formal verification job rejects incomplete, sampled and unknown results. Each successful run publishes state counts, transitions, runtimes and negative-control traces in the verification report.

Cover artwork rendered with [Bloodshot](https://github.com/anomalyco/bloodshot).
