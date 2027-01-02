# Visceral playground

Choose or drop a PDF to [compare full-document text with PDF.js](https://visceral-playground.vercel.app/#text-race)
or [race the two byte scanners](https://visceral-playground.vercel.app/#compare).
Files stay in browser memory. There is no upload endpoint or analytics.

## Build offline HTML

Run `make playground` from the repository root. Open `build/playground/index.html` directly in a recent browser and press **Play walkthrough**. The file includes six sample PDFs, the page preview, the Blood WebAssembly module and the interface. You can copy it to another machine. Files stay local.

The build needs Python 3.12+, [Blood 0.0.28](https://github.com/anomalyco/blood/releases/tag/v0.0.28)
and LLVM’s `wasm-ld`. Set `BLOOD_WASM_LD` to the linker path if necessary.
The builder also checks for the linker bundled with Rust when `rustc` is available.
The first build also uses curl to fetch [pdf-lib 1.17.1](https://www.npmjs.com/package/pdf-lib/v/1.17.1).
The builder checks the npm archive against its pinned SHA-256, caches it under `build/` and embeds
the library with its MIT license. The browser needs WebAssembly and Web Workers.
The builder also verifies the SHA-256 of [PDF.js 6.5.438](https://www.npmjs.com/package/pdfjs-dist/v/6.5.438)
and embeds its Apache 2.0 license. It scopes the two modules in one classic worker
so the PDF.js local message port works from a file URL. No server is required.
The walkthrough and page inspector use Blood for Flate decoding. Only the scan
race prepares local PDFs with pdf-lib and the browser’s DecompressionStream.

## Walkthrough

Pause or step through the 44 bytes behind the greeting in [hello.pdf](../fixtures/synthetic/hello.pdf).
The slash in `/F1` starts a name. The space in `(Hello, Blood!)` belongs to the same string.
The [Blood scanner](../src/plain.blood) produces ten tokens. Each highlighted piece comes from its actual byte marks.
The string step shows the [literal reader](../src/literal.blood) output as ASCII for this greeting.

**Choose a font** compares the highlighted `/F1` with `/F#31` from the synthetic `escaped-font-name` example.
The [Blood name reader](../src/name.blood) gives the same bytes, `46 31`, for both. Each bracketed range
starts at the slash in its own input and excludes the following space. The Wasm bridge returns the end
offset and decoded count in two 32-bit fields and collapses errors to zero for these fixed samples.
The lesson checks agreement before playback.

Expand **Inspect the two source streams** below the instructions. Select a range to open the raw file at its first encoded byte.
The [worker](engine.js) supplies the known object 5 index offset and filter for each sample.
The [Blood loader](../src/loader.blood) parses the dictionary and length, checks the stream and object
endings, and passes the encoded range to the [decoder](../src/streams.blood).
It verifies that the 44 unfiltered bytes and 52 compressed bytes decode to the same 44-byte greeting.
The lesson uses the Flate result. Encoded ranges and exclusive stream and object ends come from Blood. The [stream bridge](bridge/web.blood)
is specific to these nonempty samples and treats zero output as a failed read. The native API also accepts empty results.

The page preview is a pre-rendered detail from hello.pdf. The [lesson](tour.js) explains the meanings of its five commands.
The [Wasm bridge](bridge/instructions.blood) feeds the scanner's marks to the [Blood assembler](../src/instructions.blood).
The walkthrough highlights the emitted operands and keyword and shows their zero-based, inclusive byte
positions. It stops on unexpected tokens or offsets. A separate offset buffer allows even a
one-byte `q` to emit its offset and the separator 255. The bridge accepts at most 255 input bytes.
Expand **Explore graphics state, matrices and colours** to select each instruction in a second
synthetic example. Follow `re W n` between the two matrices to see the rectangle, pending clip
and end of the path. After `Q`, select the RGB fill (`rg`) and CMYK stroke (`K`). The interface
highlights the emitted spans and supplies the explanations. The [restricted scanner](../docs/specification.md#plain-tokens)
cannot supply signed or decimal operands, starred operators like `W*` and `T*`, quotes or arrays for `TJ`. The scan mode measures tokenization or classification alone.
The [page inspector](#inspect-bytes) resolves supported simple fonts and shows extracted text. It does not render pages.

To regenerate [the page preview](hello.png) from the original fixture, run from the repository root with pypdfium2 5.16.1 and Pillow installed.

```python
import pypdfium2

pdf = pypdfium2.PdfDocument("fixtures/synthetic/hello.pdf")
pdf[0].render(scale=4).to_pil().convert("L").save("playground/hello.png", optimize=True)
```

## ToUnicode example

In the walkthrough, expand **How a character code becomes Unicode**. This standalone decoded stream
is separate from the greeting. Enter one to four hex bytes. Blood WebAssembly reads the sample and
returns either a miss, an out-of-codespace result or the Unicode scalars and a highlighted byte span.
Try `0022` and `22` to see why width matters. The UI uses the browser's fonts to display the scalars.
With `0022`, switch from **Empty blocks · strict** to **Empty blocks · compatibility**.
The same bytes change from a rejection to U+05D3 with `<0022> <05D3>` highlighted at [104, 117).
This selector affects only the lesson. The page inspector keeps strict parsing for uploaded files.
Select **BMP identity · scalar rows** and enter `03B2` for β. Try `D800` for an unmapped
surrogate or switch to **BMP identity · strict** to see the original rejection.
With `0022`, both CIDSystemInfo variants yield `fi` at different source offsets.
Switch **256 dict** from strict to compatibility to allow the larger wrapper.
The reader marks `<0022> <03C0>` at [242, 255) and shows π. Code `0023` remains unmapped.

Switch **Font path** from strict to compatibility to read Ω from `<0022> <03A9>`
at [259, 272). The path is part of the sample name. The browser opens no font file.
**Spaced font name** shows the same mapping at [272, 285) after the longer
resource name. The strict reader rejects its embedded space.
For **Short currentdict**, enter `41`. The strict reader rejects
`currendict` in the trailer. Compatibility mode accepts this spelling
and highlights `<41><03A9>` at [124, 134). Both this example and **Spaced
font name** use [legacy wrapper handling](../docs/specification.md#legacy-cmap-wrappers)
in compatibility mode.
The [offline check](test_browser.py) covers these settings, a sequential interval, an explicit array,
a surrogate pair and missing or invalid codes.

## Cross-reference stream rows

Expand **Where is an object stored?** and select an object number to highlight
its decoded bytes. The [Blood bridge](bridge/xref_streams.blood) parses the
displayed dictionary and reads four rows in a separate synthetic stream.
The example exports 32-bit fields, uses unescaped names and accepts up to
four rows. Set `/Size` to 8 to see objects 8 and 9 disappear from the list
while the decoded bytes stay visible. It shows an object stream number and index without decoding
the compressed object. Uploaded files are separate from this example.

**From the footer to the catalog** loads the entire 610-byte [greeting](../fixtures/synthetic/hello-xref.pdf)
through Blood. The offsets refer to the original file. Flip one bit in the Flate
checksum to see the entire index disappear. This separate example allows one
revision, 32 entries, 1 KiB of encoded and decoded index bytes each, a 4 KiB
file and plain names. It does not inspect uploads.

**Open a page inside an object stream** uses the complete
[packed greeting](../fixtures/synthetic/hello-packed.pdf). The Wasm reader
shows the encoded file range, the catalog’s decoded range and the page
content. Switching the catalog slot discards the page. This fixture-only
example allows a 4 KiB file, one revision, eight members, 1 KiB of encoded
and decoded object stream data, one page and one 256-byte content stream.

## Compressed objects

Expand **Read a compressed object** to select either member of the
[greeting with compressed objects](../fixtures/synthetic/hello-objects.pdf). The
[Blood bridge](bridge/object_streams.blood) uses its known xref address,
loads both streams, decodes Flate, and reads both type 2 rows against one
[object stream table](../docs/object-streams.md). Choose 7 0 R for a dictionary
or 8 0 R for its subject string. **7 0 R · offset before space** changes the
second decoded offset from 8 to 7. The member now starts with a space at
byte 15 and the dictionary still starts at byte 16. The highlighted bytes belong to the decoded
stream. The offline lesson uses ASCII for these literals, a 64-byte decoded
limit and two ten-byte previews. Uploaded PDFs use a separate path.

## Follow an indirect reference

Expand **Follow an indirect reference** below the walkthrough. A separate synthetic fragment and a
[supplied index entry](bridge/resolver.blood) exercise the [Blood resolver](../src/resolver.blood).
Switch from `29 4 R` to `29 3 R` to see why an old reference gives null. Blood returns the byte ranges
used for highlighting or the stale-generation result. This Wasm example accepts a numeric body and at
most 255 bytes so its four offsets fit in bytes. It does not read the xref table of uploaded files.

## Page order

Open **How does a PDF set page order?** below the walkthrough. This separate
[three-page example](../tests/specification/page_tree.txt) has a nested branch.
Reverse the root’s children to move the last page to the front. Select a page, parent,
rotation owner or resource owner to inspect its dictionary and half-open byte range
in the displayed ASCII fragments. Stream references appear as text.

The [Wasm bridge](bridge/page_tree.blood) parses the selected dictionary bytes and calls
[the catalog adapter](../src/page_objects.blood) and walker. The [test index](../tests/integration/page_index.blood)
supplies the known fragment identities and two stream dictionaries. The example shows
the ordered stream references without reading their payloads. The bridge encodes just
three descriptors, small references, quarter turns from −1 to 1 and up to two streams per page.
For local files, the [inspector](#inspect-bytes) uses the Blood file reader. The scan race uses pdf-lib.

## From instructions to characters

Open **How do text instructions become characters?** and select a piece. The [Wasm lesson](bridge/runs.blood)
reads [two simple fonts](../docs/text-runs.md#example) or
[Type 0 · Identity-H](../docs/text-runs.md#identity-h-example) through the pipeline, run assembler
and extractor. Select the ligature to see both bytes of `0001`, or select `s` and `h` to see two
codes from the same hex string. Adjustments and empty strings have their own source ranges.
Select **Text after an empty path** to see why two consecutive `n` operators
leave the earlier font selection in effect. **Text after an empty stroke** shows
the same selection across two bare `S` operators. The highlighted `(A)` maps to α.
This lesson supplies synthetic font bindings and maps. Its fixed interface accepts at most 128 source
bytes, ten decoded bytes, seven pieces and two scalars per piece. Run numbers start at one in the browser.

## Why does 7F print a bullet?

Open the [WinAnsi example](../docs/winansi.md#price-example) and select a hex byte.
The [Wasm bridge](bridge/winansi.blood) reads the fixed string and looks up each byte in a
nonsymbolic Type 1 font with no ToUnicode map. Each row returns one scalar and the two source
digits that produced it. This lesson uses only the built-in fragment and supplied font metadata.

## One name, two XObjects

Open **How can the same name select an image or a form?** and change pages.
The [Wasm bridge](bridge/xobjects.blood) indexes the [three-page example](../docs/xobjects.md#examples),
walks the page tree with the [sample lookup](../tests/integration/xobject_pages.blood)
and resolves the decoded name at [396,400). It supplies the owner, target, dimensions
or box and the highlighted byte range. The example uses fixed ASCII name offsets,
small references, dimensions up to 65,535 and signed 16-bit integral form coordinates.
It leaves uploaded files and operator dispatch unchanged.

## One code, two fonts

Select a piece below the walkthrough to highlight its half-open byte range in the synthetic
`font-switch` fragment. The [Wasm example](bridge/extraction.blood) reads both `Tf` names and
the shown strings in Blood. It supplies the code boundaries and a small index over synthetic
font dictionaries and embedded streams. The [provider](../docs/page-fonts.md) resolves each name
and the [extractor](../src/extraction.blood) maps the codes. The lesson shows the resolved font
and ToUnicode object numbers. The bridge holds five records with up to two scalars each.
The offline test checks both meanings of `21`, the object references, explicit space,
adjustment and highlighted bytes. Uploaded files do not use these demonstration fonts.

## Live race

Press **Start race** for the sample or **Choose PDF** for your own file.
Full PDF text accepts up to 32 MiB. Scan speed and the page inspector accept up to 8 MiB.
Switching modes starts a fresh comparison. **Stop**, replacing the file, hiding
the tab or changing views cancels both workers.

### Full PDF text

Open [Full PDF text](https://visceral-playground.vercel.app/#text-race) for one timed pass.
Each [worker](text_worker.js) receives the original bytes before either timer
starts. Both signal readiness before opening the PDF. Each measures its own
elapsed time through the end of text extraction, including page progress
messages and UTF-8 size checks. The final transfer, comparison and display
are outside the timer. Visceral reopens the file per page using the shared
[document profile](../src/document_text.blood). This profile also resolves
[indirect content filters](../docs/file-reader.md#indirect-content-filters)
during full-document extraction. For a partial ToUnicode range, the document
reader can [recover a named code](../docs/page-text.md#tounicode-gaps) from
the font’s explicit Differences. For [Type 3 document evidence](../docs/page-text.md#type-3-document-evidence),
the default document profile checks exact names for in-range misses and,
when ToUnicode is absent, recognises a small set of verified drawings.
The [examples](../docs/specification.md#type-3-document-evidence) yield
`X1`, `4 4` and `𝟙`. The single-page inspector keeps the original misses
and links to the decoded content bytes.
PDF.js keeps one open document and
concatenates text items without inserting line breaks. It runs without
external CMaps, system fonts or other fetched assets.

The [comparison](text_race.js) checks strings exactly, including whitespace,
and opens the first differing or incomplete page. **Compare page** shows both
outputs side by side. The result names a faster reader only for nonempty text on every page
with equal page counts, no reported issues and identical text on every page.
Agreement does not prove correctness. Timing reflects one run on this device.

The race allows two minutes, 4,096 pages and 32 MiB of UTF-8 text per reader.
Visceral allows 1,048,576 Unicode scalars per page. PDF.js allows up to 1,048,576 UTF-16
code units per page. An unreadable page or unmapped code prevents a winner.
**Extract entire PDF** starts a separate [Visceral download](#extract-an-entire-pdf).

### Scan speed

Visceral in Blood WebAssembly and an independent JavaScript reader run in separate [workers](engine.js).
Each writes a mark for every input byte. The live score shows copies processed and the two output previews.

- **Page 1 tokens** runs automatically if both readers accept the full first page under the [simple grammar](../docs/specification.md#plain-tokens).
  The [page helper](page.js) uses pdf-lib to locate the page and concatenates its decoded streams in order.
  ISO 32000-1 §7.7.3.3 requires breaks at token boundaries. The helper adds no separator bytes.
  It supports up to 64 unfiltered or FlateDecode streams without decode parameters, up to 1 MiB total decoded page content.
  Each extracted stream must match its resolved `/Length` in encoded bytes before decompression.
  Missing or inconsistent lengths and external file specifications (`/F`) trigger whole-file classification.
  The browser never loads external content.
  A separate worker has five seconds to prepare the page. The readers must agree on acceptance and every mark.
- **Whole file bytes** compares classification of the original bytes, including metadata and compressed data.
  This runs automatically if the helper cannot extract the page, it has no tokens, or both tokenizers reject the syntax.
  You can also select it directly after a page race. A mismatch cancels the result in either mode.
  A PDF header is required for file races. A matching classification does not establish PDF validity.
- **Use sample** drops the comparison input and restores the 44-byte greeting. The walkthrough always uses this fixture.
- **Inspect page 1** stops the race and opens the uploaded file in the [byte explorer](#inspect-bytes).
  You can inspect signed numbers and other syntax even when the race uses whole-file classification.

Each worker warms up for at least 60 ms, then checks all marks before a shared five-second race.
A batch fits as many copies as possible in 32 KiB, with a minimum of one copy and a maximum of 512.
Only batches completed before the deadline count. Every 75 ms or so and at the finish, each worker
checks its full batch and sends its count and a short preview. The chart uses those counts.
The sample’s strips move one sequence per 25 million copies unless reduced motion is enabled.
Custom previews show up to 12 tokens from the first 96 bytes or 12 raw bytes in hex.
Leaving the tab, changing views or replacing a file stops the current race.

Rates use decimal MB/s of input. Timing includes Wasm calls, progress reports and live output checks.
It excludes file I/O, extraction, decompression, module loading, buffer setup and drawing.
Results reflect repeated scans on this device and cannot predict full-document parsing or rendering speed.
Use the [native benchmarks](../benchmarks/README.md) to measure regressions.

## Extract an entire PDF

Open **Inspect bytes → Open PDF** or [choose a PDF in the race](https://visceral-playground.vercel.app/#compare).
Select **Extract entire PDF**. The explorer shows progress and lets you cancel.
The default and race shortcut use the same [compatibility settings](../docs/specification.md#whole-document-text-compatibility)
as **Full PDF text**. They read tagged text directly without building a token
preview. **Use the page inspector settings** switches the download to the
inspector's options and limits. The single-page inspector starts in strict mode.

In the [inherited clipping example](test_browser.py), **Extract entire PDF**
returns `AB`. The strict inspector shows the 51 decoded bytes and stops at
the second `Tr` (byte 39). The document reader accepts the change before
the first show in the new text object. See the [scope checks](../docs/specification.md#whole-document-text-compatibility).

In the [reencoded CFF example](test_browser.py), automatic extraction
shows `Attic 20°`. The first `<1F>` selects the Calibri Italic ligature
`tti`. The second selects the SymbolMT degree sign. The strict inspector
keeps both codes unmapped and links each to its own decoded source span.
See the [required font evidence](../docs/page-text.md#reencoded-type1c-glyphs).

**Download .txt** saves UTF-8 text. A form feed between two
line feeds separates pages, including pages without text. Automatic mode
[infers line and column separators](../src/document_lines.blood) and can restore
[display order](../docs/page-text.md#document-reading-order) for some layouts. It cannot guarantee
reading order, detect all missing text, read form fields or recognize scans.
The status warns when a page has no text and marks reported failures incomplete. If a page fails to decode, fails text extraction
or has unmapped codes, the reader lists that page and continues. The
**Download partial .txt** file marks the affected pages with bracketed
diagnostics before any recovered text.

The editor accepts files up to 8 MiB. For larger files up to 32 MiB, use
**Full PDF text** and select **Extract entire PDF**. Only automatic extraction
is available above 8 MiB. Automatic mode allows
16 MiB of decoded page and form content per page, 65,536 index entries,
16,384 document dictionary nodes and 65,536 bytes for their decoded data,
up to 4,096 pages and 1,048,576 output scalars per page.
One offline worker reopens the PDF for each page and returns only text
and status. The preview shows up to 131,072 UTF-16 code units. The download
includes the remaining text. A document open failure, worker failure,
five-second page timeout or output over 32 MiB stops the run without a
download. Changing options, leaving the explorer or replacing the input
cancels the run and clears the previous result.

## Inspect bytes

The page inspector executes known instructions inside nested `BX` and `EX`
sections. In the synthetic [compatibility example](../tests/specification/content.json)
the decoded stream contains `(EX) ZZ`. Select the middle letter of `ABC` in
the source links to find `(B)` at [43, 46). Only the unknown groups have
no effect on the text. The same unknown word after the final `EX` prevents
extraction and clears the links. The Wasm page reader uses the native
[compatibility limits](../docs/specification.md#compatibility-sections).


Select **Marked content · ActualText** to see the decoded string bytes. Select the tag, string or
either operator to jump to its first source byte. This [Wasm example](bridge/marked.blood) accepts
one inline pair, at most 255 input bytes and 16 object nodes. It leaves replacement to the caller.

Use the arrow keys or select a byte. Try **Whitespace traps** to compare a null byte (`00`, whitespace)
with a vertical tab (`0B`, regular). Text edits use UTF-8 and the browser’s line endings. Use Hex for exact bytes.
The editor accepts up to 16 KiB. Open or drop a local PDF up to 8 MiB to inspect its raw bytes, 48 at a time.
The inspector starts with the original file, including headers and compressed bytes. **Compare this PDF**
always races the original file, even when you are viewing the decoded page.

Choose **Inspect page 1** to run the [Blood file reader](../docs/file-reader.md)
in a disposable offline worker. It reads classic tables or cross-reference streams,
resolves compressed objects, walks the page tree and decodes the selected page.
Use **Page** to change pages in document order. The readout names
Blood, the page and its object identity. Select a stream range to visit its encoded
bytes in the original file. **Back to raw file** restores the previous raw position.
When an invoked Form contains only a zlib header and the complete empty
fixed block followed immediately by `endstream`, page inspection reports
a Form decoding error. Whole-document extraction can verify the missing
empty checksum and preserve the text around the call. See the
[framing example](../docs/page-text.md#flate-recovery-for-document-text).

An absent `/Contents` has no sources. An empty stream has a zero-length decoded span.

Open [the hybrid greeting](../fixtures/synthetic/hello-hybrid.pdf) and
check **Allow hybrid indexes**. The [empty update](../docs/document.md#hybrid-indexes)
exposes a hidden member and preserves the visible page stream at [379, 423).
Opening another file clears the option.

Open [the incremental greeting](../fixtures/synthetic/hello-reuse.pdf) to see
`Hello, Blood!` from [379,423). Changing the first revision to put its catalog
or object stream number on the free list fails in both modes. No previous page
text or source links remain visible.

The inspector starts each file in strict mode. To try the
[compact greeting](../fixtures/synthetic/hello-compact.pdf), open it and choose
**Inspect page 1**. Strict mode rejects it. Check **Allow compact object zero**
and choose **Inspect page 1** again. Blood accepts the
[compact free head](../docs/xref-streams.md#compact-object-zero) with two-, three-
or four-byte offsets and reports **Object 0 free, generation 255**. A nonzero
link must lead through a valid free list. The same option admits a validated
generation-zero head in an initial stream with two- or three-byte offsets.
No linearization is required. With four-byte offsets, a dense initial
stream can also report **Object 0 free, generation 0** if the head links
to a validated free row. The [linked variant](../docs/file-reader.md#compact-object-zero)
produces the same greeting. A link to the packed catalog fails. Select
the stream link to see the greeting at file byte 144. The option applies to all pages of this file. Changing it cancels
an active read, clears cached page data and returns to the original bytes.
Uncheck it, replace the file or return to the sample to restore strict mode.

Open the [linearized greeting](../fixtures/synthetic/hello-linearized.pdf).
Check **Allow linearized indexes** and inspect page 1 to see
`Hello, Blood!` linked to object 7 at [926, 970). The variant with
`/T 1055` requires **Allow /T at the first row** too. The
[paired stream greeting](../fixtures/synthetic/hello-linearized-stream.pdf)
needs **Allow linearized indexes** and **Allow compact object zero**.
Blood reports **Object 0 free, generation 0** and links to [836, 880).
Uploading the file again restores strict mode.
These options also apply to the original index of an incrementally saved
file. The inspector links the replacement stream to its new file offsets.

In the [two-save example](test_browser.py), automatic extraction reads
`Latest` from the final version of stream 4. Each save reserves a number
without an entry. The inspector still requires full coverage even with
**Allow compact object zero**. In the RGB adjustment example, the strict
inspector links the decoded bytes to stream 4 and reports unavailable
text. **Extract entire PDF** keeps the adjustment and returns `Label`.
The whole-document worker only returns text and status, so source links
remain in the inspector.
The [overlapping passes example](test_browser.py) extracts A through E
on separate lines. The inspector retains ADEBC and the link to the
original B string.

In the [delayed columns example](test_browser.py), whole-document extraction
pairs A with x, B with y and C with z before the footer Z. The inspector
retains ABCZxyz and links x to its original string.

In the [painted panel example](test_browser.py), whole-document extraction
reads A and C inside the frame before B and D. The page inspector still
shows ABCD in content order and links C to the original string.
Whole-document extraction also supports [reserved index slots](../docs/document.md#saved-indexes-and-reserved-numbers),
[document reading order](../docs/page-text.md#document-reading-order) and
[Group 4 mask framing](../docs/page-text.md#inline-image-masks).
See the [supported subset](../docs/document.md#linearized-classic-tables).

**Allow a wide ToUnicode codespace** separately enables
[simple-font repair](../docs/page-fonts.md#wide-simple-font-codespace)
for this file. One 0000–FFFF declaration may cover one-byte sources,
a final padded space after one-byte characters, or sequential ranges
with consistently zero-padded endpoints. For Type 1, MMType1 and TrueType,
a second F000–FFFF range after 00–EF may be discarded if no mapping uses it.
In that case F0–FF stay outside even with gap recovery. A wrapped table
can instead extend the range with [verified Latin mappings](../docs/page-fonts.md#wide-simple-font-codespace).
A wrapped 00–FF and 0100–FFFF split can retain just the byte range when
every mapping is a one-byte `bfchar`. Repaired hits have **ToUnicode · repaired
codespace** links to the original string.

The **Type 1 program** source includes [Dingbats](../docs/page-text.md#dingbats)
when the embedded font identity, glyph name and slot all agree.
With the [Type1C symbol examples](../docs/specification.md#type1c-symbols),
`<0c320e>` yields ⏐⎡ and `<2b332c>` yields ☞✓. The mapped pair and
unmapped supplement both link to decoded bytes [11, 19).

**Use StandardEncoding for standard Latin Type 1 fonts** enables the
[standard font option](../docs/page-text.md#standard-latin-type-1-fonts).
Undefined positions still appear as unmapped codes.

**Use built-in Symbol and ZapfDingbats encodings** enables the
[standard symbolic option](../docs/page-text.md#standard-symbolic-type-1-fonts)
for this file. In the [two-font example](../docs/specification.md#standard-symbolic-type-1-fonts),
the **Symbol** link selects decoded bytes [11, 21) for Αα•.
**ZapfDingbats** selects [33, 43) for ✡✓→. Each trailing 80 is unmapped.

The inspector resolves [indirect font names](../docs/page-text.md#indirect-font-names)
automatically. With WinAnsi and matching names, the link for `<80>` in
`BT /F 9 Tf <80> Tj ET` selects decoded bytes [11, 15) for **€**.
A mismatched subset name leaves the text and links empty.

**Allow a missing font descriptor Type** enables the
[descriptor exception](../docs/page-text.md#missing-descriptor-type)
for declared PDF encodings and verified Type 1 FontFile programs.
A conflicting type, mismatched name or invalid
flags still prevent recovery. Changing any checkbox clears the current
result. Each new upload starts with all checkboxes cleared.

Whole-document extraction joins [verified TeX components](../docs/page-text.md#assembled-tex-symbols).
For example, four ordered horizontal brace tips can yield a single ⏞ or ⏟.
Page inspection retains the original per-code mapping results.

The [BookMaster pointer](../docs/page-text.md#bookmaster-pointer)
appears as ► with a Type 1 Differences link to the original string.
The example `<02>` selects the four source bytes at [11,15).
With a partial ToUnicode map, whole-document extraction can confirm
a named pointer using the embedded font. In the document example,
`<020301>` gives X►►. The declared X keeps priority.

**Allow Type1C-confirmed WinAnsi** enables the [per-code agreement
check](../docs/page-text.md#type1c) for symbolic Type 1 fonts. A confirmed
code links to its decoded string. Conflicts and holes have **Missing map**
links and contribute to the omitted-code count.

**Expand Adobe glyph sequences** enables [two or three Adobe names](../docs/page-text.md#adobe-glyph-sequences)
per code in simple fonts without ToUnicode. In the
[example](../docs/specification.md#adobe-glyph-sequences), `f_i` emits two letters,
`fi` still emits U+FB01 and `f_unknown` stays unmapped. Each link selects
the original string bytes. Uploading a PDF clears the option.

**Use explicit encoding for ToUnicode gaps** enables the
[per-code option](../docs/page-text.md#tounicode-gaps). Inspect the page
again to see links for WinAnsi, MacRoman, Type 1 or TrueType Differences or an embedded
Type 1 program labelled
**ToUnicode gap**. In the [mixed example](../docs/specification.md#simple-font-tounicode-gaps),
the links select decoded bytes [11,21) and identify separate scalar ranges
for the declared sequence, the override, the base and the outside code.
The [program example](../docs/specification.md#embedded-program-gaps)
shows `fiεε`. Its **Type 1 program** link covers scalars [2,4) and
selects byte 11, the start of the original string.

**Recognise EC Typewriter** enables [exact Cork subsets](../docs/page-text.md#ec-typewriter).
The inspector checks unused glyphs too. Choosing another file clears the option.

**Recognise pdfTeX TS1 symbols** enables the
[exact subset check](../docs/page-text.md#pdftex-ts1). A matching
`<88>` shows a bullet linked to the original four decoded bytes.
Changing files clears the option.

**Recognise the PSTricks bullet** enables the
[PSTricks alias](../docs/page-text.md#pstricks-bullet). A matching
glyph produces • with a **Type 3 Differences** or **Type 1 Differences** link to the decoded
string. A ToUnicode gap still produces an unmapped code.

**Use Adobe GB1, CNS1, Japan1 and Korea1 maps** enables [predefined Type 0
encodings](../docs/page-text.md#adobe-cid-maps). For example, the bytes
`41 81 41` in 90ms-RKSJ-H produce A、 in the Adobe-Japan1 collection.
The source link selects the original showing string. The setting clears
on a new upload, and an embedded ToUnicode still takes priority.

**Recover text around nonstandard paths** enables [path recovery](../docs/specification.md#path-recovery)
for the current file. Select it and inspect the page again. For example, in
`/F 9 Tf B f BT (A) Tj ET` the text link selects decoded bytes [15,18).
Uploading the file again restores strict placement checks.

**Flate line ending in /Length** controls [counted separator compatibility](../docs/file-reader.md#counted-flate-line-endings).
The default is **Strict**. For a page, Form or ToUnicode map with a single Flate filter, allow
one counted LF or CRLF, or choose the mode that also accepts CR. A Type 1
FontFile permits only LF or CRLF in either non-strict mode. Inspect the
page again to see the text. Page and Form ranges include any counted ending.
For a ToUnicode map the text link still selects the original code in the
decoded page content. Only **Allow LF, CRLF or CR plus LF before LF/CRLF**
also accepts one counted LF followed by one outside LF or CRLF. It leaves
font programs unchanged. Changing modes clears the page cache
and cancels any active read. A new file or sample resets the mode. Comparisons
and raw decoding always use the original bytes and strict rules.

**Unicode in content order** shows [tagged page text](../docs/page-text.md#tagged-page-text).
**ActualText · property name** links to the name in decoded content when
a replacement comes from the active resource dictionary.
Blood applies inline or named `ActualText` once per span and reads explicitly encoded
Identity-H fonts with embedded ToUnicode maps. In `ReversedChars`, Blood reverses
codes within each member string and preserves the order of strings and replacements.
In a mixed sequence, clipping-only text keeps its own links and ordinary mapping.
Mode 7 preserves painted Type 3 text inside the mark. Only mode 3 makes it invisible.
Empty strings and spacing adjustments keep their source links. A show with no
character bytes cannot paint, clip or split a replacement across a form.
A replacement that would need disjoint record ranges makes Unicode unavailable.
The inspector accepts [embedded Type 1 headers](../docs/page-text.md#embedded-type-1-programs)
with whole-line comments in FontInfo. A commented assignment leaves the
declared slots and their source links intact. A literal StandardEncoding
declaration uses the same program label. The [LINE10 example](../docs/specification.md#latex-picture-symbols)
shows four supplementary-plane arrowheads and reports two unmapped strokes.
Click the Type 1 program link to select decoded bytes [11, 25).

In the [TeX symbol example](../docs/page-text.md#tex-symbol-fonts),
enable the missing descriptor Type option and allow LF or CRLF. The bbding
string `<0C1D21>` shows ✉✑✓ with a link to decoded bytes [11,19).

With a verified [manfnt program](../docs/page-text.md#tex-manual-and-mathematical-symbols),
`BT /F 9 Tf <7F> Tj ET` shows ☡. Its Type 1 program link selects decoded
bytes [11,15). Reflected signs remain unmapped.

**Type 1 program** links show the original string span for codes resolved
from an [embedded font encoding](../docs/page-text.md#embedded-type-1-programs),
including [Type1C](../docs/page-text.md#type1c). The offline build includes
the [FontTools notice](../docs/fonttools.md) for the CFF tables.
For example, `/visiblespace` and `/u1040C.alt` show ␣ and 𐐌 with one
scalar per code, including the supplementary character.

To inspect the [TeX relations](../docs/specification.md#tex-relations-and-marks),
open a Type 1 PDF with Differences
`[97/turnstileright 27/simequal 127/tie 10/harpoonleftright 23/cwm 190/arrowhorizex]`
and `BT /F 9 Tf <611B7F0A17BE> Tj ET`. Select the source link for [11,25).
The six scalars include the combining tie and the invisible non-joiner.
The first visible symbol is ⊣ and the harpoons have the right arrow on top.

The [TeX slot example](../docs/specification.md#tex-slot-pairs) links
six scalars, including a combining mark, to the hex string at [11,25).

The [TeX math slots](../docs/specification.md#tex-math-slots) show
`↑⏐↓⇑⇓⇓𝚥`. Select the run to see decoded bytes [11,27). The final
mathematical dotless j occupies one scalar in the seven-code run.

The [TeX symbol example](../docs/specification.md#tex-and-unicode-glyph-names)
maps `KLMN` through Type 1 Differences. Selecting the ℏ≪≃⊖ run links its
four scalars to decoded bytes [11,17).

For [CMEX math names](../docs/specification.md#cmex-math-names), a Differences
run starting at 87 with `/parenleftbigg /summationdisplay /uniontext.alt /parenrightbigg`
shows `(∑⋃)` and links the four scalars back to `(WXYZ)`.
The [component example](../docs/specification.md#cmex-delimiter-components)
shows `⎛⎜⎝⎪` with four separate scalars linked to `(ABCD)`.

**TrueType Differences** identifies an explicit override. With
`[65/B 219/Euro]` the string `<4180DBCA>` alternates these links with
**MacRoman**. Type 1 Differences can also identify [TS1 signs](../docs/page-text.md#ts1-type-1-names)
and Type 1 program links include [WASY signs](../docs/page-text.md#tex-manual-and-mathematical-symbols).

**MacRoman** links also identify [Type 1](../docs/page-text.md#type-1-macroman) and [TrueType MacRoman](../docs/page-text.md#truetype-macroman).
The inspector shows PDF currency at DB, counts holes such as AD and retains
links to the original string even when no scalar was emitted for a byte.
[Type 3 Differences](../docs/page-text.md#type-3-differences) links identify
explicit glyph names. For example, `[65/B/A]` maps `(AB)` to BA without a
BaseFont. A ToUnicode map takes precedence and has its own source label.

[Type 1 Differences](../docs/page-text.md#type-1-differences) links distinguish
an explicit glyph override from a byte inherited from StandardEncoding,
WinAnsi or MacRoman. Greek and math overrides such as `/epsilon` and
`/asteriskmath` link ε and ∗ to their original string token. With
`[65/Aogonek/afii10017#2Ealt.2]`, the same link for `(AB)` shows Ą and
Cyrillic А. The offline HTML includes the [Adobe notice](../docs/adobe-glyph-list.md).
An unsupported override shows **Unmapped**. An untouched
code without a known base shows **Missing map**. Both count as omitted.
Form XObjects run in invocation order. Each **Form** source links the decoded
bytes of that call to its encoded stream, including repeated calls. The token
preview covers the original page contents only. Images contribute no text.
Unicode extraction continues past [unfiltered inline masks](../docs/page-text.md#inline-image-masks)
even where the separate token preview stops at `BI`. Select a later text link
to inspect its original position after the sample bytes.
**Text sources** links up to
128 groups to decoded bytes, with exclusive scalar ranges. Replacement strings
and covered codes get priority. The links stay in content order. Missing or
unmapped codes are counted and omitted. Unsupported instructions, fonts and metadata leave the
decoded bytes available. The text step allows 1,024 XObject calls, 32 nested
forms, 64 KiB of decoded instructions including repeated forms,
64 font names and fonts, 1 MiB of aggregate decoded maps, 16,384 code bytes
and pieces, 1,024 named property lookups, 128 KiB of retained property
strings, 4,096 replacements and 32,768 scalars. The worker converts the validated scalar values
to a browser string. It performs no PDF font decoding in JavaScript.

Each selection has five seconds. Replacing the file, clearing it or leaving the explorer
cancels pending work. The [Wasm bridge](bridge/reader.blood) caps opening at 32 revisions,
4,096 rows, 4,096 tree nodes, 4,096 stream occurrences and 16,384 object lookups.
A selected page allows 64 streams, 8 MiB in aggregate encoded bytes, eight filters per
stream, 1 MiB per intermediate stage and 1 MiB in total decoded bytes. Errors leave
the original file open. If opening succeeded, other pages remain selectable.
The inspector has no pdf-lib fallback. The [scan race](#scan-speed) still uses pdf-lib
for its own preparation, so its page availability can differ.

The [Blood content tokenizer](../src/content.blood) reads the decoded page with the
[name and string readers](../src/content_objects.blood). Select a token to jump to its first
byte. The [Wasm bridge](bridge/web.blood) returns the kind and two 32-bit offsets from the
start of decoded content, excluding the end. The preview shows up to 128 tokens and 48 source
bytes per label. Nonprinting and non-ASCII bytes appear as `\xHH` and literal backslashes are doubled.
The controls stay disabled until the Wasm startup checks pass. Operator labels identify
candidate words without validating their operands. If the tokenizer stops on syntax such as
an inline image, the inspector shows the stop offset and keeps the entire decoded byte map.

Select **Literal with CRLF** or click an opening parenthesis in the editor’s byte map.
The [Blood reader](../src/literal.blood) starts at that offset. The inspector marks the visible input range
and shows the exclusive end, decoded byte count and first 48 bytes in hex. Try changing `0D 0A` to
`5C 0D 0A` to turn a line break into a continuation. An unfinished string has no preview.
This treats the selected byte as an opener regardless of context. The WebAssembly bridge packs the end offset
and decoded length into one 64-bit result and always supplies a full-size buffer.

Choose **Hex string · odd digit** to see Blood decode `<41 4>` as `41 40`. Select a `<` in the byte map
for any editor input to try the [hexadecimal string reader](../docs/specification.md#hexadecimal-strings) at that offset.
The underlined bytes and half-open range show what it consumed. The result is raw bytes displayed in hex.
The Wasm bridge packs the end offset and output length into two 16-bit fields within the 16 KiB editor limit.

Choose **TJ text array** to see the ordered values in `[(A) -120 <42>] TJ`. The example uses pdf-lib to decode
just the two known string spans. [Blood WebAssembly](bridge/tj.blood) runs the array reader, including the
boundary scanner and exact number reader. The range ends just after `]`. Select a result to inspect its first
source byte. Selecting either string also runs the corresponding Blood string reader in the inspector.
Editing the fixed example hides the array results. The lesson does not interpret the `TJ` operator.

Choose **Signed decimals · tokens** to see the [content tokenizer](../src/content.blood) in Blood WebAssembly.
Each button shows the original spelling, kind and half-open byte span. Select one to jump to its first byte
or select any byte to locate its token. Editing hides the lesson. This sample shares the page inspector's
token bridge. The race still uses `scan_plain`.

Select **ASCII85Decode** to pass the editor bytes to the [Blood filter](../src/ascii85.blood).
The byte map covers the encoded input. The preview shows the input range and decoded size, then the first
32 output bytes in hex and printable ASCII (a dot marks other bytes). Edit the sample to try another stream.
For example, `zz~>` expands to eight zero bytes. On rejection the preview shows how many input bytes Blood examined.
The WebAssembly bridge uses up to four output bytes per input byte and omits the detailed native error code.
Selecting another example or opening a file closes the preview. The race's PDF extraction rules are unchanged.

Choose **ASCII85Decode → FlateDecode** to decode the editable input with a fixed two-filter dictionary.
The [Blood bridge](bridge/filter_chains.blood) limits each stage to 64 KiB. The preview shows the encoded
range, final byte count and up to 32 bytes. A failed stage produces a single rejection message.
For example, `z~>` succeeds as ASCII85 but the four zero bytes fail Flate decoding.

Choose **ASCII85Decode → FlateDecode with PNG Up** for two six-byte rows.
Blood uses the same chain with `/Predictor 12 /Columns 6`. Each row begins with a selector.
In this example both selectors are 2, so Blood adds the previous row and removes the selectors.
Editing keeps the same dictionary. The preview reports the encoded range and reconstructed bytes.
The Blood page inspector supports PNG prediction on uploaded files. The race helper
still requires streams without decode parameters.

Choose **Dictionary and reference** in **Inspect bytes**. Blood reads the editable object and
returns each node's type and half-open source range. Select a range to jump to its first byte.
Try changing `9 2 R` to `9 2` to see two integers. This view appears for one complete dictionary
or array up to 255 input bytes and 32 nodes, using the [full byte readers](../src/object_reader.blood). Try `[/F#31(A)<4>]`.
Unsupported syntax or larger inputs still get byte classification. The view never resolves references.

Choose **hello.pdf · raw file** to see the latest [classic cross-reference section](../docs/specification.md#classic-cross-reference-sections).
The Blood worker reports the entry count. Select **xref** or **Trailer dictionary** to inspect the keyword or the first `<` at its original byte position.
Choose **Classic xref · blank line before trailer** for a one-row section with an extra LF at byte 38. The dictionary starts at byte 47. This fragment has no catalog or pages.
The same controls appear on other inputs with a readable, nonempty classic section of up to 4,096 entries.
When [document loading](../docs/document.md) also succeeds, the inspector shows the revision count,
current index size and a **Root** button. Select it to visit the current catalog header, including
after an incremental update. The WebAssembly inspector uses plain names, up to 32 revisions and
4,096 rows in total. A missing index leaves the provisional section controls available.
The [offline test](test_browser.py) also changes the layout and damages a row to check that the controls update and disappear.

Choose **Text moves · operand groups** or **Text shows · operand groups** for the
[Blood text pipeline](bridge/pipeline.blood). The moves example uses hex to preserve the CR
that ends a comment. The second example includes adjacent literal and hexadecimal strings and a
mixed array. Both use the two-slot text profile. Choose **Extended graphics and text · operand groups**
to opt into the six-slot profile. Follow the two matrices, quotes and `TJ` array between `q` and `Q`.
Choose **Shading paint · operand groups** to locate `/S#31 sh` at [8,16).
The name decodes to S1. The inspector leaves the shading unresolved and shows the
following text group with its original source range.
Choose **Named graphics state · operand groups** to locate `/a#30 gs` at [10,18).
The Extended profile leaves the resource unresolved. The following `Q` restores the saved
font selection before `Tj`. The browser shows the original spelling of the name.
In a complete PDF, the page inspector can resolve that name. The
[opacity test](test_browser.py) links A to decoded [20,23) and checks that
a `/Font` entry instead makes the Unicode result unavailable.
**Line dash patterns · operand groups** also uses Extended. Select the odd-length pattern and
fractional phase, then the `[] 0 d` solid-line reset. The example shows the parsed groups without rendering a stroke.
**Colour spaces · operand groups** uses the same profile. Find the escaped G in
`/DeviceR#47B cs`, the three components of `sc` and the separate stroke space `/C#30 CS`.
Blood checks the operand shapes and returns the original ranges. The example leaves C0 unresolved.
These choices apply only to the examples. The custom PDF page inspector still previews tokens.
Select an instruction to find its first byte, or select any byte to find the instruction.
Wasm checks the entire decoded source before exporting each operand count and half-open range.
The three-byte records limit this lesson to 255 input bytes. Stream framing runs separately.

## Test the page

With Chrome installed, use [uv](https://docs.astral.sh/uv/) to run the browser tests in an isolated environment.

```sh
uv run --no-project --with playwright==1.66.1 make test-playground PYTHON=python
```

Alternatively, install `playwright==1.66.1` in a virtual environment and run `make test-playground PYTHON=.venv/bin/python`.
For Playwright’s bundled Chromium, install it with `python -m playwright install chromium` in that environment and set
`PLAYGROUND_BROWSER=chromium`. The browser checks run offline against the freshly built HTML, separately from `make ci`.
They check the five §7.3.4.2 examples against the hand-written bytes and inspect hexadecimal strings,
arrays, signed decimals, ASCII85 data and dictionary references. The walkthrough checks cover ToUnicode
lookups, cross-reference locations, checksum failures, compressed objects, stale references and page order. Both race tokenizers run on 2,560 fragments spanning the byte domain.
They also compare edited and compressed PDFs, switch to whole-file classification, and check cancellation, replacement and invalid files.
One session checks a tagged page with 64 stream occurrences, an opt-in compact file,
strict rejection on re-upload and a fresh mapped page. A separate page fills all 16,384
code slots before a final replacement. A mixed page checks the links for repeated forms,
caller and form replacements, per-string reversal and restoration of the page font.
Faults change the stream budget, font name, instruction offsets and a reference class at startup.
Other faults corrupt race results after warmup, including a byte beyond the visible preview. No test requires a particular winner.

## Publish on Vercel

[Verify main](../.github/workflows/main.yml) builds the [hosted playground](https://visceral-playground.vercel.app/playground.html)
after a verified CI receipt or a successful full run. It tests the branded HTML in Chrome,
deploys the complete site and compares both public HTML files with the tested bytes.
Use `/#text-race` for extraction or `/#compare` for scan speed. Older `/#scan-speed` links also open scan speed.

The landing page, demo and alpha downloads have a separate release cycle.
[Production packaging](production.py) fetches those files from the public site and checks
each SHA-256 digest before changing the playground revision label. A missing or changed
asset stops deployment. To update launch assets, review their bytes and update the pinned
digests and label together. For recovery, restore the last good deployment in Vercel first.
Deploying only `build/playground` would remove the launch site.

To inspect a build locally, start with an absent `build/site` directory and run

```sh
make playground
python3 playground/production.py "$(git rev-parse HEAD)"
vercel deploy build/site --dry
```

## Extend it with the parser

1. Keep implementation code in [src](../src/). The builder copies those sources, the [page test index](../tests/integration/page_index.blood) and the [XObject example lookup](../tests/integration/xobject_pages.blood)
   into a temporary package with [web-only exports](bridge/). This keeps browser-specific FFI out of the native package.
2. Expose the smallest useful result with source byte offsets. Show the output in the lesson. Explain any interpretation or preview supplied by the interface.
3. Add a small example and a [browser check](test_browser.py). For specification examples, embed just the [input bytes](../tests/specification/content.json) and keep expected answers independent. The inspector also includes a generated byte range, an extra vertical tab and the raw bytes of `hello.pdf` and `hello-flate.pdf`.
4. Compare speed only for equivalent work. Check output before displaying results.
