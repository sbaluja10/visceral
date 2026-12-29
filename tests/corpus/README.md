# Whole-document regression checks

Use the [pinned setup](../../docs/getting-started.md#run-the-checks) on Linux or macOS.
After setup the checks run offline. From the repository root, run the CI subset,
the full generated suite, a single case or a directory of authorized PDFs.

```sh
make corpus-smoke PYTHON=.venv/bin/python
.venv/bin/python -m tests.corpus --count 1000
.venv/bin/python -m tests.corpus --start 61 --count 1
.venv/bin/python -m tests.corpus --directory fixtures/synthetic --timeout 5 --max-bytes 16777216
```

The [generator](generate.py) writes original, redistributable PDF 1.7 documents
in memory, independently of Blood, pypdf and the four performance inputs.
Each case number seeds its own Python 3.12 random generator. Cases 0–15
are pinned by a combined SHA-256 digest in the smoke test. They cover 136 pages.
The [negative controls](test_corpus.py) check a false page count, a hybrid marker,
changed output fields, worker failures, limits and report privacy.

## Comparison

The [Blood adapter](adapter.blood) connects the classic document loader, indexed
object loader and catalog walk. Replace the bridge through `read_pages` when the
library provides that operation. The [reference](reference.py) uses pypdf 6.21.4
in strict mode on the same bytes. Both enumerate leaves in the latest revision.
Compare the count and, for each page in order, its object number and generation,
immediate parent, signed rotation, effective media and crop rectangles, inline
versus indirect resources and ordered content stream identities including repeats.
These checks exercise ISO 32000-1 §§7.5.2–6 and 7.7.2–3.

Box values compare numerically at Python JSON precision. Generated fractions
are exact halves. Stream arrays and single streams compare by identity sequence.
This checks neither resource dictionary contents nor rendering, decoded graphics,
text extraction or full conformance. pypdf may tolerate malformed files even
in strict mode. A disagreement needs investigation.

Stream array members must resolve to streams before comparison. Two negative
controls record `reference_rejected` with pypdf 6.21.4. It fails to load an
object whose body is another reference, and an explicit null leaf resource
entry hides an inherited dictionary in its flattened page. Blood reaches the
terminal stream and inherits the dictionary respectively.

## Limits and results

The default is 1,000 synthetic cases. Choose 1–10,000 per run. Directory mode
reads only immediate entries ending in `.pdf` (case insensitive), up to 10,000.
It reports zero-based positions in sorted filename order. Keep that directory
unchanged for replay. Links and nonregular entries fail without being read.
Only use authorized, redistributable files. No PDF is uploaded or saved by the runner.

Each parser gets a fresh process, a copy of the same input via stdin and a
five-second timeout (configurable up to 60 seconds). Input is capped at 16 MiB
and can be lowered. Blood allows 100,000 xref rows, 50,000 lookups, 4,096 tree
nodes and 8,192 stream references, with other library limits unchanged.
The reference also limits tree traversal, stream references and declared
stream lengths. Linux additionally caps each worker's address space at 512 MiB.
Process isolation and timeouts do not provide a security sandbox.

Stdout is one JSON object with source, settings, totals, matched page count
and failure records. These contain only case numbers, statuses and differing
field names. Worker stderr, paths, file data and parsed values stay out of
the report. An empty corpus or any outcome other than `match` exits nonzero.

- `wrong_output` means both parsers succeeded and their descriptors differed.
- `unsupported` requires an explicit unsupported feature. Other failures to
  parse are `rejected` or `limit`. Input errors and oversize files are
  `input_error` and `input_limit`.
- `timeout`, `crash` (abnormal exit) and `protocol_error` take priority over
  parser rejections. Reference failures have a `reference_` prefix. Both
  worker statuses are retained whenever both ran.

## Initial coverage

Cases 0–999 yielded 1,000 distinct synthetic files (588–9,086 bytes, 1–23 pages),
including 191 incremental revisions that reverse the root children. The writer
varies physical order, generations, LF and CRLF, nesting, escaped names,
inheritance and overrides, indirect values and lengths, plain and ASCIIHex
streams. Nonzero generations represent previously reused objects retained in
a rewritten standalone file. All 11,934 pages matched. Of those, 2,921 had no contents, 2,946 had
single streams and 6,067 used arrays, including 3,569 with repeated references.
The two repository greetings also matched in directory mode. No real-world PDFs
were tested. The generated suite covers classic tables only.
