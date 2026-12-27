# Visceral playground

Run `make playground` from the repository root. Open `build/playground/index.html` directly in a recent browser and press **Play walkthrough**. The file includes the sample PDF, its preview, the Blood WebAssembly module and the interface. You can copy it to another machine. Files stay local.

The build needs Python 3.12+, [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25)
and LLVM’s `wasm-ld`. Set `BLOOD_WASM_LD` to the linker path if necessary.
The builder also checks for the linker bundled with Rust when `rustc` is available.
The browser needs WebAssembly and Web Workers. No server is required.

## Walkthrough

Pause or step through the 44 bytes behind the greeting in [hello.pdf](../fixtures/synthetic/hello.pdf).
The slash in `/F1` starts a name. The space in `(Hello, Blood!)` belongs to the same string.
The [Blood scanner](../src/plain.blood) produces ten tokens. Each highlighted piece comes from its actual byte marks.

The [builder](build.py) selects bytes 379 through 422 of the known, uncompressed fixture and checks them against the example.
The page preview is a pre-rendered detail from that file. The [lesson](tour.js) explains the meanings of its five commands.
Visceral currently handles the [restricted token grammar](../docs/specification.md#plain-tokens). Locating page streams in arbitrary files,
interpreting operators and rendering pages are outside this implementation. The lesson stops on an unexpected token sequence.

To regenerate [the page preview](hello.png) from the original fixture, run from the repository root with pypdfium2 5.16.1 and Pillow installed.

```python
import pypdfium2

pdf = pypdfium2.PdfDocument("fixtures/synthetic/hello.pdf")
pdf[0].render(scale=4).to_pil().convert("L").save("playground/hello.png", optimize=True)
```

## Live race

Press **Start race**. Visceral in Blood WebAssembly and a separate JavaScript tokenizer process the same
44 bytes repeatedly. The JavaScript reader scans whole runs using its own character tables. Both readers mark each
source byte and restart at each copy. Both run in separate [workers](engine.js) with a common clock.

- Each worker warms up for at least 60 ms, then checks all output marks against the agreed sample. Both must be ready to race.
- The score counts whole batches of 512 copies completed before a shared five-second deadline. At approximately 75 ms intervals and at the finish, each worker checks the current batch and sends its count and a sample of its tokens. A mismatch clears both scores. Leaving the tab or changing views stops a running race.
- The chart plots reported counts against elapsed time. To keep the output readable, the animated strips move one token sequence per 25 million completed copies. Reduced motion shows a static sequence. The finish shows both complete sequences. No winner is preset.
- The race includes calls into Wasm, progress reports and live output checks. File I/O, module loading, buffer setup and rendering are outside the timed loops. Scheduling, CPU contention, power settings and caching affect the result.

This is a live demonstration of tokenization on one repeated input. It cannot predict full-document performance or establish a speedup over a general PDF engine. Use the [native benchmarks](../benchmarks/README.md) to measure regressions.

## Inspect bytes

Use the arrow keys or select a byte. Try **Whitespace traps** to compare a null byte (`00`, whitespace)
with a vertical tab (`0B`, regular). Text edits use UTF-8 and the browser’s line endings. Use Hex for exact bytes.
The editor accepts up to 16 KiB. Open or drop a local PDF up to 8 MiB to inspect its raw bytes, 48 at a time.
The inspector classifies every byte in isolation, including compressed bytes. The walkthrough and race always use the built-in sample.

## Test the page

With Chrome installed, use [uv](https://docs.astral.sh/uv/) to run the browser tests in an isolated environment.

```sh
uv run --no-project --with playwright==1.66.1 make test-playground PYTHON=python
```

Alternatively, install `playwright==1.66.1` in a virtual environment and run `make test-playground PYTHON=.venv/bin/python`.
For Playwright’s bundled Chromium, install it with `python -m playwright install chromium` in that environment and set
`PLAYGROUND_BROWSER=chromium`. The browser checks run offline against the freshly built HTML, separately from `make ci`.
They compare both tokenizers on 2,560 fragments spanning the byte domain. Separate tests deliberately corrupt a reference class at startup and a race result after warmup. No test requires a particular winner.

## Extend it with the parser

1. Keep implementation code in [src](../src/). The builder copies those sources into a temporary package with
   [web-only exports](bridge/web.blood). This keeps browser-specific FFI out of the native package.
2. Expose the smallest useful result with source byte offsets. Show the output in the lesson. Explain any interpretation or preview supplied by the interface.
3. Add a small example and a [browser check](test_browser.py). For specification examples, embed just the [input bytes](../tests/specification/content.json) and keep expected answers independent. The inspector also includes a generated byte range, an extra vertical tab and the raw PDF.
4. Compare speed only for equivalent work. Check output before displaying results.
