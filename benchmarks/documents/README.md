# Native document benchmarks

Run from the repository root. The default smoke run checks every supported result once
without collecting timings. It builds Visceral from this checkout and includes MuPDF
and PDFium when their pinned dependencies are installed.

## Setup

Use the [project environment](../../docs/getting-started.md#run-the-checks) with Python 3.12,
Blood 0.0.25, a C11 compiler (`CC` defaults to `cc`) and Git.

```sh
.venv/bin/python -m benchmarks.documents --require visceral
```

The optional
[wheel pins](requirements.txt) cover macOS 13+ arm64 and glibc Linux x86-64
(2.28+, with /proc). Run these commands explicitly to add both engines locally.

```sh
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r benchmarks/documents/requirements.txt
.venv/bin/python -m benchmarks.documents.headers
.venv/bin/python -m unittest benchmarks.documents.test_adapter benchmarks.documents.test_workloads
make bench-documents-smoke PYTHON=.venv/bin/python
```

PyMuPDF 1.26.7 supplies MuPDF 1.26.12 and its headers. pypdfium2 5.16.1 supplies
PDFium 161.0.8216.0. The [header setup](headers.py) downloads four public headers
from that exact PDFium revision into the ignored `.benchmarks` directory.
Their SHA-256 hashes are checked at setup and build. The worker loads the C libraries
directly. The wheels and headers stay outside Git. Review upstream licensing
([MuPDF](https://mupdf.com/licensing), [PDFium](https://pdfium.googlesource.com/pdfium/+/main/LICENSE))
before distributing a build.

Missing reference wheels or headers produce an unavailable entry. A missing required
adapter, version mismatch, build error, changed built-in stage mask, failed native call
or output mismatch fails the run. Use only successful reports.
The smoke target saves `.benchmarks/documents-smoke.json` and checks that a changed character
on the last page fails content validation even though geometry still matches. It requires
all three engines. CI checks Visceral on every input, the Blood ABI and the pypdf
workload oracles without the optional native dependencies.

## Inputs and output contracts

The only inputs are original, redistributable synthetic PDF 1.7 documents.
[Workloads](workloads.py) pins the thirteen whole-file digests. The ten [greetings](../../fixtures/synthetic/)
each have one page with five operations showing one string. `hello` and `hello-flate` use
classic tables and plain or Flate-compressed page content. `hello-xref` keeps the plain
content and replaces the classic table with a Flate cross-reference stream.
`hello-packed` locates the catalog, page tree and page in one Flate object stream.
`hello-packed-space` includes the LF before the catalog in its declared member interval.
`hello-reuse` replaces two live objects and reuses a free number for the object's stream length.
`hello-linearized` splits the index between the first and last tables.
`hello-linearized-row` sets `/T` to the first digit of the main free row.
`hello-linearized-stream` uses two cross-reference streams with packed
objects and an all-zero free head. The Visceral benchmark enables
linearization, the first-row spelling, hybrid indexes and compact heads at all three stages.
`hello-hybrid` uses a complete supplemental stream over a classic table
with retired placeholders for an object stream and its member.
`hello-blank-line` inserts an LF at byte 570 before the uncompressed file’s trailer.

Each generated ledger uses a classic table and has 24 pages
with 120 operations and 24 text objects each (2,880 operations, 576 objects). Its two branches
order pages opposite to physical object order. Each page has distinct geometry, inherited
resources and two content streams with comments, escaped names and alternating literal and
hex strings. The first two ledgers use plain and Flate-compressed content. The third uses FlateDecode
with PNG Up on seven-byte rows, padding the last row with PDF whitespace. Its 48 streams
yield the same operations as the other ledgers. These bounded text workloads have no
external assets and no claim of corpus coverage.
The [reference test](test_workloads.py) independently decodes the streams with pypdf and checks
every instruction and operand against the expected lines.

Each stage starts with the same resident file bytes and ends after closing a fresh document.
Only compare the same stage, input digest and output digest. The stages are cumulative.

| Stage | Required output | Visceral | MuPDF | PDFium |
| --- | --- | --- | --- | --- |
| `open` | Header version and page count, rejecting repaired cross-reference tables | Load the index, catalog and root page count | Open memory stream and count pages | Load memory document and count pages |
| `pages` | Open plus width and height of every page in document order | Walk the tree, check counts and stream framing, read inherited attributes | Look up each page and apply the page transform | `FPDF_GetPageSizeByIndexF` without loading page contents |
| `operations` | Pages plus the complete ordered operation sequence per page, including counts, decoded names and string bytes, sizes and positions | Decode page streams and validate instructions without font lookup | `pdf_process_contents` with recording callbacks, including font lookup | Unsupported. Public page objects lose source operators |
| `objects` | Pages plus every text object's type, font size, origin and UTF-16 text in object order, with per-page counts | Unsupported | Unsupported | `FPDF_LoadPage`, text-page creation, object enumeration and text extraction using built-in font substitutes |

An open can defer work and a page count alone says nothing about decoded content.
PDFium's object stage includes Unicode conversion. It cannot establish an operations time.
No stage renders pixels. The adapters support only the listed corpus vocabulary.
The operations recorder handles `BT`, `Tf`, `Td`, `Tj` and `ET`. Extend the contract, callbacks,
input hashes and independent tests together before adding operators.

## Measurement

Complete [validation](../../tests/README.md) first. Reserve this command for an idle machine.

```sh
.venv/bin/python -m benchmarks.documents --require visceral mupdf pdfium --measure > .benchmarks/documents.json
```

Each engine, input and stage gets a separate native process. Processes run sequentially.
The worker reads the input and oracle once, initializes the library, validates one untimed
parse, warms up ten times, then saves 100 individual wall times with `CLOCK_MONOTONIC_RAW`.
This measures warm library and memory conditions with a new document each time. It excludes
cold process startup, disk reads, fixture generation, compilation and library initialization.
Each interval includes the native adapter call, parser allocations, writing all records into
a reusable caller buffer and document disposal. The worker poisons this buffer before each call
and checks its length and every word afterwards, outside the interval. A mismatch in preflight,
warmup or any sample aborts the run.

Reports include raw nanoseconds, median, nearest-rank p95 and rates based on the median.
Throughput counts one document or all encoded input bytes once per call, even when an open
reads only part of the file. Peak RSS covers the entire worker, including libraries, setup,
oracle and output buffers (macOS `ru_maxrss` or Linux `VmHWM`, normalized to bytes).
Allocation counts are null because the engines lack a common allocation counter.
Record the report's compiler, engine identities, machine, Git revision and load alongside results.
Repeat on the same quiet host before drawing conclusions. CI checks correctness only.

## Visceral integration

The runner copies [the adapter](blood/adapter.blood) and the current `src` tree into a
temporary Blood package and builds a release shared library. The adapter reads the
declared root count for `open`. The later stages copy the file once into an owned page
resolver and walk the tree. Geometry is limited to unrotated, origin-based, integral
media boxes with a matching crop box. For `operations`, the resolver reads each framed
stream again. The adapter concatenates decoded bytes in page order with a 1 MiB limit
per page and at most one filter per stream. These costs are inside the timed call.

To override the bundled build, supply a trusted native shared library with
`--visceral PATH --visceral-build "REVISION, BLOOD VERSION, FLAGS"`.
The [ABI](adapter.h) accepts the stage, immutable input slice and a disjoint mutable u32 slice.
Build with `blood build PACKAGE --release --emit cdylib` and export these symbols.

| Export | Blood signature | Result |
| --- | --- | --- |
| `document_init_v1` | `() -> u32` | Supported stage bits, zero on error |
| `document_run_v1` | `(stage: u32, input: [u8], mut output: [u32]) -> u64` | Written word count, zero on error |
| `document_drop_v1` | `()` | Release library state |

Advertise only complete stages. Parse the supplied bytes on every call, retain no document,
never infer counts from buffer capacity and return zero on overflow or partial work.
The [test-only Blood probe](probe/echo.blood) widens bytes to verify the ABI and timer.
It cannot parse a PDF and never supplies benchmark results.
