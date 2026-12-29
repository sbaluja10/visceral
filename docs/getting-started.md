![Visceral, an engraved heart beating through a stack of paper](visceral-cover.png)

# Visceral

**A PDF parser written in [Blood](https://github.com/anomalyco/blood).**

[Compare your PDF](https://visceral-playground.vercel.app/#compare) · [Playground guide](../playground/README.md)

Visceral [scans decoded page content](../src/boundaries.blood) and reads [numbers](specification.md#numeric-objects),
[names](specification.md#name-objects), [literal strings](specification.md#literal-strings)
and [hexadecimal strings](specification.md#hexadecimal-strings).
The [content tokenizer](specification.md#content-tokens) returns one typed token at a time.
Use `visceral.content.Objects {}` to read names and strings. A [simpler tokenizer](specification.md#plain-tokens) drives the playground race.

Given a resolved stream offset, length and filter, the [content pipeline](specification.md#content-pipeline)
reads unfiltered or Flate data and returns [typed text instructions](specification.md#text-instructions)
with byte ranges and ordered [`TJ` adjustments](specification.md#tj-arrays).
For decoded bytes, opt into all 63 operators, including [compatibility sections](specification.md#compatibility-sections), [line dashes](specification.md#line-dash-patterns), paths, [colour spaces](specification.md#colour-spaces), device colours, named graphics states, [shading paint](specification.md#shading-paint) and `Do`, with
`visceral.pipeline.decoded_with_profile(input, .Extended, mut scratch)`.
The default `decoded` and `read_stream` calls retain the six text operators.
The opt-in [marked-content reader](specification.md#marked-content) interleaves these instructions
with marked points and nested scopes and preserves inline `ActualText` bytes.
Visceral can [decode chains of ASCII85 and Flate filters](specification.md#filter-chains),
[reverse PNG prediction](specification.md#png-prediction) and
[map a character code to Unicode](specification.md#tounicode-cmaps) using a decoded ToUnicode CMap.

Use [`visceral.reader.open`](file-reader.md) to list pages in a PDF with a classic table or cross-reference stream and
decode a selected page's contents with stream identities and file ranges.
Use [`visceral.page_text.extract`](page-text.md) for Unicode in content order,
including source ranges, unmapped codes and the selected simple fonts.
Use [`visceral.page_text.extract_tagged`](page-text.md#tagged-page-text) to include
Identity-H fonts, apply inline or named `ActualText` and reverse codes within each
`ReversedChars` show string while retaining original code and source ranges.
Opt in to [Adobe GB1 and Japan1 mappings](page-text.md#adobe-cid-maps) for selected Type 0 fonts.
Both page calls follow [`Do` into nested forms](page-text.md#executing-do) at each call site.
Images contribute no characters.
The offline [page inspector](../playground/README.md#inspect-bytes) uses this call in Blood WebAssembly.
The reader and inspector default to strict cross-reference checks. For affected TeX and PyMuPDF files,
[allow compact object zero](file-reader.md#compact-object-zero) per file.
For simple fonts with one-byte mappings in a full two-byte range, opt in to
[codespace repair](page-fonts.md#wide-simple-font-codespace). For a declared
encoding whose descriptor omits its required type,
[allow a missing descriptor Type](page-text.md#missing-descriptor-type).
For the twelve Latin standard Type 1 fonts without a descriptor or encoding,
[enable StandardEncoding](page-text.md#standard-latin-type-1-fonts).
For bare Symbol and ZapfDingbats, separately enable their
[built-in encodings](page-text.md#standard-symbolic-type-1-fonts).
For a symbolic Type 1 font with explicit WinAnsi, opt in to
[per-code confirmation from Type1C](page-text.md#type1c).
For an unmapped byte in a valid ToUnicode range, opt in to
[explicit PDF or embedded Type 1 encoding fallback](page-text.md#tounicode-gaps).
For a Type 3 PSTricks dot font, opt in to the
[documented bullet alias](page-text.md#pstricks-bullet).
For nonstandard path placement, use [path recovery](specification.md#path-recovery)
to keep text and its source ranges on supported pages and Forms.
For pdfTeX Type 3 fonts, opt in to
[exact TS1 subset recognition](page-text.md#pdftex-ts1) or
[EC Typewriter](page-text.md#ec-typewriter) independently.
For one linearized revision, opt in to [paired tables](document.md#linearized-classic-tables)
or [paired streams](document.md#linearized-streams). Classic tables with `/T` at the first row
need the separate row-start option. An independent [hybrid option](document.md#hybrid-indexes)
checks a complete supplemental index in an empty classic update.
The PDF coverage runs enable these options, leave
[surrogate rows unmapped in complete BMP identity maps](specification.md#complete-bmp-identity-maps),
accept [two legacy CIDSystemInfo headers](specification.md#legacy-cidsysteminfo-headers),
[font paths in CMapName](specification.md#font-paths-in-cmapname) and
[empty mapping blocks in populated ToUnicode maps](specification.md#empty-mapping-blocks)
and allow [a counted Flate line ending](file-reader.md#counted-flate-line-endings)
in page, Form and ToUnicode streams, including the separate opt-in for one
counted LF before an outside LF or CRLF. Type 1 FontFile also accepts counted LF
or CRLF under the selected compatibility option. The library defaults stay strict.

The [object reader](specification.md#dictionaries-and-references) preserves nested values and indirect references.
Given a parsed dictionary and decoded bytes, it can [read a cross-reference stream](xref-streams.md)
and [look up compressed objects](object-streams.md) by type 2 row.
With a current index, Visceral can [load typed objects and locate encoded streams](indexed-objects.md),
including [catalogs and pages stored in object streams](indexed-objects.md#compressed-members).
With a current index and a body reader, Visceral can [resolve one indirect reference](specification.md#indirect-objects).
With a trailer’s `/Root` and a parsed object lookup, it can [list pages and their content streams](page-tree.md#from-a-catalog) in document order.
Given a page and its index, it can [resolve an image or form XObject](xobjects.md) by name.
It also [reads a classic cross-reference section](specification.md#classic-cross-reference-sections)
and [loads files with classic tables or PDF 1.5–1.7 cross-reference streams](document.md) into a current index and catalog reference.

Given the decoded `Tf` name and page resources, Visceral can [resolve fonts and embedded ToUnicode maps](page-fonts.md).
Given simple, Identity-H/V or supported RKSJ font bindings, Visceral can [assemble text runs](text-runs.md) from typed instructions.
Both page extractors support [embedded Type 1 encodings](page-text.md#embedded-type-1-programs),
[embedded Type1C](page-text.md#type1c), [Type 1 and TrueType MacRoman](page-text.md#type-1-macroman)
and [Type 1 Differences](page-text.md#type-1-differences) with per-code misses and source links.
Tagged extraction can also [compose a short TeX mapsto](page-text.md#short-mapsto)
while retaining both code records. The option defaults off.
An [Adobe glyph sequence option](page-text.md#adobe-glyph-sequences)
expands names such as `f_f_i` to ordered letters without a ToUnicode map.
With a resolved [WinAnsi simple font](winansi.md) or other font maps and code boundaries, it can [extract Unicode text in supplied order](specification.md#unicode-extraction).

## Try two percent signs

Run `make boundary-demo`, open `.reports/boundaries.html` and press **Play**.
The offline example replays the byte ranges from Blood for this fragment.

```text
BT/F1 18 Tf% choose a font
(50% off) Tj ET
```

The slash ends `BT` even without a space. The first `%` starts a comment that disappears at the line break.
The second belongs to the text. At `(`, the caller passes the opening offset to the
[literal string reader](specification.md#literal-strings). It returns `50% off` as bytes and the offset just after `)`.

## Try a decimal point

Run `make number-demo` and open `.reports/numbers.html`. Choose `4`, `4.` or `4.x` to see
how one byte changes the result from an integer to a real or invalid input. The example
shows the actual [scanner spans and numeric values](../examples/numbers.blood) from Blood.

## One page, five instructions

These instructions come from [a 624-byte PDF](../fixtures/synthetic/hello.pdf).
[Its compressed twin](../fixtures/synthetic/hello-flate.pdf) contains exactly the same drawing commands.
The [bounded stream reader](specification.md#bounded-streams) decodes either one given the stream offset, resolved length, filter and output limit.
[A third version](../fixtures/synthetic/hello-xref.pdf) uses a Flate-compressed cross-reference stream to locate the original objects.
[A fourth](../fixtures/synthetic/hello-objects.pdf) stores two extra objects in a compressed object stream.
[The packed greeting](../fixtures/synthetic/hello-packed.pdf) stores the catalog, page tree and page together in one Flate object stream.
[Its compact variant](../fixtures/synthetic/hello-compact.pdf) uses a one-byte generation for free object zero.
[The incremental greeting](../fixtures/synthetic/hello-reuse.pdf) reuses a free number for a stream length.

```text
BT
/F1 18 Tf
72 720 Td
(Hello, Blood!) Tj
ET
```

The first instruction starts a text object. The next two set a font and position.
`Tj` shows a string, and `ET` ends the text object. Put `ET` inside parentheses and
it becomes string data. That distinction is one of our [specification examples](../tests/specification/content.json).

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

The full suite uses pinned pypdf and FontTools wheels. Run it in a virtual environment.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r tests/requirements.txt
make ci PYTHON=.venv/bin/python
```

| Check | What passing means |
| --- | --- |
| `make test` | Blood checks, lint, scanner and reader tests, instruction assembly, the content pipeline, object lookup, page traversal, cross-reference sections, ToUnicode mappings, Unicode extraction, walkthroughs, fixture integrity, stream decoding and the PR review validator’s unit tests pass. |
| `make fuzz` | Runs the exhaustive Flate check, 1,281 ASCII85 round trips with Python and 1,000 generated cases per fuzz test for readers, text and graphics instructions, streams, filter chains, object lookup, page trees, cross-reference sections and revisions, ToUnicode mappings and Unicode extraction. |
| `make exhaustive` | Blood and Python zlib agree on successful output and the budget boundary for all 865,280 one-byte replacement and limit combinations on one stream. |
| `make reference` | Checks 131 streams, a standalone dictionary, four indirect object fragments, six cross-reference stream fragments, twelve PDFs including a hybrid index and both linearized layouts, a mapped font, cross-reference streams, compressed objects and named XObjects, a synthetic page tree, pypdf differences for [line endings, NUL separators and surrogate rows](specification.md#reference-checks), [generations](document.md#initial-generation) and [index bounds](xref-streams.md#entries-beyond-the-declared-size), the published tables and the reference benchmark. |
| `make iso-tables` | Both Blood engines agree with PDF 1.7 tables 1 and 2 on all 256 bytes. Native WinAnsi and Type 1 and TrueType MacRoman results match Annex D.2 and the glyph list. |
| `make verify` | Checks 42 finite models and 42 implementation refinements. Independent checks cover termination, 45,879 cleanup steps and 196,608 scanner replays. Includes the library tests. |
| `make verify-library` | All 299 self-tests of the locked verification library pass. |
| `make bench` | Measures byte classification, scanning, tokenization, number and byte readers, `TJ` arrays, instruction assembly, the content pipeline, bounded streams, filter chains, PNG prediction, ASCII85, zlib, object parsing and lookup, object streams, cross-reference tables and streams, document loading, page traversal, font resolution, named XObjects, form invocation, ToUnicode lookup, text runs, WinAnsi, Type 1 and TrueType MacRoman, Type 1 Differences, embedded Type 1 and Type1C encoding arrays and extraction. The [document harness](../benchmarks/documents/README.md) tracks separate whole-file workloads. |

The first `make reference` or `make iso-tables` run downloads the [standard](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf) with curl.
To run only the examples, use `make reference-examples PYTHON=.venv/bin/python`.
For offline use, place that PDF at `.reports/standards/PDF32000_2008.pdf`. The check verifies its SHA-256 digest on each run.

## Coverage

- [Specification tracker](specification.md) maps examples to ISO 32000-1 clauses.
- [Formal verification](../tests/verification/README.md) separates model proofs from implementation checks.
- [Benchmarking](../benchmarks/README.md) explains same-machine comparisons and the independent Python baseline.

The formal verification job rejects incomplete, sampled and unknown results. Each successful run publishes state counts, transitions, runtimes and negative-control traces in the verification report.

Distributions that include the [Adobe Glyph List](../src/adobe_glyph_list.blood)
must retain its [copyright notice, conditions and disclaimer](adobe-glyph-list.md).

Distributions that include the [Adobe CMaps](../src/adobe_cid_tables.blood)
must retain the [Adobe mapping notices and conditions](adobe-cmaps.md).

Cover artwork rendered with [Bloodshot](https://github.com/anomalyco/bloodshot).
