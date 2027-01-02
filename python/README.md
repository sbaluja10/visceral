# Visceral PDF

Extract text locally from a digital PDF. The wheel includes the native Blood parser and installs the `visceral` command. It requires Python 3.10 or later and has no runtime package dependencies.

Download the wheel for your system from [GitHub Releases](https://github.com/sbaluja10/visceral/releases). In a virtual environment, run `python -m pip install ./NAME.whl` with the downloaded filename.

```sh
visceral report.pdf
visceral --json - < report.pdf
```

```python
from pathlib import Path
from visceral_pdf import extract_pages

for number, text in enumerate(extract_pages(Path("report.pdf").read_bytes()), 1):
    print(number, text)
```

Plain text uses a form feed between pages. JSON returns an object with a `pages` array. A blank page keeps its position. An entirely blank, invalid or unsupported file raises `visceral_pdf.ExtractionError`. The CLI returns nonzero and writes errors to stderr without partial text.

## Upgrading from 0.1.0a1

Version 0.1.0a2 infers spaces, line breaks and reading order from page geometry by default. This can change text and character offsets within a page. Rebuild indexes that store offsets into earlier output. Check columns and tables against the original PDF.

The input limit increases from 8 MiB to 32 MiB. Each worker still has 30 seconds and a 16 MiB limit on intermediate JSON containing Unicode scalar numbers. Keep a fallback for unsupported files and scans. There is no OCR. The worker runs in a separate local process and writes intermediate data to a temporary file. Use your own sandbox for untrusted input.
