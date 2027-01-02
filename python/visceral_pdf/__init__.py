"""Local, all-or-nothing PDF text extraction."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryFile

MAX_INPUT = 8 << 20


class ExtractionError(Exception):
    """The document did not produce a complete, nonblank set of pages."""


def _decode(output: bytes) -> list[str]:
    # The native worker emits arrays of scalar values or fixed failure labels.
    # Reject the whole document before exposing any successful pages.
    if not output.startswith(b"["):
        raise ExtractionError("Cannot open this PDF")
    try:
        rows = json.loads(output)
        pages = []
        for row in rows:
            if isinstance(row, str) and row.isascii() and row.isidentifier():
                raise ExtractionError(f"Page {len(pages) + 1}: {row}")
            if not isinstance(row, list) or any(
                type(c) is not int or 0xD800 <= c <= 0xDFFF for c in row
            ):
                raise ValueError
            pages.append("".join(map(chr, row)))
    except (ValueError, OverflowError, RecursionError):
        raise ExtractionError("Invalid worker response") from None
    if not any(page.strip() for page in pages):
        raise ExtractionError("No extractable text")
    return pages


def extract_pages(pdf: bytes, *, document: bool = False) -> list[str]:
    """Return physical pages, including blanks. Use document=True for inferred spacing and reading order."""
    if not isinstance(pdf, bytes):
        raise TypeError("Expected PDF bytes")
    if not pdf or len(pdf) > MAX_INPUT:
        raise ExtractionError("Expected a nonempty PDF of at most 8 MiB")
    launcher = Path(__file__).with_name("_launch.py")
    command = [sys.executable, "-IS", str(launcher)]
    if document:
        command.append("--document")
    try:
        # A regular file lets the kernel enforce the worker's output limit.
        with TemporaryFile() as output:
            subprocess.run(command, input=pdf, stdout=output,
                           stderr=subprocess.DEVNULL, timeout=30, check=True)
            output.seek(0)
            return _decode(output.read())
    except subprocess.TimeoutExpired:
        raise ExtractionError("PDF extraction timed out") from None
    except (OSError, subprocess.CalledProcessError):
        raise ExtractionError("PDF worker failed or exceeded a resource limit") from None


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract UTF-8 text from a local PDF.")
    parser.add_argument("file", help="PDF path or - for standard input")
    parser.add_argument("--json", action="store_true", help="emit a JSON object with a pages array")
    parser.add_argument("--document", action="store_true", help="use document compatibility and infer spacing and reading order")
    parser.add_argument("--version", action="version", version="%(prog)s " + version("visceral-pdf"))
    args = parser.parse_args()
    try:
        if args.file == "-":
            pdf = sys.stdin.buffer.read(MAX_INPUT + 1)
        else:
            with open(args.file, "rb") as stream:
                pdf = stream.read(MAX_INPUT + 1)
        pages = extract_pages(pdf, document=args.document)
        text = json.dumps({"pages": pages}, ensure_ascii=False) if args.json else "\n\f\n".join(pages)
        sys.stdout.buffer.write((text + "\n").encode())
        return 0
    except (ExtractionError, OSError) as error:
        print(f"visceral: {error}", file=sys.stderr)
        return 1
