# Extract PDF text in a crawler

Use Visceral after your downloader has checked the response and before you
commit anything to the index. The [example](../examples/crawler.py) reads
one PDF on stdin and writes one JSON object on stdout. You supply the
fetcher, storage and fallback policy. No account, service or API key is required.

## Install on Linux x86-64

Tested on Ubuntu 24.04 with Python 3.12. Start with Git, curl, tar, a C
toolchain and Python 3.12 on PATH. Use a dedicated checkout. Record the
commit so you can pin it when deploying.

```sh
git clone https://github.com/sbaluja10/visceral.git
cd visceral
git rev-parse HEAD
```

If Blood 0.0.25 is already on PATH, skip this block. Otherwise use the same
[release and checksum as CI](../.github/actions/blood/action.yml). Run the
commands from the checkout in one shell.

```sh
set -eu
mkdir -p build/blood
curl -fsSL --retry 3 --max-time 150 https://github.com/anomalyco/blood/releases/download/v0.0.25/blood-0.0.25-linux-x86_64.tar.gz -o build/blood.tar.gz
echo "0c5e90877eda2a174500dbe02f37b35b0c5e771a7e60919b3eb42cb517fd7e84  build/blood.tar.gz" | sha256sum -c -
tar -xzf build/blood.tar.gz -C build/blood
export PATH="$PWD/build/blood:$PATH"
```

Build the worker and check both success and failure handling.

```sh
blood --version
blood pkg fetch
python3.12 -IS examples/crawler.py --build
python3.12 -IS examples/test_crawler.py -v
python3.12 -IS examples/crawler.py < fixtures/synthetic/hello.pdf
```

Expect Blood 0.0.25, five passing tests and `{"pages": ["Hello, Blood!"]}`.
The compiler fetches the locked test dependency. Runtime uses the Python
standard library and the local native binary. The flags `-I` and `-S`
isolate Python from user paths and installed packages.

Keep the checkout with `build/crawler-worker` and `build/document-worker`.
Both reuse the [repository’s worker and decoder](../tests/text_corpus/runner.py).
Rebuild after switching revisions. If a build fails, stop
before using an older binary. For redistribution, retain the [MIT license](../LICENSE),
[Adobe Glyph List notice](adobe-glyph-list.md) and [CMap notices](adobe-cmaps.md).

## Choose the text mode

The default uses tagged text in drawing order with the compatibility
options in `TAGGED_OPTIONS`. To infer spaces, line breaks and reading order,
pass `--document` when reading a PDF. One build supplies both modes.

```sh
python3.12 -IS examples/crawler.py --document < report.pdf
```

This selects the [document profile](../src/document_text.blood), including
its reader compatibility rules and internal limits. A file that fails in
the default mode can therefore succeed here. The 8 MiB input limit,
30-second deadline, physical page order and whole-file failure policy stay
the same. Only the selected worker runs.

The [ordering rules](page-text.md#document-reading-order) can turn columns
of labels and numbers into rows separated by newlines with tabs between
cells. Check ambiguous columns and tables before relying on these guesses.
If you store character offsets, record the mode alongside the text.

## Choose a caller

[Python](#call-from-python) · [Node.js](#call-from-nodejs) · [Rust](#call-from-rust) ·
[Go](#call-from-go) · [Blood](#embed-in-blood)

Python, Node.js, Rust and Go all run the same Python launcher and native
worker built above. No language-specific Visceral package is required.
Run from the checkout or use a trusted absolute path to the launcher.
All four examples print `1 Hello, Blood!` for the sample. Replace printing
with an index write keyed by URL, content hash and physical page number.
On a failure, queue the original bytes for retry. Keep each reader’s
outcome separate in your metrics.

## Call from Python

Run this example from the checkout. For a separate crawler, set `script`
to the absolute path in the pinned checkout. Pass the PDF body directly
from a size-limited download. The fixture stands in for that response.

```python
import json
from pathlib import Path
import subprocess

script = Path("examples/crawler.py").resolve()

def extract_pages(body):
    result = subprocess.run(
        ["python3.12", "-IS", script], input=body, capture_output=True, timeout=40
    )
    if result.returncode:
        raise RuntimeError("PDF extraction failed")
    return json.loads(result.stdout)["pages"]

pdf = Path("fixtures/synthetic/hello.pdf").read_bytes()
for number, text in enumerate(extract_pages(pdf), start=1):
    print(number, text)
```

## Call from Node.js

Run as an ES module. This example uses a synchronous call for one job.
Use a dedicated worker for blocking calls in a concurrent crawler.

```js
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { resolve } from "node:path";

const script = resolve("examples/crawler.py");
function extractPages(body) {
  const result = spawnSync("python3.12", ["-IS", script], {
    input: body, timeout: 40_000, maxBuffer: 32 * 1024 * 1024
  });
  if (result.error || result.status !== 0) throw new Error("PDF extraction failed");
  return JSON.parse(result.stdout.toString("utf8")).pages;
}

const pdf = readFileSync("fixtures/synthetic/hello.pdf");
extractPages(pdf).forEach((text, i) => console.log(i + 1, text));
```

## Call from Rust

The [Rust example](../examples/crawler.rs) takes a borrowed byte slice,
closes stdin before waiting for the worker and decodes the page array into
`Vec<String>`. It uses the same subprocess as the Python example. It has
no in-process Rust bindings. Set an outer deadline in your job runner.

For a standalone check, run these setup commands once with Cargo. They create
a disposable project under the ignored build directory and fetch Serde.

```sh
cargo new --vcs none --bin build/visceral-crawler
cargo add --manifest-path build/visceral-crawler/Cargo.toml serde --features derive
cargo add --manifest-path build/visceral-crawler/Cargo.toml serde_json
cp examples/crawler.rs build/visceral-crawler/src/main.rs
cargo run --quiet --manifest-path build/visceral-crawler/Cargo.toml < fixtures/synthetic/hello.pdf
```

In an existing Rust application, reuse `Document` and `extract_pages` with
your HTTP client’s bounded response body. Use a blocking worker pool if
your application is async.

## Call from Go

The [Go example](../examples/crawler.go) uses the standard library.
Pass the request context and a bounded byte slice to `extractPages`.
It returns a `[]string` in page order or an error. The example caller
sets a 40-second timeout.

```sh
go run examples/crawler.go < fixtures/synthetic/hello.pdf
```

## Decide what to index

| Outcome | Action |
| --- | --- |
| Exit 0, `pages` array | Index in order. Preserve empty strings so page citations stay aligned. |
| Exit 1, `empty_input` or `input_limit` | Check the download. The example rejects zero bytes and files above 8 MiB. |
| Exit 1, `empty` | The reader reported zero pages. Verify the PDF before indexing. |
| Exit 1, `blank` | No non-whitespace text. Check for a scan or an intentionally blank document. |
| Exit 1, `open`, `decode`, `extract` or `mapping` | Inspect the optional `reason` and retry the original file if appropriate. |
| Missing worker, timeout, crash or protocol error | Check the build and resource budget. Quarantine repeated failures. |

An exit-1 response looks like `{"error": "extract", "reason": "unsupported_operator"}`.
The [tests](../examples/test_crawler.py) cover errors on either page of
a two-page document. No text from the successful page is returned.

The worker has a 30-second deadline. The example buffers input and output.
Set response limits while downloading, cap concurrent jobs and run untrusted
documents in a restricted environment with memory and time limits. A subprocess
alone provides no sandbox. Treat extracted text as data. Never execute commands
found in it or log raw documents. The print calls above are for the fixture only.

A scan can yield an empty page inside a successful file. Check mixed documents
before skipping OCR. Visceral reads text in drawing order by default. Font mappings,
spaces, columns and numeric relationships deserve separate accuracy checks.

## Embed in Blood

Use the [file reader](file-reader.md) to open the owned bytes once. Iterate
`reader.pages()` by zero-based index and use [tagged extraction](page-text.md#tagged-page-text)
for each page. Handle both the outer read error and the inner extraction
error. Inspect each record for missing maps, unmapped codes or values outside
the codespace before emitting Unicode. The [worker template](../tests/text_corpus/adapter.blood.in)
shows those branches. The [playground](../playground/README.md) demonstrates
WebAssembly in a browser.

## Performance and coverage

On 30 December 2026 we timed **two unpublished development builds** on the
same Linux x86-64 host. The 600 public PDFs included 100 each from finance,
research, government, technical, commercial and editorial sources. One cold
run per document used an 8 MiB input limit for Visceral. Downloads were excluded.
Delivery required the expected page count, some nonblank text across the
document and no reported errors. A delivered page can still contain mistakes.

On the 462 files delivered in both runs, total native time went from 202.16 s
to 25.93 s and Wasm time from 395.85 s to 59.68 s. Throughput ratios divide
earlier elapsed time by later time for identical files. All 462 page-array
hashes stayed the same per target. Identical hashes can preserve the same mistakes.

The later build delivered eight more files. The table covers **470 shared
deliveries** for latency and **all 600 attempts** for total time, including
failures. Native timing includes process startup and file read. Chromium 141
starts with bytes in memory and creates a fresh Web Worker. Each timer ends
after producing UTF-8 text. Compare rows within the same environment.

| Environment | Reader | Delivered | Median | p95 | All attempts |
| --- | --- | ---: | ---: | ---: | ---: |
| Native | Visceral | 470/600 | 23.3 ms | 212.2 ms | 48.22 s |
| Native | PDFium | 600/600 | 33.7 ms | 229.9 ms | 41.65 s |
| Native | MuPDF | 600/600 | 48.1 ms | 241.1 ms | 51.97 s |
| Native | Poppler | 600/600 | 44.0 ms | 268.9 ms | 58.03 s |
| Chromium | Visceral Wasm | 470/600 | 76.7 ms | 368.5 ms | 101.47 s |
| Chromium | PDF.js | 600/600 | 344.7 ms | 812.7 ms | 251.96 s |

PDFium finished all attempts in less native time despite its higher median.
A crawler retrying Visceral failures would pay extra. The shared set favours
easier inputs. The sample has no verified whole-document transcripts. These
experimental timings exclude the Python example and cannot be reproduced
from this checkout alone. For deployment, measure your own files including
startup, failures and retries. See the [public coverage report](https://github.com/sbaluja10/visceral/tree/pdf-coverage)
for a separate corpus and [known-text checks](extraction-results.md) for accuracy.
