![Visceral, an engraved heart beating through a stack of paper](docs/visceral-cover.png)

# Visceral

**A PDF parser written in [Blood](https://github.com/anomalyco/blood).**

[![CI](https://github.com/sbaluja10/visceral/actions/workflows/ci.yml/badge.svg)](https://github.com/sbaluja10/visceral/actions/workflows/ci.yml)
· [Compare your PDF](https://visceral-playground.vercel.app/#compare) · [Playground guide](playground/README.md)

Visceral [scans decoded page content](src/boundaries.blood) and reads [numbers](docs/specification.md#numeric-objects),
[names](docs/specification.md#name-objects), [literal strings](docs/specification.md#literal-strings)
and [hexadecimal strings](docs/specification.md#hexadecimal-strings).
The [content tokenizer](docs/specification.md#content-tokens) returns one typed token at a time.
Callers supply readers for names and strings. A [simpler tokenizer](docs/specification.md#plain-tokens) drives the playground race.

With a string decoder, Visceral [assembles the array operand of `TJ`](docs/specification.md#tj-arrays).
Given typed operands and keyword ranges, it can [assemble six text instructions](docs/specification.md#text-instructions).
It can [decode a bounded ASCII85 stream](docs/specification.md#ascii85decode) and
[map a character code to Unicode](docs/specification.md#tounicode-cmaps) using a decoded ToUnicode CMap.

The [object reader](docs/specification.md#dictionaries-and-references) preserves nested values and indirect references.
Given a parsed dictionary and decoded bytes, it can [read a cross-reference stream](docs/xref-streams.md).
With a current index and a body reader, Visceral can [resolve one indirect reference](docs/specification.md#indirect-objects).
With a trailer’s `/Root` and a parsed object lookup, it can [list pages and their content streams](docs/page-tree.md#from-a-catalog) in document order.

## Try two percent signs

Run `make boundary-demo`, open `.reports/boundaries.html` and press **Play**.
The offline example replays the byte ranges from Blood for this fragment.

```text
BT/F1 18 Tf% choose a font
(50% off) Tj ET
```

The slash ends `BT` even without a space. The first `%` starts a comment that disappears at the line break.
The second belongs to the text. At `(`, the caller passes the opening offset to the
[literal string reader](docs/specification.md#literal-strings). It returns `50% off` as bytes and the offset just after `)`.

## Try a decimal point

Run `make number-demo` and open `.reports/numbers.html`. Choose `4`, `4.` or `4.x` to see
how one byte changes the result from an integer to a real or invalid input. The example
shows the actual [scanner spans and numeric values](examples/numbers.blood) from Blood.

## One page, five instructions

These instructions come from [a 624-byte PDF](fixtures/synthetic/hello.pdf).
[Its compressed twin](fixtures/synthetic/hello-flate.pdf) contains exactly the same drawing commands.
The [bounded stream reader](docs/specification.md#bounded-streams) decodes either one given the stream offset, resolved length, filter and output limit.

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
| `make test` | Blood checks, lint, scanner and reader tests, instruction assembly, object lookup, page traversal, ToUnicode mappings, walkthroughs, fixture integrity, stream decoding and the PR review validator’s unit tests pass. |
| `make fuzz` | Runs the exhaustive Flate check, 1,281 ASCII85 round trips with Python and 1,000 generated cases per fuzz test for readers, instructions, streams, object lookup, page trees and ToUnicode mappings. |
| `make exhaustive` | Blood and Python zlib agree on successful output and the budget boundary for all 865,280 one-byte replacement and limit combinations on one stream. |
| `make reference` | Checks 20 streams, a standalone dictionary, three indirect object fragments, three cross-reference stream fragments, both PDFs, a synthetic page tree, pypdf differences for [line endings](docs/specification.md#reference-checks) and [index bounds](docs/xref-streams.md#entries-beyond-the-declared-size), the published tables and the reference benchmark. |
| `make iso-tables` | Both Blood engines agree with PDF 1.7 tables 1 and 2 on all 256 bytes. |
| `make verify` | Checks eighteen finite models and eighteen implementation refinements. Independent checks cover termination, 43,764 cleanup steps and 196,608 scanner replays. Includes the library tests. |
| `make verify-library` | All 299 self-tests of the locked verification library pass. |
| `make bench` | Measures byte classification, scanning, tokenization, number and byte readers, `TJ` arrays, instruction assembly, bounded streams, ASCII85, zlib, object parsing and lookup, cross-reference streams, page traversal and ToUnicode lookup. Whole-parser timings are pending. |

The first `make reference` or `make iso-tables` run downloads the [standard](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf) with curl.
To run only the examples, use `make reference-examples PYTHON=.venv/bin/python`.
For offline use, place that PDF at `.reports/standards/PDF32000_2008.pdf`. The check verifies its SHA-256 digest on each run.

## Coverage

- [Specification tracker](docs/specification.md) maps examples to ISO 32000-1 clauses.
- [Formal verification](tests/verification/README.md) separates model proofs from implementation checks.
- [Benchmarking](benchmarks/README.md) explains same-machine comparisons and the independent Python baseline.

The formal verification job rejects incomplete, sampled and unknown results. Each successful run publishes state counts, transitions, runtimes and negative-control traces in the verification report.

Cover artwork rendered with [Bloodshot](https://github.com/anomalyco/bloodshot).
