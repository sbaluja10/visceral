# Measuring Visceral

Run `make bench` from the repository root for the native workloads below. For comparisons, reference measurements and regression investigations, follow the [benchmark skill](../.agents/skills/pdf-benchmark/SKILL.md).

Use `make bench`, `make bench-smoke` or `make compare` for the full native set.
Blood 0.0.25 generates a single nested command dispatcher that exceeds its
resolver depth with 190 workloads. The [runner](compare.py) groups whole
feature files in sorted order, with up to 128 workloads per invocation.
The comparison checks for duplicates and missing measurements across the
combined results. Use `blood --frozen bench -k NAME` for a focused run.

## Release Wasm regression check

Use Python 3.12+, [the playground build tools and browser test environment](../playground/README.md#test-the-page)
and a clone containing the [pinned control](https://github.com/sbaluja10/visceral/commit/fa1fb55f22439f7a34ee5dff6b9a12f7eb094924).
For a shallow checkout, run `git fetch --unshallow origin`. Run on a quiet machine from the repository root.

```sh
make test-performance                         # deterministic decision tests, no browser
make bench-wasm PYTHON=.venv/bin/python       # working tree
.venv/bin/python -m benchmarks.wasm --candidate 63cff0d0c634844a486a85474111b9820e9c5674
.venv/bin/python -m benchmarks.wasm --candidate 8c340545df3839d6c1e01a6bd953cb93cb718f7c
```

Use only trusted local revisions. The first historical candidate is the original fast PR head
(`git fetch origin refs/pull/4/head` if missing). It and mainline control `fa1fb55` have
the same Git tree. Repeat this A/A comparison to check noise. The last command should
**fail** even though the scalar build produces identical marks. Save
`.benchmarks/wasm.json` before rerunning. CI uploads it and the native report as
**wasm-performance** and **native-performance**, respectively, for 30 days, including on regression.

[The runner](wasm.py) builds both complete offline pages with their own release builders,
the same Blood compiler and linker environment. It loads the embedded modules in one
offline Chrome worker from the control page. The [worker](worker.js) runs the two
implementations sequentially on identical synthetic input. The pinned JavaScript
reader supplies expected marks only. Each call must return the full count. Before
warmup and after every batch the worker checks every input byte and output mark
outside the timer. Allocation, module startup, extraction and decompression are excluded.

- **classify** writes one mark per raw byte. Cases cover 4 KiB + 1 and aligned
  64 KiB cycling bytes, 1 MiB + 13 of cycling bytes, PDF syntax or seeded binary,
  and 4 MiB + 15 of seeded binary. Unaligned lengths exercise the scalar tail.
- **tokenize** marks restricted decoded page streams. A batch of 512 separate
  44-byte greetings checks scanner restarts. Two larger streams stress short path
  commands with integers and text objects with long literal strings.

After 80 ms warmup per side, 12 pairs alternate which module goes first. Each
sample completes at least 25 ms of calls, reading the clock after groups covering
at least 64 KiB. Divide elapsed time by completed calls. The report records raw
measurements, module hashes, versions, median and nearest-rank p95 per-call time,
decimal input MB/s and paired candidate/control time ratios. Larger ratios are slower.

Any workload with a median paired ratio **≥2×** and **at least 9 of 12 pairs ≥1.5×**
fails the job. A single interruption cannot fail it. Medians ≥1.10× below the
failure rule raise a warning. Repeat changes above 5% and investigate sustained
changes over 10%. Missing cases, invalid samples, worker errors and wrong marks
are errors, regardless of speed. No part of the visible race supplies a threshold.

To refresh the control, first compare the proposed mainline revision as a candidate
against the existing pin. Check repeated results, the build flags, worker ABI, input
bytes and marks. Resolve slowdowns before changing the pin. In the same review,
show repeated A/A passes with the new control and show the known scalar build
still fails. Never advance the pin merely because the PR base has slowed down.

## Native comparisons

`make compare BASE=origin/main` runs every native benchmark on one Blood thread,
with 30 samples per workload. CI uses the PR base SHA, previous push SHA or
parent on manual runs. The base builds with the current compiler pin. Any other
manifest difference stops the comparison. The inventory uses each file's Blood namespace and public
`bench_*` function names to match the compiler's fully qualified results.
The comparison requires matching byte counts and source
hashes for the benchmark file and its known synthetic fixtures. New, changed or
unrecognized workloads are listed separately. Missing benchmarks or invalid
measurements fail the command. When adding a shared fixture, update
[the workload inventory](compare.py) so a same-length change is also detected.

Any median slowdown over 5% or extra allocation triggers a second run in reverse
order. Both runs appear in `.benchmarks/comparison.json`, including p95, RSS,
throughput where applicable, allocations and raw batch times. Sustained slowdowns
over 10% or extra allocations raise a warning. These tiny native fixtures are
sensitive to host noise, so their timing signals are advisory.

## Whole documents

The [native document harness](documents/README.md) builds Visceral from this checkout and
checks opening, page geometry and source operations on fourteen in-memory synthetic PDFs.
Optional MuPDF and PDFium adapters use the same files. PDFium text objects have a separate
output contract. The default run checks outputs without timing. The feature workloads below
remain independent.

## Workloads

[Embedded Encoding metadata](features/encoding_metadata.blood) compares direct
and indirect horizontal CMap entries and a wrapped program with signed
dictionary capacities and a signed zero Supplement. A second wrapped case uses
hexadecimal Registry and Ordering strings. Each iteration reads one page from an
open document, checks four original bytes and two Unicode scalars, and counts
the four source code bytes. Run `blood --frozen bench -k bench_encoding_metadata`.

[`bench_inherited_clip_reset`](features/inherited_clip.blood) copies and
opens a one-page PDF, then extracts both text objects. It counts all file
bytes and checks both codes, their Unicode values and the second source span.

[`bench_running_matter`](features/document_lines.blood) counts 143 decoded
content bytes per extraction from an open reader. It checks a delayed
header and a footer painted in reverse, including the original code pool
and the header's source offset.

[`bench_document_radical`](features/document_radical.blood) counts the
decoded content bytes per document extraction from an open reader. It
checks the assembled radical, all four source bytes, the first string
offset and the final empty scalar span.

[`bench_column_note`](features/document_lines.blood) counts 220 decoded
bytes per extraction from an open reader. It checks the entire display
sequence, the original codes and the first relocated note record.

[`bench_running_head`](features/document_lines.blood) counts 101 decoded
bytes per document extraction from an open reader. It checks the order of
two split labels, the body and footer, the original code sequence and the
source offset of the first displayed glyph.

[`bench_late_margin`](features/document_lines.blood) counts 186 decoded
bytes per extraction on an open reader. It checks the full display order
of two columns, the original code sequence and the first marginal
string’s source offset. The first line has two shows and the margin
uses its own graphics scale.

[`bench_overlapping_passes`](features/document_lines.blood) counts 121
decoded bytes per extraction on an open reader. It checks the displayed
lines and original code bytes and consumes the source offset of B.

[`bench_delayed_columns`](features/document_lines.blood) counts 186 decoded
bytes per extraction on an open reader. It checks three label/value pairs,
the footer and the original code bytes. It consumes the first value’s source offset.

[`bench_painted_panel`](features/document_lines.blood) counts 120 decoded
bytes on an open reader. It checks the framed column's display order
and the original four code bytes.

[`bench_parallel_grids`](features/document_lines.blood) counts 270 decoded
bytes on an open reader. It checks the complete display order of two
side-by-side tables and the footer, plus the original code bytes.

[Indirect filter](features/indirect_filter.blood) counts eleven encoded bytes per
iteration. It reloads a page stream and its indirect length, resolves a separate
one-element filter array and checks the three decoded bytes on an open reader.
The second workload also resolves an undefined parameter reference to PDF null.

[`bench_math_assembly`](features/document_lines.blood) processes a named
arrow pair split across shows with compensated spacing, four brace tips
and double strokes at the inclusive 0.61 em drop on an open reader.
Each iteration counts decoded content bytes and checks all nine records
and the formatted text. In the same file, `bench_lasy_spacing` counts
decoded content bytes on an open reader and checks the assembled underline,
the intervening adjustment and the final empty scalar span.

[Document lines](features/document_lines.blood) and [Artifact clipping](features/artifact_clip.blood)
count decoded content bytes on an open reader. `bench_document_marks`
checks a saved MCID clip, invisible metadata with a null entry, a line
advance, adjacent substitutions and a record-free replacement at a translated
text origin. It checks the resulting scalar ranges.
`bench_document_form_labels` counts the page stream and both sibling Form
streams. It checks the position of a replacement, the LF between labels
and the first scalar range after the break. The `bench_document_fragments`
workload counts the same three kinds of streams. It checks a rotated split
label, coincident Form and baseline breaks, a font change before a glyph-free replacement and a leading `TJ`
adjustment after an explicit line advance.
The document layout workload
checks a translated row and a space inside a text array. The positioned show
workload counts 68 decoded bytes and resolves indirect simple-font widths for
each extraction on an open reader. The [Identity-H workload](features/document_cid_widths.blood)
counts 63 decoded bytes and checks both explicit CID width forms, a two-byte
code ending in 32 and the resulting word boundary. The inline xref workload
counts the entire input and loads the index on each iteration. [Producer CMaps](features/producer_cmap.blood)
counts decoded map bytes for a full byte table and whole PDF bytes for a composite
scalar extraction. [Index compatibility](features/index_compatibility.blood)
counts all bytes across three complete inputs. These new workloads lack historical timings.

[`bench_picture_differences`](features/picture.blood) copies and opens one
synthetic PDF. It extracts tagged text with a LINE10 program and PDF
Differences, checks both heads, one repeated assignment and one unresolved
stroke, and counts the entire file once. The document harness stops before text.

[`bench_embedded_program_gap` and `bench_embedded_program_hits`](features/program_gaps.blood)
read 27 decoded content bytes from an open reader in tagged mode. Both
enable gap recovery. The first checks a declared pair, two uses of one
embedded Type1C slot and an outside code. The second checks four declared
pairs without a program lookup. The document harness stops before text.

[`bench_standard_symbolic`](features/standard_symbolic.blood) opens a synthetic
PDF and extracts a tagged page with both standard symbolic encodings. It
checks six scalars, two unmapped bytes and both mapping sources. Throughput
counts the whole PDF once. The document harness stops before text extraction.

[`bench_adobe_glyph_sequences`](features/glyph_sequences.blood) extracts
[six codes](../docs/specification.md#adobe-glyph-sequences) from an open
reader with the sequence option enabled. It checks the ordered expansions,
single-scalar fi, one unmapped override and byte and scalar spans. Throughput
counts 31 decoded content bytes. The document harness stops before font lookup.

[`bench_pfa_symbols` and `bench_pfa_counted`](features/pfa.blood) each
copy and open a full PDF and extract a tagged page. The first checks
three bbding symbols and the decoded string span. The second checks
a Flate member with a counted LF and an explicit Z assignment.
Throughput counts the full file once. Document operations stop before text.

[`bench_pfa_manfnt`](features/manfnt.blood) opens a synthetic PDF and
extracts a tagged page. It checks the dangerous bend, reflected-sign
miss and absent slot along with their original string span. Throughput
counts the full file once. Document operations stop before text.

[`bench_type1_dingbats`](features/dingbats.blood) opens the synthetic PDF,
reads the embedded Type 1 array and checks four named symbols in tagged
text. It counts the whole file once. Document operations stop before text.

[`bench_tounicode_gaps`](features/tounicode_gaps.blood) extracts a tagged
page from an open reader and checks the declared sequence, a Differences
override, a WinAnsi slot and an outside code. Throughput counts 27 decoded
content bytes. The document harness has no page text stage.

[`bench_document_outside_names`](features/tounicode_gaps.blood) runs the
document reader on an open PDF. It checks the named brackets surrounding a
declared Z and counts the 25 decoded content bytes per iteration.

[`bench_cork_pair`](features/cork.blood) measures all bytes in the
[EC Typewriter PDF](../fixtures/synthetic/cork.blood). Each call copies
and opens the file, reads tagged text, unpacks the design table and checks
both programs, including the unused sibling. It checks the output scalar,
code and source span.

[`bench_type3_evidence`](features/type3_evidence.blood) runs document
extraction on three open [Type 3 pages](../fixtures/synthetic/type3_evidence.blood).
Each iteration counts the 69 decoded content bytes once. It checks a named
ToUnicode gap, a repeated vector glyph, a space and a monochrome mask,
including the spans of the original codes.

[`bench_ts1_bullet`](features/ts1.blood) measures the entire
[synthetic PDF](../fixtures/synthetic/ts1.blood) in bytes, including copying,
opening, tagged extraction and full TS1 glyph comparison. It checks the code,
scalar and source span.

[`bench_pstricks_bullet`](features/pstricks.blood) copies and opens the
[synthetic file](../fixtures/synthetic/pstricks.blood), extracts tagged
text with the [PSTricks option](../docs/page-text.md#pstricks-bullet)
and checks the code, scalar and decoded source range. Throughput counts
the entire file once. The document operations workload stops before font
selection.

[Adobe CID maps](features/adobe_cid.blood) use original in-memory PDFs
with the tagged option enabled. `bench_adobe_rksj` counts 25 decoded
content bytes on an open reader, including font binding, one single-byte
code, one two-byte code and both lookups. `bench_adobe_gb1_page` and `bench_adobe_cns1_page` each count the
complete PDF once and include copying, opening, checking the embedded
stream, extracting the first page and checking both scalars and a source
span. The native document harness ends before Unicode extraction.

[Page bindings](features/page_bindings.blood) charges the full PDF once
per iteration. It opens the reader, executes 256 distinct names for one
opaque image and then invokes a Form. It checks the Form text, source and
caller text. The workload exercises name lookup separately from the
large inline Form category.

[Research extraction](features/research.blood) counts the entire input file
once per iteration. `bench_research_xref` loads a two-row stream and checks
all three logical entries and the trailer end. `bench_research_figure`
copies and opens a one-page PDF, processes a clipped adjustment, selects
the last of 4,096 names in a Form and checks the nested text. Run these
with the font cases using `blood --frozen bench -k bench_research_`.

[Saved streams and RGB cells](features/saved_streams.blood) also count
the complete input once per iteration. `bench_research_saved_streams`
loads three cross-reference streams with nine entries of budget and
checks the current address and two reserved numbers.
`bench_research_rgb_clip` copies and opens a one-page file, executes
two clipped adjustments in a Form and checks both shows and caller text.

[`bench_research_reencoded_cff`](features/reencoded_cff.blood) counts both
complete synthetic PDFs once. Each iteration copies and opens both files,
extracts document text and checks the source codes and scalar ranges for
two Calibri ligatures and an aligned Latin Modern double bar.

[`bench_research_split_bytes_and_korea1`](features/split_bytes_and_korea1.blood)
counts two complete synthetic PDFs per iteration. It opens each file and
extracts tagged text, checking a wrapped one-byte ToUnicode map with a
leading replacement marker and an Adobe-Korea1-2 map with an unassigned CID.

[`bench_type3_differences`](features/type3_differences.blood) extracts a
tagged page from an open reader, resolves an indirect encoding and checks
one named override, one numeric name and one missing slot. Throughput
counts the 22 decoded content bytes. The document harness has no page
text stage.

[`bench_pipeline_shading`](features/shading.blood) counts all 27 decoded bytes
of the escaped shading name and surrounding font selection and text.
[`bench_page_shading`](features/shading.blood) copies and opens a synthetic PDF,
then extracts tagged text from a page and a Form that each paint a shading.
It counts the full file once and checks the inherited font and both scalars.

[`bench_compatibility`](features/compatibility.blood) checks tagged extraction
from an open page with nested `BX` and `EX` sections. It checks all three shows
and the middle string range. Throughput counts the 62 decoded bytes once.
The document operations workload does not run the page text stage.

[`bench_indirect_font_names`](features/font_names.blood) opens a complete
synthetic PDF and extracts tagged text with a shared indirect name in
the font and its descriptor. It checks WinAnsi selection, the original
code and string range and the euro scalar. Throughput counts the file
once. The separate document operations stage stops before font selection.

[`bench_inline_mask`](features/inline_image.blood) extracts tagged page text
from an open reader. It checks both shows and the source range after two
padded mask rows containing a false `EI`. Throughput counts the full decoded
content once. The document operations benchmark has no page text stage.

[`bench_object_stream_history`](features/reuse.blood) merges two seven-revision
stream histories. Each has 21 rows, two ordinary replacements and two sparse gaps.
The earlier owner is valid in one file and reuses a free number in the other.
The workload includes both results and counts each encoded file once.

[`bench_packed_catalog`](features/packed.blood) requests the second member of a
two-value object stream using a supplied current index. It checks the owner
wrapper, decoded catalog tree and nested reference. Throughput counts all 111
physical bytes once. The `hello-packed` document workload adds xref discovery,
Flate decoding, page traversal and content operations.

[`bench_packed_fonts`](features/packed_fonts.blood) copies and opens a
64-page PDF, then extracts tagged text from every page. Each page uses a
different font from the same object stream as the page tree. The timed
loop checks that each page yields `A`. Throughput counts the complete PDF
once per iteration.

[`bench_type3_marked`](features/type3_marked.blood) extracts two shows in
mode 7 from an open reader. It checks the font switch, original code bytes and
`BACD` output. Throughput counts the decoded page source once.

[`bench_empty_show`](features/empty_show.blood) extracts 98 decoded bytes
from an open reader. It checks one replacement spanning seven records, including
an adjustment between two empty strings in rendering mode 7.

[`bench_marked_clipping`](features/marked_clipping.blood) extracts a page with
two rendering modes under `ReversedChars`. It checks `ABDC`, the original code
order and source links. Throughput counts 68 decoded stream bytes. Opening the
reader is outside the loop.

[`bench_reversed_chars`](features/reversed.blood) copies and opens a complete
file and checks the tagged result for mixed `Tj` and `TJ` strings, a two-scalar
mapping and a trailing unmarked string. Throughput counts the encoded file once.

[`bench_named_properties`](features/named_properties.blood) copies and opens
the entire encoded PDF per iteration. It selects an inherited layer and an
indirect replacement, checks `Afi`, the covered code, the name span and the
terminal object. Throughput counts file bytes once.

[`bench_tagged_page_text`](features/tagged_page_text.blood) copies and opens
an in-memory file, resolves a Type 0 Identity-H font, maps the page and
checks one replacement spanning two shows. It checks `AfiA`, four records,
eight code bytes and the covered range. Throughput counts the entire encoded
file once. The whole-document operations stage ends before Unicode extraction.

[`bench_page_font_resources`](features/font_resources.blood) opens the reader
once, then extracts tagged text from 64 distinct WinAnsi fonts in one inherited
256-entry font dictionary. It checks the font, record and scalar counts and
the last scalar, font ID and source range. Throughput counts the 1,083 decoded
content bytes per selection. The font dictionary is outside that byte count.

[`bench_form_empty_show`](features/form_empty_show.blood) checks the caller's
replacement across a mode-7 form with empty strings and an adjustment.
Throughput counts 93 decoded bytes per selection from an open reader.

[`bench_form_text`](features/invocations.blood) opens a complete in-memory PDF,
resolves an image and executes two calls to a form with a local font and a
compressed child. It checks the six scalars, caller font restoration, five
source occurrences and 116 decoded bytes. Throughput counts the encoded
file once per iteration, including shared streams only once.

[`bench_page_extgstate`](features/page_extgstate.blood) copies and opens an entire
two-page file. Tagged extraction selects a font, applies the same indirect
opacity state twice and checks both letters and source records. Throughput
counts the encoded file once. The document operations stop before text extraction.

[`bench_page_text`](features/page_text.blood) measures a complete in-memory file
through selected-page Unicode. It copies and opens the two-page PDF, decodes
the first page, resolves two inline fonts and switches back to the embedded
map. It checks six scalars, seven records, an out-of-codespace result, the font
count and one source stream. Throughput counts each encoded file byte once.
The document harness's operations stage has a separate contract without mapping.

[`bench_type1c_face`](features/cff.blood) opens and extracts the tagged
CMEX10 page. It checks the two exact assignments, the unmapped supplement
and its decoded span. Throughput counts the encoded file once per iteration.
The whole-document operations stage stops before font mapping.

[`bench_type1c_dots`](features/cff.blood) copies and opens a synthetic
PSTricks file, confirms both declarations and checks the bullet and
its source range through the tagged reader.

[`bench_type1c_subset`](features/cff.blood) opens a tagged subset font
and checks its original name, three encoded scalars and the source span
through the tagged page API. The workload includes copying the full PDF.

[`bench_bookmaster_gap`](features/cff.blood) extracts a document page
from an open PDF. It checks a declared X and two pointer recoveries
from the same font. Throughput counts 25 decoded content bytes per call.

[`bench_type1c_bookmaster`](features/cff.blood) opens the synthetic PDF,
checks the named pointer and its tagged source span, and counts the
encoded file once per iteration. The document adapter has no text stage.

[`bench_type1c`](features/cff.blood) copies and opens a synthetic PDF and
extracts a tagged page through a Type1C range and two kinds of SID. It
checks all three codes, scalars and the decoded string span. Throughput
counts the encoded file once. The document operations stage stops before
font mapping.

[`bench_type1c_confirmed_winansi`](features/confirmed_winansi.blood) opens and
extracts a symbolic Type 1 page with explicit WinAnsi. It checks one confirmed
code, two conflicts, one hole and the original source span. Throughput counts
the encoded PDF once. The document operations stage stops before font mapping.

[`bench_type1_program`](features/type1_program.blood) opens a synthetic PDF and
extracts a tagged page through a clear-text font program. It checks the
original codes, Z and epsilon scalars and the decoded source span. Each
iteration counts the encoded PDF bytes once.

[`bench_type1_header`](features/type1_header.blood) opens a synthetic PDF with
a UTF-8 comment and a commented assignment in FontInfo. It checks the
original codes, Z and epsilon and the tagged string span. Throughput counts
the encoded file once. The document operations stage stops before mapping.

[`bench_truetype_macroman`](features/tt_roman.blood) checks the same four
scalars, hole and source span as the Type 1 case below. Each tagged
extraction opens the full file and resolves an indirect TrueType descriptor.
Throughput counts the encoded file once.

[`bench_type1_macroman`](features/macroman.blood) copies and opens a complete
in-memory PDF and extracts tagged text with an explicit Type 1 MacRoman name.
It checks the selected encoding, four scalars, one miss and the string span.
Throughput counts the encoded file once per iteration. The document harness
stops before Unicode mapping.

[`bench_type1_differences`](features/differences.blood) copies and opens an
in-memory PDF, binds a Type 1 encoding dictionary with two overrides and no
explicit base, and runs tagged page extraction. It checks raw `AB`, extracted
`BA` and the decoded source range. Throughput counts the encoded file once.

[`bench_type1_math_glyphs`](features/math_glyphs.blood) opens an in-memory
PDF and checks four explicit Type 1 overrides, tagged text `∗⟨ε⟩`, input codes
and the source span. Throughput counts the encoded file once.

[`bench_type1_tex_relations`](features/tex_relations.blood) opens a
[Type 1 program example](../docs/specification.md#tex-relations-and-marks)
and extracts tagged text. It checks the seven bytes, six scalars and the
unmapped bar stub with its source span. Throughput counts the whole PDF.
The document harness ends before text extraction.

[`bench_type1_tex_slots`](features/components.blood) opens the entire
[slot example](../docs/specification.md#tex-slot-pairs), checks all six
codes, scalars and the shared source span and counts the PDF bytes.

[`bench_type1_tex_symbols`](features/components.blood) opens the synthetic
[TeX example](../docs/specification.md#tex-and-unicode-glyph-names) and
checks all four codes, their scalars and the decoded string span during
tagged page extraction. Throughput counts the whole PDF.

[`bench_type1_components`](features/components.blood) opens an in-memory
PDF and checks four [delimiter pieces](../docs/specification.md#cmex-delimiter-components),
the original codes and the decoded string span through tagged extraction.
Throughput counts the encoded file once. The whole-document harness has
no page text stage.

[`bench_type1_cmex`](features/cmex.blood) opens an in-memory PDF and
checks the four [CMEX slots](../docs/specification.md#cmex-math-names),
tagged text `(∑⋃)` and the decoded string span. Throughput counts the
encoded file once.

[`bench_type1_math_slots`](features/math_slots.blood) opens the entire
[synthetic page](../docs/specification.md#tex-math-slots), extracts tagged
text and checks the arrow directions, extension, dotless j, raw codes and
source span. Throughput counts the encoded PDF once.

[`bench_type1_tex_glyphs`](features/tex_glyphs.blood) opens an in-memory PDF
and extracts tagged text through a Type 1 program with FontInfo metadata.
It checks two TeX names, two Unicode production names, an unknown name,
raw codes and the source span. Throughput counts the encoded file once.

[`bench_type1_adobe_glyphs`](features/adobe_glyphs.blood) copies and opens
the [six-code example](../docs/specification.md#adobe-glyph-names), binds
the font and checks tagged text, raw codes, an unmapped slot and the source
span. Throughput counts the encoded file once.

[`bench_standard_type1`](features/standard_type1.blood) opens a synthetic Times-Roman
PDF and extracts tagged text with the [standard font option](../docs/page-text.md#standard-latin-type-1-fonts).
It checks the two quotes, fi, an undefined slot and the original codes. Bytes
per iteration count the entire file.

[`bench_omitted_descriptor_type`](features/descriptor.blood) opens a synthetic PDF
and extracts tagged text through an indirect descriptor with the
[missing Type option](../docs/page-text.md#missing-descriptor-type). It checks
the two explicit assignments, original bytes and unresolved base. Throughput
counts each encoded file byte once.

[`bench_wide_simple_codespace`](features/wide_simple_codespace.blood) opens an in-memory
PDF and extracts tagged text with the [simple-font opt-in](../docs/page-fonts.md#wide-simple-font-codespace).
It checks the repair flag, four scalars from three codes and a fourth unmapped
code. Throughput counts each encoded file byte once.

[`bench_unused_wide_space`](features/unused_wide_space.blood) opens a complete
in-memory PDF and extracts tagged text with gap recovery enabled. It checks
the three mapped bytes and the excluded `F0` and `FF`. Throughput counts each
encoded file byte once.

[`bench_padded_simple_sources`](features/padded_simple_sources.blood) opens
two in-memory PDFs and extracts tagged text. It checks a final padded
space after a ligature and both endpoints of a padded sequential range.
Throughput counts the sum of the two file sizes. The document operations
benchmark has no page text stage.

[`bench_page_metadata`](features/page_text.blood) times the same open-through-text
path with two WinAnsi fonts. One has an indirect encoding dictionary with
an explicit type. It checks the two records and the scalars for `A€`, counting
each file byte once.

[`bench_counted_flate_eol`](features/flate_eol.blood) copies and opens a
two-page file, reads the first page with `.CountedLfOrCrLf` and checks the
tagged greeting, the 53-byte encoded extent and the cursor after `endstream`.
Throughput counts the entire encoded file once. The whole-document adapter
keeps strict mode.

[`bench_flate_lf_before_eol`](features/flate_lf.blood) opens the two-page
file and extracts the tagged greeting with one LF inside the 53-byte extent
and CRLF outside. It checks the complete source range and next offset.
Throughput counts the entire file once. The strict document adapter is unchanged.

[`bench_counted_tounicode_eol`](features/tounicode_eol.blood) copies and opens
a file with a counted CR in the selected ToUnicode map. It checks the original
code, source range and both scalars of `fi`. Throughput counts the encoded file
once. The whole-document operations stage stops before font selection.

[`bench_file_reader`](features/reader.blood) counts all encoded file bytes once.
It copies an in-memory two-page PDF, opens the classic index, checks both page IDs
in document order and decodes the second page. The array contains a Flate greeting
with indirect length and a plain newline. Each iteration checks the 45 output bytes
and source offsets. The whole-document pages and operations stages use the same
[reader](../docs/file-reader.md). Their geometry and operator restrictions stay in the adapter.

The [byte benchmarks](features/byte_class.blood) time each predicate separately over bytes 0 through 255 in order. One iteration checks 256 inputs. `black_box` keeps the inputs opaque to the compiler. The timed work includes the loop and a check of the hit count.

`bench_byte_classes_hello` calls all three predicates on each of the 44 decoded bytes of the sample page. It counts 10 whitespace bytes, 3 delimiters and 31 regular bytes. The space inside `(Hello, Blood!)` counts too. Throughput counts each input byte once. This measures raw classification without tokenization or string handling.

[`bench_boundaries`](features/boundaries.blood) scans `BT/F1 18 Tf% choose a font\r\nET` through EOF. Throughput counts all 30 decoded bytes once, including the comment and CRLF. The timed loop checks the final cursor and a checksum of all six ranges and their kinds. Run it alone with `blood --frozen bench -k bench_boundaries`. It measures outer scanning without literal or operator handling.

[`bench_literal`](features/literal.blood) decodes one 23-byte literal with nested parentheses, an escaped close, three-digit and short octal escapes, a continuation and an unescaped CRLF. Throughput counts source bytes including both outer delimiters. Each iteration reuses a 12-byte output buffer and checks the exclusive end, count and every decoded byte. It excludes scanning and operator processing.

[`bench_content_tokens`](features/content.blood) scans all 20 bytes of `+2 -3 m .5 -1.25 l S` through EOF.
Each iteration checks the seven kinds and exact numbers, the span checksum and final cursor.
This isolates dispatch with whitespace, regular words and numeric conversion. No byte object reader runs.

[`bench_pipeline_groups`](features/pipeline.blood) groups the 25 decoded bytes of
`BT 12 -.5 Td%up\r3 4 Td ET` with an actual CR. It measures tokenization, owned operand
collection and EOF. The timed loop checks four word ends, a range checksum and the final cursor.
No stream decoder or operator validator runs.

[`bench_marked`](features/marked.blood) reads all 42 decoded bytes of `marked-actual-text` through
EOF with reusable scratch and node storage. It includes owned output allocation and checks the tag,
replacement bytes, ranges, depth and final cursor. There is no file, font or layout work.

[`bench_marked_graphics`](features/marked.blood) reads all 106 decoded bytes of `marked-graphics`
through EOF. It checks 15 events, nested replacement text and the final state, and accumulates
their end offsets. The benchmark includes grouping, path and device colour checks and owned output.

[`bench_pipeline_flate`](features/pipeline.blood) takes a framed Flate stream through bounded
decoding, tokenization, owned operands, operator validation and EOF. Throughput counts the 44
decoded bytes. The timed loop checks the end of the frame, instruction count, show range and
raw greeting bytes. It excludes file and page lookup.

[`bench_pipeline_extended`](features/extended_pipeline.blood) reads the 96 decoded bytes of
`pipeline-extended` through the Extended profile. Each iteration checks all 11 operators, a checksum
of word and operand ranges and the middle `TJ` adjustment. It includes grouping, byte ownership,
validation and EOF. Framing, decompression and page lookup are excluded. The separate
[document harness](documents/README.md#inputs-and-output-contracts) retains its text-only vocabulary.

[`bench_pipeline_extgstate`](features/extgstate.blood) counts all 31 decoded bytes of
`named-graphics-state` once. Each iteration checks seven instructions, the decoded name,
the `gs` and `Tj` operators and a checksum of the name, word and final offsets. This covers
grouping, validation and font restoration through EOF. It excludes resource lookup.

[`bench_dash_pattern` and `bench_dash_page`](features/dash.blood) exercise the Extended profile.
The first counts all 26 decoded bytes of `line-dashes`, checking the fractional length, phase,
solid reset and operator order. The second counts a complete synthetic PDF once per iteration.
It copies and opens the file, joins two content streams split inside an array, and checks both
dash instructions and the following text show. Fixture construction is outside the timer.

[`bench_colour_spaces`](features/colour_spaces.blood) counts all 72 decoded bytes of
`colour-spaces` once. Each iteration runs the Extended pipeline through EOF, checks the
decoded RGB name, the 11 operators and a checksum over every operand and word span.
This includes selecting two spaces, saving and restoring graphics state, checking
three colour settings and showing text. File lookup, resource resolution and rendering are excluded.

The [number benchmark](features/number.blood) reads `+17`, `-98`, `34.5`, `+123.6`, `4.`, `-.002` and `0.0` as seven independent words. One iteration counts 26 token bytes and includes checking each object's kind and exact value. Token boundaries are supplied. There is no scanning, operator dispatch or whole-document parse.

The [hexadecimal string benchmark](features/hex_strings.blood) decodes `<00fF 41\n4>` with an actual LF.
Each iteration counts the 11 encoded bytes once, including brackets and whitespace. It checks the end offset, decoded length and four bytes
`00 ff 41 40` in a preallocated buffer. Run it alone with `blood --frozen bench -k bench_hex_strings`.

The [stream benchmarks](features/streams.blood) call the bounded PDF reader on the greeting with a resolved length of 44 (unfiltered) or 52 (FlateDecode).
Throughput counts 44 decoded bytes in both cases. Each iteration checks the framing, range, cursor and every output byte, including allocation and decoding.
Fixture setup and dictionary resolution are outside the timed work. Run both with `blood --frozen bench -k bench_stream`.

[`bench_filter_chain`](features/filter_chains.blood) plans ASCII85Decode followed by FlateDecode
from parsed dictionary values. Each iteration decodes 21 encoded bytes through a 15-byte zlib member
and checks all seven output bytes. Throughput counts the 21 input bytes once. The measurement includes
allocations and excludes dictionary parsing, lookup and stream framing.

[`bench_filter_png_up`](features/png.blood) plans and decodes one Flate stream with 256
seven-byte cross-reference rows. Each iteration allocates the result, reverses PNG Up and checks
all 1,792 reconstructed bytes. Throughput counts those bytes once. Dictionary parsing, lookup,
fixture compression and xref interpretation are outside the loop.

The [TJ benchmark](features/tj.blood) reads the 20 bytes of `[(A) -120 <42> -.25]` into preallocated element and byte buffers. It includes outer scanning, both exact adjustments, copying two prevalidated one-byte strings and checking the output. It excludes string decoding and operator processing. Run `blood --frozen bench -k bench_tj_array`.

The [ASCII85 benchmark](features/ascii85.blood) decodes 30 encoded bytes into 22 preallocated bytes.
Throughput counts encoded bytes including whitespace and `~>`. Each iteration checks success and both counts,
and consumes the last byte. This includes `z`, four full numeric groups and a partial tail.

The [object benchmark](features/objects.blood) reads a 57-byte dictionary with a decimal,
an array, an integer, a comment inside a reference, a nested dictionary, a boolean and a name.
Each iteration checks the end, output counts, reference, subtree boundary and boolean in preallocated
storage. Throughput counts each input byte once. Run `blood --frozen bench -k bench_objects`.
It uses unescaped names and excludes object resolution.

[`bench_xref_gap`](features/xref_gap.blood) reads the 70-byte suffix from `xref` through the final LF of a one-row example with a blank line before `trailer`. It checks the row, dictionary and footer positions and supplies the dictionary extent.

[`bench_xref`](features/xref.blood) reads a synthetic three-subsection suffix with reordered numbers, a live address and two free links. Each iteration counts the 118 bytes from `xref` through the final LF, including the supplied trailer span. It checks footer discovery, table parsing, the dictionary handoff, row data and source positions. The benchmark supplies the dictionary end and hybrid flag. It excludes dictionary parsing, revision merging and dereferencing.

The [zlib benchmark](features/flate.blood) inflates 52 encoded bytes to 44 decoded bytes. Throughput counts **decoded** bytes. Fixture construction happens outside the loop. The [pypdf baseline](reference.py) measures parsing and converting instructions to the test representation. Full-file runs include opening the in-memory PDF, resolving its page and reading its content. They exclude disk I/O. These are different operations. No direct speed comparison between them is valid.

The [comparison script](compare.py) needs Python 3.12 or later. It exports the base using `git archive`, leaves the checkout alone, uses one Blood worker and samples each native benchmark 30 times. The report in `.benchmarks/comparison.json` includes sample times and revision information. See [native comparisons](#native-comparisons) for the repeat and reporting policy.

Separate jobs [check release Wasm performance](#release-wasm-regression-check) and report native changes. The required **Blood tests** check waits for both. These synthetic workloads measure individual stages. They do not measure whole-document parsing, rendering or file I/O.

The [plain token benchmark](features/plain.blood) scans the same 44-byte greeting into a preallocated output buffer.
Each iteration starts between tokens, checks success and consumes the mark for the opening parenthesis.
The [browser race](../playground/README.md#live-race) measures two workers contending for CPU on one device.
Use the native comparison above for changes between commits.

The [name benchmark](features/name.blood) reads the three adjacent names in `/F2+0/F#31/#2F#20#ff`.
Each iteration counts 20 encoded bytes including the slashes, reuses a four-byte destination and checks
all three end offsets and all nine decoded bytes. Run it alone with `blood --frozen bench -k bench_names`.

[`bench_instructions`](features/instructions.blood) assembles ten typed greeting tokens and checks EOF,
the five operators and a checksum of keyword and operand offsets. Throughput counts only the ten
keyword bytes read by the assembler. Tokenization and operand validation happen outside this workload.

[`bench_graphics`](features/graphics.blood) feeds the 20 typed tokens of `saved-matrices` through
`q cm BT Tm TL ET Q` and checks EOF, operator order and a weighted checksum of the offsets.
Throughput counts 12 keyword bytes per iteration. No tokenization or matrix arithmetic is timed.

[`bench_paths`](features/paths.blood) assembles seven typed tokens from `0 -.5 40 20 re W* n`.
It checks the three operators, path states, offsets and EOF. Throughput counts the five operator
bytes. `bench_pipeline_paths` checks the same geometry inside a saved state with text and counts
all 44 decoded bytes, including tokenization and owned operands.
`bench_pipeline_empty_paths` counts all 25 bytes of `/F1 9 Tf n n BT (A) Tj ET`.
It checks both redundant discards and the following string and source range.
[`bench_pipeline_empty_stroke`](features/empty_stroke.blood) counts the 25 bytes
of `/F1 9 Tf S S BT (A) Tj ET` and checks both strokes and the following string.
`bench_page_empty_stroke` counts the full in-memory PDF once, opens it and
checks tagged extraction of page one, including Unicode and the source span.

[`bench_path_recovery`](features/path_recovery.blood) consumes 46 decoded bytes
through the instruction cursor. It checks ten operators, the fill colour space
and EOF after empty fills, style changes and a leading clip.
`bench_page_path_recovery` copies and opens a complete in-memory PDF and
checks tagged text `AB` and the page and Form string offsets. Throughput
counts the full PDF once.

[`bench_device_colour`](features/device_colour.blood) assembles `0 .25 1 rg 1 0 .5 .75 K .5 g`
from typed ranges. Each iteration checks numeric ranges, operator order, a weighted offset
checksum and EOF. Throughput counts the 18 component and keyword bytes, excluding spaces.
The whole-document operations recorder supports only text instructions.

[`bench_tounicode`](features/tounicode.blood) parses a 180-byte synthetic decoded CMap and checks
three hits and a miss per iteration. It includes allocation, sorting and disposal. The sequential
entry covers 256 codes. Throughput counts the stream once, excluding query bytes. There is no
font selection, filter decoding or whole-document traversal.

[`bench_tounicode_bmp`](features/cmap_compat.blood) reads all 5,529 decoded bytes of
a BMP identity table, then checks a mapped span and a surrogate miss.
`bench_tounicode_legacy_page` counts the complete in-memory Identity-H file once,
including copying, opening and tagged extraction with a leading inline-def header.
Fixture generation is outside both timers.

[`bench_cmap_capacity`](features/cmap_capacity.blood) checks a 328-byte resource
with a 256-entry wrapper capacity and one mapping. It checks π and [242, 255).
`bench_cmap_capacity_page` opens a complete synthetic PDF containing that resource,
extracts π and checks the source span of the shown string. Both enable only
the wrapper capacity option and count all input bytes.

[`bench_font_path_cmap`](features/font_path_cmap.blood) reads a 345-byte decoded
ToUnicode stream with a font path as its resource name and checks the Ω mapping
and its byte span. `bench_font_path_page` copies and opens an Identity-H PDF,
extracts tagged text and checks Ω and its page source. Each iteration counts the
decoded stream or entire PDF once. Both build their inputs before timing.

[`bench_legacy_cmap_wrapper`](features/legacy_cmap_wrapper.blood) counts a 358-byte
decoded stream with a space in the resource name. It checks the cursor, Ω and
[272, 285). `bench_legacy_wrapper_page` counts the complete synthetic Identity-H PDF
and checks tagged text and the source of the shown string after copying and
opening it. Both construct the input before timing and enable only the legacy
wrapper option.

[`bench_empty_cmap_blocks`](features/empty_cmap.blood) enables empty mapping blocks and checks
one lookup, its span and full consumption of the 160-byte decoded stream. `bench_empty_cmap_page`
builds a synthetic Identity-H PDF before timing, then copies and opens it on each iteration,
resolves the font and checks tagged extraction, the scalar and its source span. Throughput counts
the decoded stream or the complete in-memory PDF once per iteration, respectively.

[`bench_resolver`](features/resolver.blood) resolves a numeric object by its sparse index entry,
checks identity, value and both spans and adds the exclusive end to the checksum.
Count the 28 bytes from the first header digit through `endobj`, including the comment.
File setup, index construction, xref parsing and traversal are outside the loop.

[`bench_page_tree`](features/page_tree.blood) walks a five-node typed graph with
three leaves. Each iteration includes the example callback, vector construction,
inheritance, identity and count checks, descriptor allocation and a result checksum.
The input has no byte cursor. Report time per tree or trees per second, with no
byte throughput. It excludes dictionary parsing, file lookup and stream decoding.

[`bench_page_objects`](features/page_objects.blood) starts at a catalog with seven
pre-parsed objects. Each iteration includes eight synthetic index lookups with node
and decoded byte copies, validation, inheritance, two pages, an indirect array,
one reused stream and a checksum. Report time per tree or trees per second.
Setup, object parsing, file access, decoding and whole-document work are excluded.

[`bench_xref_streams`](features/xref_streams.blood) reads two sparse ranges with
128 entries each, alternating file offsets and compressed locations. Each iteration
validates the parsed dictionary, decodes 1,792 bytes into reused row storage and
checks the counts and two destinations. Throughput counts decoded payload bytes.
Dictionary parsing, decompression, revision merging and object lookup are excluded.

[`bench_compact_object_zero`](features/compact_object_zero.blood) times the
[opt-in reader](../docs/xref-streams.md#compact-object-zero) on 18 decoded bytes
with a pre-parsed dictionary and reused output. Each iteration checks the
original generation, file offset and compressed location.

[`bench_compact_reader`](features/compact_object_zero.blood) opens a
[388-byte synthetic PDF](../fixtures/synthetic/reader.blood) with the option
enabled, checks free object zero and page 3, then decodes `q Q`. Each iteration
counts the file once and includes the input copy. The native document harness
retains its strict contract. The pypdf reference also reads the 590-byte
[compact greeting](../fixtures/synthetic/hello-compact.pdf).

[`bench_linked_compact_reader`](features/linked_compact.blood) opens a
1,123-byte version of the same file with 122 reusable rows in descending
order. The timed work includes copying the input, checking the chain,
opening page 3 and decoding `q Q`. Throughput counts the whole file once.

[`bench_paragraph_geometry` and `bench_paragraph_spacing`](features/paragraph_geometry.blood)
count decoded source bytes per page extracted from an open reader.
The first checks a late label above a title. The second covers the
zero-width combining mark and near-threshold adjustments in a single array.

[`bench_research_glyphs`](features/research_glyphs.blood) opens four
synthetic files and extracts their first pages. Count the sum of the file
sizes per iteration. Check MathTime names, a reencoded brace, a partial
ToUnicode map over a Calibri ligature and a Type 3 rectangle with two labels.

[`bench_empty_flate_form`](features/empty_flate_form.blood) opens a file
and extracts page one with two calls to an empty Form directly before
`endstream`. Each iteration counts the full file once, checks both
source spans and verifies the page codes and scalars.

[`bench_linked_zero_reader`](features/linked_compact.blood) opens a dense
128-row initial index with four-byte offsets, a generation-zero head,
a link from 0 to 127 and 121 isolated free rows. The numerator counts
the full in-memory file once per open.

[`bench_compact_offsets_2` and `bench_compact_offsets_3`](features/compact_offsets.blood)
repeat that open, page traversal and decode with two- and three-byte offsets.
Setup rewrites only the final cross-reference stream before timing. Throughput
counts the resulting 376-byte or 382-byte file once per iteration.

[`bench_member_space`](features/member_space.blood) reads the 48 decoded
greeting bytes and selects the dictionary after a leading space. The
dictionary describing the stream and output buffers are prepared before
timing. The whole-document `hello-packed-space` workload covers a catalog
whose offset includes a leading LF.

[`bench_object_streams`](features/object_streams.blood) prepares a two-field
array of an integer and a reference for each of 128 compressed objects.
Each iteration checks the dictionary, header, all member spans and 128
type 2 lookups on prepared decoded input using one table. Count the 2,294 decoded bytes once.
Table and duplicate-set allocation and disposal are timed. Node storage,
dictionary parsing, xref rows and decoded input are prepared outside the loop.
The [`hello-packed` whole-document workload](documents/README.md) resolves
the catalog, page tree and page in one Flate object stream.

[`bench_text_runs`](features/runs.blood) assembles the six typed instructions in
[`simple-runs`](../docs/text-runs.md#example) with two supplied font bindings. Each iteration
checks the pool, object and run counts, adjustment, empty string and font switch.
Throughput counts four decoded string bytes. Tokenization and Unicode mapping are excluded.
The document harness stops at source operations and has no equivalent run stage.

[`bench_winansi`](features/winansi.blood) queries one bound Type 1 font for all 256
single-byte codes in order. Timing includes FontMap dispatch, scalar vectors, undefined-code
checks and a checksum of the 224 destinations. Throughput counts 256 input bytes.
Font binding, string decoding and run assembly are outside the loop.

The [page font benchmarks](features/page_fonts.blood) start with the same resident index and
inherited resource descriptor. `bench_page_font` loads the owner, category, font and 78-byte
Flate stream into a fresh provider and checks `21` → `fi`. Throughput counts 105 decoded CMap
bytes. `bench_page_font_pipeline` includes that binding plus page content loading, tokenization,
instruction validation and one-code extraction. It counts the 25 decoded content bytes.
Neither measures document opening or page traversal. The native document harness's operations
contract ends before Unicode mapping.

[`bench_identity_h_runs`](features/identity_h.blood) assembles the seven typed instructions in
[identity-h-runs](../docs/text-runs.md#identity-h-example) with one supplied Type 0 binding.
Each iteration checks the ten decoded string bytes, first and last code spans, shared source range,
adjustment, empty string and run counts. Throughput counts the ten bytes. Pipeline decoding, dictionary
resolution and Unicode mapping are outside the timer. The document harness stops before assembly.

The [extraction benchmark](features/extraction.blood) maps a two-byte code to two scalars and a one-byte
code to a supplementary scalar in another font. Throughput counts three decoded code bytes. Timing includes
the numeric adjustment record, provider calls, output allocation and result checks. The input is presegmented.
Run it with `blood --frozen bench -k bench_extraction`. This measures the presegmented
extraction step. The [document profile](../docs/specification.md#whole-document-text-compatibility)
also resolves page resources and interprets content streams.

The [Indexed image case](features/saved_index.blood) resolves three indirect
array elements and a stream or hexadecimal palette on an open reader. One variant
uses a singleton device array and an undefined file reference. Each checks the two
surrounding characters and counts decoded content bytes. Run
`blood --frozen bench -k bench_inline_indexed`. The companion `bench_inline_named_device`
resolves a named RGB device and validates three default Decode pairs.
`bench_inline_direct_device_array` measures the same RGB sample and endpoints
with the family supplied directly as `[/DeviceRGB]`.

[Ordered document extraction](features/saved_index.blood) checks text and
source order around a Group 4 mask spelled `/CCF`, `/CC#46` or `[/CCF]`. The defaults case also
includes RGB samples, an ASCIIHex mask and null parameters. All variants
count the decoded content bytes on an open reader. Run
`blood --frozen bench -k bench_ordered_document`.

[Object collection lookups](features/saved_index.blood) check the selected
member and owner end with direct lengths (three hops), one shared indirect
length (five hops) or two optional fields sharing a defined or undefined null (five hops). Count the entire file once, excluding index construction
from the timed loop. Run `blood --frozen bench -k bench_object_collection`.

[`bench_indexed_stream`](features/loader.blood) loads an eight-node dictionary and
its indirect length, checks the decoded strings, encoded range and object end,
and consumes a source offset. Allocation and disposal are included. Count 89
bytes per iteration across both objects, excluding the 18 skipped payload bytes,
inter-object LF and trailing percent. Index construction and filtering are outside
the timed loop. Run `blood --frozen bench -k bench_indexed_stream`.

[`bench_hybrid`](features/hybrid.blood) loads the 964-byte hybrid greeting,
checks the nine-entry index, trailer end and hidden member location, and
counts the entire file once. Fixture construction is outside the timed loop.
[`bench_hybrid_null_info`](features/hybrid.blood) checks the corresponding
974-byte greeting with an explicit null in the supplemental stream. It
requires the same member in slot zero and trailer end 953.

[`bench_linearized`](features/linearized.blood) loads both classic tables and
checks the two bodies of a 538-byte Annex F exercise. Each iteration counts
the entire file once and checks the catalog, low object address and trailer end.
[`bench_linearized_row_start`](features/linearized.blood) changes the last digit
of `/T` from 8 to 9 and enables the exact first-row option.
[`bench_linearized_main_nulls`](features/linearized.blood) counts the
558-byte table pair with null Info and Root entries in the main trailer.
[`bench_linearized_streams`](features/linearized.blood) loads a 403-byte
pair of unfiltered streams. It checks both self entries, all seven rows by
count and the front dictionary end. Inputs are prepared outside the loop.

[`bench_document`](features/document.blood) loads two complete classic sections from memory,
including both dictionaries, header checks, replacement, deletion and index construction.
One iteration counts the file length once and checks the current rows, revision count and trailer end.
It excludes disk I/O, body parsing, page traversal and decoding.

[`bench_document_stream`](features/document_stream.blood) counts the entire PDF 1.5
file once per load, including the 20-byte Flate payload. Timed work covers dictionary
parsing, decoding, all three index rows, header checks, allocation and disposal.
It checks the root address, self-entry and dictionary end. The source is built before timing.

[Named XObjects](features/xobjects.blood) uses the [three-page PDF](../docs/xobjects.md#examples).
A test compares the in-memory input byte for byte with the fixture. Both workloads
check terminal identities, payload ranges and image or form metadata.

- `bench_xobjects` resolves Tile twice on existing page descriptors and an existing
  index. Count 480 bytes across the six indexed wrappers, excluding line feeds
  between objects and five payload bytes skipped by framing.
- `bench_xobject_document` counts all 998 bytes once. It copies the file into
  the page source, builds the classic index, walks the catalog and resolves
  Tile on all three pages. The name is supplied directly. This measures
  opening through resource lookup without operator dispatch or rendering.

## Whole-file Wasm classification

Build the full offline playground with `make playground`. Use the
[browser test environment](../playground/README.md#test-the-page) to run
`.venv/bin/python playground/benchmark_classify.py`. To compare revisions,
save each generated HTML file and pass both paths to the same script.
Use trusted builds with the same compiler, worker interface and JS reference.
Repeat in reverse order on a quiet device.

The [driver](../playground/benchmark_classify.py) calls the embedded `classify`
export on 1 MiB + 13 bytes of cycling byte values, repeated ASCII syntax and
seeded binary data. Each call produces one mark per byte. After a correctness
check and 16 warmup calls per workload, it measures 21 batches of eight calls.
The median and nearest-rank p95 are per-call times from the batch averages.
Decimal MB/s counts input once. Timing includes calls and accumulating return
counts. Allocation, setup and checks against the JS classifier are outside it.
This isolates one worker without a competing race lane or page processing.

`make test-playground` runs the same checks without benchmark batches or a
speed threshold. It covers short output, input preservation, output guards,
short inputs and all 16 tail lengths above a 64 KiB block. Correct output
alone cannot detect lost vectorization. With Blood 0.0.28, inspect the
release `classify` loop for vector loads, comparisons and stores alongside
the timings. For example, with LLVM's Wasm disassembler on macOS, run

```sh
python3 -c 'from pathlib import Path; from playground.build import build_wasm; Path("build/playground.wasm").write_bytes(build_wasm())'
/usr/bin/objdump -d build/playground.wasm | sed -n '/<classify>:/,/^$/p'
```

[Opening repeated siblings](features/open_profile.blood) counts all 554
bytes of a two-revision classic PDF per iteration. It opens the file,
checks both occurrences of the same page and reads the replacement stream
from the second position, including its original byte offset.

[`bench_document_font_marks`](features/font_marks.blood) counts three complete
synthetic PDFs. Each iteration opens the files and checks document extraction
through CIDFontType0C, named Type1C overrides and a Type 3 envelope mask.

[`bench_form_resources`](features/form_resources.blood) counts the complete
PDF for 256 sibling calls through one Form resource dictionary. The
allocation test compares one call with 64 through the same dictionary.
[`bench_short_cmap_trailer`](features/producer_cmap.blood) counts all
decoded CMap bytes and checks the mapping after trailer validation.

## Adding workloads

Add `bench_*` functions with a `mut b: std.perf.Bencher` parameter and a `u64` return value. Keep I/O and fixture setup outside `while b.step()`. Feed the result into the checksum and fail on unexpected errors. Record which bytes the throughput measures.

Use the [document adapter contract](documents/README.md#visceral-integration) for whole-file work. Keep the microbenchmarks for detecting local cost changes. Declare each workload as a public `bench_*` function under `benchmarks/features`. The comparison script checks the declarations against the compiler output.

The full-page workloads [TrueType overrides](features/tt_changes.blood),
[WASY signs](features/wasy_signs.blood) and [TS1 names](features/ts1_signs.blood)
open the file and extract tagged text on every iteration. They check the
MacRoman override table, an absent WASY code and exact Type 1 slots respectively,
including the original string spans.
