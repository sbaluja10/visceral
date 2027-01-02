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

By default, text follows drawing order. Use `visceral --document --json report.pdf` or `extract_pages(pdf, document=True)` to infer word spacing, lines and reading order. This mode also enables additional PDF compatibility rules. It can change character offsets and use tabs between cells. Verify columns and table rows before relying on them.

Both modes limit input to 8 MiB, the worker to 30 seconds and intermediate JSON containing Unicode scalar numbers to 16 MiB. Keep a fallback for unsupported files and scans. There is no OCR. The selected worker runs in a separate local process and writes intermediate data to a temporary file. Use your own sandbox for untrusted input.
