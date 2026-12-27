# Visceral playground

Open the [live race](https://visceral-playground.vercel.app/#compare) and choose or drop a PDF to start a comparison.
Files stay in browser memory. There is no upload endpoint or analytics.

## Build offline HTML

Run `make playground` from the repository root. Open `build/playground/index.html` directly in a recent browser and press **Play walkthrough**. The file includes both sample PDFs, the page preview, the Blood WebAssembly module and the interface. You can copy it to another machine. Files stay local.

The build needs Python 3.12+, [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25)
and LLVM’s `wasm-ld`. Set `BLOOD_WASM_LD` to the linker path if necessary.
The builder also checks for the linker bundled with Rust when `rustc` is available.
The first build also uses curl to fetch [pdf-lib 1.17.1](https://www.npmjs.com/package/pdf-lib/v/1.17.1).
The builder checks the npm archive against its pinned SHA-256, caches it under `build/` and embeds
the library with its MIT license. The browser needs WebAssembly and Web Workers.
The walkthrough uses Blood zlib. Uploaded Flate pages in the race use the browser’s DecompressionStream. No server is required.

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
The [worker](engine.js) supplies known object 5 offsets and dictionary values from both samples to the [Blood reader](../src/streams.blood).
It verifies that the 44 unfiltered bytes and 52 compressed bytes decode to the same 44-byte greeting.
The lesson uses the Flate result. Encoded ranges and next cursors come from Blood. The [stream bridge](bridge/web.blood)
is specific to these nonempty samples and treats zero output as a failed read. The native API also accepts empty results.

The page preview is a pre-rendered detail from hello.pdf. The [lesson](tour.js) explains the meanings of its five commands.
The [Wasm bridge](bridge/instructions.blood) feeds the scanner's marks to the [Blood assembler](../src/instructions.blood).
The walkthrough highlights the emitted operands and keyword and shows their zero-based, inclusive byte
positions. It stops on unexpected tokens or offsets. This bridge reuses the mark buffer for one-byte
offsets and reserves 255 as a separator, so it accepts at most 255 bytes. The [restricted scanner](../docs/specification.md#plain-tokens)
cannot supply arrays for `TJ`. The race still measures tokenization or classification alone.
The parser does not locate arbitrary page streams, resolve fonts or render pages.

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
It does not extract fonts or CMaps from uploaded files. The [offline check](test_browser.py) covers
a sequential interval, an explicit array, a surrogate pair and missing or invalid codes.

## Follow an indirect reference

Expand **Follow an indirect reference** below the walkthrough. A separate synthetic fragment and a
[supplied index entry](bridge/resolver.blood) exercise the [Blood resolver](../src/resolver.blood).
Switch from `29 4 R` to `29 3 R` to see why an old reference gives null. Blood returns the byte ranges
used for highlighting or the stale-generation result. This Wasm example accepts a numeric body and at
most 255 bytes so its four offsets fit in bytes. It does not read the xref table of uploaded files.

## Page order

Open **How does a PDF set page order?** below the walkthrough. This separate
[three-page example](../tests/specification/page_tree.txt) has a nested branch.
Reverse the root’s children to move the last page to the front. Select any
reference to inspect the defining dictionary and its half-open byte range
in the displayed variant of the ASCII fragments.

The [Wasm bridge](bridge/page_tree.blood) runs the real [walker](../src/page_tree.blood)
on a [typed transcription](../examples/page_tree.blood) of the fragments. The bridge
only encodes this example’s three descriptors, small references, turns and stream counts.
Uploaded documents still use the independent page helper for the race.

## Live race

Press **Start race** to run the sample, or **Choose PDF** to compare your own file (up to 8 MiB).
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
- **Whole file** compares classification of the original bytes, including metadata and compressed data.
  This runs automatically if the helper cannot extract the page, it has no tokens, or both tokenizers reject the syntax.
  You can also select it directly after a page race. A mismatch cancels the result in either mode.
  A PDF header is required for file races. A matching classification does not establish PDF validity.
- **Use sample** drops the comparison input and restores the 44-byte greeting. The walkthrough always uses this fixture.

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

## Inspect bytes

Use the arrow keys or select a byte. Try **Whitespace traps** to compare a null byte (`00`, whitespace)
with a vertical tab (`0B`, regular). Text edits use UTF-8 and the browser’s line endings. Use Hex for exact bytes.
The editor accepts up to 16 KiB. Open or drop a local PDF up to 8 MiB to inspect its raw bytes, 48 at a time.
The inspector classifies every byte in isolation, including compressed bytes. Uploaded files stay in raw inspection mode.
Choose **Compare this PDF** to race the file without changing the inspector.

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
or select any byte to locate its token. Editing hides the lesson. This example exports only integers, reals
and operator candidates with one-byte offsets for the fixed sample. The race still uses `scan_plain`.

Choose **hello.pdf · raw file** to see the latest [classic cross-reference section](../docs/specification.md#classic-cross-reference-sections).
The Blood worker reports the entry count. Select **xref** or **Trailer dictionary** to inspect the keyword or the first `<` at its original byte position.
The same controls appear on other inputs with a readable, nonempty classic section of up to 4,096 entries.
When [document loading](../docs/document.md) also succeeds, the inspector shows the revision count,
current index size and a **Root** button. Select it to visit the current catalog header, including
after an incremental update. The WebAssembly inspector uses plain names, up to 32 revisions and
4,096 rows in total. A missing index leaves the provisional section controls available.
The [offline test](test_browser.py) also changes the layout and damages a row to check that the controls update and disappear.

Select **ASCII85Decode** to pass the editor bytes to the [Blood filter](../src/ascii85.blood).
The byte map covers the encoded input. The preview shows the input range and decoded size, then the first
32 output bytes in hex and printable ASCII (a dot marks other bytes). Edit the sample to try another stream.
For example, `zz~>` expands to eight zero bytes. On rejection the preview shows how many input bytes Blood examined.
The WebAssembly bridge uses up to four output bytes per input byte and omits the detailed native error code.
Selecting another example or opening a file closes the preview. The race's PDF extraction rules are unchanged.

Choose **Dictionary and reference** in **Inspect bytes**. Blood reads the editable object and
returns each node's type and half-open source range. Select a range to jump to its first byte.
Try changing `9 2 R` to `9 2` to see two integers. This view appears for one complete dictionary
or array up to 255 input bytes and 32 nodes, using [unescaped names](../docs/specification.md#dictionaries-and-references).
Unsupported syntax or larger inputs still get byte classification. The view never resolves references.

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
lookups, stale references and page order. Both race tokenizers run on 2,560 fragments spanning the byte domain.
They also compare edited and compressed PDFs, switch to whole-file classification, and check cancellation, replacement and invalid files.
Faults change the stream budget, font name, instruction offsets and a reference class at startup.
Other faults corrupt race results after warmup, including a byte beyond the visible preview. No test requires a particular winner.

## Publish on Vercel

The hosted version is a manual static deployment. After validation, deploy just the generated page
from the repository root with `vercel deploy build/playground --project visceral-playground --prod`.
Check that the public page matches the tested HTML. Use `/#compare` to open the race directly.
The default route starts the walkthrough.

## Extend it with the parser

1. Keep implementation code in [src](../src/). The builder copies those sources and the [page tree example](../examples/page_tree.blood)
   into a temporary package with [web-only exports](bridge/). This keeps browser-specific FFI out of the native package.
2. Expose the smallest useful result with source byte offsets. Show the output in the lesson. Explain any interpretation or preview supplied by the interface.
3. Add a small example and a [browser check](test_browser.py). For specification examples, embed just the [input bytes](../tests/specification/content.json) and keep expected answers independent. The inspector also includes a generated byte range, an extra vertical tab and both raw PDFs.
4. Compare speed only for equivalent work. Check output before displaying results.
