"""Check PDF MacRoman using Annex D.2 and the Adobe Glyph List."""

import re

# The MAC column has no assignments at these positions. Python's codec
# includes controls, mathematical symbols, a lozenge and a private-use logo.
HOLES = {*range(32), 0x7F, 0xAD, 0xB0, 0xB2, 0xB3, *range(0xB6, 0xBB),
         0xBD, 0xC3, 0xC5, 0xC6, 0xD7, 0xF0}


def expected(code):
    if code in HOLES:
        return 0  # Sentinel for an Unmapped record. PDF MAC has no NUL.
    if code == 0xDB:
        return 0xA4  # D.2 note 1, currency in place of the modern euro.
    return ord(bytes([code]).decode("mac_roman"))


def published(pdf):
    from pypdf._codecs import adobe_glyphs, charset_encoding

    field = r"(?:[0-7]{3}|—)"
    row = rf"^.? ([a-zA-Z]+)(?: *[1-6])? +{field} +({field}) +{field} +{field} *$"
    names = {}
    for page in range(660, 664):
        for name, mac in re.findall(row, pdf.pages[page].extract_text(), re.M):
            if mac == "—":
                continue
            code = int(mac, 8)
            if code in names or not 32 <= code <= 255:
                raise ValueError(f"Invalid MAC assignment {mac} {name}")
            names[code] = name
    if len(names) != 207 or set(range(256)) - names.keys() != HOLES | {0xCA}:
        raise ValueError("Review D.2 MAC holes and duplicate SPACE at octal 312")
    if names.get(0xDB) != "currency" or names.get(32) != "space":
        raise ValueError("Review D.2 MAC notes 1 and 6")
    names[0xCA] = "space"
    codec = charset_encoding["/MacRomanEncoding"]
    differences = set()
    for code in range(256):
        glyph = ord(adobe_glyphs["/" + names[code]]) if code in names else 0
        text = 0xA0 if code == 0xCA else glyph
        if text != expected(code):
            raise ValueError(f"MAC / AGL mismatch at {code:02X} {names.get(code)}")
        if codec[code] != bytes([code]).decode("mac_roman"):
            raise ValueError(f"Review pypdf MacRoman mapping at {code:02X}")
        if code not in names or text != ord(codec[code]):
            differences.add(code)
    if differences != HOLES | {0xDB}:
        raise ValueError("Review PDF and system MacRoman differences")
    print("D.2 MAC and glyph list matched 208 assignments and 48 holes, 49 differences from pypdf")


def check_blood(blood):
    export = blood("native", "--tag", "assurance", "-k", "export PDF MacRoman", "--show-output")
    row, = export["choices"]
    output = row["observation"]["stderr"]
    actual = re.findall(r"^MAC (\d+) (\d+)$", output, re.M)
    if len(actual) != 256:
        raise ValueError(f"Expected 256 MacRoman rows, got {len(actual)}")
    for code, values in enumerate(actual):
        if tuple(map(int, values)) != (code, expected(code)):
            raise ValueError(f"Review MacRoman export at {code:02X} {values}")
    print("Both page APIs matched all 256 PDF MacRoman codes on native")
