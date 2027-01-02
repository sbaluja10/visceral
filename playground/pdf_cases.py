"""Original redistributable PDF programs shared by browser and installed-wheel tests."""


def classic_pdf(objects, *, leading_lf=False):
    size = len(objects) + 1
    pdf = b"%PDF-1.7\n"
    xref = b"xref\n0 %d\n0000000000 65535 f \n" % size
    for i, obj in enumerate(objects, 1):
        xref += b"%010d 00000 n \n" % len(pdf)
        if leading_lf:
            pdf += b"\n"
        pdf += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    return pdf + xref + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (size, len(pdf))


def payload(data, fields=b""):
    return b"<<" + fields + b"/Length %d>>\nstream\n" % len(data) + data + b"\nendstream"


def lasy_pdf(stream, *, courier_space=None):
    mapping = b"/ToUnicode 6 0 R" if courier_space is not None else b""
    target = courier_space.encode("utf-16-be").hex().encode("ascii") if courier_space is not None else b"0020"
    clear = (b"%!PS-AdobeFont-1.0: LASY6 003.002\n11 dict begin\n/FontType 1 def\n"
             b"/FontName /ABCDEF+LASY6 def\n/PaintType 0 def\n/UniqueID 5011945 def\n"
             b"/FontInfo 7 dict dup begin\n/version (003.002) readonly def\n/FamilyName (LaTeX) readonly def\n"
             b"/FullName (LASY6) readonly def\n/Weight (Medium) readonly def\nend readonly def\n"
             b"/Encoding 256 array\n0 1 255 {1 index exch /.notdef put} for\ndup 58 /a58 put\n"
             b"readonly def\ncurrentdict end\ncurrentfile eexec\n")
    return classic_pdf([
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1/MediaBox[0 0 100 100]/Resources<</Font<</F 5 0 R"
        b"/A<</Type/Font/Subtype/Type1/BaseFont/Courier/Encoding/WinAnsiEncoding" + mapping + b">>>>>>>>",
        b"<</Type/Page/Parent 2 0 R/Contents 4 0 R>>",
        payload(stream),
        b"<</Type/Font/Subtype/Type1/ToUnicode 6 0 R/BaseFont 8 0 R/FirstChar 58/LastChar 58/Widths[833.3]"
        b"/Encoding<</Differences[58/a58]>>/FontDescriptor<</Type/FontDescriptor/FontName/ABCDEF+LASY6"
        b"/Flags 4/FontFile 7 0 R>>>>",
        payload(b"begincmap 1 begincodespacerange <00><ff> endcodespacerange 1 beginbfchar <20><" + target +
                b"> endbfchar endcmap"),
        payload(clear + b"xxxx", b"/Length1 %d/Length2 4/Length3 0" % len(clear)),
        b"/ABCDEF+LASY6",
    ])


def mapsto_pdf(stream, *, base=b"6 0 R", name=b"/CM#53Y10", width=0, bar=b"mapsto"):
    widths = b"1000 1000 " + b"0 " * 21 + str(width).encode("ascii")
    return classic_pdf([
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1/MediaBox[0 0 100 100]/Resources<</Font<</S 5 0 R>>>>>>",
        b"<</Type/Page/Parent 2 0 R/Contents 4 0 R>>",
        payload(stream),
        b"<</Type/Font/Subtype/Type1/BaseFont " + base + b"/FirstChar 32/LastChar 55/Widths[" + widths +
        b"]/Encoding<</Differences[32/arrowleft/arrowright 55/" + bar + b"]>>>>",
        b"7 0 R", name,
    ])


def double_bar_pdf(stream):
    return classic_pdf([
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1/MediaBox[0 0 100 100]/Resources<</Font<</S 5 0 R>>>>>>",
        b"<</Type/Page/Parent 2 0 R/Contents 4 0 R>>",
        payload(stream),
        b"<</Type/Font/Subtype/Type1/BaseFont/CMEX10/FirstChar 13/LastChar 13/Widths[555.6]"
        b"/Encoding<</Differences[13/vextenddouble]>>>>",
    ])
