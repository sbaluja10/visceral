"""Check all standard symbolic slots independently in the ISO and Blood jobs."""

from hashlib import sha256
import re

# One scalar per code in byte order, UTF-8 with NUL for Unmapped. The
# reference job derives these vectors without the parser or its tables.
EXPECTED = {
    "Symbol": (179, "e7d96220b34e5a1cfad315e7961deae330b3c23d4311fe7b60e9f4f04ff849e5"),
    "ZapfDingbats": (188, "f057ee282913c4d2458dd3aaab7dc5e1af493fea1e6ecbcd4bc89c47816b13a1"),
}


def check(face, values):
    count, digest = EXPECTED[face]
    data = "".join(map(chr, values)).encode()
    if len(values) != 256 or sum(bool(v) for v in values) != count or sha256(data).hexdigest() != digest:
        raise ValueError(f"Review {face} slots and Unicode values")
    print(f"{face} matched {count} assignments and {256 - count} unmapped positions")


def published(pdf):
    from fontTools.agl import toUnicode

    for face, pages in [("Symbol", range(675, 678)), ("ZapfDingbats", range(678, 680))]:
        # Printed pp. 668–672. Some codes wrap to the following line.
        names = {}
        for page in pages:
            text = pdf.pages[page].extract_text()
            for name, octal in re.findall(r"^\S* ([A-Za-z]+\d*)\s+([0-7]{3}) *$", text, re.M):
                code = int(octal, 8)
                if code in names:
                    raise ValueError(f"Repeated {face} slot {octal}")
                names[code] = name
        slots = {*range(32, 127), *range(161, 240), *range(241, 255)}
        if face == "Symbol":
            slots.add(160)
        if names.keys() != slots:
            raise ValueError(f"Review {face} octal codes")
        values = [0] * 256
        for code, name in names.items():
            scalar = ord(toUnicode(name, isZapfDingbats=face == "ZapfDingbats"))
            if 0xE000 <= scalar <= 0xF8FF:
                # Adobe private-use rows. Only the 19 documented delimiter
                # components have a supported replacement (docs/page-text.md).
                if face != "Symbol":
                    raise ValueError(f"Unexpected private {face} assignment")
                if 0xE6 <= code <= 0xEF:
                    scalar = ord("⎛⎜⎝⎡⎢⎣⎧⎨⎩⎪"[code - 0xE6])
                elif 0xF6 <= code <= 0xFE:
                    scalar = ord("⎞⎟⎠⎤⎥⎦⎫⎬⎭"[code - 0xF6])
                else:
                    scalar = 0
            values[code] = scalar
        check(face, values)


def check_blood(blood):
    run = blood("native", "--tag", "assurance", "-k", "export standard symbolic", "--show-output")
    result, = run["choices"]
    output = result["observation"]["stderr"]
    for face in EXPECTED:
        rows = re.findall(rf"^{face} (\d+) (\d+)$", output, re.M)
        if [int(code) for code, _ in rows] != list(range(256)):
            raise ValueError(f"Missing or out-of-order {face} records")
        check(face, [int(scalar) for _, scalar in rows])
