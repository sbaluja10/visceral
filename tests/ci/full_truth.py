"""Measure known text separately from agreement on the public PDF corpus."""
from collections import Counter
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import subprocess

from tests.text_corpus import runner

FONTS = ("helv", "hebo", "tiro", "tibo", "cour", "coit")
RFCS = ("9000", "9110", "9111", "9112", "9113", "9114", "9239", "9293", "9457", "9535")
PINS = Path(__file__).with_name("rfc_sources.json")
LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"})
# Fixed case and character totals keep accidental omissions out of the report.
EXPECTED = {"invoices": (1000, 7206447), "layouts": (36, 1392), "abstracts": (10, 3481)}


def empty():
    return Counter(cases=0, exact=0, missing=0, reference=0, output=0, edits=0)


def record(counts, expected, actual, distance):
    """A missing result costs all expected characters, including for an unopened PDF."""
    if not expected:
        raise ValueError("Empty expected text")
    result = actual or ""
    counts.update(cases=1, exact=int(result == expected), missing=int(not result),
                  reference=len(expected), output=len(result), edits=distance(expected, result))


def validate(totals):
    if not isinstance(totals, dict) or totals.keys() != EXPECTED.keys():
        raise ValueError("Missing known-text measurements")
    for name, (cases, size) in EXPECTED.items():
        row = totals[name]
        if (not isinstance(row, dict) or row.keys() != empty().keys()
                or any(type(n) is not int or n < 0 for n in row.values())
                or (row["cases"], row["reference"]) != (cases, size)
                or row["exact"] + row["missing"] > cases
                or (name == "invoices" and row["exact"] != cases)
                or (row["edits"] == 0) != (row["exact"] == cases)
                or not max(cases - row["exact"], abs(row["output"] - size)) <= row["edits"] <= size + row["output"]):
            raise ValueError(f"Invalid known-text measurement for {name}")


def layouts():
    """Original one-page controls. Each cell is a separate PDF text operation."""
    import pymupdf

    for family in FONTS:
        font = pymupdf.Font(family)
        cases = (
            (("Item", "Quantity", "Price"), ("Café", "12", "£3.50"), ("Thé", "8", "€2.75")),
            (("Łódź — Αθήνα — Москва",), ("ﬁrst ﬂoor • naïve façade",)),
            (("∑ x² ≥ 0",), ("∫ f(t) dt ≈ π × 2",), ("α + β = γ",)),
        )
        for cells in cases:
            for compressed in (False, True):
                with pymupdf.open() as doc:
                    page = doc.new_page(width=612, height=792)
                    page.insert_font(fontname="Embedded", fontbuffer=font.buffer)
                    for row, values in enumerate(cells):
                        for col, value in enumerate(values):
                            if not all(font.has_glyph(ord(ch)) for ch in value):
                                raise ValueError(f"Missing glyph in {family}")
                            page.insert_text((50 + 170 * col, 60 + 25 * row), value,
                                             fontsize=12, fontname="Embedded")
                    doc.subset_fonts()
                    yield doc.tobytes(deflate=compressed, no_new_id=True), "".join(map("".join, cells))


def compact(text):
    return runner.without_whitespace(text.translate(LIGATURES))


def html_abstract(html):
    # The ten pinned HTML editions mark each paragraph and link back with a pilcrow.
    paragraphs = re.findall(r'<p id="section-abstract-\d+">(.*?)</p>', html, re.S)
    text = unescape(re.sub(r"<[^<>]*>", "", "".join(paragraphs))).replace("¶", "")
    if not compact(text):
        raise ValueError("Missing HTML abstract")
    return compact(text)


def abstract(text, number):
    """Locate the whole first-page section without searching for the answer."""
    end = "IESGNote" if number == "9239" else "Stream:"
    body, found, _ = compact(text).partition("Abstract")[2].partition(end)
    return body if found else ""


def verify_printed(data, number, expected):
    """Check the HTML against PDF words and visible ink in an independent raster."""
    import pymupdf
    import pypdfium2

    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        words = pdf[0].get_text("words", sort=False)
    labels = [word[4] for word in words]
    start = labels.index("Abstract") + 1
    stop = labels.index("IESG" if number == "9239" else "Stream:", start)
    if compact("".join(labels[start:stop])) != expected:
        raise ValueError(f"RFC {number} PDF words differ from HTML")
    with pypdfium2.PdfDocument(data) as pdf:
        bitmap = pdf[0].render(scale=2, grayscale=True)
        try:
            pixels = bytes(bitmap.buffer)
            for word in words[start:stop]:
                x0, y0, x1, y1 = (pymupdf.Rect(word[:4]) * 2).irect
                if not (0 <= x0 < x1 <= bitmap.width and 0 <= y0 < y1 <= bitmap.height and
                        any(min(pixels[y * bitmap.stride + x0:y * bitmap.stride + x1]) < 160
                            for y in range(y0, y1))):
                    raise ValueError(f"RFC {number} word outside page or without ink")
        finally:
            bitmap.close()


def fetch(number, suffix, digest):
    url = f"https://www.rfc-editor.org/rfc/rfc{number}.{suffix}"
    data = subprocess.check_output(["curl", "-q", "-fsSL", "--retry", "3", "--max-time", "45",
                                    "--max-filesize", str(4 << 20), url])
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Changed RFC input at {url}")
    return data


def sources():
    pins = json.loads(PINS.read_text())
    if set(pins) != set(RFCS):
        raise ValueError("Changed RFC sample")
    for number in RFCS:
        html = fetch(number, "html", pins[number]["html"])
        data = fetch(number, "pdf", pins[number]["pdf"])
        expected = html_abstract(html.decode("utf-8"))
        verify_printed(data, number, expected)
        yield number, data, expected


def measure(worker, limits):
    from rapidfuzz.distance import Levenshtein

    def first_page(data, *, single=False):
        pages = []
        result = runner.worker(worker, data, timeout=120, limits=limits, page_text=pages)
        if result["status"] in runner.FATAL:
            raise ValueError(f"Known-text worker failed: {result['status']}")
        if single and len(pages) > 1:
            raise ValueError("Unexpected extra page in a generated control")
        return pages[0] if pages and isinstance(pages[0], str) else ""

    generated, published = empty(), empty()
    for data, expected in layouts():
        record(generated, expected, first_page(data, single=True), Levenshtein.distance)
    for number, data, expected in sources():
        record(published, expected, abstract(first_page(data), number), Levenshtein.distance)
    return {"layouts": generated, "abstracts": published}
