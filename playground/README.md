# Visceral playground

Build a single offline page from this checkout. From the repository root, run

```sh
make playground
```

Open `build/playground/index.html` directly in a recent browser with WebAssembly and Web Workers enabled.
You can copy the file to another machine. It includes the compiled parser, samples and interface. No server or upload is involved.

The build needs Python 3.12+, [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25)
and LLVM’s `wasm-ld`. Set `BLOOD_WASM_LD` to the linker path if necessary.
The builder also checks for the linker bundled with Rust when `rustc` is available.

## Try it

- **Explore** starts with the 44 bytes of the greeting in [hello.pdf](../fixtures/synthetic/hello.pdf).
  Select the slash in `/F1` and use the arrow keys to see where a delimiter gives way to regular bytes.
  Switch to **Whitespace traps** to compare a null byte (`00`, whitespace) with a vertical tab (`0B`, regular).
- **Replay** reveals the classifications in order. Pause, step or drag the slider.
  Byte offsets start at zero. The progress counter starts at one. Totals cover the entire input.
- **Race** times the same classification task in Blood WebAssembly and an independent JavaScript table.
  It checks all 256 byte values at startup. A disagreement prevents startup or invalidates the timing.

Text edits use UTF-8 and the browser’s line endings. Use Hex for exact bytes, including CR, NUL or invalid UTF-8.
The editor accepts up to 16 KiB of bytes. Open or drop a local PDF up to 8 MiB to inspect its raw bytes, 48 at a time.
The page treats every byte in isolation under [ISO 32000-1:2008 §7.2.2](../docs/specification.md).
For example, the space in `(Hello, Blood!)` has the whitespace byte class but belongs to the string.
The current classifier cannot recognize strings, find page content, decompress streams or render pages.

## How the comparison works

Both loops read the same bytes and write one class per byte into separate buffers.
Small inputs repeat in full to reach at least 256 KiB. The worker warms up both loops and checks every output
byte before timing and after each of nine rounds. Each round reverses the order and times repeated passes
for at least 12 ms per implementation, capped at 4,096 passes. The bars show median throughput in decimal MB/s.
Timing includes the Wasm call. It excludes input repetition, allocation, file reading, copying, comparison and display.

Browser load, timer precision, caching and repeated inputs affect results. Use the [native benchmarks](../benchmarks/README.md)
for regressions. A comparison with a PDF engine such as PDF.js needs a shared parsing task and equivalent output first.

## Test the page

With Chrome installed, use [uv](https://docs.astral.sh/uv/) to run the browser tests in an isolated environment.

```sh
uv run --no-project --with playwright==1.66.1 make test-playground PYTHON=python
```

Alternatively, install `playwright==1.66.1` in a virtual environment and run `make test-playground PYTHON=.venv/bin/python`.
For Playwright’s bundled Chromium, install it with `python -m playwright install chromium` in that environment and set
`PLAYGROUND_BROWSER=chromium`. The browser checks run offline against the freshly built HTML, separately from `make ci`.
They include a deliberately wrong reference table and require the page to reject it. They make no speed assertions.

## Extend it with the parser

1. Keep the implementation in [src](../src/). The [builder](build.py) copies those sources into a temporary
   Blood package with a [web-only export](bridge/web.blood). The native package stays free of browser-specific FFI.
2. Expose the smallest useful result, including source byte offsets where possible. Use [the worker](engine.js) for
   Wasm calls and [the interface](app.js) to display the result. Replay reveals existing output, without simulating parser decisions.
3. Add a small example and an observable check in [the browser suite](test_browser.py). The builder embeds only inputs
   from [the specification cases](../tests/specification/content.json). Keep expected answers and proof models independent.
4. Add a speed comparison only when both implementations perform equivalent work. Reject differing results before displaying numbers.
