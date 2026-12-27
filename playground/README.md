# Visceral playground

Open the [live race](https://visceral-playground.vercel.app/#compare) and choose or drop a PDF to start a comparison.
Files stay in browser memory. There is no upload endpoint or analytics.

## Build offline HTML

Run `make playground` from the repository root. Open `build/playground/index.html` directly in a recent browser and press **Play walkthrough**. The file includes the sample PDF, its preview, the Blood WebAssembly module and the interface. You can copy it to another machine. Files stay local.

The build needs Python 3.12+, [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25)
and LLVM’s `wasm-ld`. Set `BLOOD_WASM_LD` to the linker path if necessary.
The builder also checks for the linker bundled with Rust when `rustc` is available.
The first build also uses curl to fetch [pdf-lib 1.17.1](https://www.npmjs.com/package/pdf-lib/v/1.17.1).
The builder checks the npm archive against its pinned SHA-256, caches it under `build/` and embeds
the library with its MIT license. The browser needs WebAssembly and Web Workers.
Flate pages use the browser’s DecompressionStream. No server is required.

## Walkthrough

Pause or step through the 44 bytes behind the greeting in [hello.pdf](../fixtures/synthetic/hello.pdf).
The slash in `/F1` starts a name. The space in `(Hello, Blood!)` belongs to the same string.
The [Blood scanner](../src/plain.blood) produces ten tokens. Each highlighted piece comes from its actual byte marks.

The [builder](build.py) selects bytes 379 through 422 of the known, uncompressed fixture and checks them against the example.
The page preview is a pre-rendered detail from that file. The [lesson](tour.js) explains the meanings of its five commands.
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
The inspector classifies every byte in isolation, including compressed bytes. Choose **Compare this PDF** to race the file without changing the inspector.

## Test the page

With Chrome installed, use [uv](https://docs.astral.sh/uv/) to run the browser tests in an isolated environment.

```sh
uv run --no-project --with playwright==1.66.1 make test-playground PYTHON=python
```

Alternatively, install `playwright==1.66.1` in a virtual environment and run `make test-playground PYTHON=.venv/bin/python`.
For Playwright’s bundled Chromium, install it with `python -m playwright install chromium` in that environment and set
`PLAYGROUND_BROWSER=chromium`. The browser checks run offline against the freshly built HTML, separately from `make ci`.
They compare both tokenizers on 2,560 fragments spanning the byte domain. They also compare edited and compressed PDFs, switch to whole-file classification, and check cancellation, replacement and invalid files.
Faults corrupt a reference class at startup and race results after warmup, including a byte beyond the visible preview. No test requires a particular winner.

## Publish on Vercel

The hosted version is a manual static deployment. After validation, deploy just the generated page
from the repository root with `vercel deploy build/playground --project visceral-playground --prod`.
Check that the public page matches the tested HTML. Use `/#compare` to open the race directly.
The default route starts the walkthrough.

## Extend it with the parser

1. Keep implementation code in [src](../src/). The builder copies those sources into a temporary package with
   [web-only exports](bridge/web.blood). This keeps browser-specific FFI out of the native package.
2. Expose the smallest useful result with source byte offsets. Show the output in the lesson. Explain any interpretation or preview supplied by the interface.
3. Add a small example and a [browser check](test_browser.py). For specification examples, embed just the [input bytes](../tests/specification/content.json) and keep expected answers independent. The inspector also includes a generated byte range, an extra vertical tab and the raw PDF.
4. Compare speed only for equivalent work. Check output before displaying results.
