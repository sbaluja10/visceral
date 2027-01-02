# Unicode from a selected page

Open a supported PDF once with the [file reader](file-reader.md). Give
[page_text.extract](../src/page_text.blood) that reader, a zero-based page index and
limits. It decodes the selected page once, in stream order, and reads its entire
[Extended instruction sequence](specification.md#content-pipeline). Both page readers validate paths,
dash patterns and colour instructions without painting. Named colour spaces receive
[operand checks](specification.md#colour-spaces) without resolving their definitions.
For [marked content](specification.md#marked-content)
and composite fonts, use [`extract_tagged`](#tagged-page-text) with the same arguments.

The [crawler example](../examples/crawler.py) uses the [whole-document profile](../src/document_text.blood).
To evaluate document formatting in the [corpus adapter](../tests/text_corpus/runner.py),
pass `tagged=True, document_profile=True` to `build`. This selects
`extract_document` and the whole-document reader and page limits.

Both calls accept `.{ allow_path_recovery: true }` for [empty fills, device colour
and line width changes during construction, and leading clips](specification.md#path-recovery).
The option follows each Form call. Each Form still has its own path and
graphics stack. The default rejects these placements at the offending word.

```blood
let reader = visceral.reader.open(move file, .{})?
let page = visceral.page_text.extract(reader, index, .{})?
match page.extraction {
    .Ok(out) => {
        for record in out.text.records {
            let span = record.piece.source
            let spelling = page.decoded.bytes[span.start..span.end]
            let range = record.scalars
            let unicode = out.text.scalars[range.start..range.end]
            // Check record.outcome before using unicode.
        }
    },
    .Err(reason) => { /* The decoded page and stream ranges remain available. */ },
}
```

## Repeated codes

Within one mapped batch the page reader can reuse a validated single
scalar for the same resolved font and complete one- or two-byte code.
A fixed 256-slot table uses the last byte as the slot. Each hit checks
the font, width and any leading byte, charges the scalar limit and keeps
a distinct source record. Recoveries, sequences and misses still consult
the provider. The public extraction API makes no stability assumption
about caller-supplied font maps. [Tests](../tests/specification/extraction_tests.blood)
exercise collisions, font changes, leading zeroes and budget exhaustion.

### Whole-document layout and resource reuse

For display, a leading `TJ` displacement can separate words when a
preceding show establishes the cursor. A graphics-only Form preserves the
caller’s last text baseline. Separate multi-character labels across Form
boundaries without forcing a break between individual glyph fragments.
Carry the pending boundary through sibling and nested invocations until
the next show with character codes. Count consecutive shows on a continuing
cursor as one label. If its first show has just one code, a second code
confirms the break belongs before the first. This also applies to rotated
or skewed text and to shows separated by an empty replacement. A new text
object or a positioning instruction ends the continuation. For example,
two Forms showing
`First` and `Second` produce `First` followed by LF and `Second`, even
with a graphics-only Form between them. If the first fragment also
crosses a baseline, both reasons produce one LF. Later line advances
still separate their own lines.
The [layout tests](../tests/specification/document_lines_tests.blood) check
word boundaries after reordering as well as order and spacing.

Resource lookups can reuse validated object stream tables during one
page extraction with a single reader and fixed limits. A hit still checks
the requested member and charges the lookup path. The caller can lend
a decoded table to a Form. Each invocation resolves names in its own
resource scope. Graphics state lookups cache whether a font survives
the operation, including negative answers.

## What the result means

Reading or decoding a page can fail with a [reader error](file-reader.md#local-limits-and-errors).
Once decoding succeeds, `Page.decoded` retains the page bytes and any successfully
decoded forms even if `Page.extraction` fails. A text error discards all partial text.
Content errors preserve byte offsets. Font, metadata, encoding, XObject and run
errors carry a zero-based instruction index in execution order, counting each
inline image once and entering each invoked form immediately after its `Do`. Extraction errors index pieces.

Ordinary extraction gives Unicode scalars in showing order. The [records](specification.md#unicode-extraction)
preserve the source string or adjustment span, object, run, outcome and scalar range.
A code span addresses `out.codes`. Several codes can share the same spelling.
Use `out.fonts[record.piece.font - 1]` for the resolved identity and mapping policy.
Font IDs are local to one selection. Missing maps, unmapped codes and codes outside
a map's codespace have distinct records and emit no scalars. Empty strings and
numeric adjustments also have records. No layout, spaces or line breaks are inferred.

## Flate recovery for document text

The document profile enables a narrow recovery for a truncated zlib
trailer in a page, Form or ToUnicode stream. The normal decoder must
report truncation for a single Flate stage with no predictor. The
declared stream must end immediately before `endstream`. The bounded
inflater must consume the complete DEFLATE body, including two empty
flushes and a final empty fixed block. The retained Adler-32 bytes must
match the recomputed prefix up to its first zero byte. If the first
byte is zero, no checksum bytes survive. This is a recovery heuristic
and cannot establish the integrity of the missing trailer.

An invoked Form can also have exactly a zlib header and the complete
empty fixed block `03 00`. The next bytes must be `endstream` or an
outside LF or CRLF followed by `endstream`.
Only after a truncation error, the document reader appends the unique
empty Adler-32 trailer `00 00 00 01` and verifies the entire member with a
zero output limit. This requires the document trailer and LF options.
A partial trailer, an incomplete block or an invalid header still fails.

Raw filter calls, default reader limits, font programs and chained
filters keep their existing validation. This policy accepts neither
partial DEFLATE output nor a checksum mismatch in a complete trailer.
See the [framing tests](../tests/specification/flate_eol_tests.blood).

## Document reading order

`extract_document` can restore rows on pages painted in reverse order
or by columns. It can also reunite headings, body text and annotations
painted in separate font and size passes. The [ordering check](../src/document_order.blood)
considers three to 2,048 independently positioned horizontal `Tj` or
`TJ` shows in one coordinate system. A shared quarter turn or a single
form occurrence can supply that system. Mixed frames, split shows in a
text object and replacement scopes disable individual show sorting.
Strong RTL characters and explicit line controls preclude both methods.

For split shows in page coordinates a [block pass](../src/document_blocks.blood)
can relocate a header or footer, a late caption or table, and reverse-painted
fields. It follows descending text in paint order, keeping inline fragments
together. It starts a new block at a substantial return, a vertical gap
over 2.25 text heights, a distant change of identity Form, or a wide
backwards step on one line. A reflected text matrix under one mirrored
page scale can supply upright page coordinates. Nested unknown frames
remain ineligible.

The pass requires at least six shows and sustained text (four rows) or
two groups of at least three fields. In vertical order it groups overlapping
blocks, bridging gaps up to four text heights between narrow paragraphs.
It looks for gutters of at least half a text height. Within a band, a
crossing span can prevent a column split. Unknown advances make these
extent estimates less reliable. A short two-line header can share its
first line with a detached label on the right. In a final band of two
one-row blocks separated by at least three text heights, the right
field can sit up to 0.55 of its text height above the left field and
still follow it. Other rows use a tolerance of 0.4. The existing 2,048-show
limit, script checks and indivisible replacement rule still apply.
The parser locates each group's replacement scopes by binary search
in source order and rebases them only if every scope fits intact.

A separate block check can move two split running heads to the start
of the page. It requires a single isolated top row with two measured
runs in reverse order. A short delayed label can also move beside an
aligned label above the largest title, or to its left when a single
identity Form occupies that position. A two-show caption can put a
smaller alphanumeric label above its longer description. Each move
preserves the code pool, record offsets and complete replacement scopes.
When only a local label or caption moves, its surrounding prose stays
in paint order.

The [article layout check](../src/document_sequence.blood) handles
blocks made of split shows in page coordinates. A high return between
two sustained columns can identify a smaller note below the left
column or a delayed inset above the right. The reader looks back up to
eight text heights for a show ending a sentence, keeping raised
citations attached. Without a safe cut the note stays in place.
A pair of upper paragraphs can share a row only if both start together,
have a common gap and end with sentence punctuation. No general
row-by-row scan across prose columns is performed.

A narrow right column painted before a large title can move behind the
article. A well-separated lead summary above smaller notes can stay
with the byline. Other evidence includes a footer followed by disjoint
vertical bands, a late identity Form above all text and a stack of three
or more reverse-painted captions with paired legends. A page beginning
with an identity Form can have a shared footer across Form boundaries.
Rotated chart labels remain opaque inside the illustration. An isolated
Form retains the ordinary local ordering rules.

The check tries at most eight column turns, six title returns and eight
vertical bands within the same 2,048-show limit. It combines moves by
original show index and coalesces contiguous spans before permuting
the records once. The original code pool, interior breaks, source
offsets and whole replacement spans survive. A replacement crossing
a cut or an empty replacement record range prevents the combined move.
Strong RTL text, bidi controls and explicit line breaks also prevent it.
These are display heuristics. A note between two complete sentences
can interrupt a search phrase spanning their boundary.

Display spacing uses a full line of separation across positive axial
scales, a measured gap returning from a script, and boundaries around
Form labels split over several shows. A tightly set script stays inline.
A single-code soft-hyphen replacement immediately after a visible
hyphen retains its replacement entry with an empty display span.

A single raised or lowered Latin letter or digit can precede a word
across a measured gap of 0.15 em when two following letters confirm
the return to prose. Independent positive axial scales can also supply
both endpoints of a gap. In the document view an otherwise blank
replacement ending in BEL or BS uses a space for that control. It
keeps the replacement's length and its source. Tagged extraction
retains the original substitution.

For horizontal identity CIDs, a declared `DW` can supply the advance
when the descendant supplies `BaseFont`, `CIDSystemInfo` and `FontDescriptor`.
With no `W`, the default applies to every CID. A nonempty validated `W`
overrides the default for the CIDs it lists. An empty or invalid table
disables both sources of metrics. An explicit
zero width remains unmeasurable. Missing metrics do not change decoding.

When a placed chart is painted twice, a single rectangular clip can
exclude the second copy. A horizontal run well outside the clip must
also repeat at least 16 earlier scalars exactly. To exclude a run on the
left, the reader needs known advances and checks the rightmost measured
edge. A backward `TJ` adjustment can put the final cursor to the left of
visible letters. The reader checks up to
eight ranges with a shared budget of eight comparisons per page scalar.
A replacement intersecting the range prevents suppression. The original
codes and source records survive with empty display spans. This does
not remove a title repeated in a visible citation. See the
[document cases](../tests/specification/document_lines_tests.blood).

For a narrow left column drawn after a wider one, a separate check can
move the entire column before the body. A clear gap below a large title
keeps the title and byline first unless the margin starts beside the
first two lines of the title. Both columns must descend for at least
five rows with sustained overlap, a measured gutter at least as wide as
the first marginal text height and a main span at least 1.5 times as wide
as the margin. There must be four returns to the main margin. The reader
checks at most eight upward returns in up to 2,048 horizontal shows.

This check can compare positive axis-aligned scales directly on the page,
including translated origins. It preserves split words, leaves an
intervening form with its surrounding content and never compares that
form’s coordinates with page coordinates. A nonempty `ActualText` scope
can travel intact with a column. An empty record span or a scope across
a cut cancels the move. As with other display choices, the code pool
and source offsets stay in content order. The output records and
replacement spans follow the new reading order.

An upward move of more than twice the larger text height can signal
a delayed pass even when fonts repeat. Check up to 32 such moves for
horizontal overlap with an earlier, lower line of measured width.
A jump across a gutter can instead start a separate column. If that
happens before a delayed table, keep the local grid rule. A lone
trailing show must also look like a smaller header above the first
line at the same margin. When two runs of at least four lines descend
along separate margins and the next starts level with the first show,
keep the columns intact. A wide footer or watermark can still give
misleading evidence.

Two aligned title lines can introduce each column. Matching captions
in a different font can use the heading height to judge vertical spacing.
One standalone number among at least five lines in every column can
belong to prose when each line has only one text show.

The reader checks [alignment in both directions](reading-order-research.md)
before splitting text into neighbouring blocks. It can reunite labels
and values when the entire value column was drawn after the labels.
Two columns need different text heights and at least three shared
baselines. Three to twelve columns need at least four shared baselines.
Every column must keep a consistent height and match the left or right
edge of its first cell within a quarter of that height. Adjacent cells
need half a text height of clear space. Row spacing must be between
1.75 and 4 times the height of the first label. Two prose columns with
similar spacing can still be ambiguous.

When this evidence is absent, the whole-table rule uses repeated tab
stops and numeric cells. A separate numeric grid within a page needs at
least three columns sharing three or more baselines. A group of late headings
must align with separate paragraphs in the same order. Where baselines
are slightly staggered, compare each with the start of its row to avoid
chaining small shifts. Distinct font and size passes need at least two
upward jumps. Small field labels can precede larger values with a
common inset or a repeated right edge relative to each label. Paired
headings and separate two-line blocks require a measured gutter.

When two to four matching headings introduce separate sections, finish
each section from left to right, reading its own table rows across.
Each section needs at least two aligned body rows. Extra stops need
support on multiple rows. A simple numeric column alone cannot establish
a parallel section. A sidebar without a matching heading needs a continuous
measured gap and independent baselines, or stronger evidence of a short
paragraph beside a grid. The search considers at most five candidate
margins and fewer than 256 shows per block. A spanning line can end a block.

Before the first text show, the reader retains up to 32 simple rectangles
painted immediately after construction in page coordinates, including
translations. It ignores compound paths, clips and unpainted rectangles.
A measured gap can separate a framed block from its neighbour. Read the
left block first, keeping each side's rows together. A prominent initial
between two neighbouring baselines can start the block. A large empty
figure can also introduce two or three caption lines just below its left
edge. Text in an invoked form disables these page-level cues.

These are display heuristics. A caption below a graphic may have the
same position as a note following the table next to it. Text geometry
alone cannot reliably settle such cases.

Tabs, spaces and line breaks count against the scalar limit. Each record
keeps its original code and source offsets. Numeric adjustments and their
word gaps travel with the show. See the [regressions](../tests/specification/document_lines_tests.blood)
and [randomized provenance check](../tests/fuzz/document_order_tests.blood).

The whole-document profile accepts up to 16 MiB of decoded page source,
1 MiB of code bytes and 1,048,576 run pieces. For drawing layers, `allow_crossing_layers`
lets consecutive innermost `/OC /Name BDC` marks cross text boundaries.
Bare `BMC` and inline properties do not qualify. Layer visibility is
ignored. The [drawing cases](../tests/specification/autocad_tests.blood)
exercise these limits and the strict defaults.

The whole-document profile permits a saved path-only clip under a mark
whose only inline property is a nonnegative integer `MCID`
(`allow_mcid_clip_save`). The leading save must balance later and the
[scope restrictions](../tests/specification/artifact_clip_tests.blood) still apply.

For a top-level `Artifact` without properties, `allow_hidden_clip` also
recognizes a saved path clip followed by a single text object in inherited
invisible mode. A leading restore can precede the new save. Both operations
still use the real graphics stack. Require one nonempty show, preserve its
text and reject additional shows or clipping text in this exception.

With `allow_hidden_metadata`, an outer inline mark with a single
nonnegative integer property (for example, OCR confidence) can close
inside a text object after an invisible show. The mark must start outside
text. Visible paint, clipping, nested sequences, replacements and
`ReversedChars` disqualify it. The reader still requires the final `ET`
and preserves the text, source spans and font checks. The standalone
marked reader retains its strict crossing rule.

Both the MCID and invisible metadata checks ignore direct null properties
(§7.3.9). They still count toward the property node limit. A second active
property, including an empty array or dictionary, disqualifies the mark.

## Inline image masks

Both page readers handle [unfiltered stencil masks](../src/inline_image.blood)
in page and form content (§§8.2, 8.9.2, 8.9.6–7). A mask is a visible graphics
object for marked content. It emits no code or scalar. The standalone tokenizer,
instruction profiles and marked reader still stop at `BI`.

Use `ImageMask true`, positive integer `Width` and `Height`, and optionally
`BitsPerComponent 1`, boolean `Interpolate` and `Decode [0 1]` or `[1 0]`.
Decode endpoints use exact integer or real values (§7.3.3), including
`[+0 +1]` and `[1.0 -0.0]`. Fractions, repeated endpoints and extra values fail.
Short keys `IM`, `W`, `H`, `BPC`, `I` and `D` are equivalent. Duplicate keys,
filters, colour spaces, other entries, malformed syntax, pending operands and
open paths or text objects preserve the original `InlineImage` error at `BI`.

Exactly one whitespace byte follows `ID`. Each row occupies ⌈width / 8⌉ bytes.
The reader checks the height against the remaining source before multiplying,
then requires whitespace and a delimited `EI` at the computed end. It never
searches the samples or allocates a pixel buffer. The page source limit also
bounds image bytes. An invalid tail discards the entire extraction.

An empty filter array declares zero stages (Table 5). The same unfiltered
framing applies to samples and masks, with absent, null or zero-length
parameter lists. An explicit null `Intent` is equivalent to omission.
Filter values follow the same §7.3.5 name rules as dictionary keys.
For example, `/AH#78` means `/AHx` and `/CC#46` means `/CCF`. A space or
comment immediately after the slash ends the name and fails at `BI`.

With `allow_hex_masks`, a mask may use `ASCIIHexDecode` or `AHx` as a
name or a single-filter array. Require exactly the decoded sample length
from the dimensions and the ASCIIHex `>` terminator before the separate
`EI`. Whitespace and a final odd nibble follow §7.4.2. No pixel buffer
is allocated.

With `allow_group4_masks`, a stencil may instead use `CCITTFaxDecode`
or `CCF` with only a negative `K` and explicit `Columns` equal to its width.
The filter name and parameter dictionary may each appear directly or
inside a one-element array. Nested and multi-element filter arrays fail.
An empty filter list cannot take Group 4 parameters.
A null `DecodeParms` acts as an omitted entry. A single null array item
or an empty parameter dictionary can stand for the ASCIIHex filter's
absent parameters. Group 4 still
requires both `K` and `Columns`. The parameter dictionary allows up to
16 entries and 256 decoded name bytes, including null entries. Duplicate
names and other non-null parameters fail.
The reader checks the T.6 end-of-facsimile-block marker at any bit alignment,
at least one bit per row, zero padding and a separate `EI`. An earlier ambiguous
terminator fails. This validates framing only. It neither decodes nor
certifies the pixel data. [Tests](../tests/fuzz/inline_image_tests.blood)
exercise all eight alignments and truncation.

The original, redistributable [inline-mask case](../tests/specification/content.json)
contains two 17-bit rows at [54,60), hex `61 20 45 49 20 62`. The spaced `EI`
inside the samples is data. The real `EI` ends at byte 63. The shows at [11,14)
and [67,70) yield `AB` with the same font. The [page tests](../tests/specification/inline_image_tests.blood)
also cover malformed lengths, forms and replacement text.

## Executing Do

ISO 32000-1:2008 §8.2 Figure 9 and §8.8 Table 87 allow `Do` with one name
outside a text object. The Extended pipeline validates this signature. The
standalone run assembler rejects `Do` because it has no resource provider.
The page reader resolves the decoded name against the active `/XObject`
dictionary and checks the terminal stream identity and framing.
After the first successful selection, each page or Form execution frame
can retain the decoded names of a reference-only dictionary. The reader
charges the full original lookup cost on every call and resolves the
selected target again. A null or non-reference sibling disables this
shortcut. A nested frame cannot change the caller's bindings. See the
[scope and alias checks](../tests/specification/page_bindings_tests.blood)
and [allocation check](../benchmarks/features/form_resources.blood).

- An image contributes no characters. The reader checks the subtype and
  positive dimensions. Pixel filters, colour spaces, samples and OCR are
  outside text extraction. Use the [metadata reader](xobjects.md) for its
  additional checks on pixel declarations.
- A form executes at the call site (§8.10). Its `/Resources` replaces the
  caller's dictionary in full. With that entry absent the legacy rule in
  §7.8.3 selects the page resources, including for nested forms. Graphics
  state starts with the caller's selected font and subtype, rendering mode
  and both colour spaces. The form has independent operand, text and save
  scopes. At a clean EOF the caller resumes unchanged. Matrices and bounding boxes are validated without
  computing layout, clipping or visibility.
- The first `page.contents` entries of `page.decoded.sources` describe the
  concatenated page streams. Every decoded form occurrence appends one source
  with a terminal object ID and encoded file range. Its decoded bytes have
  their own EOF. Records point into that same byte buffer. Offsets can
  decrease when execution returns from a form.
- A terminal stream ID already on the active path is a cycle. Separate
  invocations of a completed form execute again. Unknown subtypes, missing
  bindings, external streams, reference forms, unsupported filters on forms
  and unsupported nested instructions all fail explicitly.

The original redistributable [example](../fixtures/synthetic/invocations.blood)
reads `BT/F 9 Tf(A)Tj ET /I Do /#58 Do /X Do BT(D)Tj ET` through byte 48.
Image I contributes no text. Form X shows B and invokes a Flate-compressed
form showing C. The resulting code bytes are `41 42 43 42 43 44`. Each
three-byte source string starts at 9, 58, 74, 92, 108 or 40 in show order.
The [reference check](../tests/differential/reference.py) uses pypdf to read
the operations and compressed bytes independently of Blood.

In the [mixed tagged example](../tests/specification/invocation_tests.blood), the page
selects RGB fill, CMYK stroke and a dash pattern. The outer form saves and restores both
channels around a switch to gray, resets the dash pattern and strokes a path. A nested
form uses the inherited spaces with `scn` and `SCN`. The four string spellings start at
decoded bytes 10, 183, 256 and 81. Inline `ActualText` at [245,248) replaces X with C,
so the original codes read `ABXD` and the text reads `ABCD`.

Both page APIs execute forms. In tagged mode a caller's open marks also
cover the pieces produced by a form. Each form must balance its own marks.
The reader tracks membership in execution order and preserves the
original decoded offsets for source links. In the [mixed example](../tests/specification/invocation_tests.blood),
`/F` selects Courier on the page and Identity-H in form X. Two calls to X
surround a caller replacement covering form Y and a reversed page string.
The result is `BA!PCDBA!E`. The replacement strings start at decoded bytes
169, 32 and 272, in that order.

## Selecting a mapping

Under ISO 32000-1:2008 §§7.8.3, 9.3–4 and 9.6, each distinct decoded `Tf` name
resolves in the current resource scope. Only referenced fonts are loaded.
Aliases share a font ID. Repeated names in the same scope reuse their binding.
Graphics saves and restores preserve the selected font and its code width.
Under §8.4.5 Table 58, `gs` changes only the parameters in its dictionary.
With a selected font, both page APIs resolve the decoded name in the current
page or form's `/ExtGState`. A dictionary with no top-level `/Font` and an
absent or correct `/Type /ExtGState` preserves the selection, code width and
Type 3 rendering behavior. The extractor does not apply other graphics effects.
A `/Font` key (even malformed or null), missing or invalid state, or exhausted
lookup budget clears the selection. The next show then fails with `MissingFont`
unless `Tf` or `Q` restores a known font. A state never establishes a font.
The [standalone assembler](specification.md#named-graphics-state) has no resources.

The ordinary `extract` entry point rejects composite fonts and marked boundaries.

1. A simple font's embedded ToUnicode map takes precedence under §§9.10.2–3.
   By default this includes codes with no mapping. Invalid declared maps fail the selection's
   text step. The optional [wide codespace repair](page-fonts.md#wide-simple-font-codespace)
   accepts a full two-byte declaration with one-byte sources or either supported
   zero-padding pattern. It also accepts 00–EF followed by F000–FFFF on Type 1,
   MMType1 and TrueType fonts if every mapping stays within 00–EF.
   Wrapped maps can also extend that range with verified Latin characters
   or retain 00–FF from a split byte table. The separate [gap option](#tounicode-gaps)
   applies only to in-range misses in the ordinary and tagged page APIs.
2. Without a map or an encoding, the reader checks for an
   [embedded Type 1 program](#embedded-type-1-programs). Without a program or an applicable
   [Latin](#standard-latin-type-1-fonts) or [symbolic](#standard-symbolic-type-1-fonts)
   standard font option, the code yields `MissingMap`. The simple
   [WinAnsi path](winansi.md) requires a nonsymbolic Type 1 or TrueType font
   with explicit `WinAnsiEncoding`, as a name or a dictionary's `BaseEncoding`.
   Nonsymbolic [Type 1](#type-1-macroman) and [TrueType](#truetype-macroman) fonts also support MacRoman.
   A Type 1 dictionary with [Differences](#type-1-differences) uses the separate
   rules below. A dictionary's optional direct `Type` must be the name `Encoding`.
3. [Type 3 Differences](#type-3-differences) use the resolved subtype alone.
   Other encoding fallbacks require a direct subtype and a nonempty `BaseFont`.
   A descriptor must have direct type `FontDescriptor`, a matching `FontName`
   and direct integer `Flags` in the unsigned 32-bit range. A Latin base
   requires Nonsymbolic set and Symbolic clear (§9.8.2). Without a descriptor
   only exact Latin standard Type 1 names qualify (§9.6.2.2). Symbol and
   ZapfDingbats never qualify for a Latin base. By default a standard font name alone supplies no encoding.

The encoding and descriptor may be indirect. A direct null or a reference
resolving to a null object counts as absent (§7.3.9). When an explicit
encoding requires metadata, stale references, unresolved targets and cycles
remain errors. Unavailable optional program data leaves the map missing.

## ToUnicode gaps

Set `visceral.page_text.Limits.allow_tounicode_gaps` to `true` for either page
reader to try explicit encoding evidence after `Unmapped`. This interprets
§9.10.2's priority order per character code. Every declared match keeps its
entire sequence. The ordinary and tagged page APIs preserve `OutsideCodespace`.
The independent codespace option can establish a
[repaired one-byte range](page-fonts.md#wide-simple-font-codespace).

With the same gap option enabled, `extract_document` also checks a one-byte
code outside the declared range against the font’s explicit Differences
array (§9.6.6.3). A simple font consumes one byte even when ToUnicode
covers only part of the font. An exact name bound to one scalar yields
a mapped record with `gap_source = .Some(.Differences)`. The CMap stays
unchanged. This document policy excludes Type 3 and composite fonts,
inherited encodings, deferred picture glyphs and direct program slots.
The [BookMaster pointer](#bookmaster-pointer) needs a program check to
confirm its explicit name even outside the range.
Unknown or suffixed names and multi-scalar assignments preserve the miss.
See the [source bytes and expected output](specification.md#simple-font-tounicode-gaps).

For a non-Type 3 simple font, the reader validates a secondary encoding once
per selected font using the same metadata and resolver limits. It accepts
explicit nonsymbolic WinAnsi, Type 1 or TrueType MacRoman and Type 1 or TrueType Differences.
An untouched slot needs an explicit supported base. An unknown override
shadows that base. The [exact glyph assignments](#type-1-differences)
include Adobe production names and independently documented TeX and CMEX
names. This local compatibility policy extends beyond the Latin and Symbol
name sets in §9.10.2. Suffixed names and [glyph sequences](#adobe-glyph-sequences) are ineligible on this path.

The reader can use [embedded program assignments](#embedded-type-1-programs)
only when the font has a direct `/Subtype /Type1` and its PDF `Encoding`
is absent or null. This opt-in policy draws on §§9.6.6.2 and 9.9. It accepts
explicit Type 1 array slots and custom Type1C encoding slots with exact
glyph names. No implicit StandardEncoding applies. A malformed encoding,
an unsupported base or a Differences dictionary blocks this program path,
including untouched slots. Invalid or unavailable evidence preserves
the original miss.

A separate [picture symbol](#latex-picture-symbols) check can confirm
a declared Differences name. Only an in-range miss at an eligible override
can trigger that program read. It retains the Differences source and
cannot inherit an untouched program slot.

After all mandatory font selections, the first eligible uncovered miss
reopens the same font dictionary under the original object limits. The
reader checks its terminal owner and source offset and charges the existing
shared font byte budget. It caches success or failure once per resolved
font. Hits and ActualText-covered bytes never trigger a read. Outside
codes can trigger a read only for an explicit BookMaster pointer or a
[reviewed private Type1C name](#private-type1c-names).
See the [two-program example](specification.md#embedded-program-gaps).

The font keeps `Mapping.ToUnicode`. A recovered code has outcome `Mapped`
and `record.gap_source` identifies `WinAnsi`, `MacRoman`, `Differences` or
`Type1Program` (including Type1C). Document extraction can also record
`TrueTypeProgram` for [embedded Identity fonts](#embedded-identity-fonts-in-document-text).
Other records keep `None`. The code and source spans, scalar limit,
ActualText coverage and reversal rules apply as usual.
See the [mixed-source example](specification.md#simple-font-tounicode-gaps).

## Standard Latin Type 1 fonts

Set `visceral.page_text.Limits.allow_standard_type1` to `true` to use the
built-in StandardEncoding for the twelve Latin faces of Courier, Helvetica and
Times (§§9.6.2.2, 9.6.6.2 and Annex D.2). Both page readers require a direct
`/Type1` subtype, an exact base name and an absent descriptor.
Direct null and indirect references ending in null count as absent.
A stale, missing or cyclic target cannot establish absence.
A subset prefix, alias, Symbol or ZapfDingbats cannot qualify. ToUnicode,
an explicit encoding and embedded program evidence retain priority.

The reader reports `Mapping.Standard`. Bytes 27, 60 and AE in hexadecimal
map to U+2019, U+2018 and U+FB01. An undefined slot such as 80 remains
`Unmapped` with its source range and fails whole-document coverage.

## Standard symbolic Type 1 fonts

Set `visceral.page_text.Limits.allow_standard_symbolic` to `true` to enable
the two symbolic faces of §9.6.2.2 separately from `allow_standard_type1`.
Both readers require a direct `/Type1` subtype and an exact decoded
`/BaseFont` name, either `/Symbol` or `/ZapfDingbats`. A subset or alias
does not qualify. As for Latin faces, `FontDescriptor` and `Encoding` must
be absent or null, including resolved nulls. Unresolved references cannot
establish absence. A declared ToUnicode map retains priority, including
its gaps and codespace failures. Explicit encodings, Differences and
embedded programs retain their existing rules.

ISO 32000-1 Table 111 and §§9.6.6.1–2 identify the built-in encoding.
The Unicode conversion is a local extension of §9.10.2's name lookup
to these exact standard faces. Each input byte retains its record and
source span. A missing slot produces `Unmapped`, contributes no scalar
and prevents whole-document completion. A mapped slot costs one scalar.

- `Mapping.Symbol` uses [D.5](../src/symbol.blood) and the Adobe Glyph
  List. Of 189 names, 160 map directly and 19 have documented
  [delimiter component values](specification.md#cmex-delimiter-components).
  Ten remaining private-use names stay unmapped at hex 60, BD–BE,
  D2–D4, E2–E4 and F4. For example `mu` maps to U+00B5 and `fraction`
  to U+2044.
- `Mapping.ZapfDingbats` uses all 188 [D.6 slots](../src/dingbats.blood)
  including space, with FontTools' ZapfDingbats name mapping. The separate
  [embedded program](#dingbats) path still requires each name to match
  its assigned position.

See the [two-font example](specification.md#standard-symbolic-type-1-fonts)
and the [check against the published tables](../tests/specification/symbolic.py).

## Indirect font names

ISO 32000-1 §§7.3.5, 7.3.10, 9.6.2, 9.6.4 and 9.8.1 permit name objects
to be indirect. For encoding fallback and embedded Type 1 programs, resolve
`BaseFont` and the descriptor’s `FontName` independently under the existing
font loader limits. Each lookup includes aliases and any object stream owner.
Compare the complete decoded names, including the subset tag. A mismatched
tag, missing name, null, empty name, stream or wrong object type fails
explicit encoding selection with `Metadata`. Stale references and cycles
retain the loader error. Failed optional program lookup leaves a missing map.
A selected ToUnicode map bypasses these lookups unless the optional
[gap policy](#tounicode-gaps) checks an explicit secondary encoding.

The whole-document profile enables `allow_subset_descriptor` for an
explicit, direct WinAnsi or MacRoman encoding. When an indirect descriptor
omits the six uppercase letters and plus sign of a subset prefix, require
an exact remaining face name, nonsymbolic flags and one nonempty, internal
TrueType or Type1C stream of the expected kind. This exception does not
apply to a different prefix or to gap recovery. The default remains off.

In the [original synthetic example](../fixtures/synthetic/font_names.blood)
both entries point to object 6, `/Helvet#69ca`. With explicit WinAnsi and
flags 32, `BT /F 9 Tf <80> Tj ET` ends at byte 21. The string at [11, 15)
supplies byte `80` and maps to U+20AC at [0, 1). The
[reference check](../tests/differential/reference.py) resolves the same
escaped name using pypdf.

## Missing descriptor Type

ISO 32000-1 §9.8.1 Table 122 requires `/Type /FontDescriptor`. By default both
page readers reject an untyped descriptor used for encoding fallback.
Set `visceral.page_text.Limits.allow_missing_descriptor_type` to `true` to accept
this nonconformant input. A direct null counts as absent under §7.3.9.
This option applies only to the direct or indirect `FontDescriptor` dictionary
of a selected font with a declared PDF encoding or a verified Type 1
`FontFile` declaration. A present type must still be
the direct name `FontDescriptor`. The decoded `FontName` must equal the
nonempty `BaseFont`. When the type is absent, `Flags` must be a direct unsigned
32-bit integer with exactly one of Symbolic and Nonsymbolic and no reserved
bits set (§9.8.2 Table 123). This check concerns extraction metadata only.
It does not validate font metrics.

Deferred FontFile recovery for a ToUnicode gap still requires an explicit
`/Type /FontDescriptor`, even when this option is enabled.

A recovered descriptor supplies no implicit StandardEncoding. Explicit
Differences still apply, and unassigned codes without a supported explicit
base produce `MissingMap`. The option leaves ToUnicode precedence, WinAnsi
eligibility and Type1C checks unchanged. A `FontFile` must still meet all
[program checks](#embedded-type-1-programs), including name agreement.

The original redistributable [example](../tests/specification/page_text_tests.blood)
declares `/Differences[65/B/fi]` and links Helvetica to
`<</FontName/Helvetica/Flags 4>>`. In `BT /F 9 Tf <4142> Tj ET`, the string at
[11, 17) contains bytes `41 42`. Strict extraction returns `Metadata(1)` at
the font selection with the decoded stream intact. With compatibility enabled
the reader consumes 23 bytes and emits U+0042 and U+FB01. The
[pypdf check](../tests/differential/reference.py) independently reads the
dictionary and resolves the same two glyphs.

## Embedded Type 1 programs

ISO 32000-1 §§9.6.6.2 and 9.9 allow a Type 1 font to define its own code
assignments. Recovering Unicode from these glyph names is a local extraction
policy beyond the standard conversion conditions in §9.10.2. Both page
readers use the program when `ToUnicode` and `Encoding` are absent or null.
With a declared map and no PDF encoding, the [gap option](#tounicode-gaps)
can use an explicit slot for an in-range miss. Without a map, a Differences
array can also use [Type1C evidence](#type1c) for untouched slots.

The PDF font and its direct or indirect descriptor must agree on the name.
Exactly one of Symbolic and Nonsymbolic must be set. A descriptor may declare only one
program. For an indirect `FontFile`, integer `Length1`, `Length2` and `Length3`
must account for the complete decoded stream. Each may be a direct integer or
a reference resolved under the existing loader limits (§7.3.10, Table 127).
An unresolved reference, cycle, non-integer or negative value invalidates the map. The second segment needs at
least four bytes. Only the first segment is inspected, up to 16 KiB.
Both non-strict [Flate modes](file-reader.md#counted-flate-line-endings)
allow a single counted LF or CRLF next to `endstream` on a verified zlib
member. A bare CR still fails. A Type1C program permits one counted LF
only under `CountedEol` with `allow_flate_lf_before_eol` and a separate LF
or CRLF before `endstream`. The zlib checksum and CFF checks still apply.
The existing encoded, filter and cumulative decoded font budgets apply.
A decoded program consumes its actual length even if its layout proves
unsupported. Each intermediate stage is also capped at the remaining output
allowance. A filter error consumes that full allowance because the decoder
does not report partial output. No program decode starts at zero allowance.

The [reader](../src/type1_program.blood) recognizes an LF-delimited Type 1
subset with a matching FontName, FontType 1 and an optional FontDirectory
check. Empty lines and whole lines starting with `%` may precede the prologue
or separate dictionary fields. Only those comments may contain non-ASCII
UTF-8. CR and other ASCII controls except LF invalidate the program.
The slot array still requires exact lines.

In whole-document mode a [fully enumerated vector](../tests/specification/type1_program_tests.blood)
can confirm a symbolic Type 1 font’s explicit MacRoman base under a PDF
Differences array. Require flags 4 or 68, the typed descriptor, a matching
FontFile and exactly 256 consecutive literal assignments from 0 to 255.
For this vector only, a whole-line comment can contain single-byte credits.
Require each inherited slot to agree with the MacRoman scalar. Preserve
every PDF override, reject incomplete vectors and leave disagreements
unmapped. The result records the confirmed slot mask in `ConfirmedMacRoman`.
The standalone page paths and ToUnicode gap rules are unchanged.

The outer dictionary uses `dict begin` with size 9–13 or 20, or the literal
`13 dict dup begin`. One or two spaces can separate the font name from
`def`. The reader accepts WMode 0 and StrokeWidth 0 or 1. FontInfo declares
5–16 entries. Supported fields include numeric `em`, `ascent`, `descent`,
`CapHeight`, `XHeight`, `Ascender` and `Descender`,
literal FSType 0 or 8, strings under `version` or `Version` and booleans
under `isFixedPitch` or `IsFixedPitch`.
A FontMatrix has six literal numbers in brackets, with optional `readonly`
before `def`. A readonly FontBBox has four numbers in matching brackets
or braces. The supported `/XUID [a b c d] def` form occurs at most once
and uses four canonical decimal integers from 0 to 2147483647. This local
subset excludes operators, signs and leading zeroes in XUID fields.

Exactly one outer declaration supplies the encoding. A 256-slot array
initialized to `.notdef` requires one or more distinct `dup CODE /NAME put`
lines. Alternatively, the exact line `/Encoding StandardEncoding def` selects
the Annex D.2 standard vector. Undefined positions yield `Unmapped`.
This is evidence from the font program. It gives no special meaning to a PDF
encoding named `StandardEncoding` (§9.6.6.1) and does not enable the
[standard font option](#standard-latin-type-1-fonts). Both forms require
the exact closing sequence through `currentfile eexec`. The reader never
runs PostScript or interprets encrypted bytes.
Dynamic definitions, alternate layouts and invalid streams leave
the map missing. The [same glyph lookup](#type-1-differences) applies after
program validation. An unsupported glyph name yields `Unmapped`. A slot with
no explicit assignment stays `MissingMap`. Original codes and decoded
string spans are preserved. The inspector labels mapped records **Type 1 program**.

### Dingbats

A clear-text symbolic Type 1 program can use the numeric glyph names in ISO 32000-1
Annex D.6. The [lookup](../src/dingbats.blood) requires flags 4, a six-capital
subset prefix followed by `+Dingbats`, the AdobeFont 1.0 header for Dingbats
001.005 and one FontInfo dictionary with the exact family, full name
(including its trailing space) and Regular weight. A numeric name must
match its declared byte. Neither a name in another face nor a byte alone
identifies a character. The 187 non-space assignments agree with FontTools
in ZapfDingbats mode. The ordinary glyph list supplies space.

In `BT /F 9 Tf <212B49D5> Tj ET` the hex string at [11, 21) yields
U+2701, U+261E, U+2729 and U+2192 for a1, a12, a36 and a161. EOF is 27.
An explicit PDF encoding still takes precedence.

### TeX symbol fonts

The [face-specific lookup](../src/tex_symbols.blood) requires flags 4,
a six-capital subset prefix, a matching program title and a single FontInfo
with exact family, full name, version and weight. A name and its assigned
byte must agree. Recognized suffixes with conflicting identity metadata
supply no symbol mappings. For bbding and MarVoSym, conflicting flags
never enable ordinary Latin glyph lookup. In particular, the old MarVoSym slot named
`T` is insufficient evidence for either a letter or a telephone.

- For bbding 001.000, require XUID `[1021 815 1457696305 14564588]`.
  The 11 supported `enc-N` pairs agree between [TeX4ht](https://ctan.org/pkg/tex4ht)
  (`unicode/public/bbding.htf`) and [LaTeXML's ding map](https://github.com/brucemiller/LaTeXML/blob/master/lib/LaTeXML/Package/ding.fontmap.ltxml).
  Slots 17, 18, 57 and 119 have conflicting scalars and stay unmapped.
- For the August 2011 [MarVoSym](https://ctan.org/pkg/marvosym) TeX face,
  the AFM and package definitions identify each of 13 code/name pairs.
  [LaTeXML](https://github.com/brucemiller/LaTeXML/blob/master/lib/LaTeXML/Package/marvosym.sty.ltxml)
  supplies the single Unicode values. TeX4ht's `unicode/marvosym/fmvr8x.htf`
  agrees where it assigns those slots. Torque directions, `Letter` and
  `ClockLogo` have conflicting readings. They remain unmapped.

The [examples and controls](../tests/specification/pfa_tests.blood) retain
each code and its original string span, including unresolved assignments.

A converted `TeX_CM_Maths_Symbols` clear program can supply U+2212 at
slot zero. Require its [specific header and ordered vector](../src/type1_program.blood),
including `C0` through `C31` followed by `space`. Other private names
in this vector remain unresolved.

### TeX manual and mathematical symbols

The [additional faces](../src/tex_faces.blood) use the same clear Type 1
array and flags 4. BaseFont, descriptor FontName and the program FontName
must agree, including the six uppercase subset letters. A single FontInfo
must give the exact face as FullName. The following identities were observed
in embedded programs. Each row requires the AdobeFont 1.0 title with that
face and release, plus the indicated dictionary size and fields.

| Face | Title release | FontInfo size | version | FamilyName | Weight | UniqueID |
| --- | --- | ---: | --- | --- | --- | --- |
| manfnt | 1.0 | 14 | 1.0 | manfnt | Medium | absent |
| wasy10 | 001.000 | 14 | 001.002 | wasy10 | Normal | absent |
| wasy10 | 001.001 | 10 | 001.001 | wasy | Regular | absent |
| LASY6 | 003.002 | 7 | 003.002 | LaTeX | Medium | 5011945 |
| LASY10 | 003.002 | 7 | 003.002 | LaTeX | Medium | 5011949 |

For LASY require a matching FontDirectory check or UniqueID definition.
If both occur, both must agree. Reject duplicate definitions and any XUID
for these faces. A recognized suffix with conflicting metadata yields
unmapped assignments, even for ordinary names. The existing PDF encoding
and ToUnicode selection rules still apply.

- [Knuth's manfnt.mf](https://ctan.org/pkg/knuth-lib) lines 408–438 and
  [manfnt.sty](https://ctan.org/pkg/manfnt) distinguish the dangerous bend
  at 127 from the reflected sign at 126 and the inverse at 0.
  [unicode-math](https://ctan.org/pkg/unicode-math) identifies the ordinary
  sign as U+2621. The upright logo declarations at lines 592–594 and
  641–652 assign METAFON both to the corresponding capital letters and
  to 47–53 in order. Require the matching lowercase two-digit hexadecimal
  name prefixed by `char`. Neither the variants nor the errata arrow qualifies.
- In addition to the existing [WASY pairs](#additional-tex-pairs),
  [wasysym.sty](https://ctan.org/pkg/wasysym) assigns lightning and kreuz
  to 18 and 54. [TeX4ht](https://ctan.org/pkg/tex4ht) `unicode/misc/wasy.htf`
  and [LaTeXML](https://github.com/brucemiller/LaTeXML/blob/master/lib/LaTeXML/Package/wasysym.sty.ltxml)
  agree on U+21AF and U+2720. The [WASY metrics](#additional-tex-pairs) and wasysym also assign
  `female` at 25 and `male` at 26. The Adobe Glyph List gives U+2640
  and U+2642. With those two assignments, `BT /F 9 Tf <191A80> Tj ET`
  emits ♀♂ and one missing record. The string spans [11,19) and EOF is 25.
- [AMSFonts](https://ctan.org/pkg/amsfonts) `lasy6.afm` and `lasy10.afm`
  provide the decimal `aN` names. Join the [latexsym.sty](https://ctan.org/pkg/latex-base)
  declarations to [LaTeXML's math bindings](https://github.com/brucemiller/LaTeXML/blob/master/lib/LaTeXML/Engine/math_common.pool.ltxml)
  and TeX4ht `unicode/latex/lasy.htf`. Bytes 1–4 give U+22B2, U+22B4,
  U+22B3 and U+22B5. Bytes 48, 50, 51, 60 and 61 give U+2127, U+25A1,
  U+25C7, U+228F and U+2290. [lasy.mf](https://ctan.org/pkg/latex-fonts)
  lines 259–278 describe 58 as a connecting piece. TeX4ht's U+223F is a
  substitute. Leave the standalone extension, disputed join and arrow
  unmapped. See the [document underline rule](#assembled-tex-symbols).

These are independently checked slot identities. The [synthetic examples](../fixtures/synthetic/type1_program.blood)
are original and redistributable. They contain no copied font data or outlines.

### LaTeX picture symbols

This [local rule](../src/picture.blood) uses the Type 1 assignments in
§§9.6.4, 9.6.6.2 and 9.9 as evidence beyond §9.10.2. Require identical
six-capital subset names in BaseFont, descriptor and program. The family
is `LaTeX`, FullName is the exact face without the prefix, and Weight is
Medium or Bold for the W variants. Require an explicit slot N named
`aN` in canonical decimal. A PDF Differences override with that exact
code and name can use the verified program slot. Other overrides retain
priority. None of these names gains a generic meaning.

For a clear program require Flags 4, AdobeFont-1.0 version 003.002 and
one matching FontInfo. A FontDirectory check must name the same face.
Both its ID and any declared UniqueID must match 5011940 (LINE10),
5011941 (LINEW10), 5011942 (LCIRCLE10) or 5011943 (LCIRCLEW10).
For Type1C require Flags 4 or 6, the tagged Name INDEX entry, all four
matching Top DICT strings for 003.002, any stated UniqueID, custom
encoding and charset. Missing compact metadata cannot be inferred from
a string elsewhere in the program.

The [LaTeX fonts](https://ctan.org/pkg/latex-fonts) drivers share
`circle.mf` and `line.mf` across weights. The [AMSFonts](https://ctan.org/pkg/amsfonts)
003.002 AFMs in `latxfont` (lcircle1, lcirclew, line10 and linew10)
bind the codes to names. Compare the [Unicode character names](https://www.unicode.org/Public/17.0.0/ucd/UnicodeData.txt)
for the following shapes.

- `circle.mf` lines 47–369 draw the four quadrant arcs in order from
  upper right clockwise, at ten sizes. Codes 0–39 repeat U+25DD,
  U+25DE, U+25DF and U+25DC. Lines 370 onward draw outline circles
  (96–110, U+25CB) and filled discs (112–126, U+25CF). The LaTeX
  kernel selects these bases separately in `\@circle` and `\@dot`.
- `line.mf` lines 25–71 and 511–555 draw triangle heads. The kernel
  supplies the shafts separately in its horizontal and vertical vector
  macros. Left, up, right and down use codes 27, 54, 45 and 63 and
  U+1F890 through U+1F893 respectively. Other slopes, strokes and
  extensible pieces stay unmapped.

For older AdobeFont-1.1 clear programs, FontTools 4.69.1 recorded each
embedded Type 1 outline in the public subset with a RecordingPen.
Require the same `aN` name and identical ordered drawing operations and
coordinates as the corresponding 003.002 PFB. This offline comparison
justifies only these additional slots. Runtime checks still require
the exact version in both header and FontInfo.

| Version | Face | Verified decimal codes |
| --- | --- | --- |
| 1.001 | LINE10, LINEW10 | 27, 45, 54, 63 |
| 1.001 | LCIRCLE10 | 0–19, 24–27, 36–39, 99–101, 105, 110, 112–117, 119, 125–126 |
| 1.001 | LCIRCLEW10 | 4–23, 36–39, 101–102, 114 |
| 1.00 | LCIRCLE10 | 36–39 |
| 1.00 | LCIRCLEW10 | 8–11, 102 |

The examples redistribute no source fonts, glyph outlines or Unicode
tables. See the [concrete cases](specification.md#latex-picture-symbols).

## Type1C

For a Type 1 font, the [CFF reader](../src/cff.blood) accepts an indirect
`FontFile3` stream with direct subtype `Type1C` (§9.9, Table 126). It shares the
font byte budgets above. The PDF font name must agree with the CFF name,
allowing a six-capital-letter subset tag followed by `+` on the PDF side
(§9.6.4). No prefix is removed from a glyph name. Section 9.9 excludes
`Length1`, `Length2` and `Length3` from CFF streams. The reader tolerates
these redundant keys and uses the stream length and CFF table boundaries.

[Adobe Technical Note 5176](https://adobe-type-tools.github.io/font-tech-notes/pdfs/5176.CFF.pdf)
§§4–14 and appendices A–C define the following relations.

- Custom Encoding formats 0 and 1 assign codes to consecutive glyph indices
  from one. Supplements must refer to a previously encoded SID. The charset
  maps indices to unique SIDs using ISOAdobe or formats 0, 1 and 2.
  StandardEncoding selects only SIDs present in that charset.
- SIDs 0–390 use the [standard strings](../src/cff_strings.blood)
  ([FontTools notice](fonttools.md)). Others index the String INDEX from
  zero. Only the resulting name can supply a scalar. GID zero is unencoded.
- Local bounds are one font, CFF 1.0, at most 4,096 entries per String,
  Global Subr and CharStrings INDEX, 48 DICT operands and 127 bytes per
  referenced glyph name. Custom glyph names must consist of ASCII letters,
  digits, period, underscore, hyphen or plus. Any other character in a
  referenced name prevents binding the program. INDEX offsets must start at one, remain monotone
  and stay in the stream. The referenced tables must be disjoint. The reader
  checks CharStrings boundaries and never executes outlines or subroutines.
  Expert encodings and charsets, CID and synthetic fonts, duplicate slots,
  invalid ranges and unavailable program data yield no program map.

When Top DICT includes BaseFontName (12 22, TN 5176 Table 9), the
subset must give the identical tagged name in the PDF and CFF Name INDEX.
The SID must select a custom string matching the complete original name
after the six capitals and plus. The reader requires a nonempty custom
Encoding to supply program slots. The name supplies no inferred codes. BaseFontBlend and
SyntheticBase remain unsupported. The separate [untagged BookMaster
case](#bookmaster-pointer) never contributes an implicit encoding.

With Differences and no base, Table 114 makes the program the implicit base.
With a symbolic font and an explicit WinAnsi base, this reader conservatively
requires the same code in the CFF encoding to resolve to the WinAnsi glyph
scalar. Only then does it emit the PDF WinAnsi text value, including the
duplicate-space and hyphen rules. A conflict or missing slot stays
`MissingMap`. This corroboration is a local extraction policy. A trusted
explicit base or ToUnicode hit needs no program lookup. The `Type1C` and
`ConfirmedWinAnsi` base masks mark inherited slots separately from the
Differences mask. Overrides always win, including unknown names.

Without Differences, a symbolic descriptor and explicit WinAnsi normally
produce an encoding error. Set `visceral.page_text.Limits.allow_confirmed_winansi`
to `true` to apply the same per-code check to a Type 1 font with a named
WinAnsi encoding or a direct WinAnsi base in an encoding dictionary. This
requires a typed descriptor with the Symbolic flag set, Nonsymbolic clear,
no reserved bits and a valid embedded Type1C encoding. An invalid program
or exhausted program budget still fails selection. The
`Mapping.ConfirmedWinAnsi` mask records exactly the corroborated slots.
Conflicting, unknown and absent slots retain their original bytes and a
`MissingMap` record. A declared ToUnicode map precludes program confirmation,
even on misses. The option does not change how Differences are resolved.

### Private Type1C names

In document text, `fonts.allow_cff_aliases` enables a small
[face-specific dictionary](../src/cff_aliases.blood) of private names.
The PDF must supply the exact name in Differences and the embedded CFF
must include it in its custom charset. BaseFont, the typed descriptor's
FontName and the Name INDEX must agree, including the six-capital subset
tag. An existing ToUnicode mapping wins. The usual stream limits apply.

For MinionVariableConcept-Roman and AcuminVariableConcept, check the
individual descriptor flags, exact Notice, default Encoding and literal
`/FSType 8 def` string referenced by the PostScript operator. No program
is executed. For the symbol faces, require flags 4 and a BaseFontName
matching the original name. A predefined or empty encoding can confirm a
name but cannot supply a byte assignment.

The dictionary reflects reviewed glyph outlines in public subsets.
These names are conventions of particular fonts, with no portable Unicode
meaning. For example, `gid00041` indicates H in that Minion face and n in
that Acumin face. Unlisted names stay unresolved. A font revision that
reuses the same metadata can still change the meaning of a private name.
For AdvP4C4E74, `C1` identifies the centred dot operator U+22C5.
AdvP4C4E46 uses the same name for a closing parenthesis.
The spacing macron U+00AF represents the TeX accent slot. Reconstructing
its attachment to a base character is outside this lookup.

### Reencoded Type1C glyphs

The [private name checks](#private-type1c-names) also cover the
following Type 1 Differences in document text. ISO 32000-1 §§9.6.6.2,
9.9 and 9.10.2 describe the encoding and mapping precedence. The
interpretations below are local to the listed faces. A numeric suffix
has no meaning on its own.

| Original face | Flags | Exact glyph | CFF encoding evidence | Document text |
| --- | --- | --- | --- | --- |
| Calibri | 32 | `g425` | StandardEncoding and custom charset | tt |
| Calibri-Bold | 4 | `g425` | 127 | tt |
| Calibri-Italic | 32 | `g415`, `g427` | StandardEncoding and custom charset | ti, tti |
| SymbolMT | 4 | `g113` | 176 | ° U+00B0 |
| LMMathExtension10-Regular | 6 | `vextendsingle` | 12 | ⏐ U+23D0 |
| LMMathExtension10-Regular | 6 | `vextenddouble` | 13 | ‖ U+2016 for a stack |
| MTEX | 4 | `vextendsingle` | 175 | ⏐ U+23D0 |
| RMTMI | 68 | `Delta1` | 49 | ∆ U+2206 |

A numbered entry requires the exact glyph at that native slot in a
validated custom CFF encoding. The PDF can select it at another byte.
Calibri and SymbolMT require matching BaseFontName and the literal
PostScript label `/FSType 8 def`. That label supplies no implicit
assignments. Only explicit names qualify. The sequence option must
also be enabled for ligatures. One record retains the original byte
and owns the entire expansion. A ToUnicode gap stays scalar-only.

Latin Modern requires the Jackowski and Nowacki 2003–2009 notice and
Normal weight. Both MathTime faces require the TeXplorators 1992–1993
notice, Medium weight and matching BaseFontName. All three require a
custom encoding without a PostScript operator. The reduced profiles
reject additional version, FullName or FamilyName declarations.

The reviewed public subsets show the joined letters in “Settlement”,
“latipes” and “Abbottina”, the raised ring in geographic coordinates
and the upright triangular increment in ∆V. FontTools confirms the
charset and native slots. The increment follows Adobe `Delta`. The
single stroke has its own vertical extension scalar. Two parallel
strokes form one double bar only when successive pieces align as in
the [assembly examples](specification.md#reencoded-type1c-examples).
An isolated double piece stays unmapped. These checks cannot distinguish
a different font revision that reuses all the same identifiers.

### Type1C symbols

Two [compact font examples](specification.md#type1c-symbols) use
additional evidence under §§9.6.6.2, 9.9 and 9.10.2. This local rule
requires descriptor flags exactly 6 (Serif and Symbolic), the same
six-capital subset tag and face in BaseFont, FontName and the CFF Name
INDEX, and these Top DICT strings (TN 5176 Table 9).

| Face | version | FullName | FamilyName | Weight |
| --- | --- | --- | --- | --- |
| CMEX10 | 003.002 | `CMEX10` | `Computer Modern` | Medium |
| Dingbats | 001.005 | `Dingbats ` (one trailing space) | `Dingbats` | Regular |

Only an otherwise unresolved encoded glyph qualifies. CMEX10 requires
the exact [component names](specification.md#cmex-delimiter-components)
at AFM slots 48–62 and 64–67, or [TeX pairs](specification.md#tex-slot-pairs)
for `vextendsingle` (12 or 175), `arrowvertex` (63) and `radicalbt` (116).
Dingbats uses the same [Annex D.6 pairs](#dingbats) as the clear program.
Each assignment, including a supplement, must independently match the
code and complete name. Missing or conflicting metadata leaves the
generic lookup intact. PDF overrides and program limits still apply.

### Type1C manfnt and Type 1 em space

A Type1C subset with flags 6, matching tagged names, full and family
names `manfnt`, weight Medium and version 1.0 can use the same
[TeX assignments](#tex-symbol-fonts) as its Type 1 counterpart.
Both code and glyph name must agree. For example, 127 and `char7f`
identify U+2621 CAUTION SIGN. A numeric glyph name alone is insufficient.

For a Type 1 Differences entry the exact name `emspace` denotes
[U+2003 EM SPACE](https://www.unicode.org/charts/PDF/U2000.pdf).
This local extension preserves the spacing character in the scalar
stream. It does not infer characters from advance widths.

### BookMaster pointer

As a local fallback under §9.10.2, an explicit Differences entry named
`/SM590000` yields U+25BA (►) only without an explicit base encoding
and with a matching embedded Type1C program. With ToUnicode present,
only the document reader with gap recovery enabled can confirm the
name on an in-range or outside miss. The PDF BaseFont and
descriptor FontName, CFF Name INDEX and Top DICT BaseFontName (12 22,
TN 5176 Table 9) must all name `BookMaster` exactly. The charset must
select that exact glyph name. A suffix, a loose String INDEX entry,
a subset prefix or a truncated program supplies no evidence. This
additional DICT form supplies no inherited slots. The code number has
no special meaning.

[IBM's conversion tables](https://public.dhe.ibm.com/software/dw/java/cdctables.zip)
give `25BA  SM590000  BLACK RIGHT-POINTING POINTER` in
`Package1.zip` → `IBM-437.zip` → `34B001B5.RPMAP100` (IBM Canada,
version 1.00). The [OS/2 Universal Glyph List](https://www.borgendale.com/glyphs.htm)
row 016 independently associates that code point with the PostScript
name SM590000 and the alias triagrt. These tables identify the glyph
by name. The PDF assigns its own byte through Differences.

IBM's [printing manual](https://public.dhe.ibm.com/printers/specs/admnfont.pdf)
also calls SM590000 “right hand”. In the examined IBM BookMaster programs
the named outline is a filled right-pointing triangle. The parser never
executes outlines or applies this assignment to other fonts.

## Type 1 MacRoman

With no ToUnicode map, both page APIs accept an explicit
`/Encoding /MacRomanEncoding` on a nonsymbolic Type 1 font. The same evidence
rules apply with and without an embedded font program. The reader also accepts
`/Encoding << /BaseEncoding /MacRomanEncoding >>` with absent or null
`Differences` (§9.6.6, Table 114). The encoding name, dictionary and MacRoman
base name can be indirect. Escapes are decoded before an exact name comparison.
Without Differences, a missing or null dictionary base fails as `Metadata`.
An absent or null `Encoding` on the font still allows the embedded Type 1
program to supply code assignments. A non-null Differences array still
goes through the [override rules](#type-1-differences).
The WinAnsi provider and other font subtypes retain their prior requirements.

`Mapping.MacRoman` identifies a whole-font selection in `out.fonts`. Each byte
uses the [PDF MAC column](../src/latin_glyphs.blood) of Annex D.2. It has
208 assigned codes and 48 holes. A hole produces an `Unmapped` record with
an empty scalar range. The content stream in the [synthetic PDF](../fixtures/synthetic/macroman.blood)
ends at byte 30. Its string `<80DBCAADDE>` occupies [12,24). The five code
records retain that span and emit U+00C4, U+00A4, U+00A0, nothing, then U+FB01.

The [independent check](../tests/specification/macroman.py) reads 207 primary
assignments on printed pages 653–656 of the digest-pinned standard, looks up
the names in the Adobe Glyph List and adds the duplicate space at octal 312
(hex CA) with nonbreaking semantics under note 6. PDF retains the currency
sign at octal 333 (hex DB) under note 1. Python's `mac_roman` codec and pypdf
6.21.4 use the euro there and return characters for the 48 holes, including
≠ at AD. `make iso-tables` checks these 49 differences and compares the
[page records from both APIs](../tests/specification/macroman_table_tests.blood)
against all 256 expected results.

## TrueType MacRoman

For TrueType, §§9.6.3, 9.6.6.4 and 9.10.2 permit a named
`/MacRomanEncoding`. Both APIs require an indirect FontDescriptor
(Table 111), an explicit descriptor type, matching decoded names and
unambiguous nonsymbolic flags. A dictionary base alone is insufficient.
The reader uses the same Annex D.2 assignments and source ranges as
[Type 1](#type-1-macroman), without interpreting TrueType outlines.
The example `BT /F 12 Tf <80DBCAADDE> Tj ET` ends at byte 30. The
string at [12,24) emits Ä, currency, nonbreaking space, one unmapped
record and ﬁ. ToUnicode retains precedence. Only the existing gap
option can consult this encoding after an in-range miss.

For a dictionary with explicit MacRoman base and Differences, §9.6.6.4
describes updating the table for nonsymbolic fonts even though Table 114
discourages this spelling. Apply the same descriptor checks and require
exact glyph names. Unsupported overrides shadow their base entries. No
implicit base, TeX slot inference or StandardEncoding fill applies.
In `BT /F 12 Tf <4180DBCA> Tj ET` the string at [12,22) gives B, Ä, €
and nonbreaking space with `[65/B 219/Euro]`. EOF is 28. The two unchanged
codes keep their MacRoman provenance.

## Type 3 Differences

Under §9.6.5 Table 112 and §9.6.6.3 the Differences array defines the
entire Type 3 encoding. Neither a BaseFont nor a descriptor supplies a
default. Both page readers accept a direct or indirect encoding dictionary
and Differences array. They validate the same [runs and base names](#type-1-differences)
as for Type 1 and always record `Mapping.Differences(.Unresolved, overrides)`.
A declared ToUnicode map retains priority (§9.10.2). Ordinary and tagged
page reads keep its misses. Document extraction can use the
[named gaps](#type-3-document-evidence) below.

The original, redistributable `type3-differences` stream
`BT /F 9 Tf (AB) Tj ET` ends at byte 21. Its string at [11,15) contains
hex 41 42. With `[65 /B /A]`, the [reference](../tests/differential/reference.py)
and [page tests](../tests/specification/differences_tests.blood) yield U+0042
U+0041. As for Type 1, applying the named glyph lookup outside the standard
character sets is a local extraction policy. A name such as `/a66` or `/67`
provides no Unicode value. It produces an `Unmapped` record. An unassigned
code produces `MissingMap` even with a BaseEncoding. The extractor does
not execute CharProcs. [Generated cases](../tests/fuzz/differences_tests.blood)
vary the assigned byte, name, base declaration and dictionary location.

### Type 3 document evidence

The [document profile](../src/document_text.blood) enables two independent
[checks](../src/type3_evidence.blood). Both require an indirect encoding
dictionary with `/Type /Encoding`, a direct Differences run beginning at
FirstChar, and one positive integer width per code through LastChar,
except for the fractional pdfTeX envelope below.
The optional WinAnsi base supplies no characters. Repeated names beyond
LastChar have no eligible width. Neither check executes a CharProc.

* With `allow_tounicode_gaps`, the first uncovered, in-range CMap miss
  triggers a search for exact single-scalar Adobe glyph names. The same
  name must have a reference in the font’s direct CharProcs dictionary.
  A successful record names Differences as its gap source. This lookup
  consumes no glyph stream bytes. Hits, codes outside the declared range,
  ActualText and malformed primary CMaps retain their original behavior.
* With `allow_type3_drawings` and no ToUnicode, an unresolved explicit
  code can use a matching drawing. The extractor checks each requested
  program once, after mandatory font selection, and caches success and
  failure. The existing font limits apply with a further 2,400-byte cap
  on each encoded and decoded program. Only unfiltered or FlateDecode
  streams with a direct length and no other keys qualify. A SHA-256
  digest covers the entire decoded program. Unknown or modified drawings
  retain the original unmapped record.

For vector outlines, the diagonal FontMatrix scale is .004883. A name
such as `/uni00000017` names glyph index 23 in this writer’s font.
The [signatures](../src/type3_outlines.blood) check the index, advance
and drawing against printable ASCII in Times New Roman Regular 5.01.4x.
Only a match permits the corresponding Unicode value, here U+0034.
Glyph 3 is the face’s space glyph. The face also uses this drawing for
nonbreaking space. This text profile emits ordinary space. Reproduce
the 95 signatures with fontTools and a locally licensed copy of the
face using `python tests/differential/type3_outlines.py FONT.ttf`.
The [generator](../tests/differential/type3_outlines.py) reads the Unicode
cmap, horizontal metrics and quadratic contours, computes implicit midpoints
and converts each segment to integer cubic controls. No font file is
needed at runtime.

For a single `/x31` slot at byte 49, the diagonal scale must be .012045,
the advance 50 and the box [8 -1 43 55]. The indirect CharProcs dictionary
must contain only this name. The matched procedure contains a 35 × 56 image
mask with two stems and a joined base. Its double-struck digit one is
U+1D7D9. Identical drawings deliberately reused with different semantics
remain indistinguishable. See the [examples and reference results](specification.md#type-3-document-evidence).

The [synthetic tests](../fixtures/synthetic/type3_evidence.blood) and
[browser check](../playground/test_browser.py) use two small transcriptions
of published drawings. The vector four and blank space come from Figure 5
in [Zhao et al., Sensors](https://doi.org/10.3390/s26010224), © 2025 the
authors. The bitmap comes from the loss equation on page 6 of
[Bonte et al., PLOS Computational Biology](https://doi.org/10.1371/journal.pcbi.1013800),
© 2025 Bonte et al. Both articles grant
[Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/).
The examples isolate individual drawings, replace the page and font
dictionaries and assign new show strings.

### pdfTeX TS1

Set `visceral.page_text.Limits.allow_ts1` on either reader to recognise a
small set of exact pdfTeX bitmap subsets. This local policy defaults off.
ISO 32000-1 §9.6.5 Table 112 and §9.6.6.3 identify the glyph. They supply
no Unicode assignment for a positional name. ActualText and ToUnicode
take priority (§§14.9.4 and 9.10.2), including a miss in a declared map.
A deliberately re-encoded identical drawing cannot be distinguished.

The original [example](../tests/specification/content.json)
`BT /F 9 Tf <88> Tj ET` ends at decoded byte 21. The string at [11,15)
contains one byte, hex 88. With `[136 /a136]` alone the ordinary result is
`Unmapped`. [pypdf 6.21.4](../tests/differential/reference.py) returns
U+0088 for the bare encoding. The numeric label does not establish that
control character. With the option enabled, the [synthetic page](../fixtures/synthetic/ts1.blood)
gives U+2022. Its diagonal .01204 matrix, width 41.52, bounds [5 5 36 37]
and entire 217-byte procedure agree with both 10 pt Roman and sans.
The same slot in EC Roman has a different advance and program.

[The reader](../src/ts1.blood) requires the pdfTeX `writet3.c` layout,
including a numeric F resource label, PDF and ImageB ProcSet, exact
matrix, first and last slots, bounding box union, indirect Widths,
Encoding and CharProcs, and direct Differences without BaseEncoding.
Each `/a` label must spell its decimal slot. Every gap begins with a
reset to `/.notdef` and has zero widths. The next run starts with a reset.
There can be at most six distinct procedures. For each, match slot,
matrix, width and length, then compare every decoded byte, including
d1, image placement, decode direction, row padding and trailer.
Intersect matching faces across the subset. Any mismatch leaves the
ordinary binding unchanged, including the override mask and gaps.
[Stream reads](../src/page_fonts.blood) accept only raw bytes or one
strict FlateDecode with direct length. Encoded and decoded caps are
2,048 bytes each, subject to smaller caller limits. A failed decode
charges the remaining per-call allowance against the page font budget.
The independent PSTricks cap remains 1,024 bytes.

The [catalogue](../src/ts1_data.blood) covers 600 dpi design sizes
7, 8, 10 and 12 pt in Roman, sans and bold extended, and 8, 10 and
12 pt in typewriter. These are the only six assignments.

| Decimal code | TS1 command | Unicode |
| --- | --- | --- |
| 39 | textquotesingle | U+0027 |
| 96 | textasciigrave | U+0060 |
| 136 | textbullet | U+2022 |
| 167 | textsection | U+00A7 |
| 169 | textcopyright | U+00A9 |
| 174 | textregistered | U+00AE |

[LaTeX](https://mirrors.ctan.org/systems/texlive/tlnet/archive/latex.tar.xz)
`ts1enc.def` assigns these slots. `ts1enc.dfu` confirms the last four.
The [EC source](https://mirrors.ctan.org/fonts/ec/src/txsymbol.mf)
identifies the straight quote and ASCII grave. The corresponding
[Unicode declarations](https://mirrors.ctan.org/systems/texlive/tlnet/archive/pdftex.tar.xz)
in `glyphtounicode.tex` are quotesingle, grave, bullet, section,
copyright and registered. Slot 42 is excluded because the LaTeX input
assignment and the glyph list disagree.

With TeX Live 2023 and the [reference dependencies](../tests/requirements.txt),
run [`python tests/differential/ts1.py`](../tests/differential/ts1.py)
from the repository root to regenerate the 87 distinct programs. The
generator builds fresh METAFONT ljfour bitmaps, converts them with
gftopk and reads pdfTeX output. Its digest pins the independently
checked set. No user or corpus document supplies catalogue data.
The catalogue and test glyphs are generated output from EC fonts
© 1990–2012 Norbert Schwarz and Jörg Knappen. They include no package
files, font source code or modified font. See the
[distribution notice](https://mirrors.ctan.org/fonts/ec/src/copyrite.txt)
and [file list](https://mirrors.ctan.org/fonts/ec/src/00files.txt).
Report problems with these generated data to Visceral. Do not
redistribute them under names from the original package.

### EC Typewriter

Set `visceral.page_text.Limits.allow_ec_typewriter` on either reader for
pdfTeX EC Typewriter. This local policy defaults off and is independent of
[TS1](#pdftex-ts1). The same [dictionary, stream and budget checks](../src/ts1.blood)
apply, including the 2,048-byte per-program limit, strict filter processing
and aggregate charges. ActualText and any declared ToUnicode retain
priority (§§14.9.4 and 9.10.2). A ToUnicode miss stays unmapped.

The [catalogue](../src/cork_data.blood) covers the regular EC Typewriter
designs at 8, 9, 10, 10.95, 12, 14.4 and 17.28 pt, at 600 dpi. These are
the consecutive design sizes for which all 94 printable programs fit in
1 KiB each. The exact diagonal matrix and nonzero advance select a single
monospaced design. The [reader](../src/cork.blood) unpacks one constant
block of at most 65,536 decoded bytes and compares the complete program
and metrics of every declared glyph, even those absent from the page text.
The FontBBox must equal the union of those programs' bounds. Any mismatch
rejects the entire subset.

Require two distinct letters in A–Z or a–z. At these scales TC can share
the exact program at slots 36, 42, 44, 46, 54 and 56. None of the letter
programs coincided with a TC letter-slot program in the 555-design EC/TC
comparison. ISO 32000-1 §§9.6.5 and 9.6.6.3 establish glyph selection.
As with TS1, an identical drawing deliberately assigned other semantics
is indistinguishable. The registered subset accepts only slots 33–126.
The Cork vector `ec.enc`, `glyphtounicode.tex` and the public-domain
`q-ec-uni.enc` Unicode vector agree on these assignments. Slots 39 and 96
denote U+2019 and U+2018 respectively. Other accepted slots equal their
ASCII values. A zero-width hole contributes no assignment.

In the [synthetic case](../fixtures/synthetic/cork.blood) the stream
`BT /F 9 Tf <49> Tj ET` ends at 21. The input byte 49 hex spans [11,15).
The 10 pt design has matrix scale .01204, advances 43.59 and bounds
[5 0 40 51]. Both the 293-byte /a73 and the unused 344-byte /a108 must
match for U+0049. [pypdf 6.21.4](../tests/differential/reference.py)
also gives I from the bare encoding. Visceral retains `Unmapped` without
the option and the complete evidence.

Run [`python tests/differential/cork.py`](../tests/differential/cork.py)
with the TS1 generator dependencies to rebuild the 658 programs. The
digest checks the decoded rows independently of compression. The data
and test glyphs are pdfTeX output from EC fonts © 1990–2012 Norbert
Schwarz and Jörg Knappen. The [distribution notice](https://mirrors.ctan.org/fonts/ec/src/copyrite.txt)
and attribution above apply. No font package files or modified fonts
are included. Report problems to Visceral.

### PSTricks bullet

Set `visceral.page_text.Limits.allow_pstricks_bullet` to recognise one
documented alias in Type 3 and Type1C fonts. ISO 32000-1 §§9.6.5 and 9.6.6.3 identify the
glyph through Differences and CharProcs. §9.10.2 gives ToUnicode priority,
including gaps. The alias is a local extraction policy outside Annex D.

In the [TeX Live PSTricks archive](https://mirrors.ctan.org/systems/texlive/tlnet/archive/pstricks.tar.xz),
`dvips/pstricks/pst-dots97.pro` declares the Type 3 font and
`tex/generic/pstricks/pstricks-dots.tex` assigns both `Bullet` and
`bullet` to slot `<62>` of PSTricksDotFont. The latter file has SHA-256
`ffa0cb6a9a190f20e190c1d33fd31e67d725405e3bf7314cee84b043f7603851`.
The [reference](../tests/differential/reference.py) checks that pypdf
6.21.4 returns the name `/Bullet` unchanged and that the Adobe glyph
`/bullet` maps to U+2022. There is no general case folding.

The [TeX Live 2020 prologue](https://ftp.math.utah.edu/pub/tex/historic/systems/texlive/2020/tlnet-final/archive/pstricks.tar.xz)
`dvips/pstricks/pst-dots.pro` sets a zero advance and cache bounds
`-1000 -1000 1000 1000` in `BuildGlyph`. The older `pst-dots97.pro`
uses advance 1000 and bounds `-550 -550 550 550` for Bullet. Both
define a filled dot and assign `/Bullet` explicitly. A matching stream
must start with those exact metrics, a zero vertical advance and
`d1`, with more content after the operator. The reader decodes at most
1,024 bytes under the shared font budget and never executes drawing
instructions. Numerically equal integer and real tokens agree in the matrix,
widths and glyph metrics (§7.3.3). FirstChar and LastChar require integers.
Only direct matrix, width and CharProcs declarations
are supported. Stream filters use strict separators.

The original, redistributable `type3-pstricks-bullet` stream
`BT /F 9 Tf (b) Tj ET` ends at byte 20. The token at [11,14) contains
hex 62. Both readers retain that code. The strict result is `Unmapped`.
With the option, the exact assignment `98 /Bullet` needs the .001 diagonal
font matrix, a matching width entry and a matching `d1` declaration in
the named glyph stream. The result is one U+2022 at [0,1). Missing or
conflicting evidence leaves the slot unmapped. No other name is inferred.

For a Type 1 font with a Type1C program (§§9.6.4, 9.6.6.2 and 9.9),
require a matching subset-tagged PDF BaseFont and descriptor FontName,
Flags 4, the untagged CFF name and FamilyName `PSTricksDotFont`, and
FullName `PSTricks Dots`. Both the custom CFF encoding and the PDF
Differences without a base must assign exactly 98 to `Bullet`. The
alias never applies to a program alone, a confirmed WinAnsi base or a
ToUnicode gap. The Type 3 glyph procedure checks apply only to Type 3.

## Adobe glyph sequences

Both page APIs accept `visceral.page_text.Limits.allow_glyph_sequences`.
With this option enabled, a simple font without ToUnicode can expand a
code assigned by Type 1 or Type 3 Differences or a validated Type 1 or
Type1C program. This extends the glyph-name step of §9.10.2 to these
explicit names. As in [Adobe Glyph List 2.9 §2](https://github.com/adobe-type-tools/agl-specification#2-the-mapping),
the first decoded period removes the suffix before splitting on underscores.
For example, `f_f_i.liga` gives U+0066 U+0066 U+0069. The name `ffi` keeps
its distinct U+FB03 assignment.

Visceral supports two or three components, each an exact, case-sensitive
[Adobe table](../src/adobe_glyphs.blood) name with one accepted scalar.
An empty or unknown component, excluded scalar, longer sequence, production
name or TeX extension within the sequence leaves the whole code unmapped.
For example, Adobe's empty-string rule would reduce `f_unknown` to `f`.
Visceral preserves the miss so the text checker cannot count a partial
mapping as complete. Explicit overrides still shadow the base. A sequence
cannot confirm a WinAnsi slot or fill a [ToUnicode gap](#tounicode-gaps).

The [binding](../src/differences.blood) stores components inline in the
256-slot table. One input byte produces one record with its original source
span. The scalar limit applies to the entire sequence. Reversing a string
keeps each expansion in order and ActualText still replaces covered codes.
See the [six-code example](specification.md#adobe-glyph-sequences).

## Type 1 Differences

Both page entry points apply §9.6.6, Table 114 and §9.10.2 on a selected
`/Type1` font without ToUnicode. The [example](../fixtures/synthetic/differences.blood)
uses `/Encoding << /Type /Encoding /Differences [65 /B /A] >>`.
The stream `BT /F 12 Tf 20 100 Td (AB) Tj ET` ends at 32. Both records link
to decoded bytes [22,26). The raw code bytes stay `41 42`. The output is
`BA`, with scalar ranges [0,1) and [1,2).

- Each run starts with an integer in 0–255 followed by one or more direct
  glyph names. The names assign consecutive codes. Runs may reset in either
  direction. Empty arrays, overlaps, overflow, malformed elements, bare resets
  and decoded names over 127 bytes fail with `Encoding(_, Differences)`. At
  most 256 slots and 512 array elements are accepted per bound font. The
  array may be indirect. Null removes the entry. With a Differences array,
  the optional base name can also be indirect. Resolution uses the font load
  limits, including object nodes, bytes and reference hops.
- An assigned slot overrides any base, even for embedded or symbolic fonts.
  After validating the complete decoded name, the [name lookup](../src/latin_glyphs.blood)
  drops the first period and everything after it, following step 1 of the
  [Adobe Glyph List specification](https://github.com/adobe-type-tools/agl-specification).
  Thus `/afii10017#2Ealt.2` selects U+0410. Matching is case-sensitive.
  Existing Annex D.2, ligature, Greek and math assignments take precedence
  over the [Adobe Glyph List 2.0](../src/adobe_glyph_list.blood).
  For example `/Delta` means U+2206 and `/Deltagreek` means U+0394.
  As a TeX extension, `/angbracketleft` and
  `/angbracketright` map to U+27E8 and U+27E9. The Adobe names `/angleleft`
  and `/angleright` keep U+2329 and U+232A.
- The [table search](../src/adobe_glyphs.blood) admits only one scalar per
  component. It excludes C0, DEL, C1, surrogates, private-use values and U+FFFD.
  A multi-scalar entry, an unknown or empty base name (including `.notdef`),
  or an underscore-separated sequence gives `Unmapped` by default.
  The [sequence option](#adobe-glyph-sequences) enables the last case.
  There is no retry against the base.
- For additional conventional TeX names, 204 exact single-scalar assignments
  come from the [TeX Live pdfTeX archive](https://mirrors.ctan.org/systems/texlive/tlnet/archive/pdftex.tar.xz),
  `texmf-dist/tex/generic/pdftex/glyphtounicode.tex` version 2.95
  (SHA-256 `395e568c1f4db5e89013e6aa4aac22a668b543256a20b4349436070356870851`).
  None overlaps an Adobe row. The 155 additional rows beyond the original
  49 agree with pypdf 6.21.4, including both spellings of the reduced
  Planck constant, `planckover2pi` and `planckover2pi1`. For example, `visiblespace` selects U+2423.
  `circlecopyrt` and `negationslash` select combining U+20DD and U+0338
  [as in pdfTeX](specification.md#tex-and-unicode-glyph-names).
  Neither a font family nor a code position implies an assignment.
- The [CMEX lookup](../src/latin_glyphs.blood) adds 94 exact whole-glyph
  names from the American Mathematical Society's
  [Computer Modern extension metrics](https://mirrors.ctan.org/fonts/amsfonts/afm/cmex10.afm)
  version 003.002 (SHA-256 `daa0daa9f898a2ad99e6fa1cfd9122e02c1439ccbc1c675f9ec996a3f5b16bf4`).
  The 60 sized delimiters and radicals, 28 operators and six wide accents
  agree with the [pypdf 6.21.4 glyph dictionary](https://github.com/py-pdf/pypdf/blob/6.21.4/pypdf/_codecs/adobe_glyphs.py).
  Size and style have no general stripping rule. For example, `uniontext`
  and `uniondisplay` select U+22C3 while `union` keeps U+222A.
  The wide hat and tilde select U+02C6 and U+007E.
- For Type 1 Differences, explicit Type 1 program assignments and the opt-in Symbol table,
  19 [delimiter component names](specification.md#cmex-delimiter-components)
  select U+239B–U+23AD. The CMEX10 metrics above give the names at hex
  30–3E and 40–43. The same slots in `tex/latex/mmap/omx.cmap`
  (TeX-MEX-0 1.002 in the [TeX Live mmap archive](https://mirrors.ctan.org/systems/texlive/tlnet/archive/mmap.tar.xz),
  file SHA-256 `c07df4892d287a36825a0611a1e2be0c9f120260f632e00e17d4e8c5973331f8`)
  supply the Unicode values. Independently, [Adobe Symbol](https://www.unicode.org/Public/MAPPINGS/VENDORS/ADOBE/symbol.txt)
  gives those exact names at E6–EF and F6–FE and [Apple Symbol](https://www.unicode.org/Public/MAPPINGS/VENDORS/APPLE/SYMBOL.TXT)
  maps those positions to the same standard Unicode pieces since Unicode 3.2.
  Adobe's older private-use values remain excluded. This local extension
  requires the entire decoded name before suffix removal. Neither the font
  family nor the PDF code determines a value. For example, `parenlefttp`
  emits U+239B and `braceex` emits U+23AA even when reassigned. The reader
  preserves each piece separately without assembling delimiters. Suffixed
  pieces and `integralex` remain unmapped. Type 3 retains the generic lookup.
  [Type1C symbols](#type1c-symbols) require additional face and slot evidence.
- A further [17 Type 1 assignments](specification.md#tex-slot-pairs)
  require **both** the decoded name and the decimal code. A different
  code, a suffix or a similar name is insufficient. Only Differences and
  Type 1 program entries qualify. The generic glyph table stays strict.
  The [Computer Modern source](https://mirrors.ctan.org/systems/texlive/tlnet/archive/cm.tar.xz)
  in `bigdel.mf` identifies octal 014 and 077 as vertical extension
  modules. The CMEX10 metrics give `vextendsingle` at 12 and 175 and
  `arrowvertex` at 63. Each yields one U+23D0 VERTICAL LINE EXTENSION.
  pypdf confirms the first name and Apple Symbol confirms the second.
  TeX-MEX-0 instead uses combining U+20D2 and integral extension U+23AE.
  We preserve the standalone vertical pieces drawn by the source.
  For `radicalbt` at 116, the metrics and TeX-MEX-0 give the radical
  bottom U+23B7. [Document assembly](#assembled-tex-symbols) can join it
  to the verified upper pieces.
- The [CMR10 metrics](https://mirrors.ctan.org/fonts/amsfonts/afm/cmr10.afm)
  and TeX-OT1-0 1.002 (`ot1.cmap` in mmap) give U+0237 at 17 and 180
  for `dotlessj`, and U+0337 at 32 for `suppress`. The latter is the
  short diagonal used to cross a Polish l or L in `accent.mf` (octal 040).
  Keep the combining mark in source order. Do not compose or reposition it.
  The [CMMI10 metrics](https://mirrors.ctan.org/fonts/amsfonts/afm/cmmi10.afm)
  and `oml.cmap` map `zerooldstyle` through `nineoldstyle` at 48–57 to
  U+0030–U+0039. pdfTeX agrees on those ten digits and dotless j.
- Adobe step 3 also specifies Unicode production names. Accept exactly
  four uppercase hexadecimal digits after `uni`, or four to six after `u`.
  For example, `uni2423` and `u1040C.alt` give U+2423 and U+1040C.
  Reject noncharacters, out-of-range values and the same exclusions as the
  Adobe table, including private use on planes 15 and 16. A lowercase hex
  letter or a second group, as in `uni00410042`, leaves the override unmapped.
- For untouched slots, an established Latin font can use explicit
  `WinAnsiEncoding` or `MacRomanEncoding` (D.2 including duplicate space and
  hyphen notes). An omitted base selects StandardEncoding only with that Latin
  evidence and no font program declaration. For example code 39 then means
  U+2019. A non-null `FontFile`, `FontFile2` or `FontFile3` entry conservatively
  counts as a program declaration. Apart from [Type1C](#type1c), an unavailable
  built-in encoding, unconfirmed Latin status or `MacExpertEncoding` yields
  `MissingMap` for untouched codes. A hole in a known base yields `Unmapped`.
  Other explicit base names, including `StandardEncoding`, are invalid.
- `Mapping.Differences(base, overrides)` records the base policy and
  `overrides.contains(code)` identifies an assigned slot. Count all missed
  code records before treating a result as complete. The [inspector](../playground/README.md#inspect-bytes)
  labels each source and shows the omitted count. Name resolution happens
  once per font identity. The usual scalar, run, binding and font limits apply.

### TeX math slots

Six more [Type 1 pairs](specification.md#tex-math-slots) use the same
exact name and decimal code rule for Differences and clear-text program
assignments, including eligible ToUnicode gaps. No Type1C charset or
generic glyph assignment changes.

- [CMEX10 metrics](https://mirrors.ctan.org/fonts/amsfonts/afm/cmex10.afm)
  give `arrowtp` at 120, `arrowbt` at 121, `arrowdbltp` at 126 and
  `arrowdblbt` at 127 and 196. [LaTeX](https://mirrors.ctan.org/systems/texlive/tlnet/archive/latex.tar.xz)
  declares the first four slots as the large forms of `\uparrow`,
  `\downarrow`, `\Uparrow` and `\Downarrow` in `fontmath.ltx`.
  Its `glyphtounicode-cmex.tex` and pypdf 6.21.4 agree on U+2191,
  U+2193, U+21D1 and U+21D3. [Computer Modern](https://mirrors.ctan.org/systems/texlive/tlnet/archive/cm.tar.xz)
  draws both the head and the stem or two bars in each glyph
  (`bigdel.mf`, octal 170, 171, 176 and 177). The bare arrowheads
  U+2303 and U+2304 in `omx.cmap` omit the stem. Keep adjacent extensions
  separate, even when the printed result forms a two-ended arrow.
- [CMMI10 metrics](https://mirrors.ctan.org/fonts/amsfonts/afm/cmmi10.afm)
  assign `dotlessj` to 124. LaTeX declares `\jmath` there and
  [TeX-MI-H 1.002](https://mirrors.ctan.org/systems/texlive/tlnet/archive/mmap.tar.xz)
  gives UTF-16BE D835 DEA5 in `oml.cmap`. The [Unicode names list](https://www.unicode.org/Public/18.0.0/ucd/NamesList.txt)
  identifies U+1D6A5 MATHEMATICAL ITALIC SMALL DOTLESS J as `\jmath`.
  The text slots 17 and 180 keep U+0237.

Leave `radicaltp` (118) unmapped. The source draws the vertical stem
and its horizontal link. LaTeX gives U+231C TOP LEFT CORNER and
`omx.cmap` gives U+23AF HORIZONTAL LINE EXTENSION. Neither identifies
that radical component. The [other incomplete pieces](#additional-tex-pairs)
also stay unmapped.

### Additional TeX pairs

The [slot table](../src/latin_glyphs.blood) adds 52 exact Type 1 pairs
under the same local rule. Positions below are decimal. A code alone,
a similar name or a suffix gives no new assignment. These pairs do not
apply to Type 3 or to the internal Type1C charset. CMEX10 in Type1C
has a separate allowlist because slot 116 can also name a St Mary's
Road bracket. The [table test](../tests/specification/adobe_glyph_tests.blood)
checks all 256 positions for each additional name.

- In the [AMS metrics](https://mirrors.ctan.org/systems/texlive/tlnet/archive/amsfonts.tar.xz)
  `cmsy10.afm` assigns `turnstileright` at 97. Both pdfTeX and
  [mmap](https://mirrors.ctan.org/systems/texlive/tlnet/archive/mmap.tar.xz)
  `oms.cmap` give U+22A3 LEFT TACK. The upright is on the right.
  `turnstileleft` retains U+22A2. The unspecific `turnstile` has no entry.
- For `msam10.afm` and `msbm10.afm`, join the slots to `umsa.cmap` and
  `umsb.cmap`. The AMSa black lozenge `diamondsolid` (7, 168) is U+29EB.
  Its command is `\blacklozenge` in `amssymb.sty`. The generic pdfTeX
  U+2666 is the card suit. The harpoon pairs `harpoonleftright` (10, 173)
  and `harpoonrightleft` (11, 174) are U+21CC and U+21CB respectively,
  also confirmed by pdfTeX. AMSb `Digamma` at 122 is the lowercase
  `\digamma` U+03DD, distinct from Adobe `Digammagreek` U+03DC.
- [TX Fonts](https://mirrors.ctan.org/systems/texlive/tlnet/archive/txfonts.tar.xz)
  `txsyc.afm` and `txfonts.sty` bind `simequal` at 27 to `\cong`
  (U+2245) and `colonequal` at 66 to `\coloneqq` (U+2254).
  See [unicode-math](https://mirrors.ctan.org/systems/texlive/tlnet/archive/unicode-math.tar.xz)
  `unicode-math-table.tex` and its `\coloneqq` alias for `\coloneq`.
  The existing `similarequal` remains U+2243.
- The [LaTeX encoding declarations](https://mirrors.ctan.org/systems/texlive/tlnet/archive/latex.tar.xz)
  in `omlenc.def` and `ts1enc.def` identify the CMMI10 `tie` (127 and
  its metric duplicate 196) and TS1 `tieaccentlowercase` (26) as `\t`.
  [xunicode](https://mirrors.ctan.org/systems/texlive/tlnet/archive/xunicode.tar.xz)
  explicitly assigns U+0361 to that accent and to `\capitaltie`
  (`tieaccentcapital`, 27). The source `italms.mf` calls it a tie accent.
  We preserve the combining mark in source order. The U+2040 in
  `glyphtounicode-cmex.tex` and `oml.cmap` denotes a spacing character tie.
- Join [Latin Modern](https://mirrors.ctan.org/systems/texlive/tlnet/archive/lm.tar.xz)
  `lm-ec.enc` and `lm-ts1.enc` through LaTeX's `t1enc.def`, `ts1enc.def`
  and `tuenc.def`. T1 `cwm` at 23 is the compound word mark U+200C.
  TS1 gives `bigcircle` (79, U+25EF), `ohm` (87, U+2126), `tildelow`
  (126, U+02F7), `peso` (145, U+20B1) and `permyriad` (152, U+2031).
  For `lm-qx.enc` positions 247 and 248 the same family's
  `lmroman10-regular.otf` Unicode cmap assigns `anglearc` U+2222
  (spherical angle) and `diameter` U+2300.
- [Old Arrows](https://mirrors.ctan.org/systems/texlive/tlnet/archive/old-arrows.tar.xz)
  `oasy10.afm` and `old-arrows.sty` declare the four complete short arrows
  at 32–35 as left, right, up and down. `oms.cmap` gives U+2190, U+2192,
  U+2191 and U+2193. [St Mary's Road](https://mirrors.ctan.org/systems/texlive/tlnet/archive/stmaryrd.tar.xz)
  `stmary10.afm` and `stmaryrd.sty` assign the two horizontal arrows at
  0–1, `boxast` and `boxbar` at 24–25, and `llbracket` and `rrbracket`
  at 74–75. [LaTeXML's bindings](https://github.com/brucemiller/LaTeXML/blob/0db6f47ea859391f9099e6e25e7405afad8467bf/lib/LaTeXML/Package/stmaryrd.sty.ltxml)
  give U+2190, U+2192, U+29C6, U+25EB, U+27E6 and U+27E7.
  The `stmarych.mf` size chains also give four complete brackets on each
  side (113–116 and 121–124). The following assembly pieces stay unmapped.
- [WASY metrics](https://mirrors.ctan.org/systems/texlive/tlnet/archive/wasy-type1.tar.xz)
  `wasy10.afm`, [wasysym.sty](https://mirrors.ctan.org/systems/texlive/tlnet/archive/wasysym.tar.xz)
  2.4 and [LaTeXML's WASY bindings](https://github.com/brucemiller/LaTeXML/blob/0db6f47ea859391f9099e6e25e7405afad8467bf/lib/LaTeXML/Package/wasysym.sty.ltxml)
  agree on the command identities at 11, 17, 31, 36–37, 44–45, 47 and
  49–51. These select the eighth note (metric spelling `eigthnote`,
  U+1D160), filled right triangle, diameter, two moons, three faces,
  bowtie, square and diamond. At 190 the Adobe Symbol name `arrowhorizex`
  and Apple Symbol assignment give the horizontal extension U+23AF.

Some published text fallbacks represent a whole object or an approximation.
The [Computer Modern source](https://mirrors.ctan.org/systems/texlive/tlnet/archive/cm.tar.xz)
in `symbol.mf` calls the zero-width `mapsto` at 55 a bar stub. LaTeX
`fontmath.ltx` adds a separate arrow and similarly joins the `romms.mf`
hooks at 44 and 45 to arrows. Each name stays unmapped in isolation.
The four `bracehtip` pieces at 122–125 cannot each denote a whole overbrace
or underbrace. The `bigdel.mf` double extension `vextenddouble` (13, 176)
is neither a combining stroke overlay nor a complete double bar.
In particular we do not use the whole arrows, brackets or U+20E6 from
`glyphtounicode-cmex.tex` for these parts. Explicit ToUnicode entries
retain their usual priority.

### Assembled TeX symbols

[Document extraction](../src/document_math.blood) can combine adjacent
codes into a single displayed symbol after ordinary Unicode lookup.
The ordinary and tagged page APIs preserve their per-code answers.
In document mode the unresolved components must have exact Type 1
Differences or embedded program names at their documented slots.
A declared mapping of a component prevents that recovery. An arrow
shaft must already decode to the required Unicode scalar. A partial
ToUnicode font still requires the gap option for secondary evidence.

| Components in display order (decimal slots) | Placement | Result |
|---|---|---|
| mapsto 55, arrowright 33 | Shaft at the bar's advance | ↦ U+21A6 |
| mapsto 55, minus 0, arrowright 33 | Minus overlaps the arrow by one sixth em | ⟼ U+27FC |
| arrowhookleft 44, arrowright 33 | Overlapping advances on one baseline | ↪ U+21AA |
| arrowleft 32, arrowhookright 45 | Overlapping advances on one baseline | ↩ U+21A9 |
| Brace tips 122, 125, 124, 123 | Joined centre and equal outer spans | ⏞ U+23DE |
| Brace tips 124, 123, 122, 125 | Joined centre and equal outer spans | ⏟ U+23DF |
| At least two vextenddouble pieces at 13 or 176 | Same column, successive drops of 0.575–0.61 em | ‖ U+2016 |
| CMEX top 118, one or more extensions 117, bottom 116 | Same column, first drop 0.56 em, then 0.575–0.61 em | √ U+221A |
| One or more contiguous LASY slot 58 glyphs in one show | Below overlapping text in the same text object | ﹏ U+FE4F |

For a radical, require a 1.056 em advance and an independently decoded
U+23B7 bottom. For a wave, the PDF and the LASY program must both name
`a58`. Require a 0.8333 em advance, a drop of 0.2–2.1 em and at most
64 pieces in the show. Use the painted baselines, including text rise
and one graphics translation per baseline. A leading `TJ` displacement
can move either show. The quote operators advance the line before
matching. The double quote also sets word and character spacing.
Word spacing affects code 32 only. For slot 58, character spacing and
intervening `TJ` adjustments must cancel between successive marks.
Spacing after the last mark changes the cursor only. Positive horizontal
scaling changes the width of the marks and their displacements.
A known advance of zero or less still positions the next mark, even
when the cursor is unsuitable for inferring a word gap. Require positive
overlap with a measured glyph in the preceding show. Its mapping must
contain a scalar outside the Unicode `White_Space` property. Allow a millionth
of an em for edge rounding. Neither an unknown width nor a gap between
letters establishes overlap. The low line is a display convention.
A verified CMEX10 CFF charset and custom encoding can also supply brace parts.

The [Unicode charts](https://www.unicode.org/charts/) identify these
symbols. The geometry follows the TeX constructions described above.
This display heuristic compares the positions from §§9.4.3–4 and the
declared widths of known math faces. It allows rounding, slight overlap
in a vertical stack and the negative thin space between a hook and arrow.
An adjacent up or down double-arrow tip can block double-bar recovery.
Long braces can span text objects when connecting rules interrupt text.
The rule graphics themselves are not validated.

All pieces need the same effective horizontal and vertical sizes, stream
and compatible upright coordinates. Compare the painted baselines after
rise. Apply positive horizontal scaling to advances and adjustments alike.
Only adjustments and empty strings may intervene. Resolve the face through
the [decoded font name](#indirect-font-names). A named CMSY mapsto bar
with explicit zero width retains its cursor across shows. It cannot
establish a word gap. Character spacing still moves the cursor and a
following `TJ` can cancel it. Word spacing applies only to code 32.
Reencoded parts require equal horizontal and vertical sizes.

Compare effective sizes to a relative tolerance of 10⁻¹². Treat a
placement within 10⁻⁹ em of a boundary as lying on that boundary.
For example, the stack accepts both 0.575 and 0.61 em. The mapsto
shaft must miss the bar's advance by strictly less than 0.003 em.
This keeps equivalent decimal scales and translated endpoints stable.

Clipping reordering or 4,096 candidate positions skip assembly. On pages with replacement scopes only uncovered
wave runs and verified reencoded Latin Modern double bars remain eligible.
A bar can use a positive uniform text matrix scale. Its width must be
within 0.003 em of 0.556 em. Every piece must use the same PDF code.
Even a zero-code ActualText boundary between pieces blocks the join.
A matched page keeps stream order. One source record remains per piece. The first
record owns the resulting scalar, the other code records are mapped with
empty spans, and internal layout breaks disappear. Both the original
mapping and the final formatted text must fit the scalar budget.
See the [worked examples](specification.md#assembled-tex-symbols).

### TS1 Type 1 names

[CM Super](https://ctan.org/pkg/cm-super) in `cm-super-ts1.enc` assigns
`recipe` and `gnaborretni` at 147 and 149. [LaTeX](https://ctan.org/pkg/latex-base)
in `ts1enc.def` binds these positions to `textrecipe` and `textinterrobangdown`.
Its `tuenc.def` gives U+211E and U+2E18. The same exact [Type 1 slot policy](#additional-tex-pairs)
applies in a validated program or explicit Differences. A declared
ToUnicode hit still wins in the [example](specification.md#tex-math-slots).

## Tagged page text

[`visceral.page_text.extract_tagged(reader, index, limits)`](../src/tagged_page_text.blood)
consumes [marked events](specification.md#marked-content) through EOF and sends every
ordinary instruction to the same [run assembler](text-runs.md). A mark cannot interrupt
a path or cross a text object boundary. All font, string and graphics checks still
apply inside replacement text.

By default, a Type 0 font requires an embedded ToUnicode map and an explicit
`/Encoding /Identity-H` on the resolved dictionary. The name may be indirect.
Each decoded showing string must contain complete two-byte codes (§9.7.5.2).
Pairs cannot cross strings in a `TJ` array. Unicode comes from ToUnicode, including
its usual unmapped and out-of-codespace outcomes. An explicit option enables
[additional composite mappings](#adobe-cid-maps).

With `fonts.allow_pair_encoding`, a Type 0 font with ToUnicode can use
an [embedded horizontal encoding](../src/encoding_stream.blood) (§9.7.6.2).
The stream and program must agree on a CMap name. The stream dictionary
requires `/Type /CMap` and a name for `/CMapName`. Both may be indirect.
`/WMode` must be integer zero or absent. Null, including a reference
resolving to null, has the same effect as omission. All metadata references
share the font loader's hop limit for this stream. In the program,
a literal `/UseCMap` as the value of `/CMapName` names the resource.
The `/UseCMap` dictionary entry and `usecmap` operator request inheritance
and remain unsupported. Read decimal CMapType, WMode, codespace and CID
operands by value, allowing leading zeroes and a single sign. Reject
negative values and real numbers. The same rule applies to both dictionary
capacities (1–100) and to the nonnegative PostScript integer
`/Supplement` (0–2147483647) in either form of `/CIDSystemInfo`.
The Encoding accepts literal or hexadecimal strings for `/Registry` and
`/Ordering` in either form. These strings are inert. ToUnicode retains its
separate unsigned syntax and literal metadata strings. Require CMapType 1,
one full 0000–FFFF codespace, disjoint `cidchar` or `cidrange`
assignments in any order and 16-bit CID destinations. Reject external and inherited
maps. The stream consumes the same encoded and cumulative decoded
budgets as ToUnicode. The encoding determines pair boundaries only.
CID advances and Adobe collection fallback do not apply. The [test](../tests/specification/encoding_stream_tests.blood)
maps 0041 to CID 23 and obtains X from the ToUnicode entry for 0041.

Membership follows §14.6.3 independently at each nesting level. A sequence
containing a clipping object and no visible object includes its clips and
forbids `q` and `Q` inside it. With visible content, ordinary `7 Tr` text and paths ending
in `W n` or `W* n` fall outside the sequence. Excluded text still maps normally.
Invisible `3 Tr` text and constructed paths ending in plain `n` always belong.
A redundant `n` or [bare `S`](specification.md#path-instructions) with no current
path contributes no graphics object and leaves
the replacement range and clipping membership unchanged. Modes 4–6
paint as well as clip and count as visible, as do painted paths. The rendering
mode and selected font persist across text objects. Each `q` saves both for `Q`.

A text show with no decoded character bytes neither paints nor clips (§§9.3.6,
9.4.3). This includes escaped line continuations. Each show keeps its run ID
and usual budgets. Empty strings and adjustments keep their source records.
An empty array has no records. A nonempty code counts even when Unicode
mapping fails.

For replacement ranges, a `TJ` with any code owns all its records, including
adjustments and empty strings. This is a local provenance convention. In a
mixed sequence, shows without codes cannot set either endpoint of the range.
Their records stay inside when they fall between members. In a sequence
without excluded clips the entire record range remains intact.

In the original, redistributable
[`empty-text-show` example](../tests/specification/content.json), the mode 7
array `[() -3 <>]` between two visible strings contributes three records.
At the end of the 98-byte stream the replacement `X` covers all seven records.
Adding a character to the final string would split the replacement and cause `Disjoint`.

Only `3 Tr` affects Type 3 glyphs (§9.3.6). The reader uses the resolved
subtype at each show and counts Type 3 text in other modes as painted for
membership. It does not render or inspect glyph programs. The original mode
still applies when switching fonts. A text object that has entered modes 4–7
must stay in those modes until `ET`. Marked-content failures still take
precedence over a pending font error.

In the original, redistributable [Type 3 example](../fixtures/synthetic/type3_marked.blood),
the 76-byte fragment shows `AB` at [35,39) in mode 7 and `CD` at [62,66)
in mode 0 with an ordinary font. The resulting text is `BADC`. Replacing
the tag with inline `ActualText` of `X` covers records [0,4). If both
fonts use mode 7, only the second show clips, giving `BACD` or `XCD`.

A form inherits both the selected font and its rendering mode. Returning restores both.
Visceral treats [shading paint](specification.md#shading-paint) as visible in
pages and Forms regardless of text rendering mode. This follows the painting
semantics of §§8.2 and 8.7.4.2. The list in §14.6.3 omits shading. It emits no text or run. Neither
page reader resolves the shading dictionary or draws the gradient.
Every `Do` counts as visible in the enclosing sequence, including an image
or an empty form. A [mark inside the form](../tests/specification/form_clip_tests.blood)
uses only the objects executed inside that mark. Instruction order determines
membership even when returning to a smaller decoded byte offset.

In the [empty form show example](../tests/specification/form_empty_show_tests.blood),
the caller shows `AB`, executes a form containing `7 Tr BT [() -12 <>] TJ ET`,
then shows `EF`. The form contributes records [2,5) and no glyphs.
The caller’s `ActualText` emits `X` for records [0,7). Replacing `<>` with
`<43>` creates an excluded clip and fails with `Disjoint` at byte 26.

In the [painted form example](../tests/specification/type3_form_tests.blood),
the page and the form each bind `/F`. The form inherits Type 3, then selects
its own Type 1 at `7 Tr`. Only the Type 3 shows paint. The repeated calls
and returns give `BACDBAEFBABACDBAEFBA` under `ReversedChars`.

The [dash reset example](../tests/specification/type3_form_tests.blood) calls
the same form twice with RGB fill and CMYK stroke. The first mark contains
an empty Type 3 show and the Type 1 clip `CD`, so it yields `DC`. After `Q`
restores both colours and the inherited font at `7 Tr`, the painted `AB`
in the second mark reverses and the clip `EF` stays in order. The two calls
occupy decoded bytes [104,295) and [295,486). With the caller's final `AB`
at [95,99), the result is `DCBAEFDCBAEFAB` using two font bindings.

The original redistributable [marked-clipping example](../tests/specification/marked_clip_tests.blood)
ends at byte 68. It keeps `AB` at [35,39) in authored order and reverses `CD`
at [54,58), giving `ABDC`. With an inline `ActualText` value of `X` in place of
the reverse tag, only the last two records are covered and the result is `ABX`.
One replacement has one record interval. If an excluded show would split that
interval, the selection fails with `Disjoint` and returns no partial text.

The decoded tag `/ReversedChars` on `BMC` or `BDC` reverses character
codes **within each show string** (§14.8.2.3.3). This includes `Tj`, both quote
operators and each string of `TJ`. Strings, adjustments and operators stay in
stream order. Nested occurrences apply once. A one-code string stays unchanged,
even when a writer positions every glyph separately in visual order. The reader
does not infer bidirectional layout or check the writer's restriction on interior
spaces.

After successful extraction, records follow the resulting code order, including
misses. Each record still addresses its original string and its original bytes
in `out.codes`, so code offsets can decrease. Scalar ranges follow the output.
An expansion such as `fi` stays intact. The pass skips covered records and
leaves replacement strings untouched. It visits records in order and reorders each
eligible string in place. The source cap bounds show and scope counts. The
marked depth cap bounds the active stack.

The original, redistributable [example](../fixtures/synthetic/reversed.blood)
ends at byte 97. The codes `0021`, `0022` and `0023` map to `A`, `fi` and `B`.
The string at [30,40) gives `fiA`. The array gives `ABBfi`, then an unmarked
string gives `Afi`. The [reference](../tests/differential/reference.py) applies
the clause to pypdf's raw operands. [Parser tests](../tests/specification/reversed_tests.blood)
and [generated arrays](../tests/fuzz/reversed_tests.blood) check provenance,
limits and order.

For a named `BDC`, [resolve](../src/named_properties.blood) the decoded
name in `/Resources/Properties` (§§7.8.3, 14.6.2). Use the effective page
resources, including inheritance. A form with its own resources uses only
those bindings. A form without resources uses the page resources. Direct
and indirect dictionaries, indirect strings and packed objects are supported.
Only the selected property list and its top-level `/ActualText` are interpreted.
A missing or null `/ActualText` leaves ordinary scope handling intact, including
`ReversedChars`. Optional content visibility is outside this extraction profile.

A direct or indirect null category or property list counts as absent.
The decoded name offset identifies an unbound or dangling reference
(`NamedProperties`), wrong value type or stream (`MalformedProperty`),
load failure including cycles (`PropertyLoad`), or named-property budget
failure (`PropertyLimit`). A dangling string reference fails even though an
explicit null string field is absent (§7.3.9). Extraction fails atomically.

A `/Span` with inline or named `/ActualText` emits its text once (§14.9.4). This includes
graphic-only scopes. The document profile also enables `allow_figure_actual_text`
for `/Figure` with the same replacement, membership, nesting and scalar rules.
An empty value suppresses the covered text. Adjacent
replacements concatenate across horizontal gaps. In the document profile,
explicit advances and qualifying vertical baseline changes put a line break
before the replacement, including when the scope starts with empty shows
or has no records. The [text string decoder](../src/actual_text.blood)
uses UTF-16BE after an initial `FE FF`, including surrogate pairs, and PDFDocEncoding
otherwise (§7.9.2.2, Table D.2). Undefined bytes, malformed UTF-16, Unicode language
escapes, other tags with `ActualText` and nested replacements
fail explicitly. Ordinary marks can nest. The call does not traverse structure trees.

Use `out.text.scalars` for the complete result. Each `out.replacements` entry links
three half-open ranges in content order.

| Field | Range |
| --- | --- |
| `source` | Inline string including delimiters or named `BDC` operand including the slash in `page.decoded.bytes` |
| `records` | Covered entries in `out.text.records`, possibly empty |
| `scalars` | Replacement in `out.text.scalars`, possibly empty |

For a named replacement, `property` is a zero-based index into
`out.property_sources`. Each entry identifies the terminal object containing
the string (`owner`). The `spelling` range includes its delimiters in file
bytes or in the decoded object stream identified by `packed` when present.
Inline replacements have `property = None`.

The [named example](../fixtures/synthetic/named_properties.blood) reaches EOF
at byte 62. A layer leaves `A` intact. The name `/P#31` at [35,40) selects
object 6, whose string bytes `fe ff 00 66 00 69` replace `B` with `fi`.
[Concrete tests](../tests/specification/named_properties_tests.blood) and
[generated bindings](../tests/fuzz/named_properties_tests.blood) check scope,
provenance and failure positions.

Covered codes retain their original font, code bytes, source, object and run.
Their outcome is `Covered`, with an empty scalar range at the end of the
replacement. Adjustments and empty strings retain their outcomes. The scalar
limit counts only emitted text. Marked and replacement errors carry decoded byte
offsets. Instruction indices count ordinary events. Extraction errors keep their
original piece indices.

The [original example](../fixtures/synthetic/tagged_page_text.blood) is
redistributable. At EOF (byte 95), `00 21 00 22 00 21 00 21` yields `AfiA`.
The string at [39,53) supplies `fe ff 00 66 00 69` and covers records [1,3).
The [reference](../tests/differential/reference.py) checks the raw fragment against
pypdf. [Parser tests](../tests/specification/tagged_page_text_tests.blood)
and [generated scopes](../tests/fuzz/tagged_page_text_tests.blood) check output,
provenance and rejection.

## Adjustment-only clipping and large figures

Some marked table cells save the graphics state inside the mark and
restore it after the mark ends. The document profile enables
`allow_adjustment_clip` for a rectangle, clip, path end and positioned
text containing only a single numeric `TJ` adjustment. Paragraphs need
an integer nonnegative MCID. A language span also needs its direct
`Lang` string. A pagination artifact must identify the top header or
bottom footer. Between the positioning matrix and the adjustment, a
nonstroking gray (`g`) or [RGB change](../tests/specification/rgb_clip_tests.blood)
(`rg`) can set the colour without painting anything (§8.6.8, Table 74).
The operator reader checks component count and range. The parser executes
the saves, adjustments and restores, retains the adjustment spans and
checks that the graphics stack balances. A string in the array does not
qualify. See the
[control cases](../tests/specification/research_content_tests.blood)
and the [equivalent outside save](../tests/fuzz/research_tests.blood).

The document profile enables `allow_large_form_xobjects` for a single
direct `Resources/XObject` dictionary in a framed Form with a direct
integer length. This permits up to 8,192 short names with indirect
reference values. Every decoded key must be unique, including unused
entries. The active Form indexes the bindings once. Each `Do` still
resolves its target and checks the current path for recursion.
`ordinary_programs` keeps both ordinary invocation attempts and decoded
streams at 4,096 each. Descendants of a validated large Form can use the
remaining page allowances of 24,576 calls and 24,576 streams in total.
The existing depth, byte, code and output limits still apply.

## Embedded math symbols

The [symbol cases](../tests/specification/research_glyph_tests.blood)
cover three assignments. A checked WASY9 or WASY10 Type 1 subset can
fill a ToUnicode gap at slot 35 named `Circle` with U+25CB. The CFF
symbol face AdvP4C4E74 uses `C3` for U+2217. CMEX10 uses U+23D0 for
`vextendsingle` when an explicit PDF encoding selects the name and the
custom CFF encoding confirms it at native slot 12 or 175. Reduced AMS
subsets must retain the exact CMEX10 notice and Medium weight if they
omit the version, family and full name. The extractor preserves each
vertical extension piece as a separate scalar.

## Local limits and checks

The reader charges each page stream and form occurrence against the same stream,
encoded and decoded allowances. The text step caps all decoded source bytes at
1 MiB by default and applies the remaining capacity before expanding each form.
The whole-document profile allows 16 MiB of combined decoded source per page,
1 MiB of code bytes, 1,048,576 pieces and 1,048,576 output scalars.
The playground accepts PDF files up to 32 MiB for full-document extraction
and 8 MiB for page inspection.
The default selection allows 4,096 attempted invocations and 32 active forms, with
[lookup limits](xobjects.md#result-and-limits) per call. An explicit stack
holds suspended callers. Run limits allow 256 distinct scoped names,
262,144 decoded code bytes and 262,144 pieces. Unicode output defaults to
1,048,576 scalars. `limits.fonts` bounds unique fonts, object loads, individual
map streams and their combined decoded size. The first unbound name in each
page or form frame loads its resource path. Subsequent names in that frame
share the parsed owner of the `/Font` dictionary. Returning from a form
restores the caller's resources. Only bindings for the same resource owner
and name are reused across invocations. The [nested example](../tests/specification/form_font_tests.blood)
selects three different fonts named `/F` and a fourth named `/G` after the
inner form returns. Repeating the outer call still uses four bindings.
Graphics state checks use the same 127-byte decoded name bound and
`limits.fonts.load` per indirect edge. A separate cache holds at most
`limits.runs.bindings` scoped state names, including unsuccessful lookups.
It consumes no font slots. A `gs` with no current selection skips lookup.
Each new font uses its validated dictionary for encoding checks.
Indirect fonts, encodings and descriptors still have their own bounded lookups. Tagged extraction defaults to
64 nested marks, 256 nodes per inline or selected property dictionary and
4,096 replacements. Named keys allow 127 decoded bytes. `limits.properties`
defaults to 4,096 loader lookups across the page (including aliases and
object-stream dependencies) and 1 MiB of retained string bytes. Each load
has an 8 MiB window and the remaining default resolver limits. Repeated
uses of a decoded key under the same resource owner share the lookup and
string storage. Each occurrence charges the replacement and scalar limits.
Each call starts fresh.

The [examples](../tests/specification/page_text_tests.blood) check that the
25-byte stream in `mapped.pdf` consumes through EOF and maps `<21>` at [15,19)
to `fi`. The [generated two-page file](../fixtures/synthetic/page_text.blood)
and mixed `page-text` fragment are original, redistributable test inputs. The
reference checks the fragment's operators and raw codes. Blood checks the
handwritten scalar sequence, two embedded misses and adjustment separately.
See [finite coverage](../tests/verification/README.md#page-text-refinement)
and [generated font switches](../tests/fuzz/page_text_tests.blood).

## Document font marks

These are local recovery rules under ISO 32000-1 §§9.6.5, 9.6.6.2,
9.7.4–5, 9.9 and 9.10.2. The standard gives no general Unicode meaning
to an Identity CID, a decimal glyph label or an image mask.

* With `allow_type3_drawings`, a single-slot pdfTeX Type 3 font can
  supply U+2709 ✉. Require the .01204 matrix, indirect width 83.06,
  box [−2 −2 86 60], /a0 encoding and CharProc. Verify the complete
  [87 × 62 drawing](../fixtures/synthetic/font_marks.blood), including
  the four-pixel frame, diagonal flap, mask polarity and graphics wrapper.
  A changed sample leaves the code unmapped. A declared ToUnicode map wins.
* With `fonts.allow_cff_aliases`, a tagged HelveticaNeueLTCom-Roman
  Type1C subset with flags 4, matching Name INDEX, BaseFontName and inert
  /FSType 4 def metadata can confirm [private names](../src/cff_aliases.blood).
  Require both an exact Differences name and custom charset membership.
  The reviewed drawings include the blank /g3, a 357-unit round /g115
  bullet and Latin letters and punctuation. No other numeric suffix is
  interpreted. For example, /g040 cannot stand in for /g40.
* With the same option and `allow_adobe_cid`, horizontal Adobe-Identity-0
  can use a matching JansonTextLTStd-Roman CIDFontType0C subset with
  flags 6. Check the descriptor, CFF name, ROS and original face, then
  [follow the charset](../src/cid_marks.blood) to both CID 1 and CID 114.
  Require a blank 259-unit glyph and a 519-unit bullet with 337-unit
  stems and four quarter curves. Only those CIDs map to U+0020 and
  U+2022. Require a single font dictionary, format 0 charset and FDSelect.
  Unsupported evidence retains the composite error. Stream limits and
  filter failures remain errors. This check does not run a Type 2 interpreter.

## Embedded Identity fonts in document text

Under §§9.7.4–5, 9.9 and 9.10.2–3, Adobe-Identity-0 alone supplies no
Unicode values. With `allow_adobe_cid`, document extraction retains
complete Identity-H or Identity-V codes as `MissingMap` if the Type 2
descendant, names, explicit identity GID map and embedding agree.
This preserves other text and reports the unresolved codes. An odd byte
still fails. The tagged and ordinary page APIs retain their stricter rules.

With `allow_tounicode_gaps`, two horizontal cases can use an embedded
TrueType program. Both require matching parent, descendant and descriptor
names, Adobe-Identity-0 and identity CID-to-GID selection. Each recovered
record has `gap_source = .Some(.TrueTypeProgram)`. Explicit hits win.

* A wrapped full two-byte codespace with no mapping blocks needs
  `fonts.allow_codespace_only` and a validated [Unicode inverse](../src/identity_program.blood).
  The checked `maxp` and `cmap` tables must describe 2–4,096 glyphs and
  matching, one-to-one BMP ranges in formats 4 and 12. Aliases, private
  use, surrogates and missing assignments cannot supply text. For a
  map declaring only `0020` as space, the same check is deferred until
  an uncovered miss. Space keeps its declared value.
* [Reviewed math slots](../src/composite_math.blood) apply to particular
  subsets without embedded `cmap` or `post`. Cambria Math 6.99 can fill
  in-range gaps for script digits, five italic letters and a dot operator.
  Symbol Proportional BT revision 0x00010001 can supply Greek chi when
  ToUnicode is absent. Both checks require the subset name, descriptor
  flags, font revision, table bounds, checksums, metrics and simple-glyph
  header. These fields do not uniquely identify an outline. A different
  font with identical evidence could produce a wrong character.

Font data is bounded by the selected font stream limits. The parser reads
inert tables and never executes hint programs. See the [examples and
limits of verification](specification.md#document-font-evidence).

## Adobe CID maps

Set `page_text.Limits.allow_adobe_cid` for tagged or document extraction. The
[implementation](../src/adobe_cid.blood) reads the selected Type 0
dictionary's exact decoded Encoding name, including an indirect name.
A supplied ToUnicode map takes priority for every code. Gaps, codespace
misses and errors in that map never select an Adobe collection table. The ordinary
`extract` call continues to reject composite fonts.

ISO 32000-1 §§9.7.5.2 and 9.7.6.2, Tables 118–121, specify the encoding
and code boundaries. Start each decoded showing string afresh, including
each member of a `TJ` array. Preserve the original code bytes, string span
and scalar range in the output. The font's `encoding` follows selections
through cached fonts, saved graphics state and forms.

| Encoding | Code bytes | CID source |
| --- | --- | --- |
| Identity-H or Identity-V | Two, high byte first | The unsigned pair |
| 90ms-RKSJ-H | One for 00–80 and A0–DF. Two for 81–9F or E0–FC followed by 40–FC | Adobe's Microsoft CMap |
| 90pv-RKSJ-H | The same plus single bytes FD–FF | Adobe's Macintosh CMap |

Without ToUnicode, §9.10.2 maps each CID through the Adobe registry and
ordering named by the one CIDFont descendant. The collection lookup accepts only
`CIDFontType0` or `CIDFontType2`, the registry string `Adobe`, and ordering
`GB1`, `CNS1`, `Japan1` or `Korea1`. Both RKSJ names require Japan1. The array, descendant,
CIDSystemInfo and descriptor can be indirect. The names inside the
descendant, registry and ordering strings, and nonnegative integer supplement
must be direct. Font names never supply a mapping. Identity also requires
a matching descriptor and a framed, nonempty embedded FontFile2 or
FontFile3 stream of the appropriate kind under the font load and encoded
limits. This establishes embedding evidence only. No outlines are decoded.

The [pinned Adobe tables](adobe-cmaps.md) cover cumulative
[GB1](https://github.com/adobe-type-tools/Adobe-GB1),
[CNS1](https://github.com/adobe-type-tools/Adobe-CNS1),
[Japan1](https://github.com/adobe-type-tools/Adobe-Japan1) and
[Korea1](https://github.com/adobe-type-tools/cmap-resources/tree/f5cf3bca7fdfeaceb77aa82847e974f2306c20b4/Adobe-Korea1-2/CMap) supplements.
Restrict each lookup to the declared supplement, at most GB1-5, CNS1-7,
Japan1-6 or Korea1-2. The three Korea1 supplements end at CIDs 9332,
18154 and 18351 respectively. Later supplements retain the older assignments
(§9.7.3). Missing assignments, CID zero, private-use and replacement values
stay `Unmapped`. A mapped sequence, including any variation selector, counts
against the scalar budget in full. Invalid boundaries fail the page, even
under ActualText. Missing evidence fails selection.

The [original synthetic examples](../tests/specification/adobe_cid_tests.blood)
start at decoded byte zero. In `BT /F 9 Tf <0F06041A> Tj ET`, Identity-H and
GB1 give CIDs 3846 and 1050, producing 西北, with both records linked to
[11, 21) and EOF at 27. In `BT /F 9 Tf <418141> Tj ET`, 90ms-RKSJ-H
produces CIDs 264 and 634, yielding A、 with source [11, 19) and EOF at 25.
The [reference checks](../tests/differential/reference.py) use pypdf for
both strings and the Microsoft codec. GB1 meanings come from Adobe's
published CID table. The checks compare the expanded assignments and
holes against independent digests for GB1, Japan1, Korea1 and both RKSJ maps.

The document profile also accepts unfiltered inline images with an explicit
sample depth and device colour space, or a named Indexed colour space
with a device base and a byte-string or internal stream palette. Explicit `ImageMask false`
and default `Decode` arrays are equivalent to omission (§8.9.5.2). Each
device component takes a pair from 0 to 1. Indexed samples use one pair
from 0 to 2^BPC − 1. Check these after reading all keys. Each row is rounded
up to bytes independently. The parser resolves named resources using the
page's shared property lookup budget and consumes exactly the sample extent.
The inline operand may spell a device as a name or a singleton array
such as `/CS [/RGB]`. Nested arrays, extra entries and resource aliases
inside the array fail before any sample bytes are consumed.
A device colour space can be named through the resource dictionary.
A full device name or singleton array there uses the same channel count
and default Decode pairs as the direct device operand. Only the inline
operand may abbreviate a device name. The shared budget covers the
resource dictionary, the binding and any indirect array element.

In a named Indexed resource the family, device base and maximum index
may be indirect. Each lookup and alias uses the same budget. Only a
terminal `/Indexed`, a full device name and an integer from 0 to 255
are accepted for these three elements.
The base name may appear alone or in a singleton array (§8.6.3).
Both the array and its name may be indirect. An empty name, `/I` and
`/Indexed` require a matching resource definition. Literal and hexadecimal
palettes, direct or indirect, must contain exactly (maximum index + 1)
times the base component count in decoded bytes. An internal stream
requires valid framing and no external file. An indirect `/F` must resolve
to null within the lookup budget. An absent, free or stale target counts as null. The reader does not decode stream
pixels or search the sample data for an EI token.
See the [framing cases](../tests/specification/inline_image_tests.blood).
