# Full-document text extraction in CI

The **Full-document text extraction** job compares the same 128 public files on
both sides of a change. Open the GitHub Actions run summary for before/after
counts, flagged file IDs and page numbers. Download the `text-corpus` artifact
for document and page digests, failure stages and reasons, controls and revisions (90 days).
There are no PDFs or extracted strings in the artifact.

- Pull requests compare the PR base to GitHub's test merge.
- A fresh run on `main` compares the previous tip to the new tip. An identical
  merge can reuse [verified PR results](../ci/README.md#verify-the-merge).
- A manual run compares the selected revision with its first parent.

The existing [page-tree checks](../corpus/README.md) and native performance
comparisons run independently. This job measures text coverage and agreement.
It has no speed threshold. This workflow uses GitHub-hosted Ubuntu 24.04.
A separate job runs the full public corpus when [coverage inputs change](../ci/README.md#follow-coverage-after-each-merge).

## Inputs and coverage

[panel.csv](panel.csv) freezes 64 TeX Live documents and 64 DocLayNet pages
from the 11,597-file December 2026 benchmark. The 128 files total 18,089,119 bytes
and 973 pages. Selection deliberately includes successes, blanks, divergent
text, multi-page inputs, mapping and decoding errors, and every unsupported
operator seen as a first failure (`d`, `Do`, `cs`, `CS`, `sc`, `BX`, `sh`).
The stratum is the historical first outcome on `5d7e4ff3`. This is a regression
sample. Do not extrapolate its percentages to the full corpus. Use the full
run to find new failure classes and verify release-wide coverage.

PDFs stay under their original licenses. The [loader](inputs.py) retrieves
Ubuntu's checksum-pinned TeX Live humanities documentation package and three
12 MiB ranges of the [DocLayNet](https://github.com/DS4SD/DocLayNet) 1.0.0
extra archive ([CDLA-Permissive-1.0](https://cdla.io/permissive-1-0/)).
It reads package members without installing the package. Each selected PDF
must match its SHA-256. Missing, changed or oversized inputs fail the run.
Changing the panel requires reviewing the new hashes and updating the
membership test. Keep comparisons on identical inputs.

The 34 separate controls use five existing synthetic PDFs, four original
redistributable greeting variants from the Visceral compressed-reader tests
at `5d7e4ff3` (kept [here](fixtures/) so the job runs on earlier readers),
two in-memory variations of the Flate greeting, a linearized first-row
variation, a malformed byte string and 21 original, redistributable
two-page cases generated in memory. All three linearized inputs must
yield `Hello, Blood!` in tagged mode. Changing colour and line width
inside a path must preserve `A B` on page one and `C` on page two.
The tagged candidate must recover `Hello, Blood!` with a counted CR.
Both readers must reject a counted space as a Flate error. Every reader must return `A B` on page one and `second`
on page two of the page-order control. The after-error control inserts an
invalid operator on page one. Its text must be discarded while page two
must still return `second`. Other cases exercise literal spaces,
blank pages, compressed files, font mapping, compact cross-references,
ActualText and ReversedChars. The wide simple-font control requires the
embedded map to turn `A B` into `α β` on page one with a blank second page.
The empty-block control expects the same output with an empty `bfrange` before
the mappings and an empty `bfchar` after them in a one-byte codespace.
The padded-space control requires the same text with a legacy CID header
and a final two-byte space declaration. The named-gap control expects `fi ∑`.
The declared sequence wins over `/X`, WinAnsi supplies space and the explicit
`/summationdisplay` override supplies the operator. Restricting the codespace
to 00–41 must leave B outside. An unknown override must remain unmapped.
Neither rejection may leak partial text or lose the blank second page.
The mixed-font control requires `ℏA、•⏐` on the first page and `、` on the
second. It switches between Type 1 assignments, a Microsoft RKSJ font
and a Type 3 bullet, then reselects the first font.
The wrapped-gap control combines a path name and a 256-entry CMap wrapper.
The declared π takes precedence and WinAnsi supplies the space and B.
The glyph-sequence control requires `ffi fl` and `flffi` on successive pages,
preserving all five scalars on the second page.
The bare Helvetica control maps the two quotes and fi to `A ’‘ﬁB` on the first page.
The missing descriptor Type control uses a symbolic font with explicit
Differences to map `A B` to `B A`. A wrong type, mismatched name or conflicting
flags must each return `font_metadata` with the blank second page intact.
Dash, colour and form probes can reject
while unimplemented. Once a probe succeeds its
exact output must keep matching, including text inside the form.

## Reading the two coverage measures

The **Why PDFs failed** table compares the first failure of each PDF and the
failure of each physical page separately. For example, a PDF with a broken
ToUnicode range, a readable page and a missing map counts once under
`cmap_range`. The page results also count the `missing_map` and the readable
page. A change in reason alone earns no coverage credit. Only fixed
[diagnostic labels](diagnostics.py) cross the worker boundary.

Each PDF counts once in `totals`. A complete document requires extraction
on every page. Each physical page counts once in `page_totals`, even after
a previous page failed. Percentages use all 973 pages, so long files have
more weight. Both references must agree on the page count of each file.
An open failure counts every page as failed and also contributes to the
`unopened` subset. A crash, timeout or wrong page count earns no page credit.

In the JSON artifact, `files[].pages[]` holds the one-based page number,
the results from both builds, PyMuPDF and PDFium, and the change
for that position. The first failed page determines the document's failure
stage. `done` counts all successful pages, including blanks. A file with a
failed first page and two successful later pages has no document digest
and earns credit for those two pages only. Controls never enter either total.

## Interpreting a failure

Both readers are built from source in release mode. The adapter uses the
standard reader before tagged extraction exists, then opts into compact
cross-reference offsets and tagged extraction on every page. Tagged candidates
also opt in to [linearized tables and the exact first-row spelling](../../docs/document.md#linearized-classic-tables),
[linearized streams](../../docs/document.md#linearized-streams),
[hybrid indexes](../../docs/document.md#hybrid-indexes),
[wide simple-font codespace repair](../../docs/page-fonts.md#wide-simple-font-codespace),
[empty mapping blocks in populated ToUnicode maps](../../docs/specification.md#empty-mapping-blocks),
[empty one-byte CMap pairs](../../docs/specification.md#empty-one-byte-mapping-pair),
[StandardEncoding for bare Latin standard fonts](../../docs/page-text.md#standard-latin-type-1-fonts),
[built-in Symbol and ZapfDingbats encodings](../../docs/page-text.md#standard-symbolic-type-1-fonts),
[unmapped surrogate rows in complete BMP identity maps](../../docs/specification.md#complete-bmp-identity-maps),
[two legacy CIDSystemInfo headers](../../docs/specification.md#legacy-cidsysteminfo-headers),
[wrapper capacities through 256](../../docs/specification.md#cmap-wrapper-capacity),
[legacy CMap wrappers](../../docs/specification.md#legacy-cmap-wrappers),
[supplementary range carry](../../docs/specification.md#supplementary-range-carry),
[font paths in CMapName](../../docs/specification.md#font-paths-in-cmapname),
[missing descriptor Type support](../../docs/page-text.md#missing-descriptor-type),
[explicit PDF or embedded Type 1 encoding for ToUnicode gaps](../../docs/page-text.md#tounicode-gaps),
[Adobe glyph sequences](../../docs/page-text.md#adobe-glyph-sequences),
[path recovery](../../docs/specification.md#path-recovery),
[Type1C confirmation of explicit WinAnsi](../../docs/page-text.md#type1c),
[short Type 1 mapsto composition](../../docs/page-text.md#short-mapsto),
[exact EC Typewriter subsets](../../docs/page-text.md#ec-typewriter),
[exact pdfTeX TS1 subsets](../../docs/page-text.md#pdftex-ts1),
[the PSTricks bullet alias](../../docs/page-text.md#pstricks-bullet),
[Adobe CID maps for GB1 and Japan1](../../docs/page-text.md#adobe-cid-maps),
and [one counted Flate line ending](../../docs/file-reader.md#counted-flate-line-endings)
(LF, CRLF or CR) in page, Form and ToUnicode streams. The tagged profile
separately enables and reports **Flate LF before LF/CRLF** when the reader
supports both settings.
Reader defaults stay strict. Older bases use only the options they support.
The report names both profiles. The candidate must support every listed option. The isolated worker has
a five-second deadline per file and the existing corpus worker's 512 MiB
Linux address-space limit. A failure on any page, missing map or unmapped
code rejects the document. A rejected page never contributes partial text.

The pinned PyMuPDF and pypdfium2 engines extract fresh reference strings.
The job hashes each page and the complete ordered list of page strings
verbatim, with CR and LF removed, and with all whitespace removed. No
normalization crosses a page boundary. Only nonempty pages or documents
earn agreement in their respective tables. Neither reference provides ground
truth. In particular a newly completed file can still have divergent text.

A lost document, lost page progress, lost agreement with either reference,
unexpected text change, wrong page count or blank status against both
references, malformed worker output, crash or timeout fails the job.
An output change is accepted when it gains a reference match without
losing another. Existing rejections can persist. Opening a public file with
zero pages always fails the page-count check. A gain never cancels a
loss on another file or page, even when the document remains incomplete.
Review flagged IDs and page numbers against the two reference outputs
and the PDF before changing any expectation.

## Reproduce

Use Linux with Python 3.12, curl, dpkg-deb, the [pinned Blood toolchain](../../docs/getting-started.md#run-the-checks)
and the trusted base revision available locally. From the repository root run

```sh
blood pkg fetch
.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r benchmarks/documents/requirements.txt
make text-corpus BASE=origin/main PYTHON=.venv/bin/python
```

The first run fetches the panel into `.benchmarks/text-panel/`. Later local
runs verify and reuse those files. An offline worker can receive just the
public panel and a previously exported base containing `src`, `package.blood`
and `package.lock`. Set `TEXT_CORPUS_BASE_DIR` to the export and `BASE` to its
exact commit ID. Read `.reports/text-corpus.json` for details.
Run `python3 -m unittest tests.text_corpus.test_runner` for offline tests of
the comparison rules, invalid outputs, timeouts and panel identity.
