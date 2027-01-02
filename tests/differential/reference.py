"""Check the hand-written examples against pypdf, independently of Visceral."""

import base64
import json
import re
import struct
import unittest
import zlib
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pypdf
from pypdf import PdfReader, _cmap
from pypdf.filters import ASCII85Decode
from pypdf.generic import (
    BooleanObject,
    ContentStream,
    DecodedStreamObject,
    DictionaryObject,
    IndirectObject,
    NameObject,
    NullObject,
    read_object,
)

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
PDFS = ROOT / "fixtures/synthetic"
HELLO = b"BT\n/F1 18 Tf\n72 720 Td\n(Hello, Blood!) Tj\nET"


def bmp_identity():
    data = b"begincmap\n1 begincodespacerange\n<0000> <ffff>\nendcodespacerange\n"
    for start, count in ((0, 96), (96, 96), (192, 64)):
        data += b"%d beginbfrange\n" % count
        for row in range(start, start + count):
            data += b"<%02x00> <%02xff> <%02x00>\n" % (row, row, row)
        data += b"endbfrange\n"
    return data + b"endcmap\n"


# Review coverage independently of content.json. An ID alone cannot show that
# a case still exercises its original spelling, delimiters and line endings.
REQUIRED_CASES = {
    "inherited-clip-reset": ("9.3.6", b"BT /F 9 Tf 7 Tr (A) Tj ET BT /F 8 Tf 0 Tr (B) Tj ET"),

    "tj-variable-spaces": ("9.4.3", b"BT /F 10 Tf [(Hi)-198(there)-202(my)-201(friend)] TJ ET"),
    "accent-advance": ("9.4.4", b"BT /B 10 Tf (AB) Tj /M 10 Tf <01> Tj /B 10 Tf (C) Tj 18 0 Td (AB) Tj ET"),
    "rmtmi-symbols": ("9.6.6.2", b"BT /F 9 Tf <313632373C> Tj ET"),
    "mtex-reencoded-brace": ("9.4.3", b"BT /F 1 Tf 10 0 0 10 5 50 Tm <06070809> Tj ET"),
    "calibri-chart": ("9.10.2", b"BT /F 9 Tf <02030402> Tj ET"),
    "scaled-times-gid": ("9.6.5", b"BT /F 9 Tf <282B28> Tj ET"),
    "inset-running-labels": ("9.4.2", b"BT /F 8 Tf 10 180 Td (L) Tj (eft) Tj /F 18 Tf 25 -25 Td (A) Tj 20 TL T* (B) Tj T* (C) Tj T* (D) Tj /F 8 Tf 125 85 Td (Right) Tj ET"),
    "declared-cid-advance": ("9.7.4.3", b"BT /F 10 Tf <0020> Tj 7 0 Td <0120> Tj ET"),
    "spaced-relation": ("9.4.4", b"BT /F 10 Tf 10 60 Td (x) Tj /F 7 Tf 5 3 Td (2) Tj /F 10 Tf 7 -3 Td (=) Tj ET"),
    "lowered-line-wrap": ("8.3.3", b"q 7 0 0 7 110 60 cm BT /F 1 Tf (4) Tj ET Q q 10 0 0 10 10 51 cm BT /F 1 Tf (Snow) Tj ET Q"),
    "running-matter": ("9.4.2", b"BT /F 8 Tf 180 10 Td (7) Tj -170 0 Td (End) Tj /F 10 Tf 0 110 Td 14 TL (One) Tj T* (Two) Tj T* (Six) Tj T* (Ten) Tj /F 8 Tf 0 92 Td (Top) Tj ET"),
    "column-note": ("9.4.2", b"BT /F 10 Tf 10 190 Td 15 TL (AA) Tj T* (BB) Tj T* (CC) Tj T* (DD.) Tj T* (EE) Tj 160 60 Td (ff) Tj T* (gg) Tj T* (hh) Tj T* (ii) Tj T* (jj) Tj T* (kk) Tj T* (ll) Tj T* (mm) Tj /F 7 Tf -160 15 Td (N) Tj 0 -10 Td (O) Tj ET"),
    "running-head": ("9.4.2", b"BT /F 10 Tf 10 100 Td (Body) Tj 150 60 Td (R) Tj (R) Tj -150 0 Td (L) Tj (L) Tj 0 -140 Td (End) Tj ET"),
    "mapsto-scale": ("9.3.4", b"BT /S 10 Tf 33 Tz 20 50 Td (7) Tj 100 Tz .33 0 0 1 20 50 Tm (!) Tj ET"),
    "stack-endpoint": ("9.4.2", b"BT /S 10 Tf 20 50 Td <0d> Tj 0 -6.1 Td <0d> Tj ET"),
    "mapsto-split": ("9.4.3", b"BT /S 10 Tf 30 50 Td 1 Tw 1 Tc (7) Tj [100] TJ (!) Tj ET"),
    "lasy-quote": ("9.4.3", b'BT /A 9 Tf 20 20 Td (ab) Tj /F 6 Tf 3 TL 5 0 (::) " ET'),
    "lasy-spacing": ("9.4.3", b"BT /A 9 Tf 20 20 Td (ab) Tj /F 6 Tf 0 -3 Td 3 Tc [(:) 500 (:)] TJ ET"),
    "late-margin": ("9.4.2", b"BT /F 10 Tf 100 160 Td 15 TL (WWWW) Tj (WWWW) Tj T* (WWWWWWWW) Tj T* (C) Tj T* (D) Tj T* (E) Tj ET q 2 0 0 2 10 158 cm BT /F 4 Tf 6 TL (a) Tj T* (b) Tj T* (c) Tj T* (d) Tj T* (e) Tj ET Q"),
    "overlapping-passes": ("9.4.2", b"BT /F 10 Tf 10 170 Td (A) Tj ET BT 10 65 Td (D) Tj ET BT 10 40 Td (E) Tj ET BT 10 140 Td (B) Tj ET BT 10 115 Td (C) Tj ET"),
    "inset-passage": ("9.4.2", b"BT /F 11 Tf 10 170 Td (A) Tj ET BT 10 35 Td (Conclusion) Tj ET BT 30 130 Td (B) Tj ET BT 30 105 Td (C) Tj ET"),
    "delayed-columns": ("9.4.2", b"BT /F 9 Tf 10 150 Td (A) Tj ET BT 10 120 Td (B) Tj ET BT 10 90 Td (C) Tj ET BT /F 10 Tf 20 30 Td (Z) Tj ET BT /F 11 Tf 125 150 Td (x) Tj ET BT 125 120 Td (y) Tj ET BT 125 90 Td (z) Tj ET"),
    "text-grid-columns": ("9.4.2", b"BT /F 10 Tf 10 155 Td (A) Tj ET BT 10 130 Td (a) Tj ET BT 10 105 Td (d) Tj ET BT 10 80 Td (g) Tj ET BT 10 20 Td (Z) Tj ET BT 140 155 Td (B) Tj ET BT 140 130 Td (b) Tj ET BT 140 105 Td (e) Tj ET BT 140 80 Td (h) Tj ET BT 270 155 Td (C) Tj ET BT 270 130 Td (c) Tj ET BT 270 105 Td (f) Tj ET BT 270 80 Td (i) Tj ET"),
    "delayed-section": ("9.4.2", b"BT /F 14 Tf 10 145 Td (A) Tj ET BT /F 10 Tf 10 120 Td (a) Tj ET BT 10 105 Td (b) Tj ET BT /F 14 Tf 170 145 Td (B) Tj ET BT /F 9 Tf 10 30 Td (Z) Tj ET BT /F 10 Tf 170 120 Td (c) Tj ET BT 170 105 Td (d) Tj ET"),
    "painted-panel": ("9.4.2", b"0 100 105 55 re S BT /F 10 Tf 10 140 Td (A) Tj ET BT 180 140 Td (B) Tj ET BT 10 116 Td (C) Tj ET BT 180 116 Td (D) Tj ET"),
    "figure-caption": ("9.4.2", b"10 125 140 70 re f* BT /F 10 Tf 210 180 Td (A) Tj ET BT 210 160 Td (B) Tj ET BT 210 140 Td (C) Tj ET BT 10 110 Td (D) Tj ET BT 10 95 Td (E) Tj ET"),
    "offset-note": ("9.4.2", b"BT /F 11 Tf 220 180 Td (A) Tj ET BT /F 10 Tf 300 180 Td (1) Tj ET BT 220 160 Td (B) Tj ET BT 300 160 Td (2) Tj ET BT 220 140 Td (C) Tj ET BT 300 140 Td (3) Tj ET BT 10 120 Td (D) Tj ET BT 10 100 Td (E) Tj ET"),
    "paragraph-grid": ("9.4.2", b"BT /F 11 Tf 10 160 Td (A) Tj ET BT /F 10 Tf 220 160 Td (B) Tj ET BT 300 160 Td (1) Tj ET BT 10 140 Td (C) Tj ET BT 220 140 Td (D) Tj ET BT 300 140 Td (2) Tj ET BT 10 125 Td (E) Tj ET"),
    "parallel-grids": ("9.4.2", b"BT /F 14 Tf 10 140 Td (A) Tj ET BT 210 140 Td (B) Tj ET BT /F 10 Tf 10 112 Td (C) Tj ET BT 90 112 Td (1) Tj ET BT 210 112 Td (D) Tj ET BT 290 112 Td (2) Tj ET BT 10 92 Td (E) Tj ET BT 90 92 Td (3) Tj ET BT 210 92 Td (F) Tj ET BT 290 92 Td (4) Tj ET BT 10 20 Td (Z) Tj ET"),
    "inset-labels": ("9.4.2", b"BT /F 9 Tf 10 95 Td (A) Tj ET BT 140 95 Td (B) Tj ET BT 270 95 Td (C) Tj ET BT /F 14 Tf 40 70 Td (1) Tj ET BT 170 70 Td (2) Tj ET BT 300 70 Td (3) Tj ET"),
    "paired-leading": ("9.4.2", b"BT /F 10 Tf 10 96 Td (A) Tj ET BT /F 12 Tf 180 96 Td (B) Tj ET BT 180 80 Td (D) Tj ET BT /F 10 Tf 10 76 Td (C) Tj ET"),
    "sidebar-grid": ("9.4.2", b"BT /F 14 Tf 10 160 Td (A) Tj ET BT 180 155 Td (B) Tj ET BT /F 10 Tf 10 140 Td (C) Tj ET BT 180 130 Td (D) Tj ET BT 260 130 Td (1) Tj ET BT 10 116 Td (E) Tj ET BT 180 104 Td (F) Tj ET BT 260 104 Td (2) Tj ET BT 10 24 Td (Z) Tj ET"),
    "embedded-program-gap": ("9.10.2", b"BT /F 9 Tf <41424243> Tj ET"),
    "standard-symbolic-type1": ("9.6.6.1", b"BT /S 9 Tf <4161B780> Tj /Z 9 Tf <4133D580> Tj ET"),
    "simple-map-gap": ("9.10.2", b"BT /F 9 Tf <41424344> Tj ET"),
    "pfa-manfnt": ("9.6.6.2", b"BT /F 9 Tf <7F7E80> Tj ET"),
    "pfa-wasy-signs": ("9.6.6.2", b"BT /F 9 Tf <191A80> Tj ET"),
    "pfa-wasy10": ("9.6.6.2", b"BT /F 9 Tf <123680> Tj ET"),
    "pfa-lasy10": ("9.6.6.2", b"BT /F 9 Tf <323A80> Tj ET"),
    "picture-lcircle": ("9.6.6.2", b"BT /F 9 Tf <000102036070> Tj ET"),
    "picture-line": ("9.6.6.2", b"BT /F 9 Tf <1B362D3F0040> Tj ET"),
    "pfa-bbding": ("9.6.6.2", b"BT /F 9 Tf <0C1D21> Tj ET"),
    "pfa-marvo": ("9.6.6.2", b"BT /F 9 Tf (Tbj) Tj ET"),
    "dingbat-slots": ("D.6", b"BT /F 9 Tf <212B49D5> Tj ET"),
    "adobe-gb1": ("9.10.2", b"BT /F 9 Tf <0F06041A> Tj ET"),
    "adobe-rksj": ("9.7.6.2", b"BT /F 9 Tf <418141> Tj ET"),
    "adobe-glyph-sequences": ("9.10.2", b"BT /F 9 Tf <414243444546> Tj ET"),
    "standard-latin-type1": ("9.6.2.2", b"BT /F 9 Tf <2760AE80> Tj ET"),
    "tounicode-bmp": ("9.10.3", bmp_identity()),
    "tounicode-capacity": ("9.10.3", (
        b"/CIDInit /ProcSet findresource begin\n256 dict begin\nbegincmap\n"
        b"/CMapName /Example def\n/CMapType 2 def\n"
        b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
        b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n1 beginbfchar\n"
        b"<0022> <03C0>\nendbfchar\nendcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n"
    )),
    "tounicode-font-path": ("9.10.3", (
        b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
        b"/CMapName //fonts/demo.otf,000-UTF16 def\n/CMapType 2 def\n"
        b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
        b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n1 beginbfchar\n"
        b"<0022> <03A9>\nendbfchar\nendcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n"
    )),
    "tounicode-legacy-wrapper": ("9.10.3", (
        b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
        b"/CMapName /-Library-Fonts-Demo Bold.ttf,000-UTF16 def\n/CMapType 2 def\n"
        b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
        b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n1 beginbfchar\n"
        b"<0022> <03A9>\nendbfchar\nendcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n"
    )),
    "tounicode-short-trailer": ("9.10.3", (
        b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
        b"1 begincodespacerange\n<00><FF>\nendcodespacerange\n1 beginbfchar\n"
        b"<41><03A9>\nendbfchar\nendcmap\nCMapName currendict /CMap defineresource pop\nend\nend\n"
    )),
    "tounicode-inline": ("9.10.3", (
        b"begincmap\n/CIDSystemInfo << /Registry (A) def /Ordering (UCS) def /Supplement 0 def >> def\n"
        b"1 begincodespacerange\n<0000> <00ff>\nendcodespacerange\n1 beginbfchar\n"
        b"<0022> <00660069>\nendbfchar\nendcmap\n"
    )),
    "tounicode-bare": ("9.10.3", (
        b"begincmap\nCIDSystemInfo << /Registry (A) /Ordering (UCS) /Supplement 0 >> def\n"
        b"1 begincodespacerange\n<0000> <00ff>\nendcodespacerange\n1 beginbfchar\n"
        b"<0022> <00660069>\nendbfchar\nendcmap\n"
    )),
    "compatibility-sections": ("7.8.2", (
        b"BT /F 9 Tf BX (A) Tj BX 1 (EX) ZZ EX /N XY (B) Tj EX (C) Tj ET"
    )),
    "inline-mask": ("8.9.7", (
        b"BT /F 9 Tf (A) Tj ET BI /IM true /W 17 /H 2 /BPC 1 ID a EI b EI BT (B) Tj ET"
    )),
    "indirect-font-names": ("7.3.10", b"BT /F 9 Tf <80> Tj ET"),
    "omitted-descriptor-type": ("9.8.1", b"BT /F 9 Tf <4142> Tj ET"),
    "wide-simple-codespace": ("9.10.3", (
        b"begincmap\n1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
        b"1 beginbfchar\n<20> <00660069>\nendbfchar\n1 beginbfrange\n"
        b"<80> <81> <03B1>\nendbfrange\nendcmap\n"
    )),
    "tounicode-unused-codespace": ("9.10.3", (
        b"begincmap\n2 begincodespacerange\n<00> <EF>\n<F000> <FFFF>\nendcodespacerange\n"
        b"1 beginbfchar\n<41> <00660069>\nendbfchar\n1 beginbfrange\n"
        b"<EE> <EF> <03B1>\nendbfrange\nendcmap\n"
    )),
    "tounicode-padded-space": ("9.10.3", (
        b"begincmap\n1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
        b"2 beginbfchar\n<41> <00660069>\n<0020> <0020>\nendbfchar\nendcmap\n"
    )),
    "tounicode-padded-ranges": ("9.10.3", (
        b"begincmap\n1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
        b"2 beginbfrange\n<0041> <0042> <03B1>\n<00FF> <00FF> <D83DDE80>\nendbfrange\nendcmap\n"
    )),
    "tounicode-empty-blocks": ("9.10.3", (
        b"begincmap\n1 begincodespacerange\n<0000> <00ff>\nendcodespacerange\n"
        b"0 beginbfrange\nendbfrange\n1 beginbfchar\n<0022> <05D3>\nendbfchar\n"
        b"0 beginbfchar\nendbfchar\nendcmap\n"
    )),
    "tounicode": ("9.10.3", (
        b"begincmap\n1 begincodespacerange\n<0000> <00ff>\nendcodespacerange\n"
        b"1 beginbfchar\n<0007> <D83DDE80>\nendbfchar\n2 beginbfrange\n"
        b"<0021> <0023> <03B1>\n<0040> <0041> [<0915> <00650301>]\nendbfrange\nendcmap\n"
    )),
    "whitespace": ("7.2.2", b"1\x002\t3\n4\f5\r6 cm"),
    "delimiters-without-spaces": ("7.2.2", b"BT/F1 12 Tf(A)Tj ET"),
    "comment-ends-at-carriage-return": ("7.2.3", b"q % Q is a comment\rQ"),
    "comment-touching-word": ("7.2.3", b"q%ignore this\rQ"),
    "comment-at-eof": ("7.2.3", b"% only"),
    "two-percent-signs": ("7.2.3", b"BT/F1 18 Tf% choose a font\r\n(50% off) Tj ET"),
    "signed-and-decimal-numbers": ("7.3.3", b"+2 -3 m .5 -1.25 l S"),
    "numeric-objects": ("7.3.3", b"123 43445 m +17 -98 l 0 34.5 -3.62 +123.6 4. -.002 c n 0.0 w"),
    "packed-winansi": ("8.6.8", b"q BT 0 0 0 rg /F1 18 Tf 24 TL <4180> Tj ET Q"),
    "type3-named-gap": ("9.10.2", b"BT /F 9 Tf <0001> Tj ET"),
    "type3-outlines": ("9.6.5", b"BT /F 9 Tf <010001> Tj ET"),
    "cid-font-marks": ("9.7.4.2", b"BT /F 9 Tf <007200010072> Tj ET"),
    "cff-private-latin": ("9.6.6.2", b"BT /F 9 Tf (ABCDEF) Tj ET"),
    "type3-envelope": ("9.6.5", b"BT /F 9 Tf <0000> Tj ET"),
    "type3-image-mask": ("9.6.5", b"BT /F 9 Tf [(1)]TJ ET"),
    "type3-differences": ("9.6.6.3", b"BT /F 9 Tf (AB) Tj ET"),
    "type1-tex-relations": ("9.10.2", b"BT /F 9 Tf <611B7F0A17BE37> Tj ET"),
    "type1-ts1-signs": ("9.10.2", b"BT /F 9 Tf <939495> Tj ET"),
    "type1-math-slots": ("9.10.2", b"BT /F 9 Tf <783F797E7FC47C> Tj ET"),
    "type1-tex-slots": ("9.10.2", b"BT /F 9 Tf <0C1120313F74> Tj ET"),
    "type1-tex-symbols": ("9.10.2", b"BT /F 9 Tf (KLMN) Tj ET"),
    "type1-components": ("9.10.2", b"BT /F 9 Tf (ABCD) Tj ET"),
    "type3-ec-typewriter": ("9.6.5", b"BT /F 9 Tf <49> Tj ET"),
    "type3-ts1-bullet": ("9.6.5", b"BT /F 9 Tf <88> Tj ET"),
    "type3-pstricks-bullet": ("9.6.6.3", b"BT /F 9 Tf (b) Tj ET"),
    "type1-cmex": ("9.10.2", b"BT /F 9 Tf (WXYZ) Tj ET"),
    "type1-tex-glyphs": ("9.10.2", b"BT /F 9 Tf (ABCDE) Tj ET"),
    "type1-adobe-glyphs": ("9.10.2", b"BT /F 9 Tf (ABCDEF) Tj ET"),
    "type1c-calibri": ("9.10.2", b"BT /F 9 Tf <1D1E1F20> Tj ET"),
    "type1c-symbolmt": ("9.10.2", b"BT /F 9 Tf <1D1E1F> Tj ET"),
    "type1c-lm-single": ("9.10.2", b"BT /F 9 Tf <1F20> Tj ET"),
    "type1c-lm-stack": ("9.4.4", b"BT /F 1 Tf 10 0 0 10 5 50 Tm <1C> Tj 0 -.6 Td <1C> Tj 0 -.6 Td <1C> Tj ET"),
    "type1c-mtex": ("9.10.2", b"BT /F 9 Tf <0304> Tj ET"),
    "type1c-rmtmi": ("9.10.2", b"BT /F 9 Tf <08090A> Tj ET"),
    "type1c-cmex": ("9.10.2", b"BT /F 9 Tf <0c320e> Tj ET"),
    "type1c-dingbats": ("9.10.2", b"BT /F 9 Tf <2b332c> Tj ET"),
    "type1c-bookmaster": ("9.10.2", b"BT /F 9 Tf <02> Tj ET"),
    "type1c-winansi": ("9.10.2", b"BT /F 9 Tf (ABCD) Tj ET"),
    "type1c-zero": ("9.6.6.2", b"BT /F 9 Tf <0042> Tj ET"),
    "type1c-subset": ("9.6.6.2", b"BT /F 9 Tf <41424344> Tj ET"),
    "type1c-dots": ("9.10.2", b"BT /F 9 Tf <62> Tj ET"),
    "type1c-range": ("9.6.6.2", b"BT /F 9 Tf (ABC) Tj ET"),
    "type1-program": ("9.6.6.2", b"BT /F 9 Tf (AB) Tj ET"),
    "type1-macroman": ("9.10.2", b"BT /M 12 Tf <80DBCAADDE> Tj ET"),
    "truetype-macroman-differences": ("9.6.6.4", b"BT /F 12 Tf <4180DBCA> Tj ET"),
    "truetype-macroman": ("9.6.6.4", b"BT /F 12 Tf <80DBCAADDE> Tj ET"),
    "type1-differences": ("9.6.6.1", b"BT /F 12 Tf 20 100 Td (AB) Tj ET"),
    "page-text": ("9.10.2", b"q BT /Z 12 Tf <212280> Tj /A 10 Tf [<80> -12 <e9>] TJ /Z 7 Tf (!) Tj ET Q"),
    "named-properties": ("14.6.2", b"/OC /L BDC BT /F 9 Tf (A) Tj /Span /P#31 BDC (B) Tj EMC ET EMC"),
    "tagged-page-text": ("14.9.4", (
        b"BT /F 9 Tf <0021> Tj /Span<</ActualText<FEFF00660069>>>BDC <0022> Tj <0021> Tj EMC <0021> Tj ET"
    )),
    "type3-marked": ("9.3.6", (
        b"/ReversedChars BMC BT /F 9 Tf 7 Tr (AB) Tj ET 0 Tr BT /G 9 Tf (CD) Tj ET EMC"
    )),
    "form-empty-clip": ("9.3.6", b"7 Tr BT [() -12 <>] TJ ET"),
    "empty-text-show": ("9.3.6", (
        b"/Span <</ActualText(X)>> BDC BT /F 9 Tf (AB) Tj ET BT 7 Tr [() -3 <>] TJ ET 0 Tr BT (CD) Tj ET EMC"
    )),
    "marked-clipping": ("14.6.3", (
        b"/ReversedChars BMC BT /F 9 Tf 7 Tr (AB) Tj ET 0 Tr BT (CD) Tj ET EMC"
    )),
    "reversed-chars": ("14.8.2.3.3", (
        b"BT /F 9 Tf /ReversedChars BMC <00210022> Tj [<00230021> -8 <> <00220023>] TJ EMC <00210022> Tj ET"
    )),
    "operator-in-string": ("7.3.4.2", b"(ET) Tj"),
    "balanced-parentheses": ("7.3.4.2", b"(a(b)c) Tj"),
    "escaped-parentheses-and-backslash": ("7.3.4.2", rb"(\(\)\\) Tj"),
    "octal-and-continued-line": ("7.3.4.2", b"(\\101\\\r\nB) Tj"),
    "unescaped-crlf": ("7.3.4.2", b"(X\r\nY) Tj"),
    "odd-hex-digit-padded-on-right": ("7.3.4.3", b"<41 4> Tj"),
    "escaped-font-name": ("7.3.5", b"/F#31 18 Tf"),
    "simple-runs": ("9.4.3", rb"BT /F#31 10 Tf [(A\041) -2.5 <> <00>] TJ /G 9 Tf (!) Tj ET"),
    "winansi-price": ("9.10.2", b"BT /F1 12 Tf <93436166E994207F2035A080> Tj ET"),
    "mapped": ("9.10.3", b"BT /F#31 12 Tf <21> Tj ET"),
    "identity-h-runs": ("9.7.5.2", (
        b"BT /f-1-1 9 Tf <0001> Tj [<00 73 0068> -25 <>] TJ (\\000 ) ' 2 3 <8140> \" ET"
    )),
    "font-switch": ("9.4.3", b"BT /East 11 Tf [<8140> -350 <21 7E>] TJ /West 9 Tf (!) Tj ET"),
    "mixed-text-array": ("7.3.6", b"[(A) -120 <42>] TJ"),
    "ascii85": ("7.4.3", b"q 2 3 m Q"),
    "png-up": ("7.4.4.4", b"3 4 m 5 6 l "),
    "filter-chain": ("7.4.1", b"3 4 m S"),
    "marked-actual-text": ("14.9.4", b"/Span << /ActualText <FEFF0041> >> BDC EMC"),
    "marked-named": ("14.6.2", b"/P BMC /Span/P1 BDC EMC EMC"),
    "marked-graphics": ("14.6.1", (
        b'q /P BMC 0 0 40 20 re W* n 0 0 0 rg BT /F 9 Tf /Span<</ActualText(A)>>BDC 1 2 (B) " EMC ET 1 0 0 1 K EMC Q'
    )),
    "dictionary-operand": ("7.3.7", b"/Tag<</M#61rk[3 -1.5 /A]>>BDC EMC"),
    "pipeline-nul-font": ("7.2.2", b"/#4E1\x001 Tf"),
    "pipeline-moves": ("7.8.2", b"BT 12 -.5 Td%up\r3 4 Td ET"),
    "pipeline-shows": ("9.4.3", rb"BT/R#32 9 Tf(x)Tj<4c>Tj[(a)-20<42>3.5(\051)]TJ ET%ok"),
    "pipeline-extended": ("7.8.2", (
        b"q 0 1 -1 0 +12 .75 cm /F#31 9 Tf BT 1 0 0 1 8 4 Tm 4 Tr (A)' 2 .25 <42>\" [(C)-20<44>]TJ ET Q%end"
    )),
    "empty-stroke": ("8.5.3.2", b"/F1 9 Tf S S BT (A) Tj ET"),
    "empty-fill": ("8.5.3", b"/F 9 Tf B f BT (A) Tj ET"),
    "path-style": ("8.2", b"/F 9 Tf q 0 0 m 1 0 0 rg 0 w 2 3 l B Q BT (A) Tj ET"),
    "leading-clip": ("8.5.4", b"/F 9 Tf W 0 0 m 1 1 l h n BT (A) Tj ET"),
    "empty-end-path": ("8.5.3", b"/F1 9 Tf n n BT (A) Tj ET"),
    "rectangle-clip": ("8.5.4", b"0 -.5 40 20 re W* n"),
    "clipped-matrices": ("8.5.4", b"q 2 0 0 3 17 9 cm 0 0 40 20 re W n BT 1 0 0 1 8 4 Tm 14 TL ET Q"),
    "clip-curves": ("8.5.2", b"1 2 m 3 4 l 1 2 3 4 5 6 c 7 8 9 0 v 1 2 3 4 y h W B*"),
    "line-dashes": ("8.4.3.6", b"q [3 0 .5] 1.25 d [] 0 d Q"),
    "colour-spaces": ("8.6.8", b"/DeviceR#47B cs 1 .5 0 sc q /C#30 CS BT /F 9 Tf .25 SCN (A) Tj ET Q 0 SC"),
    "pattern-operands": ("8.6.8", b"/Pattern CS /P#31 SCN /CS0 cs .5 1 0 /P2 scn"),
    "saved-matrices": ("8.4.4", b"q 2 0 0 3 17 9 cm BT 1 0 0 1 8 4 Tm 14 TL ET Q"),
    "device-colours": ("8.6.8", b"0 .25 1 rg 1 0 .5 .75 K 0 g 1 G BT 1 0 0 RG 0 1 1 0 k ET"),
    "colour-pair": ("8.6.8", b"0 1 0 rg 1 0 0 1 K"),
    "quarter-turn": ("8.4.4", b"0 1 -1 0 +12 .75 cm"),
    "quote-lines": ("9.4.3", b"BT /S 11 Tf 0 -13.5 TD T* (A) ' 2 .25 (B) \" ET"),
    "opacity-after-font": ("8.4.5", b"BT /F 9 Tf /a#30 gs (A) Tj ET"),
    "shading-paint": ("8.7.4.2", b"/F 9 Tf /S#31 sh BT(A)Tj ET"),
    "named-graphics-state": ("8.4.5", b"/A 9 Tf q /a#30 gs Q BT(x)Tj ET"),
    "saved-parameters": ("9.3.1", b"q\n.5 w 2 J 1 j 3 M 0 i /Perceptual ri 1 Tc 2 Tw 95 Tz 4 Tr -3 Ts Q"),
    "hello": ("7.8.2", HELLO),
    "named-xobject": ("8.8", b"/Tile Do"),
    "invoke-form": ("8.10", b"BT/F 9 Tf(A)Tj ET /I Do /#58 Do /X Do BT(D)Tj ET"),
}

# §7.3.4.2 maps an unescaped CRLF to one LF. Preserve both observations
# verbatim so a pypdf upgrade or a change in either answer requires review.
CRLF_ISO = [["Tj", [{"bytes": "580a59"}]]]
CRLF_PYPDF = [["Tj", [{"bytes": "580d0a59"}]]]

# §7.2.2 table 1 makes NUL a separator between a name and a number.
NUL_FONT_ISO = [["Tf", ["/N1", 1]]]
NUL_FONT_PYPDF = [["Tf", ["/N1\x001"]]]

# Page content dictionary and encoded bytes, then the whole-file identity.
# These are the reviewed synthetic fixtures, independent of Blood's samples.
REQUIRED_PDFS = {
    "hello-objects.pdf": (
        b"<< /Length 44 >>", HELLO,
        "5ce53dea9f61a7582913d1907bc24972899fdb98b2c0866a9374bd1adffd3484",
    ),
    "mapped.pdf": (
        b"<< /Length 25 >>",
        b"BT /F#31 12 Tf <21> Tj ET",
        "44bcee016a8b145f360026361300f9ea9917abd2866d6c283a4729cb917b7e64",
    ),
    "xobjects.pdf": (
        b"<</Length 8>>",
        b"/Tile Do",
        "b9799d3f43d0ea7138d534d1d6450fd237dd6dcf73b95c54ff3f752011c5bcae",
    ),
    "hello.pdf": (
        b"<< /Length 44 >>",
        HELLO,
        "2742569e9f7656c82f56fcbe676cddb5efa51ed5c9b911eda8071b3ea64ee2b7",
    ),
    "hello-xref.pdf": (
        b"<< /Length 44 >>",
        HELLO,
        "242a5e65e2199ea25770b71714289d0aa9bf7d86346b54ebb8b0d347ecf95545",
    ),
    "hello-hybrid.pdf": (
        b"<< /Length 44 >>", HELLO,
        "070867f3568f2d3b7bdee67bb87d7e31c034343a9666022202ba9698474137a4",
    ),
    "hello-linearized-stream.pdf": (
        b"<< /Length 44 >>", HELLO,
        "eb8b42e916eaf128c3be50d6b20ad6d9d7a446eada7c0bc99432ac6ac71a9390",
    ),
    "hello-linearized.pdf": (
        b"<< /Length 44 >>", HELLO,
        "1e00e43494ed13dd59d8737a458f4ce6f50accffa4ab9ad50b9a016628ceee08",
    ),
    "hello-reuse.pdf": (
        b"<< /Length 44 >>", HELLO,
        "68bf024f00ce585faa32b32e695f776e17c2f4541238f0488d614358ee9d7719",
    ),
    "hello-compact.pdf": (
        b"<< /Length 44 >>", HELLO,
        "4afaf31efb446c13a306e6868e0f74c0b9ae50cd07dd66e683610f523eeff078",
    ),
    "hello-packed.pdf": (
        b"<< /Length 44 >>",
        HELLO,
        "064fd6848c35a25c3afc3885d0f71748028dbd2a80e7450dd9bc44e047c31119",
    ),
    "hello-flate.pdf": (
        b"<< /Length 52 /Filter /FlateDecode >>",
        bytes.fromhex(
            "789c730ae1d277335430b4500849e3323752303732500849e1d2"
            "f048cdc9c9d75170cac9cf4f51d45408c9e2720d0100e2a30adb"
        ),
        "ce1ba8e79997be87b427fee2476945176fb5c74665c213cb1151b237e5f41489",
    ),
}


def operand(value):
    if isinstance(value, BooleanObject):
        return value.value
    if isinstance(value, bytes):
        return {"bytes": value.hex()}
    if isinstance(value, dict):
        return {key: operand(item) for key, item in value.items()}
    if isinstance(value, list):
        return [operand(item) for item in value]
    return value


def instructions(data):
    raw = DecodedStreamObject()
    raw.set_data(data)
    stream = ContentStream(raw, None, forced_encoding="bytes")
    return [[op.decode("ascii"), operand(args)] for args, op in stream.operations]


def page_bytes(pdf):
    reader = PdfReader(pdf, strict=True)
    if len(reader.pages) != 1:
        raise ValueError(f"{pdf} should have exactly one page")
    return reader.pages[0].get_contents().get_data()


class ReferenceTests(unittest.TestCase):
    maxDiff = None

    def check_inventory(self, cases):
        actual = [(case["id"], (case["clause"], case["stream"].encode("latin-1"))) for case in cases]
        self.assertCountEqual(actual, REQUIRED_CASES.items())

    def check_answer(self, case, actual):
        if case["id"] == "pipeline-nul-font":
            self.assertEqual(json.dumps(case["expect"]), json.dumps(NUL_FONT_ISO), "ISO 32000-1 §7.2.2")
            self.assertEqual(pypdf.__version__, "6.21.4", "review the pypdf disagreement")
            self.assertEqual(actual, NUL_FONT_PYPDF, "pypdf 6.21.4 name at NUL")
            return
        if case["id"] == "unescaped-crlf":
            # check_inventory pins the exact clause and input bytes.
            self.assertEqual(case["expect"], CRLF_ISO, "ISO 32000-1 §7.3.4.2")
            self.assertEqual(pypdf.__version__, "6.21.4", "review the pypdf disagreement")
            self.assertEqual(actual, CRLF_PYPDF, "pypdf 6.21.4 unescaped-crlf")
            return
        # Compare the JSON representations to distinguish 2 from 2.0.
        self.assertEqual(json.dumps(actual), json.dumps(case["expect"]), case["id"])

    def test_dictionary_reference(self):
        # Object syntax permits indirect references. Keep this out of page content.
        source = BytesIO(b"xx<</K[4 9 2 R<</X null>>]>>!")
        source.seek(2)
        obj = read_object(source, SimpleNamespace(strict=True))
        self.assertEqual(source.tell(), 28)
        self.assertEqual(list(obj), ["/K"])
        integer, ref, nested = obj.raw_get("/K")
        self.assertEqual(integer, 4)
        self.assertIsInstance(ref, IndirectObject)
        self.assertEqual((ref.idnum, ref.generation), (9, 2))
        self.assertIsInstance(nested.raw_get("/X"), NullObject)

    def test_object_stream_members(self):
        reader = PdfReader(PDFS / "hello-objects.pdf", strict=True)
        self.assertEqual(reader.xref_objStm, {7: (6, 1), 8: (6, 0)})
        stream = reader.get_object(6)
        self.assertEqual((stream["/Type"], stream["/N"], stream["/First"]), ("/ObjStm", 2, 8))
        self.assertEqual(stream.get_data(), rb"8 0 7 8 (Blood) <</Title(A\053B)/Subject 8 0 R>>")
        info = reader.trailer["/Info"]
        self.assertEqual(info.indirect_reference.idnum, 7)
        self.assertEqual(info["/Title"].original_bytes, b"A+B")
        subject = info.raw_get("/Subject")
        self.assertEqual((subject.idnum, subject.generation), (8, 0))
        self.assertEqual(subject.get_object().original_bytes, b"Blood")

    def test_member_offset_before_whitespace(self):
        reader = PdfReader(PDFS / "hello-objects.pdf", strict=True)
        stream = reader.get_object(6)
        data = rb"8 0 7 7 (Blood) <</Title(A\053B)/Subject 8 0 R>>"
        self.assertEqual((stream["/First"], reader.xref_objStm[7]), (8, (6, 1)))
        self.assertEqual(data[15:17], b" <")
        with patch.object(stream, "get_data", return_value=data):
            info = reader.get_object(7)
            self.assertEqual(info["/Title"].original_bytes, b"A+B")
            self.assertEqual(info["/Subject"].original_bytes, b"Blood")

    def test_xref_stream_rows(self):
        # Feed independent section fragments to pypdf's binary xref reader.
        # It consumes free entries but only retains live and compressed objects.
        for layout, data, direct, compressed in (
            (b"/W[1 2 2]/Index[0 1 7 2]", bytes.fromhex("00 0000 ffff 01 1234 0004 02 0003 0002"),
             {4: {7: 4660}}, {8: (3, 2)}),
            (b"/W[0 2 0]/Index[9 1]", b"\x01\x00", {0: {9: 256}}, {}),
            (b"/W[1 2 1]/Index[0 3]", bytes.fromhex("00 0000 ff 01 0010 00 02 0005 01"),
             {0: {1: 16}}, {2: (5, 1)}),
            (b"/W[1 3 1]/Index[0 3]", bytes.fromhex("00 000000 ff 01 000010 00 02 000005 01"),
             {0: {1: 16}}, {2: (5, 1)}),
            (b"/W[1 4 1]/Index[0 3]", bytes.fromhex("00 00000000 ff 01 00000010 00 02 00000005 01"),
             {0: {1: 16}}, {2: (5, 1)}),
        ):
            with self.subTest(layout=layout):
                reader = PdfReader(PDFS / "hello.pdf", strict=True)
                reader.xref.clear()
                source = BytesIO(b"11 0 obj<</Type/XRef/Size 12" + layout
                                 + b"/Length %d>>\nstream\n" % len(data) + data + b"\nendstream\nendobj")
                source.seek(1)  # pypdf has already inspected the first digit at dispatch.
                self.assertEqual(reader._read_pdf15_xref_stream(source).get_data(), data)
                self.assertEqual(source.read(), b"\nendobj")
                self.assertEqual(reader.xref, direct)
                self.assertEqual(reader.xref_objStm, compressed)

    def test_xref_stream_beyond_size(self):
        # Pin the discrepancy at the binary reader boundary. Table 15
        # requires Visceral to omit object 5 while preserving object 1.
        reader = PdfReader(PDFS / "hello.pdf", strict=True)
        reader.xref.clear()
        data = bytes.fromhex("01 11 00 01 22 00")
        source = BytesIO(b"3 0 obj<</Type/XRef/Size 4/W[1 1 1]/Index[1 1 5 1]/Length 6>>\nstream\n"
                         + data + b"\nendstream\nendobj")
        source.seek(1)
        self.assertEqual(reader._read_pdf15_xref_stream(source).get_data(), data)
        self.assertEqual(source.read(), b"\nendobj")
        self.assertEqual(reader.xref, {0: {1: 17, 5: 34}})

    def test_indirect_object_spans(self):
        # Independently authored object fragments, separate from page instructions.
        reader = PdfReader(PDFS / "hello.pdf", strict=True)
        for data, offset, identity, span, value, tail in (
            (b"%PDF-1.7\n29 4 obj\r\n-76 %endobj\nendobj\n", 9, (29, 4), (19, 22), -76, b" %endobj\nendobj\n"),
            (b"9 0 obj 4 endobj\n2 0 obj 81 endobj", 17, (2, 0), (25, 27), 81, b" endobj"),
        ):
            with self.subTest(identity=identity):
                source = BytesIO(data)
                source.seek(offset)
                self.assertEqual(reader.read_object_header(source), identity)
                self.assertEqual(source.tell(), span[0])
                self.assertEqual(read_object(source, reader), value)
                self.assertEqual(source.tell(), span[1])
                self.assertEqual(source.read(), tail)

    def test_indexed_stream_length_and_byte_objects(self):
        # Independently authored, redistributable indirect-object fragment.
        reader = PdfReader(PDFS / "hello.pdf", strict=True)
        source = BytesIO(b"8 2 obj 18 endobj\n7 0 obj <</L#65ngth 8 2 R/K[(A\\n)<4f5>/F#31]>>\n"
                         b"stream\r\n\x00endstream\nendobj!\nendstream\nendobj%")
        self.assertEqual(reader.read_object_header(source), (8, 2))
        length = read_object(source, reader)
        self.assertEqual(length, 18)
        reader.cache_indirect_object(2, 8, length)
        source.seek(18)
        self.assertEqual(reader.read_object_header(source), (7, 0))
        self.assertEqual(source.tell(), 26)
        obj = read_object(source, reader)
        self.assertEqual(obj["/K"], ["A\n", "OP", "/F1"])
        self.assertEqual(obj.get_data(), b"\x00endstream\nendobj!")
        self.assertEqual(source.tell(), 101)
        self.assertEqual(source.read(), b"\nendobj%")

    def test_stream_contains_endobj(self):
        reader = PdfReader(PDFS / "hello.pdf", strict=True)
        source = BytesIO(b"7 3 obj<</Length 10>>\nstream\nA endobj B\nendstream\nendobj%")
        self.assertEqual(reader.read_object_header(source), (7, 3))
        self.assertEqual(source.tell(), 7)
        self.assertEqual(read_object(source, reader).get_data(), b"A endobj B")
        self.assertEqual(source.tell(), 49)
        self.assertEqual(source.read(), b"\nendobj%")

    def test_adobe_glyph_sequences(self):
        from fontTools.agl import toUnicode

        ops = instructions(REQUIRED_CASES["adobe-glyph-sequences"][1])
        codes = bytes.fromhex(ops[2][1][0]["bytes"])
        names = read_object(BytesIO(b"[65/f_f/f#5Fi/f_f_i#2Eliga/fi/f_unknown/f_f_l]"), SimpleNamespace(strict=True))
        self.assertEqual(codes, bytes(range(65, 71)))
        glyphs = [names[1 + code - names[0]][1:] for code in codes]
        self.assertEqual(glyphs, ["f_f", "f_i", "f_f_i.liga", "fi", "f_unknown", "f_f_l"])
        # AGL drops unrecognised components. Visceral rejects that entire slot.
        self.assertEqual(list(map(toUnicode, glyphs)), ["ff", "fi", "ffi", "ﬁ", "f", "ffl"])
        self.assertEqual(toUnicode("longs_t"), "ſt")

    def test_picture_slots(self):
        import ast
        import unicodedata
        from fontTools.cffLib import CFFFontSet

        # Transcribed from circle.mf and line.mf. Use the Unicode names
        # independently of the parser's scalar table.
        cases = {
            "picture-lcircle": ([0, 1, 2, 3, 96, 112],
                                [f"{side} QUADRANT CIRCULAR ARC" for side in
                                 ("UPPER RIGHT", "LOWER RIGHT", "LOWER LEFT", "UPPER LEFT")]
                                + ["WHITE CIRCLE", "BLACK CIRCLE"], "◝◞◟◜○●"),
            "picture-line": ([27, 54, 45, 63, 0, 64],
                             [f"{side} TRIANGLE ARROWHEAD" for side in
                              ("LEFTWARDS", "UPWARDS", "RIGHTWARDS", "DOWNWARDS")],
                             "\U0001f890\U0001f891\U0001f892\U0001f893"),
        }
        for case, (codes, names, text) in cases.items():
            raw = instructions(REQUIRED_CASES[case][1])[2][1][0]["bytes"]
            self.assertEqual(list(bytes.fromhex(raw)), codes)
            self.assertEqual("".join(map(unicodedata.lookup, names)), text)

        # Decode the synthetic program independently, including the four
        # referenced metadata SIDs, the explicit encoding and the charset.
        fixture = (PDFS / "picture.blood").read_text()
        chunks = re.findall(r"data\.push_bytes\((b\"[^\"]+\")\)", fixture)
        cff = CFFFontSet()
        cff.decompile(BytesIO(b"".join(map(ast.literal_eval, chunks))), None)
        self.assertEqual(cff.fontNames, ["ABCDEF+LINE10"])
        face = cff[0]
        self.assertEqual((face.version, face.FullName, face.FamilyName, face.Weight),
                         ("003.002", "LINE10", "LaTeX", "Medium"))
        self.assertEqual(face.charset, [".notdef", "a27", "a45"])
        self.assertEqual([(i, g) for i, g in enumerate(face.Encoding) if g != ".notdef"],
                         [(27, "a27"), (45, "a45")])

    def test_pfa_tex_symbols(self):
        # Independent transcriptions from TeX4ht bbding.htf and LaTeXML
        # ding.fontmap, plus marvosym.afm and LaTeXML marvosym.sty.
        # Disputed rows are deliberately absent. See docs/page-text.md.
        bbding = {
            1: "✂", 12: "✉", 29: "✑", 33: "✓", 34: "✔", 35: "✕", 37: "✗",
            53: "✦", 56: "★", 88: "❉", 102: "□",
        }
        marvo = {
            72: ("Mobilefone", "📱"), 84: ("Telefon", "☎"), 98: ("WritingHand", "✍"),
            99: ("EurHv", "€"), 106: ("Radioactivity", "☢"), 107: ("EMail", "🖄"),
            109: ("Mundus", "🌍"), 111: ("Football", "⚽"), 119: ("Wheelchair", "♿"),
            123: ("Neutral", "⚬"), 164: ("EUR", "€"), 169: ("Smiley", "☺"),
            205: ("ComputerMouse", "🖰"),
        }
        for name, codes in [("pfa-bbding", "0c1d21"), ("pfa-marvo", "54626a")]:
            self.assertEqual(instructions(REQUIRED_CASES[name][1])[2][1][0]["bytes"], codes)
        source = (ROOT / "src/tex_symbols.blood").read_text()
        numeric = re.findall(r'(\d+) => \.Some\(0x([0-9a-f]+)\)', source)
        named = re.findall(r'(\d+) if glyph == "(\w+)" => \.Some\(0x([0-9a-f]+)\)', source)
        self.assertEqual([(int(c), chr(int(u, 16))) for c, u in numeric], list(bbding.items()))
        self.assertEqual([(int(c), (g, chr(int(u, 16)))) for c, g, u in named], list(marvo.items()))

    def test_private_tex_program_slots(self):
        from fontTools.agl import toUnicode

        for name, codes in [("manfnt", "7f7e80"), ("wasy10", "123680"), ("wasy-signs", "191a80"), ("lasy10", "323a80")]:
            ops = instructions(REQUIRED_CASES["pfa-" + name][1])
            self.assertEqual(ops[2][1][0]["bytes"], codes)
        self.assertEqual([toUnicode(n) for n in ("female", "male")], ["♀", "♂"])
        # No default AGL interpretation for these private names. Compare
        # with the independent source assignments in docs/page-text.md.
        self.assertEqual([toUnicode(n) for n in ("char7f", "a50", "kreuz", "lightning")], [""] * 4)
        source = (ROOT / "src/tex_faces.blood").read_text()
        man, rest = source.split("priv fn wasy_symbol")
        wasy, lasy = rest.split("priv fn lasy_symbol")
        named = re.compile(r'(\d+) if glyph == "(\w+)" => \.Some\(0x([0-9a-f]+)\)')
        logo = dict(enumerate("METAFON", 47))
        logo.update((ord(letter), letter) for letter in "METAFON")
        logo[127] = "☡"
        self.assertEqual([(int(c), g, chr(int(u, 16))) for c, g, u in named.findall(man)],
                         [(c, f"char{c:02x}", v) for c, v in sorted(logo.items())])
        self.assertEqual([(int(c), g, chr(int(u, 16))) for c, g, u in named.findall(wasy)],
                         [(18, "lightning", "↯"), (25, "female", "♀"), (26, "male", "♂"), (54, "kreuz", "✠")])
        rows = re.findall(r'(\d+) => \.Some\(0x([0-9a-f]+)\)', lasy)
        self.assertEqual([(int(c), chr(int(u, 16))) for c, u in rows],
                         list(zip([1, 2, 3, 4, 48, 50, 51, 60, 61], "⊲⊴⊳⊵℧□◇⊏⊐")))

    def test_dingbat_program_slots(self):
        from fontTools.agl import toUnicode

        ops = instructions(REQUIRED_CASES["dingbat-slots"][1])
        self.assertEqual(ops[2][1][0]["bytes"], "212b49d5")
        names = ["a1", "a12", "a36", "a161"]
        self.assertEqual("".join(toUnicode(n, isZapfDingbats=True) for n in names), "✁☞✩→")
        self.assertEqual("".join(toUnicode(n) for n in names), "")
        source = (ROOT / "src/dingbats.blood").read_text()
        rows = re.findall(r'(\d+) => \.Some\(\.\{ name: "(a\d+)", scalar: 0x([0-9a-f]+) \}\)', source)
        self.assertEqual([int(c) for c, _, _ in rows], [*range(33, 127), *range(161, 240), *range(241, 255)])
        self.assertEqual(len({n for _, n, _ in rows}), 187)
        # Annex D.6, ascending code order, one byte per numeric name suffix.
        # Pin the pairings even if a complete name/scalar pair moves.
        suffixes = bytes(int(name[1:]) for _, name, _ in rows)
        self.assertEqual(sha256(suffixes).hexdigest(),
                         "7c1f9ddc1b6c85c36ecfd90c2245d1fcca4b9deedafe39b18d6612efbfcaf392")
        for code, name, scalar in rows:
            self.assertEqual(chr(int(scalar, 16)), toUnicode(name, isZapfDingbats=True), code)

    def test_standard_symbolic_type1(self):
        from fontTools.agl import toUnicode
        from pypdf._codecs import charset_encoding

        ops = instructions(REQUIRED_CASES["standard-symbolic-type1"][1])
        for index, face, names, text, hole in [
            (2, "Symbol", ["Alpha", "alpha", "bullet"], "Αα•", "\x80"),
            (4, "ZapfDingbats", ["a10", "a19", "a161"], "✡✓→", "\uf8d7"),
        ]:
            codes = bytes.fromhex(ops[index][1][0]["bytes"])
            self.assertEqual("".join(toUnicode(n, isZapfDingbats=face == "ZapfDingbats") for n in names), text)
            # Neither D.5 nor D.6 assigns octal 200. Pin both library fillers.
            self.assertEqual("".join(charset_encoding["/" + face][c] for c in codes), text + hole)

        self.assertEqual("".join(charset_encoding["/Symbol"][c] for c in (32, 109, 164)), "\xa0μ∕")
        self.assertEqual("".join(map(toUnicode, ["space", "mu", "fraction"])), " µ⁄")
        self.assertEqual(charset_encoding["/ZapfDingbats"][32], "\xa0")

    def test_standard_latin_type1(self):
        from fontTools.agl import toUnicode
        from fontTools.encodings.StandardEncoding import StandardEncoding

        ops = instructions(REQUIRED_CASES["standard-latin-type1"][1])
        codes = bytes.fromhex(ops[2][1][0]["bytes"])
        names = [StandardEncoding[code] for code in codes]
        self.assertEqual(names, ["quoteright", "quoteleft", "fi", ".notdef"])
        self.assertEqual("".join(map(toUnicode, names)), "’‘ﬁ")

        reader = PdfReader(PDFS / "hello.pdf", strict=True)
        reader.cache_indirect_object(0, 107, read_object(BytesIO(b"null"), reader))
        for value in (b"null", b"107 0 R"):
            font = read_object(BytesIO(b"<</FontDescriptor " + value + b">>"), reader)
            self.assertIsInstance(font["/FontDescriptor"], NullObject)

    def test_type1c_tables(self):
        from fontTools.cffLib import cffStandardStrings, cffISOAdobeStrings
        from fontTools.encodings.StandardEncoding import StandardEncoding

        rows = (ROOT / "src/cff_strings.blood").read_text()
        names = re.findall(r'(\d+) => "([\w.]+)"', rows)
        self.assertEqual(names, [(str(i), s) for i, s in enumerate(cffStandardStrings)])
        self.assertEqual(cffStandardStrings[:229], cffISOAdobeStrings)
        high = rows.split("let high: [u8; 54] = [")[1].split("]")[0]
        codes = [*range(32, 127), *map(int, re.findall(r"\d+", high))]
        expected = [i for i, name in enumerate(StandardEncoding) if name != ".notdef"]
        self.assertEqual(codes, expected)
        self.assertEqual([StandardEncoding[i] for i in codes], cffStandardStrings[1:150])

    def test_type1c_reencoded(self):
        import ast
        from fontTools.agl import toUnicode
        from fontTools.cffLib import CFFFontSet

        source = (PDFS / "cff_reencoded.blood").read_text()
        cases = [
            ("regular", "Calibri", ["g425"], None),
            ("bold", "Calibri-Bold", ["g425"], [127]),
            ("italic", "Calibri-Italic", ["g415", "g427"], None),
            ("symbol", "SymbolMT", ["g113"], [176]),
            ("extension", "LMMathExtension10-Regular", ["vextendsingle", "vextenddouble"], [12, 13]),
        ]
        for function, name, glyphs, slots in cases:
            body = source.split(f"pub fn {function}()")[1].split("move data")[0]
            chunks = re.findall(r'"[^"]+"', body)
            data = b"".join(ast.literal_eval("b" + chunk) for chunk in chunks)
            fonts = CFFFontSet()
            fonts.decompile(BytesIO(data), None)
            self.assertEqual(fonts.fontNames, ["ABCDEF+" + name])
            face = fonts[0]
            self.assertEqual(face.charset, [".notdef", *glyphs])
            if function == "extension":
                self.assertEqual(face.Weight, "Normal")
                self.assertIn("B. Jackowski and J.M. Nowacki", face.Notice)
            else:
                self.assertEqual((face.BaseFontName, face.PostScript), (name, "/FSType 8 def"))
            if slots is None:
                self.assertEqual(face.Encoding, "StandardEncoding")
            else:
                self.assertEqual([(i, g) for i, g in enumerate(face.Encoding) if g != ".notdef"],
                                 list(zip(slots, glyphs)))
        # Private suffixes have no general AGL interpretation. These are
        # the conventional equivalents used for the two reviewed signs.
        self.assertEqual(toUnicode("Delta"), "∆")
        self.assertEqual(toUnicode("degree"), "°")
        for name in ("g425", "g415", "g427", "g113", "Delta1"):
            self.assertEqual(toUnicode(name), "")

    def test_document_font_marks(self):
        from fontTools.agl import toUnicode
        from fontTools.cffLib import CFFFontSet
        from fontTools.pens.boundsPen import BoundsPen

        def face(data):
            fonts = CFFFontSet()
            fonts.decompile(BytesIO(bytes.fromhex(data)), None)
            return fonts[0]

        cid = face(
            "01000401000101011d4142434445462b4a616e736f6e546578744c545374642d526f6d616e0001010128"
            "f81bf81c8b0c1e1c01890c151c018a0c161c008a0f1c009311f7070c221c008f0c251c00c00c24000401"
            "01060e1b3041646f62654964656e746974792f4653547970652034206465664a616e736f6e546578744c"
            "545374642d526f6d616e0000000072000100000000000301010224270ef89bf76df7e501e6f7e503f840"
            "f81615e840d72e2e3f3f2e2ed740e8e8d6d6e81e0ef7970e00010101068b1c00ca12"
        )
        self.assertEqual(cid.ROS, ("Adobe", "Identity", 0))
        self.assertEqual(cid.charset, [".notdef", "cid00114", "cid00001"])
        for name, width, bounds in [("cid00001", 259, None), ("cid00114", 519, (91, 218, 428, 555))]:
            glyph = cid.CharStrings[name]
            pen = BoundsPen(None)
            glyph.draw(pen)
            self.assertEqual((glyph.width, pen.bounds), (width, bounds))
        latin = face(
            "0100040100010101204142434445462b48656c7665746963614e6575654c54436f6d2d526f6d616e0001"
            "0101131c018b0c151c018c0c161c007c0f1c0080110006010103070a0d1a326733673131356734306736"
            "382f46535479706520342064656648656c7665746963614e6575654c54436f6d2d526f6d616e00000101"
            "87030005010102030405060e0e0e0e0e"
        )
        self.assertEqual(latin.charset, [".notdef", "g3", "g115", "g40", "g68"])
        self.assertEqual([toUnicode(n) for n in latin.charset[1:]], [""] * 4)
        for key, end in [("type3-envelope", 23), ("cff-private-latin", 25), ("cid-font-marks", 31)]:
            self.assertEqual(len(REQUIRED_CASES[key][1]), end)

    def test_type1c_faces(self):
        from fontTools.agl import toUnicode
        from fontTools.cffLib import CFFFontSet
        from pypdf._codecs import adobe_glyphs

        def read(case, data):
            fonts = CFFFontSet()
            fonts.decompile(BytesIO(bytes.fromhex(data)), None)
            codes = bytes.fromhex(instructions(REQUIRED_CASES[case][1])[2][1][0]["bytes"])
            return fonts.fontNames, fonts[0], [fonts[0].Encoding[c] for c in codes]

        names, face, glyphs = read("type1c-cmex",
            "01000401 000101010e 4142434445462b434d45583130 "
            "000101011e f81b00 f81c02 f81d03 f81704 1c00810f 1c007910 1c008611 8b1c009012 "
            "00050101080e1d2a37 3030332e303032 434d45583130 436f6d7075746572204d6f6465726e "
            "76657874656e6473696e676c65 627261636b65746c6566747470 0000 80020c32010e018a "
            "00018a018b 000301010203040e0e0e")
        self.assertEqual(names, ["ABCDEF+CMEX10"])
        self.assertEqual((face.version, face.FullName, face.FamilyName, face.Weight),
                         ("003.002", "CMEX10", "Computer Modern", "Medium"))
        self.assertEqual(glyphs, ["vextendsingle", "bracketlefttp", "vextendsingle"])
        self.assertEqual(adobe_glyphs["/vextendsingle"], "⏐")
        # Apple Symbol maps the legacy Adobe private glyph to U+23A1.
        self.assertEqual(toUnicode(glyphs[1]), "\uf8ee")

        names, face, glyphs = read("type1c-dingbats",
            "01000401 0001010110 4142434445462b44696e6762617473 "
            "000101011e f81b00 f81c02 f81d03 f81804 1c006b0f 1c006310 1c007011 8b1c007a12 "
            "000501010811191c1f 3030312e303035 44696e676261747320 44696e6762617473 613132 613139 "
            "0000 80022b33012c018a 00018a018b 000301010203040e0e0e")
        self.assertEqual(names, ["ABCDEF+Dingbats"])
        self.assertEqual((face.version, face.FullName, face.FamilyName, face.Weight),
                         ("001.005", "Dingbats ", "Dingbats", "Regular"))
        self.assertEqual(glyphs, ["a12", "a19", "a12"])
        self.assertEqual("".join(toUnicode(g, isZapfDingbats=True) for g in glyphs[:2]), "☞✓")

    def test_type1c_bookmaster(self):
        from fontTools.cffLib import CFFFontSet
        from pypdf._codecs import adobe_glyphs

        data = bytes.fromhex(
            "01000401 000101010b 426f6f6b4d6173746572 000101010e f81c0c16 cc0f ca10 cf11 8bd712 "
            "000201010913 534d353930303030 426f6f6b4d6173746572 0000 0000 000187 000201010203 0e0e"
        )
        fonts = CFFFontSet()
        fonts.decompile(BytesIO(data), None)
        self.assertEqual(fonts.fontNames, ["BookMaster"])
        self.assertEqual(fonts[0].BaseFontName, "BookMaster")
        self.assertEqual(fonts[0].charset, [".notdef", "SM590000"])
        code, = bytes.fromhex(instructions(REQUIRED_CASES["type1c-bookmaster"][1])[2][1][0]["bytes"])
        self.assertEqual(fonts[0].Encoding[code], ".notdef")
        # IBM OS/2 Universal Glyph List, row 016. See docs/page-text.md.
        self.assertNotIn("/SM590000", adobe_glyphs)
        self.assertEqual(adobe_glyphs["/triagrt"], "►")

    def test_math_assembly(self):
        from unicodedata import lookup

        source = (b"BT /S 10 Tf <3721> Tj /B 10 Tf 0 -15 Td <7a7d7c7b> Tj "
                  b"/V 10 Tf 0 -15 Td <0d> Tj 0 -6 Td <0d> Tj ET")
        ops = instructions(source)
        self.assertEqual([args[0]["bytes"] for op, args in ops if op == "Tj"],
                         ["3721", "7a7d7c7b", "0d", "0d"])
        self.assertEqual([args for op, args in ops if op == "Td"], [[0, -15], [0, -15], [0, -6]])
        names = ["RIGHTWARDS ARROW FROM BAR", "RIGHTWARDS ARROW WITH HOOK",
                 "LEFTWARDS ARROW WITH HOOK", "LONG RIGHTWARDS ARROW FROM BAR",
                 "TOP CURLY BRACKET", "BOTTOM CURLY BRACKET", "DOUBLE VERTICAL LINE"]
        self.assertEqual("".join(map(lookup, names)), "↦↪↩⟼⏞⏟‖")

    def test_type1c_manfnt(self):
        from fontTools.cffLib import CFFFontSet
        from unicodedata import lookup

        data = bytes.fromhex(
            "01000401 000101010e 4142434445462b6d616e666e74 000101011e f81b00 f81c02 f81d03 f81704 "
            "1c005a0f 1c005710 1c005d11 8b1c006512 00040101040a1016 312e30 6d616e666e74 6d616e666e74 "
            "636861723766 0000 00017f 00018a 000201010203 0e0e"
        )
        fonts = CFFFontSet()
        fonts.decompile(BytesIO(data), None)
        face = fonts[0]
        self.assertEqual(fonts.fontNames, ["ABCDEF+manfnt"])
        self.assertEqual((face.version, face.FullName, face.FamilyName, face.Weight),
                         ("1.0", "manfnt", "manfnt", "Medium"))
        self.assertEqual(face.Encoding[126:128], [".notdef", "char7f"])
        self.assertEqual(lookup("CAUTION SIGN"), "☡")
        self.assertEqual(ord(lookup("EM SPACE")), 0x2003)

    def test_type1c_subset(self):
        from fontTools.cffLib import CFFFontSet
        from pypdf._codecs import adobe_glyphs

        data = bytes.fromhex(
            "01000401 000101010e 4142434445462b53616d706c65 000101010e f81c0c16 cc0fc810d3118bdf12 "
            "00020101080e 657073696c6f6e 53616d706c65 0000 01014102 00003b01870024 "
            "0004010102030405 0e0e0e0e"
        )
        fonts = CFFFontSet()
        fonts.decompile(BytesIO(data), None)
        self.assertEqual(fonts.fontNames, ["ABCDEF+Sample"])
        self.assertEqual(fonts[0].BaseFontName, "Sample")
        codes = bytes.fromhex(instructions(REQUIRED_CASES["type1c-subset"][1])[2][1][0]["bytes"])
        names = [fonts[0].Encoding[code] for code in codes]
        self.assertEqual(names, ["Z", "epsilon", "C", ".notdef"])
        self.assertEqual("".join(adobe_glyphs["/" + name] for name in names[:3]), "ZεC")

    def test_type1c_dots(self):
        from fontTools.cffLib import CFFFontSet
        from pypdf._codecs import adobe_glyphs

        data = bytes.fromhex(
            "01000401 0001010110 5053547269636b73446f74466f6e74 0001010110 f81c02 f81d03 e50fe210e8118bf012 "
            "00030101071423 42756c6c6574 5053547269636b7320446f7473 5053547269636b73446f74466f6e74 "
            "0000 000162 000187 0002010102030e0e"
        )
        fonts = CFFFontSet()
        fonts.decompile(BytesIO(data), None)
        self.assertEqual(fonts.fontNames, ["PSTricksDotFont"])
        self.assertEqual((fonts[0].FullName, fonts[0].FamilyName), ("PSTricks Dots", "PSTricksDotFont"))
        code, = bytes.fromhex(instructions(REQUIRED_CASES["type1c-dots"][1])[2][1][0]["bytes"])
        self.assertEqual((code, fonts[0].Encoding[code]), (98, "Bullet"))
        self.assertNotIn("/Bullet", adobe_glyphs)
        self.assertEqual(adobe_glyphs["/bullet"], "•")

    def test_type1c_range(self):
        from fontTools.cffLib import CFFFontSet
        from pypdf._codecs import adobe_glyphs

        data = bytes.fromhex(
            "01000401 0001010107 53616d706c65 000101010a ba0fb610c1118bcd12 "
            "0001010108 657073696c6f6e 0000 01014102 00003b01870024 "
            "0004010102030405 0e0e0e0e"
        )
        fonts = CFFFontSet()
        fonts.decompile(BytesIO(data), None)
        self.assertEqual(fonts.fontNames, ["Sample"])
        self.assertEqual(fonts[0].charset, [".notdef", "Z", "epsilon", "C"])
        names = [fonts[0].Encoding[code] for code in b"ABC"]
        self.assertEqual("".join(adobe_glyphs["/" + name] for name in names), "ZεC")

        # The symbolic Type1C example confirms only the WinAnsi C slot.
        from pypdf._codecs import charset_encoding
        codes = bytes.fromhex(instructions(REQUIRED_CASES["type1c-winansi"][1])[2][1][0]["bytes"])
        win = charset_encoding["/WinAnsiEncoding"]
        self.assertEqual([fonts[0].Encoding[c] for c in codes], ["Z", "epsilon", "C", ".notdef"])
        self.assertEqual([c for c in codes if adobe_glyphs.get("/" + fonts[0].Encoding[c]) == win[c]], [67])

        # TN 5176 §12 permits code zero. FontTools 4.69.1 skips it
        # in format 0, even though the GID and charset agree on minus.
        zero = data[:43] + bytes.fromhex("00020042 0000a6") + data[50:]
        fonts = CFFFontSet()
        fonts.decompile(BytesIO(zero), None)
        self.assertEqual(fonts[0].charset[1], "minus")
        self.assertEqual(fonts[0].Encoding[0], ".notdef")
        self.assertEqual(fonts[0].Encoding[66], "epsilon")
        self.assertEqual(adobe_glyphs["/minus"], "−")

    def test_type1_fontfile_encoding(self):
        clear = (b"%!PS-AdobeFont-1.0: Sample 1.0\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /Sample def\n/PaintType 0 def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\ndup 65 /Z put\ndup 66 /epsilon put\n"
                 b"readonly def\ncurrentdict end\ncurrentfile eexec\n")
        mapping, codes = _cmap._derive_character_map_from_type1_font_file(clear + b"xxxx", {}, [])
        self.assertEqual(codes, [65, 66])
        self.assertEqual("".join(mapping[chr(code)] for code in b"AB"), "Zε")

    def test_type1_header_metadata(self):
        raw = REQUIRED_CASES["type1-program"][1]
        codes = bytes.fromhex(instructions(raw)[2][1][0]["bytes"])
        clear = (b"%!PS-AdobeFont-1.0: Sample 1.0\n\n% sample\n\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /Sample  def\n/PaintType 0 def\n/FontInfo 10 dict dup begin\n"
                 b"/Notice (100% sample) readonly def\n% /Encoding StandardEncoding def\n%\n"
                 b"/FSType 8 def\nend readonly def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\ndup 65 /Z put\ndup 66 /epsilon put\n"
                 b"readonly def\ncurrentdict end\ncurrentfile eexec\n")
        mapping, slots = _cmap._derive_character_map_from_type1_font_file(clear + b"xxxx", {}, [])
        # pypdf splits at the commented /Encoding. Removing just the inert
        # line lets it check both actual glyph assignments independently.
        self.assertEqual((mapping, slots), ({}, []))
        without_comment = clear.replace(b"% /Encoding StandardEncoding def\n", b"")
        mapping, slots = _cmap._derive_character_map_from_type1_font_file(without_comment + b"xxxx", {}, [])
        self.assertEqual(slots, [65, 66])
        self.assertEqual("".join(mapping[chr(code)] for code in codes), "Zε")

    def test_type1_tex_relations(self):
        codes = bytes.fromhex(instructions(REQUIRED_CASES["type1-tex-relations"][1])[2][1][0]["bytes"])
        clear = (b"%!PS-AdobeFont-1.0: Sample 1.0\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /Sample def\n/PaintType 0 def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\n"
                 b"dup 97 /turnstileright put\ndup 27 /simequal put\ndup 127 /tie put\n"
                 b"dup 10 /harpoonleftright put\ndup 23 /cwm put\ndup 190 /arrowhorizex put\n"
                 b"dup 55 /mapsto put\nreadonly def\ncurrentdict end\ncurrentfile eexec\n")
        mapping, slots = _cmap._derive_character_map_from_type1_font_file(clear + b"xxxx", {}, [])
        self.assertEqual(codes, bytes([97, 27, 127, 10, 23, 190, 55]))
        # Generic glyphs differ from the TeX slot assignments. See docs/page-text.md.
        self.assertEqual(slots, [97, 127, 10, 23, 190, 55])
        self.assertEqual("".join(mapping[chr(c)] for c in slots), "⊢⁀⇋\u200b\uf8e7↦")

    def test_type1_math_slots(self):
        codes = bytes.fromhex(instructions(REQUIRED_CASES["type1-math-slots"][1])[2][1][0]["bytes"])
        clear = (b"%!PS-AdobeFont-1.0: Sample 1.0\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /Sample def\n/PaintType 0 def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\n"
                 b"dup 120 /arrowtp put\ndup 63 /arrowvertex put\ndup 121 /arrowbt put\n"
                 b"dup 126 /arrowdbltp put\ndup 127 /arrowdblbt put\ndup 196 /arrowdblbt put\n"
                 b"dup 124 /dotlessj put\nreadonly def\ncurrentdict end\ncurrentfile eexec\n")
        mapping, slots = _cmap._derive_character_map_from_type1_font_file(clear + b"xxxx", {}, [])
        self.assertEqual(codes, bytes([120, 63, 121, 126, 127, 196, 124]))
        self.assertEqual(slots, list(codes))
        # The generic table uses private values for the stem and dotless j.
        self.assertEqual("".join(mapping[chr(c)] for c in slots), "↑\uf8e6↓⇑⇓⇓\uf6be")

    def test_type1_ts1_signs(self):
        from fontTools.agl import toUnicode
        from unicodedata import name
        codes = bytes.fromhex(instructions(REQUIRED_CASES["type1-ts1-signs"][1])[2][1][0]["bytes"])
        self.assertEqual(list(codes), [147, 148, 149])
        self.assertEqual([toUnicode(g) for g in ("recipe", "gnaborretni")], ["", ""])
        # CM Super TS1 names and LaTeX ts1enc.def joined to tuenc.def.
        signs = {147: chr(0x211E), 149: chr(0x2E18)}
        self.assertEqual([name(s) for s in signs.values()], ["PRESCRIPTION TAKE", "INVERTED INTERROBANG"])
        self.assertEqual("".join({**signs, 148: "X"}[c] for c in codes), "℞X⸘")

    def test_type1_tex_slots(self):
        # The TeX tables supply the standard scalars for the private
        # assignments. pypdf omits suppress and treats the bottom as a root.
        codes = bytes.fromhex(instructions(REQUIRED_CASES["type1-tex-slots"][1])[2][1][0]["bytes"])
        clear = (b"%!PS-AdobeFont-1.0: Sample 1.0\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /Sample def\n/PaintType 0 def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\n"
                 b"dup 12 /vextendsingle put\ndup 17 /dotlessj put\n"
                 b"dup 32 /suppress put\ndup 49 /oneoldstyle put\n"
                 b"dup 63 /arrowvertex put\ndup 116 /radicalbt put\n"
                 b"readonly def\ncurrentdict end\ncurrentfile eexec\n")
        mapping, slots = _cmap._derive_character_map_from_type1_font_file(clear + b"xxxx", {}, [])
        self.assertEqual(codes, bytes([12, 17, 32, 49, 63, 116]))
        self.assertEqual(slots, [12, 17, 49, 63, 116])
        self.assertNotIn(" ", mapping)
        self.assertEqual("".join(mapping[chr(c)] for c in slots), "\u23d0\uf6be\uf731\uf8e6\u221a")

    def test_type1_tex_symbols(self):
        # Original assignments, independent of the embedded font family.
        codes = bytes.fromhex(instructions(REQUIRED_CASES["type1-tex-symbols"][1])[2][1][0]["bytes"])
        clear = (b"%!PS-AdobeFont-1.0: Sample 1.0\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /Sample def\n/PaintType 0 def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\n"
                 b"dup 75 /planckover2pi1 put\ndup 76 /lessmuch put\n"
                 b"dup 77 /similarequal put\ndup 78 /circleminus put\n"
                 b"readonly def\ncurrentdict end\ncurrentfile eexec\n")
        mapping, slots = _cmap._derive_character_map_from_type1_font_file(clear + b"xxxx", {}, [])
        self.assertEqual(slots, list(codes))
        self.assertEqual("".join(mapping[chr(c)] for c in slots), "ℏ≪≃⊖")

    def test_type1_components(self):
        # Original assignments, independent of the positions in CMEX10.
        codes = bytes.fromhex(instructions(REQUIRED_CASES["type1-components"][1])[2][1][0]["bytes"])
        clear = (b"%!PS-AdobeFont-1.0: Sample 1.0\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /Sample def\n/PaintType 0 def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\n"
                 b"dup 65 /parenlefttp put\ndup 66 /parenleftex put\n"
                 b"dup 67 /parenleftbt put\ndup 68 /braceex put\n"
                 b"readonly def\ncurrentdict end\ncurrentfile eexec\n")
        mapping, slots = _cmap._derive_character_map_from_type1_font_file(clear + b"xxxx", {}, [])
        self.assertEqual(slots, list(codes))
        # pypdf keeps the old Adobe private-use assignments. TeX-MEX-0
        # 1.002 slots 30, 42, 40, 3E give the standard Unicode components.
        self.assertEqual("".join(mapping[chr(c)] for c in slots), "\uf8eb\uf8ec\uf8ed\uf8f4")

    def test_type1_cmex(self):
        # Original assignments, independent of the positions in CMEX10.
        codes = bytes.fromhex(instructions(REQUIRED_CASES["type1-cmex"][1])[2][1][0]["bytes"])
        clear = (b"%!PS-AdobeFont-1.0: Sample 1.0\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /Sample def\n/PaintType 0 def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\n"
                 b"dup 87 /parenleftbigg put\ndup 88 /summationdisplay put\n"
                 b"dup 89 /uniontext put\ndup 90 /parenrightbigg put\n"
                 b"readonly def\ncurrentdict end\ncurrentfile eexec\n")
        mapping, slots = _cmap._derive_character_map_from_type1_font_file(clear + b"xxxx", {}, [])
        self.assertEqual(slots, list(codes))
        self.assertEqual("".join(mapping[chr(c)] for c in slots), "(∑⋃)")

    def test_type1_tex_glyphs(self):
        # pypdf agrees on visible space and prime. For the two combining
        # marks use pdfTeX glyphtounicode.tex 2.95, not pypdf's © and ⁄.
        codes = bytes.fromhex(instructions(REQUIRED_CASES["type1-tex-glyphs"][1])[2][1][0]["bytes"])
        clear = (b"%!PS-AdobeFont-1.0: Sample 1.0\n20 dict begin\n/FontType 1 def\n"
                 b"/FontInfo 16 dict dup begin\n/em 1000 def\n/descent 200 def\nend readonly def\n"
                 b"/FontName /Sample def\n/Encoding 256 array\n0 1 255 {1 index exch /.notdef put} for\n"
                 b"dup 65 /visiblespace put\ndup 66 /prime put\ndup 67 /circlecopyrt put\ndup 68 /negationslash put\n"
                 b"readonly def\n/FontMatrix[0.001 0 0 0.001 0 0]readonly def\ncurrentdict end\ncurrentfile eexec\n")
        mapping, slots = _cmap._derive_character_map_from_type1_font_file(clear + b"xxxx", {}, [])
        self.assertEqual(slots, list(codes[:4]))
        self.assertEqual("".join(mapping[chr(c)] for c in slots), "␣′©⁄")

    def test_truetype_macroman_differences(self):
        codes = bytes.fromhex(instructions(REQUIRED_CASES["truetype-macroman-differences"][1])[2][1][0]["bytes"])
        pdf = pypdf.PdfWriter()
        descriptor = pdf._add_object(read_object(BytesIO(b"<</Type/FontDescriptor/FontName/Sample/Flags 32>>"), pdf))
        src = (b"<</Type/Font/Subtype/TrueType/BaseFont/Sample/FontDescriptor "
               + f"{descriptor.idnum} 0 R/Encoding<</BaseEncoding/MacRomanEncoding/Differences[65/B 219/Euro]>>>>".encode())
        font = read_object(BytesIO(src), pdf)
        self.assertEqual(font["/FontDescriptor"]["/Flags"], 32)
        encoding = _cmap._parse_encoding(font)
        self.assertEqual("".join(encoding[c] for c in codes), "BÄ€\u00a0")

    def test_truetype_macroman(self):
        codes = bytes.fromhex(instructions(REQUIRED_CASES["truetype-macroman"][1])[2][1][0]["bytes"])
        pdf = pypdf.PdfWriter()
        descriptor = pdf._add_object(read_object(BytesIO(b"<</Type/FontDescriptor/FontName/Sample/Flags 32>>"), pdf))
        src = (b"<</Type/Font/Subtype/TrueType/BaseFont/Sample/FontDescriptor "
               + f"{descriptor.idnum} 0 R/Encoding/MacRomanEncoding>>".encode())
        font = read_object(BytesIO(src), pdf)
        self.assertEqual(font["/FontDescriptor"]["/Flags"], 32)
        encoding = _cmap._parse_encoding(font)
        self.assertEqual("".join(encoding[c] for c in codes), "Ä€\u00a0≠ﬁ")
        # Annex D.2 uses currency at DB and leaves AD unassigned.
        roman = {**encoding, 0xDB: "¤", 0xAD: ""}
        self.assertEqual("".join(roman[c] for c in codes), "Ä¤\u00a0ﬁ")

    def test_type1_macroman(self):
        ops = instructions(REQUIRED_CASES["type1-macroman"][1])
        codes = bytes.fromhex(ops[2][1][0]["bytes"])
        for declaration in [b"/MacRomanEncoding", b"<</BaseEncoding/MacRomanEncoding>>"]:
            source = b"<</Type/Font/Subtype/Type1/BaseFont/Times-Roman/Encoding" + declaration + b">>"
            font = read_object(BytesIO(source), SimpleNamespace(strict=True))
            encoding = _cmap._parse_encoding(font)
            # pypdf follows the newer system codec. ISO D.2 retains currency
            # at octal 333 and has no assignment at octal 255 in MAC.
            self.assertEqual("".join(encoding[c] for c in codes), "Ä€\u00a0≠ﬁ")
            pdf = {**encoding, 0xDB: "¤", 0xAD: ""}
            self.assertEqual("".join(pdf[c] for c in codes), "Ä¤\u00a0ﬁ")

    def test_adobe_glyph_list(self):
        # Pin the original glyphlist.txt data rows, including the excluded
        # sequences and private values. Independently verify each assignment.
        from pypdf._codecs import adobe_glyphs

        source = (ROOT / "src/adobe_glyph_list.blood").read_bytes()
        rows = source.split(b'r#"')[1].split(b'"#')[0]
        self.assertEqual(sha256(rows).hexdigest(), "0d146227f9cca30bb3a388785a069ae23d111de8dbf6b479f32d1e866530133c")
        for row in rows.decode("ascii").splitlines():
            name, codes = row.split(";")
            self.assertEqual(adobe_glyphs["/" + name], "".join(chr(int(c, 16)) for c in codes.split()), name)

    def test_indirect_font_names(self):
        pdf = pypdf.PdfWriter()
        name = pdf._add_object(read_object(BytesIO(b"/Helvet#69ca"), pdf))
        ref = f"{name.idnum} 0 R".encode()
        source = (b"<</Type/Font/Subtype/Type1/BaseFont " + ref + b"/Encoding/WinAnsiEncoding"
                  b"/FontDescriptor<</Type/FontDescriptor/FontName " + ref + b"/Flags 32>>>>")
        font = read_object(BytesIO(source), pdf)
        self.assertEqual(font["/BaseFont"], "/Helvetica")
        self.assertEqual(font["/FontDescriptor"]["/FontName"], font["/BaseFont"])
        codes = bytes.fromhex(instructions(REQUIRED_CASES["indirect-font-names"][1])[2][1][0]["bytes"])
        self.assertEqual("".join(_cmap._parse_encoding(font)[code] for code in codes), "€")

    def test_predefined_cid_maps(self):
        # Canonical digests computed directly from the pinned Adobe
        # resources. Expand rows independently of the native indexing code.
        source = (ROOT / "src/adobe_cid_tables.blood").read_text(encoding="ascii")

        def words(name, size=4):
            text = source.split(f"fn {name}()", 1)[1].split('r#"', 1)[1].split('"#', 1)[0]
            rows = text.splitlines()
            self.assertTrue(all(len(r) == 16 * size for r in rows[:-1]))
            self.assertEqual(len(rows[-1]) % size, 0)
            return [int(row[i:i + size], 16) for row in rows for i in range(0, len(row), size)]

        collections = {}
        for name, count, digest in [
            ("gb1", 30284, "8a11a8c7261c46b0318b1d2c6201911c2de1fe080e8597bc0a7173d6d9883cc6"),
            ("japan1", 23060, "d6cec39151e894b93d076a260557ad9d3ab72f92180048a88cc6019eb7394e71"),
            ("korea1", 18352, "6140968b23461d39d4fb2c29e923c17beca9fa261f47e6ee2ead29f80b440c99"),
        ]:
            pool = words(name + "_sequences", 6)
            values = []
            for value in words(name + "_cids"):
                if 0xd800 <= value <= 0xf8ff:
                    at = value - 0xd800
                    seq = pool[at + 1:at + 1 + pool[at]]
                    self.assertEqual(len(seq), pool[at])
                    values.append("".join(map(chr, seq)))
                else:
                    values.append(chr(value) if value else "")
            self.assertEqual(len(values), count)
            self.assertEqual(sha256("".join(v + "\n" for v in values).encode()).hexdigest(), digest)
            collections[name] = values

        self.assertEqual(collections["korea1"][0x350], "₂")
        self.assertEqual(collections["korea1"][0x2001], "")

        for name, digest in [
            ("rksj_pv", "bcac57f04b50fb05528b817558246abf5804fa42394861a99c1847dcde6c3160"),
            ("rksj_ms", "910189e7dd45e6601f7d4ba3f4ce08c0370711cbbd87d2074ae4552abc286a9a"),
        ]:
            entries = iter(words(name))
            cids = [0] * 65536
            previous = -1
            for low, high, start in zip(entries, entries, entries, strict=True):
                self.assertLess(previous, low)
                self.assertLessEqual(low, high)
                cids[low:high + 1] = range(start, start + high - low + 1)
                previous = high
            self.assertEqual(sha256(struct.pack(">65536H", *cids)).hexdigest(), digest)
            if name == "rksj_ms":
                self.assertEqual([cids[0x41], cids[0x8141]], [264, 634])

        # pypdf provides the original string bytes and the Microsoft codec.
        # Identity-H specifies CIDs. Use Adobe-GB1-UCS2 for their meanings.
        codes = bytes.fromhex(instructions(REQUIRED_CASES["adobe-gb1"][1])[2][1][0]["bytes"])
        self.assertEqual("".join(collections["gb1"][cid] for cid in struct.unpack(">HH", codes)), "西北")
        codes = bytes.fromhex(instructions(REQUIRED_CASES["adobe-rksj"][1])[2][1][0]["bytes"])
        font = read_object(BytesIO(b"<</Type/Font/Subtype/Type0/Encoding/90ms-RKSJ-H>>"), SimpleNamespace(strict=True))
        self.assertEqual(codes.decode(_cmap._parse_encoding(font)), "A、")

    def test_omitted_descriptor_type(self):
        source = (b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding<</Differences[65/B/fi]>>"
                  b"/FontDescriptor<</FontName/Helvetica/Flags 4>>>>")
        font = read_object(BytesIO(source), SimpleNamespace(strict=True))
        self.assertNotIn("/Type", font["/FontDescriptor"])
        self.assertEqual(font["/FontDescriptor"]["/FontName"], font["/BaseFont"])
        codes = bytes.fromhex(instructions(REQUIRED_CASES["omitted-descriptor-type"][1])[2][1][0]["bytes"])
        encoding = _cmap._parse_encoding(font)
        self.assertEqual("".join(encoding[code] for code in codes), "Bﬁ")

    def test_type3_document_evidence(self):
        # Read the encoding independently. Only the first font names
        # standard glyphs. The other two require drawing evidence.
        for case, names, span, size, raw, labels in [
            ("type3-named-gap", b"0/minus/one", (11, 17), 23, b"\x00\x01", "−1"),
            ("type3-outlines", b"0/uni00000003/uni00000017/uni00000003", (11, 19), 25,
             b"\x01\x00\x01", "\x17\x03\x17"),
            ("type3-image-mask", b"49/x31", (12, 15), 21, b"1", "/x31"),
        ]:
            data = REQUIRED_CASES[case][1]
            self.assertEqual(len(data), size)
            token = data[slice(*span)]
            self.assertEqual(instructions(token + b" Tj"), [["Tj", [{"bytes": raw.hex()}]]])
            base = b"" if case == "type3-image-mask" else b"/BaseEncoding/WinAnsiEncoding"
            font = read_object(BytesIO(b"<</Type/Font/Subtype/Type3/Encoding<</Type/Encoding" + base
                                       + b"/Differences[" + names + b"]>>>>"), SimpleNamespace(strict=True))
            encoding = _cmap._parse_encoding(font)
            self.assertEqual("".join(encoding[code] for code in raw), labels)

    def test_type3_differences(self):
        source = b"<</Type/Font/Subtype/Type3/Encoding<</Type/Encoding/Differences[65/B/A]>>>>"
        font = read_object(BytesIO(source), SimpleNamespace(strict=True))
        codes = bytes.fromhex(instructions(REQUIRED_CASES["type3-differences"][1])[2][1][0]["bytes"])
        encoding = _cmap._parse_encoding(font)
        self.assertEqual("".join(encoding[code] for code in codes), "BA")

    def test_type3_ec_typewriter(self):
        from pypdf._codecs import adobe_glyphs

        data = REQUIRED_CASES["type3-ec-typewriter"][1]
        self.assertEqual((len(data), data[11:15]), (21, b"<49>"))
        code, = bytes.fromhex(instructions(data)[2][1][0]["bytes"])
        source = (b"<</Type/Font/Subtype/Type3/FirstChar 73/LastChar 108"
                  b"/Encoding<</Differences[73/a73 74/.notdef 108/a108]>>>>")
        font = read_object(BytesIO(source), SimpleNamespace(strict=True))
        self.assertEqual(font["/Encoding"]["/Differences"], [code, "/a73", 74, "/.notdef", 108, "/a108"])
        self.assertEqual(_cmap._parse_encoding(font)[code], "I")
        # The Cork vector independently names these slots I and l.
        self.assertEqual((adobe_glyphs["/I"], adobe_glyphs["/l"]), ("I", "l"))

    def test_type3_ts1_bullet(self):
        from pypdf._codecs import adobe_glyphs

        data = REQUIRED_CASES["type3-ts1-bullet"][1]
        self.assertEqual((len(data), data[11:15]), (21, b"<88>"))
        code, = bytes.fromhex(instructions(data)[2][1][0]["bytes"])
        source = (b"<</Type/Font/Subtype/Type3/FontMatrix[.01204 0 0 .01204 0 0]"
                  b"/FirstChar 136/LastChar 136/Widths[41.52]/Encoding<</Differences[136/a136]>>>>")
        font = read_object(BytesIO(source), SimpleNamespace(strict=True))
        self.assertEqual(font["/Encoding"]["/Differences"], [code, "/a136"])
        # The label alone has no TS1 semantics. ts1enc.def declares textbullet.
        self.assertEqual(_cmap._parse_encoding(font)[code], chr(0x88))
        self.assertEqual(adobe_glyphs["/bullet"], "•")

    def test_type3_pstricks_bullet(self):
        from pypdf._codecs import adobe_glyphs

        data = REQUIRED_CASES["type3-pstricks-bullet"][1]
        self.assertEqual((len(data), data[11:14]), (20, b"(b)"))
        code, = bytes.fromhex(instructions(data)[2][1][0]["bytes"])
        source = (b"<</Type/Font/Subtype/Type3/FontMatrix[.001 0 0 .001 0 0]"
                  b"/FirstChar 98/LastChar 98/Widths[0]/Encoding<</Differences[98/Bullet]>>>>")
        font = read_object(BytesIO(source), SimpleNamespace(strict=True))
        self.assertEqual(font["/Encoding"]["/Differences"], [code, "/Bullet"])
        self.assertEqual(_cmap._parse_encoding(font)[code], "/Bullet")
        # PSTricks pstricks-dots.tex declares Bullet and bullet for the same slot.
        self.assertNotIn("/Bullet", adobe_glyphs)
        self.assertEqual(adobe_glyphs["/bullet"], "\u2022")

    def test_type1_differences(self):
        for changes, codes, expected in [
            (b"65/asteriskmath/angbracketleft/epsilon/angbracketright/angleleft/angleright",
             b"ABCDEF", "∗⟨ε⟩〈〉"),
            (b"65/Aogonek/afii10017/ahiragana/Delta/angbracketleft", b"ABCDE", "ĄАあ∆⟨"),
            (b"65/B/A", b"AB", "BA"),
            (b"2/fi/fl", bytes([2, 3]), "ﬁﬂ"),
            (b"128/Adieresis/Aring 39/quotesingle 96/grave", bytes([39, 96, 128, 129]), "'`ÄÅ"),
        ]:
            source = b"<</Type/Font/Subtype/Type1/BaseFont/Times-Roman/Encoding<</Differences[" + changes + b"]>>>>"
            font = read_object(BytesIO(source), SimpleNamespace(strict=True))
            encoding = _cmap._parse_encoding(font)
            self.assertEqual("".join(encoding[code] for code in codes), expected)

    def test_embedded_program_gap_sources(self):
        from fontTools.agl import toUnicode
        from fontTools.cffLib import CFFFontSet

        ops = instructions(REQUIRED_CASES["embedded-program-gap"][1])
        codes = bytes.fromhex(ops[2][1][0]["bytes"])
        self.assertEqual(codes, b"ABBC")
        primary = DecodedStreamObject()
        primary.set_data(b"begincmap\n1 begincodespacerange\n<41> <42>\nendcodespacerange\n"
                         b"1 beginbfchar\n<41> <00660069>\nendbfchar\nendcmap")
        mapping, _ = _cmap._parse_to_unicode(DictionaryObject({NameObject("/ToUnicode"): primary}))
        self.assertEqual(mapping, {"A": "fi"})
        # Decode the synthetic payload using independent readers. Program
        # Z conflicts with the hit and C is assigned but outside the range.
        fixture = (ROOT / "fixtures/synthetic/program_gaps.blood").read_bytes()
        encoded, = re.findall(rb'r#"(.*?)"#', fixture)
        data = base64.a85decode(encoded, adobe=True)
        self.assertEqual(len(data), 66)
        fonts = CFFFontSet()
        fonts.decompile(BytesIO(data), None)
        self.assertEqual([toUnicode(fonts[0].Encoding[i]) for i in codes], ["Z", "ε", "ε", "C"])
        clear = (b"/Encoding 256 array\n0 1 255 {1 index exch /.notdef put} for\n"
                 b"dup 65 /Z put\ndup 66 /epsilon put\nreadonly def\ncurrentdict end\ncurrentfile eexec\n")
        names, _ = _cmap._derive_character_map_from_type1_font_file(clear + b"xxxx", {}, [])
        self.assertEqual([names[chr(i)] for i in codes[:3]], ["Z", "ε", "ε"])

    def test_document_gap_sources(self):
        # Check the source codes and competing A assignment separately.
        fields = (b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding"
                  b"<</Differences[2/angbracketleft/angbracketright/visiblespace 65/X]>>>>")
        font = read_object(BytesIO(fields), SimpleNamespace(strict=True))
        self.assertEqual(list(font["/Encoding"]["/Differences"]),
                         [2, "/angbracketleft", "/angbracketright", "/visiblespace", 65, "/X"])
        stream = DecodedStreamObject()
        stream.set_data(b"begincmap\n1 begincodespacerange\n<41> <41>\nendcodespacerange\n"
                        b"1 beginbfchar\n<41> <005A>\nendbfchar\nendcmap")
        font[NameObject("/ToUnicode")] = stream
        self.assertEqual(_cmap._parse_to_unicode(font)[0], {"A": "Z"})
        self.assertEqual(_cmap._parse_encoding(font)[65], "X")

    def test_simple_map_gap_sources(self):
        # Check each source independently. The codespace gate and priority
        # belong to the page reader, not pypdf's encoding table.
        fields = (b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding"
                  b"<</BaseEncoding/WinAnsiEncoding/Differences[65/X/asteriskmath]>>>>")
        font = read_object(BytesIO(fields), SimpleNamespace(strict=True))
        stream = DecodedStreamObject()
        stream.set_data(b"begincmap\n1 begincodespacerange\n<41> <43>\nendcodespacerange\n"
                        b"1 beginbfchar\n<41> <00660069>\nendbfchar\nendcmap")
        font[NameObject("/ToUnicode")] = stream
        mapping, _ = _cmap._parse_to_unicode(font)
        self.assertEqual(mapping, {"A": "fi"})
        encoding = _cmap._parse_encoding(font)
        self.assertEqual([encoding[i] for i in range(65, 69)], ["X", "∗", "C", "D"])

    def test_assembly_dimensions(self):
        # Compare the parsed decimal operands as rationals, independently
        # of the parser's floating-point geometry and rounding allowance.
        arrow = instructions(REQUIRED_CASES["mapsto-scale"][1])
        size = arrow[1][1][1]
        first = Fraction(size * arrow[2][1][0], 100)
        second = Fraction(size * arrow[5][1][0], 100) * Fraction(str(arrow[6][1][0]))
        self.assertEqual(first, Fraction(33, 10))
        self.assertEqual(first, second)
        self.assertEqual(arrow[3][1], arrow[6][1][4:])
        stack = instructions(REQUIRED_CASES["stack-endpoint"][1])
        y = stack[2][1][1]
        following = y + Fraction(str(stack[4][1][1]))
        self.assertEqual((y - following) / stack[1][1][1], Fraction(61, 100))

    def test_content_streams(self):
        self.check_inventory(CASES)
        for case in CASES:
            with self.subTest(case=case["id"], clause=case["clause"]):
                data = case["stream"].encode("latin-1")
                if case["id"].startswith("tounicode") or case["id"] == "wide-simple-codespace":
                    # pypdf keys follow mapping source widths, even for a bad codespace.
                    simple = (case["id"] in {"tounicode-short-trailer", "wide-simple-codespace", "tounicode-unused-codespace"}
                              or case["id"].startswith("tounicode-padded-"))
                    encoding = "latin-1" if simple else "utf-16-be"
                    stream = DecodedStreamObject()
                    stream.set_data(data)
                    font = DictionaryObject({NameObject("/ToUnicode"): stream})
                    mapping, _ = _cmap._parse_to_unicode(font)
                    if case["id"] == "tounicode-bmp":
                        # pypdf preserves lone UTF-16 units via surrogatepass.
                        # Visceral exposes only scalar results. None means Unmapped.
                        self.assertEqual(pypdf.__version__, "6.21.4")
                        self.assertEqual(len(mapping), 65536)
                        self.assertTrue(all(mapping[chr(i)] == chr(i) for i in range(65536)))
                        probes = (0, 946, 55295, 55296, 57343, 57344, 65535)
                        actual = {f"{i:04x}": None if 55296 <= i <= 57343 else mapping[chr(i)] for i in probes}
                    else:
                        actual = {key.encode(encoding).hex(): value for key, value in mapping.items()}
                    self.assertEqual(actual, case["expect"])
                    continue
                actual = instructions(data)
                self.check_answer(case, actual)

    def test_filter_chain(self):
        case = next(c for c in CASES if c["id"] == "filter-chain")
        drawing = case["stream"].encode("ascii")
        encoded = case["encoded"].encode("ascii")
        self.assertEqual(encoded, b"GapQj0N#nk#R184M?/M~>")
        self.assertEqual(zlib.decompress(base64.a85decode(encoded[:-2])), drawing)
        for filters, data in [
            (b"[/ASCII85Decode /FlateDecode] /DecodeParms [null <</Predictor 1>>]", encoded),
            (b"[/FlateDecode /ASCII85Decode]", bytes.fromhex("789c33748df1297651374aacb303001319034c")),
        ]:
            source = b"<</Length %d /Filter " % len(data) + filters + b">>\nstream\n" + data + b"\nendstream"
            stream = read_object(BytesIO(source), SimpleNamespace(strict=True))
            self.assertEqual(stream.get_data(), drawing)

    def test_png_prediction(self):
        case = next(c for c in CASES if c["id"] == "png-up")
        encoded = case["encoded"].encode("ascii")
        self.assertEqual(encoded, rb"Gar8!<\RCl<FB9F?t/oW!!!M7!^$~>")
        self.assertEqual(zlib.decompress(base64.a85decode(encoded[:-2])),
                         bytes.fromhex("02 33 20 34 20 6d 20 02 02 00 02 00 ff 00"))
        for filters, data, expected in [
            (b"[/ASCII85Decode /FlateDecode] /DecodeParms [null <</Predictor 12 /Columns 6>>]",
             encoded, case["stream"].encode("ascii")),
            (b"/FlateDecode /DecodeParms <</Predictor 12 /Columns 5>>",
             bytes.fromhex("789c63626060f8ff9f8991418b91918981f13a0303001f5c030a"),
             bytes.fromhex("00 0000 ffff 01 002a 0000 01 0101 0000")),
            (b"/FlateDecode /DecodeParms <</Predictor 10 /Columns 3>>",
             bytes.fromhex("789c6360646266fcffff3f1313330b332b1b3b0b072717002b9a0344"),
             bytes.fromhex("010203 fffefd 010101 05090c 0d1620")),
        ]:
            source = b"<</Length %d /Filter " % len(data) + filters + b">>\nstream\n" + data + b"\nendstream"
            self.assertEqual(read_object(BytesIO(source), SimpleNamespace(strict=True)).get_data(), expected)

    def test_ascii85(self):
        example = next(c for c in CASES if c["id"] == "ascii85")
        encoded = example["encoded"].encode("ascii")
        self.assertEqual(encoded, b'E?I"Z1E^NW;#~>')
        self.assertEqual(ASCII85Decode.decode(encoded), example["stream"].encode("ascii"))
        self.assertEqual(ASCII85Decode.decode(b"z87cURD Z~>"), bytes(4) + b"Hello")
        compressed = base64.a85decode(b"Gar8O?srce^s9_(!!aJEM?")
        self.assertEqual(zlib.decompress(compressed), bytes.fromhex("00000000ff80070003"))

    def test_simple_runs(self):
        # Synthetic single-byte tables. pypdf decodes names and strings.
        tables = {"/F1": {65: "α", 33: "fi", 0: " "}, "/G": {33: "★"}}
        pieces = []
        for op, args in instructions(REQUIRED_CASES["simple-runs"][1]):
            if op == "Tf":
                table = tables[args[0]]
            elif op in ("TJ", "Tj"):
                for item in args[0] if op == "TJ" else args:
                    if isinstance(item, dict):
                        pieces.extend([table[b] for b in bytes.fromhex(item["bytes"])] or [""])
                    else:
                        pieces.append(item)
        self.assertEqual(pieces, ["α", "fi", -2.5, "", " ", "★"])

    def test_winansi_price(self):
        ops = instructions(REQUIRED_CASES["winansi-price"][1])
        codes = bytes.fromhex(ops[2][1][0]["bytes"])
        # Here only 7F differs from CP1252. Preserve D.2 note 6's nonbreaking space.
        self.assertEqual(codes.decode("cp1252").replace("\x7f", "•"), "“Café” • 5\u00a0€")

    def test_inherited_font_map(self):
        pdf = (PDFS / "mapped.pdf").read_bytes()
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertNotIn("/Resources", reader.get_object(3))
        page = reader.pages[0]
        fonts = page["/Resources"]["/Font"]
        self.assertEqual(fonts.indirect_reference.idnum, 6)
        self.assertEqual(fonts.raw_get("/F1"), fonts.raw_get("/Alias"))
        self.assertNotIn("/ToUnicode", fonts["/Bare"])
        stream = fonts["/F1"]["/ToUnicode"]
        self.assertEqual((stream.indirect_reference.idnum, stream["/Filter"]), (7, "/FlateDecode"))
        data = stream.get_data()
        self.assertEqual(data, zlib.decompress(pdf[555:778]))
        self.assertEqual(len(data), 331)
        self.assertIn(b"<21> <00660069>", data)
        self.assertEqual(page.extract_text(), "fi")

    def test_counted_tounicode_separator(self):
        original = (PDFS / "mapped.pdf").read_bytes()
        self.assertEqual(original[520:523], b"223")
        self.assertEqual(original[778:788], b"\nendstream")
        for ending in (b"\r", b"\n"):
            pdf = original[:520] + b"224" + original[523:778] + ending + original[779:]
            page = PdfReader(BytesIO(pdf), strict=True).pages[0]
            stream = page["/Resources"]["/Font"]["/F1"]["/ToUnicode"]
            self.assertEqual(stream._data, pdf[555:779])
            member = zlib.decompressobj()
            data = member.decompress(stream._data)
            self.assertTrue(member.eof)
            self.assertEqual(member.unused_data, ending)
            self.assertEqual(len(data), 331)
            self.assertEqual(stream.get_data(), data)
            self.assertEqual(page.extract_text(), "fi")

    def test_same_content_different_resources(self):
        pdf = ((PDFS / "mapped.pdf").read_bytes()
               + (ROOT / "tests/specification/font_pages.txt").read_bytes()
               + b"xref\n2 1\n0000001019 00000 n \n8 3\n0000001134 00000 n \n0000001214 00000 n \n0000001324 00000 n \n"
                 b"trailer\n<< /Size 11 /Root 1 0 R /Prev 796 >>\nstartxref\n1479\n%%EOF\n")
        self.assertEqual(sha256(pdf).hexdigest(),
                         "2394030dc694bec678962db10e6d678b088aa2547a7fc146ce47639f934eb285")
        pages = PdfReader(BytesIO(pdf), strict=True).pages
        self.assertEqual([page.raw_get("/Contents").idnum for page in pages], [5, 5])
        self.assertEqual([page.extract_text() for page in pages], ["fi", "λ"])

    def test_identity_h_runs(self):
        # §9.7.5.2. Unpack each pypdf string separately as big-endian CIDs.
        pieces = []
        for op, args in instructions(REQUIRED_CASES["identity-h-runs"][1]):
            if op in ("Tj", "TJ", "'", '"'):
                for item in args[0] if op == "TJ" else args[-1:]:
                    if isinstance(item, dict):
                        pairs = struct.iter_unpack(">H", bytes.fromhex(item["bytes"]))
                        pieces.extend([cid for cid, in pairs] or [""])
                    else:
                        pieces.append(item)
        self.assertEqual(pieces, [1, 115, 104, -25, "", 32, 0x8140])

    def test_mask_endpoints(self):
        source = REQUIRED_CASES["inline-mask"][1]
        reference = instructions(source)
        for spelling, expected in [(b"+0 +1", [0, 1]), (b"00 001", [0, 1]), (b"1.0 0.0", [1, 0])]:
            ops = instructions(source.replace(b" ID ", b"/D[" + spelling + b"] ID "))
            self.assertEqual(ops[4][1]["settings"].pop("/D"), expected)
            self.assertEqual(ops, reference)

    def test_named_properties(self):
        # §14.6.2 resolves the decoded operand in the effective property map.
        props = read_object(BytesIO(b"<</L<</Type/OCG/Name(Layer)>>/P1<</Actual#54ext<FEFF00660069>>>>>"), None)
        ops = instructions(REQUIRED_CASES["named-properties"][1])
        layer, span = [props[args[1]] for op, args in ops if op == "BDC"]
        self.assertNotIn("/ActualText", layer)
        self.assertEqual(span["/ActualText"].original_bytes.hex(), "feff00660069")
        self.assertEqual([args[0]["bytes"] for op, args in ops if op == "Tj"], ["41", "42"])
        self.assertEqual("A" + span["/ActualText"], "Afi")

    def test_graphics_state_font(self):
        # Table 58 only replaces parameters present in the selected state.
        for state, expected in [(b"<</Type/ExtGState/ca .5>>", [("/F", b"A")]),
                                (b"<</Font[4 0 R 8]>>", [(None, b"A")])]:
            resources = read_object(BytesIO(b"<</ExtGState<</a0" + state + b">>>>"), SimpleNamespace(strict=True))
            shows = []
            for op, args in instructions(REQUIRED_CASES["opacity-after-font"][1]):
                if op == "Tf":
                    font = args[0]
                elif op == "gs" and "/Font" in resources["/ExtGState"][args[0]]:
                    font = None
                elif op == "Tj":
                    shows.append((font, bytes.fromhex(args[0]["bytes"])))
            self.assertEqual(shows, expected)

    def test_type3_marked(self):
        # The two page programs differ only in F's resolved subtype. Both
        # fonts have identity Unicode destinations for the shown codes.
        for type3, expected in [(True, (b"BADC", b"X")), (False, (b"ABDC", b"ABX"))]:
            mode = 0
            shows = []
            for op, args in instructions(REQUIRED_CASES["type3-marked"][1]):
                if op == "Tf":
                    font = args[0]
                elif op == "Tr":
                    mode = args[0]
                elif op == "Tj":
                    clip = mode == 7 and not (font == "/F" and type3)
                    shows.append((clip, bytes.fromhex(args[0]["bytes"])))
            self.assertEqual(shows, [(not type3, b"AB"), (False, b"CD")])
            reverse = b"".join(data if clip else data[::-1] for clip, data in shows)
            actual = b"".join(data for clip, data in shows if clip) + b"X"
            self.assertEqual((reverse, actual), expected)

    def test_empty_text_show(self):
        # §9.3.6 applies to shown glyphs. Count decoded bytes for a simple font.
        mode = 0
        shows = []
        for op, args in instructions(REQUIRED_CASES["empty-text-show"][1]):
            if op == "Tr":
                mode = args[0]
            elif op in ("TJ", "Tj"):
                items = args[0] if op == "TJ" else args
                data = b"".join(bytes.fromhex(i["bytes"]) for i in items if isinstance(i, dict))
                shows.append((mode, data))
        self.assertEqual(shows, [(0, b"AB"), (7, b""), (0, b"CD")])
        self.assertFalse(any(mode == 7 and data for mode, data in shows))

    def test_marked_clipping(self):
        # §14.6.3. Check authored glyphs and modes independently of Blood.
        shows = []
        mode = 0
        for op, args in instructions(REQUIRED_CASES["marked-clipping"][1]):
            if op == "Tr":
                mode = args[0]
            elif op == "Tj":
                shows.append((mode, bytes.fromhex(args[0]["bytes"])))
        self.assertEqual(shows, [(7, b"AB"), (0, b"CD")])
        self.assertEqual(shows[0][1] + shows[1][1][::-1], b"ABDC")

    def test_reversed_chars(self):
        # pypdf supplies raw operands. Apply §14.8.2.3.3 to each Identity-H
        # string independently, before expanding any code to Unicode.
        mapping = {0x21: "A", 0x22: "fi", 0x23: "B"}
        reverse = False
        pieces = []
        for op, args in instructions(REQUIRED_CASES["reversed-chars"][1]):
            if op == "BMC":
                reverse = args == ["/ReversedChars"]
            elif op == "EMC":
                reverse = False
            elif op in ("Tj", "TJ"):
                for item in args[0] if op == "TJ" else args:
                    if isinstance(item, dict):
                        codes = [cid for cid, in struct.iter_unpack(">H", bytes.fromhex(item["bytes"]))]
                        pieces.extend([mapping[c] for c in (reversed(codes) if reverse else codes)] or [""])
                    else:
                        pieces.append(item)
        self.assertEqual(pieces, ["fi", "A", "A", "B", -8, "", "B", "fi", "A", "fi"])

    def test_font_switch(self):
        # Hand-supplied code boundaries and UTF-16BE destinations (§9.10.3).
        # pypdf supplies the string bytes and operator order only.
        ops = instructions(REQUIRED_CASES["font-switch"][1])
        fonts = {"/East": {"8140": "5c71", "21": "00660069", "7e": "0020"}, "/West": {"21": "d83ddeb2"}}
        segments = iter((("8140",), ("21", "7e"), ("21",)))
        text = []
        for op, args in ops:
            if op == "Tf":
                table = fonts[args[0]]
            elif op in ("Tj", "TJ"):
                for item in args if op == "Tj" else args[0]:
                    if isinstance(item, dict):
                        codes = next(segments)
                        self.assertEqual("".join(codes), item["bytes"])
                        text.extend(bytes.fromhex(table[c]).decode("utf-16-be") for c in codes)
        self.assertEqual("".join(text), "山fi 🚲")

    def test_rejects_missing_or_duplicate_cases(self):
        for index, case in enumerate(CASES):
            with self.subTest(missing=case["id"]), self.assertRaisesRegex(AssertionError, case["id"]):
                self.check_inventory(CASES[:index] + CASES[index + 1:])
            with self.subTest(duplicate=case["id"]), self.assertRaisesRegex(AssertionError, case["id"]):
                self.check_inventory(CASES + [case])

    def test_rejects_changed_clause_or_input(self):
        for index, case in enumerate(CASES):
            for change in ({"clause": "0"}, {"stream": "", "expect": []}):
                changed = CASES.copy()
                changed[index] = case | change
                with self.subTest(case=case["id"], change=change):
                    with self.assertRaisesRegex(AssertionError, case["id"]):
                        self.check_inventory(changed)

    def test_rejects_wrong_expected_bytes(self):
        wrong = {"id": "operator-in-string", "expect": [["Tj", [{"bytes": "4555"}]]]}
        with self.assertRaisesRegex(AssertionError, "4555"):
            self.check_answer(wrong, instructions(b"(ET) Tj"))

    def test_rejects_changed_nul_font_disagreement(self):
        case = {"id": "pipeline-nul-font", "expect": NUL_FONT_ISO}
        with self.assertRaisesRegex(AssertionError, "ISO 32000-1"):
            self.check_answer(case | {"expect": NUL_FONT_PYPDF}, NUL_FONT_PYPDF)
        with self.assertRaisesRegex(AssertionError, "pypdf"):
            self.check_answer(case, NUL_FONT_ISO)
        with patch.object(pypdf, "__version__", "6.21.5"), self.assertRaisesRegex(AssertionError, "review"):
            self.check_answer(case, NUL_FONT_PYPDF)

    def test_rejects_changed_crlf_disagreement(self):
        case = {"id": "unescaped-crlf", "expect": CRLF_ISO}
        with self.assertRaisesRegex(AssertionError, "ISO 32000-1"):
            self.check_answer(case | {"expect": CRLF_PYPDF}, CRLF_PYPDF)
        for result in (CRLF_ISO, [["Tj", [{"bytes": "580d59"}]]]):
            with self.subTest(result=result), self.assertRaisesRegex(AssertionError, "pypdf"):
                self.check_answer(case, result)
        with patch.object(pypdf, "__version__", "6.21.5"), self.assertRaisesRegex(AssertionError, "review"):
            self.check_answer(case, CRLF_PYPDF)

    def test_rejects_same_disagreement_in_another_case(self):
        case = {"id": "octal-and-continued-line", "expect": CRLF_ISO}
        with self.assertRaisesRegex(AssertionError, case["id"]):
            self.check_answer(case, CRLF_PYPDF)

    def check_pdf(self, name, pdf):
        # pypdf removes /Length when reading a stream and can decode a stream
        # whose length wrongly includes the final LF (§7.3.8.2).
        dictionary, encoded, digest = REQUIRED_PDFS[name]
        number = {"xobjects.pdf": 6, "hello-linearized.pdf": 7, "hello-linearized-stream.pdf": 7}.get(name, 5)
        header = b"%d 0 obj\n" % number + dictionary + b"\nstream\n"
        offset = {"hello-linearized-stream.pdf": 804, "hello-linearized.pdf": 894, "xobjects.pdf": 366, "mapped.pdf": 323, "hello-packed.pdf": 112, "hello-compact.pdf": 112}.get(name, 347)
        start = offset + len(header)
        self.assertEqual(pdf[offset:start], header, f"{name} /Length and /Filter")
        self.assertEqual(pdf[start:start + len(encoded)], encoded, f"{name} encoded bytes")
        separator = b"" if name in ("hello-linearized.pdf", "hello-linearized-stream.pdf") else b"\n"
        self.assertTrue(pdf.startswith(separator + b"endstream\nendobj\n", start + len(encoded)), name)
        self.assertEqual(sha256(pdf).hexdigest(), digest, f"{name} file identity")

    def check_pdf_inventory(self, cases, filenames):
        links = [(case["id"], name) for case in cases for name in case.get("pdfs", [])]
        self.assertCountEqual(links, [
            ("mapped", "mapped.pdf"), ("hello", "hello.pdf"), ("hello", "hello-flate.pdf"),
            ("hello", "hello-xref.pdf"), ("hello", "hello-objects.pdf"), ("hello", "hello-packed.pdf"), ("hello", "hello-compact.pdf"),
            ("hello", "hello-reuse.pdf"), ("hello", "hello-linearized.pdf"),
            ("hello", "hello-linearized-stream.pdf"), ("hello", "hello-hybrid.pdf"),
            ("named-xobject", "xobjects.pdf"),
        ])
        self.assertCountEqual(filenames, REQUIRED_PDFS.keys())

    def test_hybrid_index(self):
        pdf = (PDFS / "hello-hybrid.pdf").read_bytes()
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertEqual(reader._startxref, 883)
        self.assertEqual(reader.trailer["/Prev"], 643)
        self.assertEqual(reader.trailer["/XRefStm"], 518)
        self.assertEqual(reader.xref[0], {1: 15, 2: 64, 3: 121, 4: 250, 5: 347, 6: 441, 8: 518})
        self.assertEqual(reader.xref_objStm, {7: (6, 0)})
        self.assertEqual(reader.get_object(7), 42)
        self.assertEqual(reader.pages[0].get_contents().get_data(), HELLO)

    def test_hybrid_null_info(self):
        original = (PDFS / "hello-hybrid.pdf").read_bytes()
        data = original.replace(b"/Length 40>>", b"/Length 40/Info null>>")
        data = data.replace(b"643", b"653").replace(b"883", b"893")
        self.assertEqual(len(data), 974)
        self.assertEqual(data[953:], b"\nstartxref\n893\n%%EOF\n")
        reader = PdfReader(BytesIO(data), strict=True)
        self.assertEqual(reader._startxref, 893)
        self.assertEqual(reader.trailer["/Prev"], 653)
        self.assertEqual(reader.trailer["/XRefStm"], 518)
        self.assertEqual(reader.get_object(7), 42)
        self.assertEqual(reader.pages[0].get_contents().get_data(), HELLO)

    def test_linearized_streams(self):
        pdf = (PDFS / "hello-linearized-stream.pdf").read_bytes()
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertEqual(reader._startxref, 216)
        self.assertEqual(reader.xref, {0: {1: 1112, 2: 15, 3: 216, 4: 506, 5: 555, 6: 675, 7: 804, 8: 897}})
        self.assertEqual(reader.xref_objStm, {9: (8, 0), 10: (8, 1)})
        self.assertEqual(reader.get_object(2)["/T"], 1111)
        self.assertEqual(reader.get_object(3)["/Prev"], 1112)
        self.assertEqual(reader.get_object(1).get_data(), bytes.fromhex("00000000 01045800"))
        self.assertEqual(reader.root_object.indirect_reference.idnum, 4)
        self.assertEqual(reader.pages[0].indirect_reference.idnum, 6)
        self.assertEqual(reader.pages[0].get_contents().get_data(), HELLO)

    def test_linearized_row_start(self):
        raw = (PDFS / "hello-linearized.pdf").read_bytes()
        self.assertEqual(raw[1046:1055], b"xref\n0 2\n")
        self.assertEqual(raw[1055:1075], b"0000000000 65535 f \n")
        alternate = raw.replace(b"/T 1054", b"/T 1055")
        reader = PdfReader(BytesIO(alternate), strict=True)
        self.assertEqual(reader.get_object(2)["/T"], 1055)
        self.assertEqual(reader._startxref, 216)
        self.assertEqual(reader.xref[0], {1: 987, 2: 15, 3: 500, 4: 549, 5: 669, 6: 797, 7: 894})
        self.assertEqual(reader.pages[0].get_contents().get_data(), HELLO)

    def test_linearized_tables(self):
        reader = PdfReader(PDFS / "hello-linearized.pdf", strict=True)
        self.assertEqual(reader._startxref, 216)
        self.assertEqual(reader.xref[0], {1: 987, 2: 15, 3: 500, 4: 549, 5: 669, 6: 797, 7: 894})
        self.assertEqual(reader.root_object.indirect_reference.idnum, 3)
        self.assertEqual(reader.pages[0].indirect_reference.idnum, 5)

    def test_reused_length_and_live_object_stream_updates(self):
        pdf = (PDFS / "hello-reuse.pdf").read_bytes()
        old = PdfReader(BytesIO(pdf[:633]), strict=True)
        self.assertEqual((old._startxref, old.get_object(7), old.get_object(8)), (477, 42, 43))
        self.assertEqual(pdf[545:550], bytes.fromhex("000009ffff"))
        self.assertEqual(pdf[590:595], bytes(5))
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertEqual(reader._startxref, 759)
        self.assertEqual(reader.xref_objStm, {8: (7, 0)})
        self.assertEqual(reader.get_object(9), 33)
        self.assertEqual(reader.get_object(7).get_data(), pdf[690:723])
        self.assertEqual(reader.root_object.indirect_reference.idnum, 8)
        # pypdf selects current rows without checking §7.5.7 free-list history.
        for number, offset in [(7, 441), (8, 459)]:
            changed = bytearray(pdf)
            changed[offset:offset + 18] = b"% unused number  \n"
            changed[547] = number
            at = 545 + 5 * number
            changed[at:at + 5] = bytes.fromhex("0000090000")
            self.assertEqual(PdfReader(BytesIO(changed), strict=True).pages[0].get_contents().get_data(), HELLO)

    def test_packed_catalog_and_page(self):
        pdf = (PDFS / "hello-packed.pdf").read_bytes()
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertEqual(reader._startxref, 437)
        self.assertEqual(reader.xref, {0: {4: 15, 5: 112, 6: 206, 7: 437}})
        self.assertEqual(reader.xref_objStm, {1: (6, 1), 2: (6, 2), 3: (6, 0)})
        self.assertEqual(pdf[509:514], bytes.fromhex("0200060001"))
        self.assertEqual(reader.get_object(6).get_data()[112:141], b"<</Type/Catalog/Pages 2 0 R>>")
        self.assertEqual(reader.root_object.indirect_reference.idnum, 1)
        self.assertEqual(reader.root_object.raw_get("/Pages").idnum, 2)
        self.assertEqual([page.indirect_reference.idnum for page in reader.pages], [3])
        self.assertEqual(reader.pages[0].get_contents().get_data(), HELLO)
        coloured = pdf[:144] + REQUIRED_CASES["packed-winansi"][1] + pdf[188:]
        self.assertEqual(PdfReader(BytesIO(coloured), strict=True).pages[0].extract_text(), "A€")

    def test_compact_object_zero(self):
        pdf = (PDFS / "hello-compact.pdf").read_bytes()
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertEqual(reader._startxref, 437)
        self.assertEqual(reader.xref, {0: {4: 15, 5: 112, 6: 206, 7: 437}})
        self.assertEqual(reader.xref_objStm, {1: (6, 1), 2: (6, 2), 3: (6, 0)})
        xref = reader.get_object(7)
        self.assertEqual(xref["/W"], [1, 4, 1])
        self.assertEqual(xref.get_data(), pdf[504:552])
        self.assertEqual(xref.get_data()[:6], bytes.fromhex("0000000000ff"))
        self.assertEqual(reader.pages[0].extract_text(), "Hello, Blood!")

    def test_linked_compact_head(self):
        original = (PDFS / "hello-compact.pdf").read_bytes()
        rows = (bytes.fromhex("0000000009ff") + original[510:552]
                + bytes.fromhex("000000000001 000000000800"))
        pdf = (original[:437] + b"7 0 obj\n<</Type/XRef/Size 10/Root 1 0 R/W[1 4 1]/Length 60>>\nstream\n"
               + rows + original[552:])
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertEqual(reader._startxref, 437)
        self.assertEqual(reader.get_object(7).get_data(), pdf[505:565])
        entries = list(struct.iter_unpack(">BIB", reader.get_object(7).get_data()))
        self.assertEqual([entries[i] for i in (0, 9, 8)], [(0, 9, 255), (0, 8, 0), (0, 0, 1)])
        self.assertEqual(reader.pages[0].indirect_reference.idnum, 3)
        self.assertEqual(reader.pages[0].extract_text(), "Hello, Blood!")

    def test_linked_generation_zero(self):
        original = (PDFS / "hello-compact.pdf").read_bytes()
        rows = bytes.fromhex("000000000900") + original[510:552] + bytes(12)
        pdf = (original[:437] + b"7 0 obj\n<</Type/XRef/Size 10/Root 1 0 R/W[1 4 1]/Length 60>>\nstream\n"
               + rows + original[552:])
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertEqual(reader._startxref, 437)
        self.assertEqual(reader.get_object(7).get_data(), pdf[505:565])
        entries = list(struct.iter_unpack(">BIB", reader.get_object(7).get_data()))
        self.assertEqual([entries[i] for i in (0, 9, 8)], [(0, 9, 0), (0, 0, 0), (0, 0, 0)])
        self.assertEqual(reader.xref_objStm[3], (6, 0))
        self.assertEqual(reader.pages[0].get_contents().get_data(), HELLO)
        self.assertEqual(reader.pages[0].extract_text(), "Hello, Blood!")

    def test_complete_xref_stream(self):
        pdf = (PDFS / "hello-xref.pdf").read_bytes()
        header = (b"6 0 obj\n<< /Type /XRef /Size 7 /Root 1 0 R /W [1 2 2] "
                  b"/Length 35 /Filter /FlateDecode >>")
        self.assertEqual(pdf[441:529], header)
        self.assertEqual(pdf[529:537], b"\nstream\n")
        self.assertEqual(pdf[537:572], bytes.fromhex(
            "789c636060f8ff9f91819f818191c101445482885f4082311a44ec6460000060f504dd"))
        self.assertEqual(pdf[572:], b"\nendstream\nendobj\nstartxref\n441\n%%EOF\n")
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertEqual(reader._startxref, 441)
        self.assertEqual(reader.xref, {0: {1: 15, 2: 64, 3: 121, 4: 250, 5: 347, 6: 441}})
        self.assertEqual(reader.get_object(6).get_data(), bytes.fromhex(
            "000000ffff 01000f0000 0100400000 0100790000 0100fa0000 01015b0000 0101b90000"))
        self.assertEqual(reader.root_object.indirect_reference.idnum, 1)
        self.assertEqual([p.indirect_reference.idnum for p in reader.pages], [3])
        self.assertEqual(reader.pages[0].get_contents().get_data(), HELLO)

    def test_xref_stream_before_catalog(self):
        # ISO 32000-1 §7.5.8.1 allows ordinary objects after endobj.
        hello = (PDFS / "hello.pdf").read_bytes()
        pdf = (hello[:15] + b"6 0 obj\n<< /Type /XRef /Size 7 /Root 1 0 R /W [1 2 2] /Length 35 >>\nstream\n"
               + bytes.fromhex("000000ffff 01008f0000 0100c00000 0100f90000 01017a0000 0101db0000 01000f0000")
               + b"\nendstream\nendobj\n" + hello[15:441] + b"startxref\n15\n%%EOF\n")
        self.assertEqual(len(pdf), 588)
        self.assertEqual(pdf[80:82], b">>")
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertEqual(reader._startxref, 15)
        self.assertEqual(reader.xref, {0: {1: 143, 2: 192, 3: 249, 4: 378, 5: 475, 6: 15}})
        self.assertEqual(reader.root_object.indirect_reference.idnum, 1)
        self.assertEqual(reader.pages[0].get_contents().get_data(), HELLO)

    def test_classic_sections(self):
        # §7.5.4–5. Offsets count original bytes, even in the compressed file.
        for name, offset, dictionary in [("hello.pdf", 441, 578), ("hello-flate.pdf", 470, 607)]:
            pdf = (PDFS / name).read_bytes()
            reader = PdfReader(BytesIO(pdf), strict=True)
            self.assertEqual(reader._startxref, offset)
            self.assertEqual(reader.xref[0], {1: 15, 2: 64, 3: 121, 4: 250, 5: 347})
            self.assertTrue(reader.xref_free_entry[65535][0])
            self.assertEqual(pdf.index(b"<<", offset), dictionary)
            self.assertEqual(reader.trailer["/Size"], 6)

    def test_classic_trailer_separators(self):
        # Section-only example. No catalog or page lookup is needed.
        for gap in (b"", b"\n", b"\r\n", b"\r", b"\x00\t\x0c ", b"% hidden trailer<<>>\n"):
            pdf = (b"%PDF-1.7\nxref\n0 1\n0000000000 65535 f \n" + gap +
                   b"trailer\n<< /Size 1 >>\nstartxref\n9\n%%EOF\n")
            reader = PdfReader(BytesIO(pdf), strict=True)
            self.assertEqual(reader._startxref, 9)
            self.assertEqual(reader.xref_free_entry, {65535: {0: True}})
            self.assertEqual(reader.trailer["/Size"], 1)
            self.assertEqual(pdf.rindex(b"<<"), 46 + len(gap))
            self.assertEqual(pdf.index(b"startxref"), 60 + len(gap))

    def test_reordered_increment(self):
        # §7.5.6. The new catalog supersedes object 1. pypdf follows /Prev
        # automatically, so its map also includes the four untouched objects.
        suffix = (
            b"6 0 obj\n(payload\nxref\ntrailer\nstartxref\n1\n%%EOF\n)\nendobj\n"
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"xref\n6 1\n0000000624 00000 n \n1 1\n0000000681 00000 n \n"
            b"trailer\n<< /Size 7 /Root 1 0 R /Prev 441 >>\nstartxref\n730\n%%EOF\n"
        )
        pdf = (PDFS / "hello.pdf").read_bytes() + suffix
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertEqual(reader._startxref, 730)
        self.assertEqual(pdf.index(b"<<", 730), 791)
        self.assertEqual(reader.trailer["/Prev"], 441)
        self.assertEqual(reader.xref[0], {6: 624, 1: 681, 2: 64, 3: 121, 4: 250, 5: 347})

    def test_document_initial_generation(self):
        # §7.5.4. pypdf checks header identity but also accepts generation
        # 42 for a new number with no previous free entry. See document.md.
        for g, offset in [(0, 673), (42, 674)]:
            pdf = (PDFS / "hello.pdf").read_bytes()
            pdf += b"6 %d obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n" % g
            self.assertEqual(len(pdf), offset)
            pdf += (b"xref\n6 1\n0000000624 %05d n \ntrailer\n<< /Size 7 /Root 6 %d R /Prev 441 >>\n"
                    b"startxref\n%d\n%%%%EOF\n" % (g, g, offset))
            reader = PdfReader(BytesIO(pdf), strict=True)
            self.assertEqual(reader.trailer.raw_get("/Root").generation, g)
            self.assertEqual(reader.xref[g][6], 624)
            self.assertEqual(reader.trailer["/Root"]["/Type"], "/Catalog")

    def test_document_free_then_reuse(self):
        # A free row for a previously absent number has no previous
        # generation. pypdf still follows the final address for both files.
        for g in (0, 42):
            pdf = (PDFS / "hello.pdf").read_bytes()
            pdf += (b"xref\n0 1\n0000000006 65535 f \n6 1\n0000000000 %05d f \ntrailer\n"
                    b"<< /Size 7 /Root 1 0 R /Prev 441 >>\nstartxref\n624\n%%%%EOF\n" % g)
            self.assertEqual(len(pdf), 741)
            pdf += b"6 %d obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n" % g
            pdf += (b"xref\n0 1\n0000000000 65535 f \n6 1\n0000000741 %05d n \ntrailer\n"
                    b"<< /Size 7 /Root 6 %d R /Prev 624 >>\nstartxref\n%d\n%%%%EOF\n" % (g, g, len(pdf)))
            reader = PdfReader(BytesIO(pdf), strict=True)
            self.assertEqual(reader.trailer.raw_get("/Root").generation, g)
            self.assertEqual(reader.xref[g][6], 741)
            self.assertEqual(reader.trailer["/Root"]["/Type"], "/Catalog")

    def test_document_deletion(self):
        # §§7.5.5–6. Add a number, then delete it and replace the catalog.
        pdf = (PDFS / "hello.pdf").read_bytes() + (
            b"6 0 obj\n42\nendobj\nxref\n6 1\n0000000624 00000 n \n"
            b"trailer\n<< /Size 7 /Root 1 0 R /Prev 441 >>\nstartxref\n642\n%%EOF\n"
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"xref\n0 2\n0000000006 65535 f \n0000000735 00000 n \n6 1\n0000000000 00001 f \n"
            b"trailer\n<< /Size 7 /Root 1 0 R /Prev 642 >>\nstartxref\n784\n%%EOF\n"
        )
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertEqual((len(pdf), reader._startxref, pdf.index(b">>", 784) + 2), (921, 784, 900))
        root = reader.trailer.raw_get("/Root")
        self.assertEqual((reader.trailer["/Size"], root.idnum, root.generation), (7, 1, 0))
        self.assertEqual((reader.xref[0][1], reader.xref[0][2]), (735, 64))
        self.assertTrue(reader.xref_free_entry[1][6])
        # pypdf keeps historical generations. Visceral exposes only current rows.
        self.assertEqual(reader.xref[0][6], 624)

    def test_invocation_order(self):
        # §§8.8–10. Read raw strings with pypdf, including the compressed
        # inner stream. No font or layout heuristics enter this comparison.
        form = read_object(BytesIO(
            b"<</Subtype/Form/BBox[0 0 1 1]/Filter/FlateDecode/Length 18>>stream\n"
            + bytes.fromhex("789c730ad170d60cc952700d01000e2702a2") + b"\nendstream"
        ), PdfReader(PDFS / "xobjects.pdf", strict=True))
        self.assertEqual(form.get_data(), b"BT(C)Tj ET")
        child = b"/F 8 Tf BT(B)Tj ET /Y Do"

        def codes(data, names):
            for op, args in instructions(data):
                if op == "Tj":
                    yield bytes.fromhex(args[0]["bytes"])
                if op == "Do":
                    target = names[args[0]]
                    if target is not None:
                        yield from codes(*target)

        names = {"/I": None, "/X": (child, {"/Y": (form.get_data(), {})})}
        self.assertEqual(b"".join(codes(REQUIRED_CASES["invoke-form"][1], names)), b"ABCBCD")

    def test_xobject_empty_filters_and_device_spaces(self):
        reader = PdfReader(PDFS / "xobjects.pdf", strict=True)
        for family in (b"DeviceGray", b"DeviceRGB", b"DeviceCMYK"):
            for space in (b"/" + family, b"[/" + family + b"]"):
                image = b"/Subtype/Image/Width 1/Height 1/BitsPerComponent 8/ColorSpace" + space
                raw = b"<<" + image + b"/Filter[]/Length 1>>stream\nx\nendstream"
                obj = read_object(BytesIO(raw), reader)
                value = obj["/ColorSpace"]
                self.assertEqual(value[0] if isinstance(value, list) else value, "/" + family.decode())
                self.assertEqual(obj.get_data(), b"x")
        form = b"<</Subtype/Form/BBox[0 0 1 1]/Filter[]/Length 3>>stream\nq Q\nendstream"
        self.assertEqual(read_object(BytesIO(form), reader).get_data(), b"q Q")

    def check_xobjects(self, pdf):
        reader = PdfReader(BytesIO(pdf), strict=True)
        self.assertEqual(len(reader.pages), 3)
        for page, expected in zip(reader.pages, [8, 9, 8], strict=True):
            self.assertEqual(page.get_contents().operations, [(["/Tile"], b"Do")])
            mapping = page["/Resources"]["/XObject"]
            ref = mapping.raw_get("/Tile")
            self.assertEqual((ref.idnum, ref.generation), (expected, 0))
            obj = ref.get_object()
            if expected == 8:
                self.assertEqual((obj["/Subtype"], obj["/Width"], obj["/Height"],
                                  obj["/ColorSpace"], obj["/BitsPerComponent"]),
                                 ("/Image", 2, 1, "/DeviceGray", 8))
                self.assertEqual(obj.get_data(), b"AB")
                self.assertEqual(pdf[570:572], obj.get_data())
            else:
                self.assertEqual((obj["/Subtype"], obj["/BBox"], obj["/Resources"]),
                                 ("/Form", [-1, 0, 12, 20], {}))
                self.assertEqual(obj.get_data(), b"q Q")
                self.assertEqual(pdf[663:666], obj.get_data())

    def test_complete_files(self):
        self.check_pdf_inventory(CASES, [pdf.name for pdf in PDFS.glob("*.pdf")])
        for name in REQUIRED_PDFS:
            case = next(c for c in CASES if name in c.get("pdfs", []))
            with self.subTest(pdf=name):
                pdf = (PDFS / name).read_bytes()
                self.check_pdf(name, pdf)
                if name == "xobjects.pdf":
                    self.check_xobjects(pdf)
                    continue
                data = page_bytes(BytesIO(pdf))
                self.assertEqual(data, case["stream"].encode("latin-1"))
                self.check_answer(case, instructions(data))

    def test_rejects_missing_pdf_even_if_link_removed(self):
        plain_only = ["hello.pdf"]
        with self.assertRaisesRegex(AssertionError, "hello-flate.pdf"):
            self.check_pdf_inventory([{"id": "hello", "pdfs": plain_only}], plain_only)

    def test_counted_flate_eol(self):
        pdf = (PDFS / "hello-flate.pdf").read_bytes().replace(b"/Length 52", b"/Length 53")
        self.assertEqual(pdf[452:462], b"\nendstream")
        member = zlib.decompressobj()
        self.assertEqual(member.decompress(pdf[400:453]), HELLO)
        self.assertTrue(member.eof)
        self.assertEqual(member.unused_data, b"\n")
        stream = PdfReader(BytesIO(pdf), strict=True).pages[0]["/Contents"]
        self.assertEqual(stream._data, pdf[400:453])
        self.assertEqual(stream.get_data(), HELLO)

    def test_empty_flate_form_adjacent_to_endstream(self):
        framed = bytes.fromhex("48 89 03 00") + b"endstream"
        with self.assertRaises(zlib.error):
            zlib.decompress(framed[:4])
        self.assertEqual(zlib.adler32(b""), 1)
        member = zlib.decompressobj()
        self.assertEqual(member.decompress(framed[:4] + bytes.fromhex("00 00 00 01") + framed[4:]), b"")
        self.assertTrue(member.eof)
        self.assertEqual(member.unused_data, b"endstream")
        with self.assertRaises(zlib.error):
            zlib.decompress(framed[:4] + bytes(4))

    def test_flate_lf_before_eol(self):
        # Trade two dictionary spaces for CRLF, keeping all xref offsets.
        pdf = (PDFS / "hello-flate.pdf").read_bytes().replace(
            b"/Length 52 /Filter /FlateDecode >>", b"/Length 53/Filter /FlateDecode>>"
        ).replace(b"\nendstream", b"\n\r\nendstream")
        self.assertEqual(pdf[450:462], b"\n\r\nendstream")
        stream = PdfReader(BytesIO(pdf), strict=True).pages[0]["/Contents"]
        self.assertEqual(stream._data, pdf[398:451])
        self.assertEqual(stream.get_data(), HELLO)
        member = zlib.decompressobj()
        self.assertEqual(member.decompress(stream._data), HELLO)
        self.assertTrue(member.eof)
        self.assertEqual(member.unused_data, b"\n")

    def test_rejects_plain_pdf_as_flate(self):
        with self.assertRaisesRegex(AssertionError, "/Length and /Filter"):
            self.check_pdf("hello-flate.pdf", (PDFS / "hello.pdf").read_bytes())

    def test_rejects_wrong_length_or_filter(self):
        for name, old, new in (
            ("hello.pdf", b"/Length 44", b"/Length 45"),
            ("hello-flate.pdf", b"/Length 52", b"/Length 53"),
            ("hello-flate.pdf", b"/FlateDecode", b"/Fl         "),
        ):
            changed = (PDFS / name).read_bytes().replace(old, new)
            with self.subTest(pdf=name, field=old):
                with self.assertRaisesRegex(AssertionError, "/Length and /Filter"):
                    self.check_pdf(name, changed)

    def test_rejects_equivalent_flate_encoding(self):
        name = "hello-flate.pdf"
        # Another valid zlib compression-level header. Same size and payload.
        changed = (PDFS / name).read_bytes().replace(b"\x78\x9c", b"\x78\xda")
        self.assertEqual(page_bytes(BytesIO(changed)), HELLO)
        with self.assertRaisesRegex(AssertionError, "encoded bytes"):
            self.check_pdf(name, changed)

    def test_rejects_changes_outside_stream(self):
        name = "hello.pdf"
        changed = (PDFS / name).read_bytes().replace(b"/Helvetica", b"/Courier  ")
        with self.assertRaisesRegex(AssertionError, "file identity"):
            self.check_pdf(name, changed)


if __name__ == "__main__":
    print(f"pypdf reference checks for {len(CASES)} streams and {len(list(PDFS.glob('*.pdf')))} PDFs")
    print("Expected unescaped-crlf disagreement (§7.3.4.2 requires 580a59, pypdf 6.21.4 returns 580d0a59).")
    print("Expected pipeline-nul-font disagreement (§7.2.2 separates the name and size at NUL).")
    print("Expected BMP identity disagreement (§9.10.3 requires UTF-16BE, pypdf preserves lone surrogates).")
    unittest.main()
