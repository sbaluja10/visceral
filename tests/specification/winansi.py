"""Join the published WIN column to glyph names independently of Blood."""

import re

# Shared bridge between the Python-only reference job and the Blood job.
# These are the six unused slots above octal 040 in ISO 32000-1 D.2 note 3.
BULLETS = {0x7F, 0x81, 0x8D, 0x8F, 0x90, 0x9D}
DUPLICATES = {0xA0: 0x20, 0xAD: 0x2D}


def expected(code):
    if code < 32:
        return (0, 0)  # Sentinel for no mapping.
    text = 0x2022 if code in BULLETS else ord(bytes([code]).decode("cp1252"))
    return DUPLICATES.get(code, text), text


def published(pdf):
    from pypdf._codecs import adobe_glyphs, charset_encoding

    # Printed pp. 653–656. Skip superscript footnotes and read octal WIN,
    # never the displayed character (e.g. Greek mu vs the AGL micro sign).
    field = r"(?:[0-7]{3}|—)"
    row = rf"^.? ([a-zA-Z]+)(?: *[1-6])? +{field} +{field} +({field}) +{field} *$"
    names = {}
    for page in range(660, 664):
        for name, win in re.findall(row, pdf.pages[page].extract_text(), re.M):
            if win == "—":
                continue
            code = int(win, 8)
            if code in names or not 32 <= code <= 255:
                raise ValueError(f"Invalid D.2 assignment {win} {name}")
            names[code] = name
    if set(range(32, 256)) - names.keys() != BULLETS | DUPLICATES.keys():
        raise ValueError("Review D.2 unassigned codes and notes 3, 5 and 6")
    for code in BULLETS:
        names[code] = "bullet"
    names.update({0xA0: "space", 0xAD: "hyphen"})
    pypdf = charset_encoding["/WinAnsiEncoding"]
    differences = set()
    for code in range(256):
        glyph = ord(adobe_glyphs["/" + names[code]]) if code in names else 0
        text = {0xA0: 0x00A0, 0xAD: 0x00AD}.get(code, glyph)
        if (glyph, text) != expected(code):
            raise ValueError(f"D.2 / AGL mismatch at {code:02x} {names.get(code)}")
        if code not in names or text != ord(pypdf[code]):
            differences.add(code)
    if differences != set(range(32)) | BULLETS or any(ord(pypdf[i]) != i for i in differences):
        raise ValueError("Review pypdf's WinAnsi decoding of controls and bullets")
    print("D.2 and glyph list matched 256 WinAnsi codes including 32 undefined and six spare bullets")


def check_blood(blood):
    export = blood("native", "--tag", "assurance", "-k", "export WinAnsi", "--show-output")
    row, = export["choices"]
    output = row["observation"]["stderr"]
    actual = re.findall(r"^WIN (\d+) (\d+) (\d+)$", output, re.M)
    if len(actual) != 256:
        raise ValueError(f"Expected 256 WinAnsi rows, got {len(actual)}")
    for code, values in enumerate(actual):
        if tuple(map(int, values)) != (code, *expected(code)):
            raise ValueError(f"Review WinAnsi export at {code:02x} {values}")
    print("All 256 WinAnsi glyph and text results matched on native")
