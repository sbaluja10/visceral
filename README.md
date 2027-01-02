![Visceral, an engraved heart beating through a stack of paper](docs/visceral-cover.png)

# Visceral

**Extract text from downloaded PDFs, one page at a time.** Visceral is a
[Blood](https://github.com/anomalyco/blood) library for crawlers, search
indexers and document pipelines. Give it PDF bytes and keep each page’s
text with its source URL and page number. Extraction runs locally.

**Alpha** · [Try your PDF in the browser](https://visceral-playground.vercel.app/#text-race) · [CLI and Python](#install-the-cli-and-python-package) ·
[Agent setup](AGENTS.md#install-or-embed-visceral) · [Coverage](https://github.com/sbaluja10/visceral/tree/pdf-coverage) · [MIT](LICENSE)

## Install the CLI and Python package

Choose a wheel from [GitHub Releases](https://github.com/sbaluja10/visceral/releases)
for Apple Silicon (macOS 15+) or x86-64 Linux (glibc 2.36+). The wheel includes
the parser. You only need Python 3.10 or later. In a virtual environment, replace
`NAME.whl` with your download.

```sh
python -m pip install ./NAME.whl
visceral report.pdf
visceral --json - < report.pdf
```

```python
from pathlib import Path
from visceral_pdf import extract_pages

pages = extract_pages(Path("report.pdf").read_bytes())
```

With a wheel built from this checkout, use `visceral --document report.pdf`
or `extract_pages(pdf, document=True)` to infer word spacing and reading
order. The default keeps drawing order. Both modes preserve physical pages.

[Package limits and errors](python/README.md) · [Build wheels](docs/wheels.md)

## Try a PDF

Use Python 3.12 and [Blood 0.0.28](https://github.com/anomalyco/blood/releases/tag/v0.0.28)
on Linux. The [Linux setup](docs/crawler.md#install-on-linux-x86-64) includes
a checksum-verified compiler install. There are no Python packages to install.

```sh
git clone https://github.com/sbaluja10/visceral.git
cd visceral
blood pkg fetch
python3.12 -IS examples/crawler.py --build
python3.12 -IS examples/crawler.py < fixtures/synthetic/hello.pdf
```

```json
{"pages": ["Hello, Blood!"]}
```

Build once. Then pipe **one downloaded PDF** into the [example](examples/crawler.py)
for each job. The first item is physical page 1. Blank pages keep their place.
A failed page produces a nonzero exit and an error without partial text.

```sh
python3.12 -IS examples/crawler.py < report.pdf
```

Add [`--document`](docs/crawler.md#choose-the-text-mode) to the crawler
command for readable text with inferred spaces, lines and table rows.

## Embed in a scraper

Pass your download buffer to the worker from [Python](docs/crawler.md#call-from-python),
[Node.js](docs/crawler.md#call-from-nodejs), [Rust](docs/crawler.md#call-from-rust)
or [Go](docs/crawler.md#call-from-go). All four examples use the same local
process and JSON contract. [Blood](docs/crawler.md#embed-in-blood) callers
can use the library directly.

## Where it fits

- **Index digital PDFs.** The example accepts up to 8 MiB per file. Keep
  download limits, concurrency and retries in your crawler.
- **Route exceptional files.** Send image-only scans to OCR. Keep a retry
  path for unsupported PDFs. The example includes neither OCR nor a second reader.
- **Check text quality.** Text follows drawing order by default. Columns can interleave,
  words can join and tables can lose their structure. Sample pages before
  indexing at scale. A successful parse does not certify the text.

## Speed on public PDFs

Two **unreleased development builds** processed the same 462 PDFs with
identical per-document output hashes. Total cold extraction time fell from
**202.16 to 25.93 seconds native** and **395.85 to 59.68 seconds in WebAssembly**.
That is **7.8× and 6.6× the throughput** on those files.

The later build delivered 470 of 600 attempted PDFs. PDFium and PDF.js each
delivered all 600. These measurements exclude downloads and use dedicated
benchmark adapters. They do not measure this checkout or the Python example.
[Timing details and comparisons](docs/crawler.md#performance-and-coverage)

## Go deeper

[Library guide](docs/getting-started.md) · [File reader](docs/file-reader.md) ·
[Page text](docs/page-text.md) · [Browser playground](playground/README.md) ·
[Historical accuracy checks](docs/extraction-results.md) · [Contributing](AGENTS.md)

Cover artwork rendered with [Bloodshot](https://github.com/anomalyco/bloodshot).
