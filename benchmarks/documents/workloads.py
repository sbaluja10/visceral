"""Original, redistributable in-memory PDF 1.7 workloads and output oracles."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import struct
import zlib

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures/synthetic"
DIGESTS = {
    "hello": "2742569e9f7656c82f56fcbe676cddb5efa51ed5c9b911eda8071b3ea64ee2b7",
    "hello-hybrid": "070867f3568f2d3b7bdee67bb87d7e31c034343a9666022202ba9698474137a4",
    "hello-xref": "242a5e65e2199ea25770b71714289d0aa9bf7d86346b54ebb8b0d347ecf95545",
    "hello-linearized-stream": "eb8b42e916eaf128c3be50d6b20ad6d9d7a446eada7c0bc99432ac6ac71a9390",
    "hello-linearized-row": "14d364e3873a1a63d42de4e75374fbd0c9ef1d7008fbbb7944844e1608eaa03b",
    "hello-linearized": "1e00e43494ed13dd59d8737a458f4ce6f50accffa4ab9ad50b9a016628ceee08",
    "hello-reuse": "68bf024f00ce585faa32b32e695f776e17c2f4541238f0488d614358ee9d7719",
    "hello-packed-space": "9514e127dd67f94194f432b924a34fe30f40bc22e44e7a695bf9d85bb6a35722",
    "hello-packed": "064fd6848c35a25c3afc3885d0f71748028dbd2a80e7450dd9bc44e047c31119",
    "hello-flate": "ce1ba8e79997be87b427fee2476945176fb5c74665c213cb1151b237e5f41489",
    "hello-blank-line": "6495cd210d5f88a017622c45881f2da128fb8ccd2a30a1cc145ac8cdd084fd2a",
    "ledger": "5658da122316e519e0a1019c0fa2aaf38323f880be666d6e6e1c0a1d389778e4",
    "ledger-png": "619548f3e57d39df37417d2260fe54f48403b8bfa287d8ccbc3d3ab6ac4d277b",
    "ledger-flate": "0e85f7820de79cef6ec6bbeadcfb2605a937f09deed07d6fa58fc7e12f540e6c",
}
STAGES = {"open": 1, "pages": 2, "operations": 4, "objects": 8}


@dataclass(frozen=True)
class Line:
    size: int
    x: int
    y: int
    text: bytes


@dataclass(frozen=True)
class Page:
    width: int
    height: int
    lines: tuple[Line, ...]


@dataclass(frozen=True)
class Workload:
    name: str
    data: bytes
    pages: tuple[Page, ...]

    def expected(self, stage):
        """Native u32 words. Op tags and record layouts are in adapter.h."""
        words = [17, len(self.pages)]
        if stage != "open":
            for page in self.pages:
                words.extend([page.width, page.height])
                if stage == "pages":
                    continue
                words.append(len(page.lines) * (5 if stage == "operations" else 1))
                for line in page.lines:
                    if stage == "operations":
                        words.extend([1, 2, 2, *b"F1", line.size, 3, line.x, line.y,
                                      4, len(line.text), *line.text, 5])
                    elif stage == "objects":
                        words.extend([1, line.size, line.x, line.y, len(line.text), *line.text])
                    else:
                        raise ValueError(stage)
        return struct.pack(f"={len(words)}I", *words)


def png_up(stream, width):
    # Trailing PDF whitespace completes the last row without changing any operation.
    source = bytes(stream) + b" " * (-len(stream) % width)
    above = bytes(width)
    tagged = bytearray()
    for i in range(0, len(source), width):
        row = source[i:i + width]
        tagged.append(2)
        tagged.extend((byte - prior) % 256 for byte, prior in zip(row, above, strict=True))
        above = row
    return tagged


def ledger(flate, *, png=False):
    if png and not flate:
        raise ValueError("PNG prediction requires FlateDecode")
    # Two branches, inherited resources, two separate content streams per leaf.
    # Author the source spellings separately from the expected decoded values.
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [4 0 R 5 0 R] /Count 24 "
        b"/Resources << /Font << /F1 3 0 R >> >> >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    # Walk in the opposite order to physical page objects.
    for start in (75, 39):
        kids = b" ".join(b"%d 0 R" % i for i in range(start, start - 36, -3))
        objects.append(b"<< /Type /Pages /Parent 2 0 R /Kids [%s] /Count 12 >>" % kids)
    pages = []
    for p in reversed(range(24)):
        number = len(objects) + 1
        objects.append(b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %d %d] "
                       b"/Contents [%d 0 R %d 0 R] >>" %
                       (4 + p // 12, 580 + p, 800 - p, number + 1, number + 2))
        lines = []
        for start in (0, 12):
            stream = bytearray()
            for row in range(start, start + 12):
                stream.extend(b"BT /F#31 %d Tf %% heading\r\n%d %d Td " %
                              (10 + row % 3, 40 + p, 740 - 28 * row))
                if row % 2:
                    stream.extend(b"<" + f"Entry ({p:02}/{row:02})".encode().hex().encode() + b">")
                else:
                    stream.extend(rb"(Entry \(%02d/%02d\))" % (p, row))
                stream.extend(b" Tj ET\n")
                lines.append(Line(10 + row % 3, 40 + p, 740 - 28 * row,
                                  b"Entry (%02d/%02d)" % (p, row)))
            filter_entry = b" /Filter /FlateDecode" if flate else b""
            if png:
                stream = png_up(stream, 7)
                filter_entry += b" /DecodeParms << /Predictor 12 /Columns 7 >>"
            encoded = zlib.compress(stream) if flate else bytes(stream)
            objects.append(b"<< /Length %d%s >>\nstream\n%s\nendstream" %
                           (len(encoded), filter_entry, encoded))
        pages.append(Page(580 + p, 800 - p, tuple(lines)))

    data = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    count = len(objects) + 1
    xref = bytearray(b"xref\n0 %d\n0000000000 65535 f \n" % count)
    for index, obj in enumerate(objects, 1):
        xref.extend(b"%010d 00000 n \n" % len(data))
        data.extend(b"%d 0 obj\n%s\nendobj\n" % (index, obj))
    data.extend(xref + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" %
                (count, len(data)))
    name = "ledger-png" if png else "ledger-flate" if flate else "ledger"
    return Workload(name, bytes(data), tuple(reversed(pages)))


def workloads():
    hello = (Page(612, 792, (Line(18, 72, 720, b"Hello, Blood!"),)),)
    cases = [Workload(name, (FIXTURES / f"{name}.pdf").read_bytes(), hello)
             for name in ("hello", "hello-flate", "hello-xref", "hello-packed", "hello-reuse", "hello-linearized",
                          "hello-linearized-stream", "hello-hybrid")]
    linear = (FIXTURES / "hello-linearized.pdf").read_bytes()
    cases.append(Workload("hello-linearized-row", linear.replace(b"/T 1054", b"/T 1055"), hello))
    # The catalog starts just after LF. Assign the separator to its interval.
    packed = next(c.data for c in cases if c.name == "hello-packed")
    members = zlib.decompress(packed[281:419])
    encoded = zlib.compress(members.replace(b"1 97", b"1 96", 1))
    if len(encoded) != 138:
        raise ValueError("Recheck the object stream length and xref address")
    cases.append(Workload("hello-packed-space", packed[:281] + encoded + packed[419:], hello))
    raw = cases[0].data
    cases.append(Workload("hello-blank-line", raw[:570] + b"\n" + raw[570:], hello))
    cases.extend([ledger(False), ledger(True), ledger(True, png=True)])
    for case in cases:
        if sha256(case.data).hexdigest() != DIGESTS[case.name]:
            raise ValueError(f"Changed {case.name} bytes. Check inputs and zlib before measuring")
    return cases
