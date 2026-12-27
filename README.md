![Visceral, an engraved heart beating through a stack of paper](docs/visceral-cover.png)

# Visceral

**A PDF parser written in [Blood](https://github.com/anomalyco/blood).**

[![CI](https://github.com/sbaluja10/visceral/actions/workflows/ci.yml/badge.svg)](https://github.com/sbaluja10/visceral/actions/workflows/ci.yml)
· [Explore PDF bytes in your browser](playground/README.md)

Visceral can [classify a byte](src/byte_class.blood) as whitespace, a delimiter or a regular character.
The goal is to turn PDF page content into an ordered sequence of operators and typed operands.
Tokenization and instruction parsing are still ahead.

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

The optional Python reference suite uses a pinned pypdf wheel. To run all CI checks locally, including the reference examples, use a virtual environment.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r tests/requirements.txt
make ci PYTHON=.venv/bin/python
```

| Check | What passing means |
| --- | --- |
| `make test` | Blood checks, lint, all 256 byte classifications, fixture integrity, zlib tests and the PR review validator's unit tests pass. |
| `make fuzz` | 1,000 generated mutations exercise the decoder's output limit. |
| `make reference` | pypdf agrees with our hand-written expectations for the examples. |
| `make verify` | Five finite models satisfy their properties. The byte classifiers match the lexical model on all inputs. Seven deliberate faults produce the expected counterexamples. |
| `make bench` | Measures byte classification and the Blood zlib decoder. Whole-parser timings are pending. |

## Coverage

- [Specification tracker](docs/specification.md) maps examples to ISO 32000-1 clauses.
- [Formal verification](tests/verification/README.md) separates the five independent model proofs from the implementation proof for byte classification.
- [Benchmarking](benchmarks/README.md) explains same-machine comparisons and the independent Python baseline.

The formal verification job rejects incomplete, sampled and unknown results. Each successful run publishes state counts, transitions, runtimes and negative-control traces in the verification report.

Cover artwork rendered with [Bloodshot](https://github.com/anomalyco/bloodshot).
