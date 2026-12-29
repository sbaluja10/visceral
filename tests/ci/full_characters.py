"""Page-aligned character error counts. Only integers leave the measuring process."""
from collections import Counter

from tests.text_corpus import runner

VERSION = "4.0.1"
READERS = {"mupdf": "PyMuPDF", "pdfium": "PDFium"}
MODES = {"raw": str, "lines": runner.without_lines, "compact": runner.without_whitespace}


def empty():
    fields = {f"{mode}_{field}": 0 for mode in MODES for field in ("reference", "output", "edits")}
    return {name: Counter(pages=0, unavailable=0, **fields) for name in READERS}


def count(pages, references, distance):
    """Sum unit-cost edits on completed pages, including empty strings on either side."""
    totals = empty()
    for name, counts in totals.items():
        for actual, expected in zip(pages, references[name], strict=True):
            if not isinstance(actual, str):
                continue
            if expected == {"status": "unicode_error"}:
                counts["unavailable"] += 1
                continue
            counts["pages"] += 1
            for mode, normalize in MODES.items():
                source, result = normalize(expected), normalize(actual)
                counts[mode + "_reference"] += len(source)
                counts[mode + "_output"] += len(result)
                counts[mode + "_edits"] += distance(source, result)
    return totals


def validate(report):
    """Account for each completed page once for each reader before publication."""
    totals = report.get("characters")
    if (report.get("rapidfuzz") != VERSION or not isinstance(totals, dict)
            or totals.keys() != READERS.keys()):
        raise ValueError("Missing character counts or unexpected distance version")
    pages = report["pages"]
    completed = pages["nonempty"] + pages["blank"]
    for name, template in empty().items():
        counts = totals[name]
        if (not isinstance(counts, dict) or counts.keys() != template.keys()
                or any(type(n) is not int or n < 0 for n in counts.values())
                or counts["pages"] + counts["unavailable"] != completed
                or (name == "mupdf" and counts["unavailable"])
                or counts["compact_output"] < pages["nonempty"] - counts["unavailable"]):
            raise ValueError("Invalid character counts")
        previous = None
        for mode in MODES:
            current = tuple(counts[mode + "_" + k] for k in ("reference", "output", "edits"))
            ref, out, edits = current
            # Removing the same set of characters cannot increase distance or length.
            if (not abs(ref - out) <= edits <= ref + out
                    or (not counts["pages"] and any(current))
                    or (previous and any(a > b for a, b in zip(current, previous)))):
                raise ValueError("Inconsistent edit totals")
            previous = current
    # PDFium can omit pages that PyMuPDF scored, but never add any.
    for mode in MODES:
        key = mode + "_output"
        difference = totals["mupdf"][key] - totals["pdfium"][key]
        if difference < 0 or (difference and not totals["pdfium"]["unavailable"]):
            raise ValueError("Inconsistent Visceral character counts")
