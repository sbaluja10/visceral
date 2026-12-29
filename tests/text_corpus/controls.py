"""Original redistributable whole-document controls with independent text oracles."""

from ..corpus.generate import Document
from .runner import COMPLETE, FATAL, HERE, ROOT, describe, worker


def two_pages(operators, *, last_content="", wide=False, empty_blocks=False, descriptor=None, standard=False,
              cmap_source=None, encoding="/WinAnsiEncoding"):
    pdf = Document(1)
    catalog, pages, first, last = [pdf.add() for _ in range(4)]

    def stream(content, fields=""):
        return pdf.add(f"<< {fields} /Length {len(content)} >>\nstream\n{content}\nendstream")

    mapping = ""
    if wide or empty_blocks:
        space = "<0000><FFFF>" if wide else "<00><FF>"
        before = "0 beginbfrange endbfrange " if empty_blocks else ""
        after = "0 beginbfchar endbfchar " if empty_blocks else ""
        cmap = stream(f"begincmap 1 begincodespacerange {space} endcodespacerange "
                      f"{before}3 beginbfchar <41><03B1> <20><0020> <42><03B2> endbfchar {after}endcmap")
        mapping = f" /ToUnicode {cmap}"
    if cmap_source is not None:
        mapping = f" /ToUnicode {stream(cmap_source)}"
    if descriptor is not None:
        encoding = f"<< /Differences [32 /space 65 /B /A] >> /FontDescriptor {pdf.add(descriptor)}"
    field = "" if standard else f" /Encoding {encoding}"
    font = pdf.add(f"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica{field}{mapping} >>")
    fonts = f"/Font << /F {font} >>"
    form = stream("BT /F 9 Tf (inside) Tj ET",
                  f"/Type /XObject /Subtype /Form /BBox [0 0 72 72] /Resources << {fonts} >>")
    content = stream(f"BT /F 9 Tf (A ) Tj ET {operators} BT /F 9 Tf (B) Tj ET")
    pdf.bodies[catalog] = f"<< /Type /Catalog /Pages {pages} >>"
    pdf.bodies[pages] = (f"<< /Type /Pages /Kids [{first} {last}] /Count 2 /MediaBox [0 0 100 100] "
                         f"/Resources << {fonts} /XObject << /X {form} >> >> >>")
    pdf.bodies[first] = f"<< /Type /Page /Parent {pages} /Contents {content} >>"
    contents = f" /Contents {stream(last_content)}" if last_content else ""
    pdf.bodies[last] = f"<< /Type /Page /Parent {pages}{contents} >>"
    return pdf.render(catalog, None)


def counted_greeting(separator):
    # A one-byte change of separator and length leaves every xref offset intact.
    data = (ROOT / "fixtures/synthetic/hello-flate.pdf").read_bytes()
    if data[452:462] != b"\nendstream" or data.count(b"/Length 52") != 1:
        raise ValueError("Changed Flate greeting")
    return data[:452].replace(b"/Length 52", b"/Length 53") + separator + data[453:]


def gap_page(*, high="FF", name="summationdisplay"):
    # The declared fi wins over /X. Space uses the base. B needs a named override.
    # Map the space explicitly in negative controls so B is the first miss
    # even with the optional gap policy disabled.
    pairs = "1 beginbfchar" if high == "FF" and name == "summationdisplay" else "2 beginbfchar <20><0020>"
    cmap = (f"begincmap 1 begincodespacerange <00><{high}> endcodespacerange "
            f"{pairs} <41><00660069> endbfchar endcmap")
    encoding = f"<</BaseEncoding/WinAnsiEncoding/Differences[65/X/{name}]>>"
    return two_pages("", cmap_source=cmap, encoding=encoding)


def mixed_fonts():
    """One file switches between single-byte, mixed-width and Type 3 codes."""
    pdf = Document(1)
    root, pages, first, last = [pdf.add() for _ in range(4)]

    def stream(data):
        return pdf.add(f"<< /Length {len(data)} >>\nstream\n{data}\nendstream")

    tex = pdf.add("<</Type/Font/Subtype/Type1/BaseFont/Helvetica"
                  "/Encoding<</Differences[12/vextendsingle 75/planckover2pi1]>>>>")
    cid = pdf.add("<</Type/Font/Subtype/Type0/BaseFont/Test/Encoding/90ms-RKSJ-H"
                  "/DescendantFonts[<</Type/Font/Subtype/CIDFontType0/BaseFont/Test"
                  "/CIDSystemInfo<</Registry(Adobe)/Ordering(Japan1)/Supplement 2>>>>]>>")
    glyph = stream("0 0 -1000 -1000 1000 1000 d1\n500 0 m 500 276 276 500 0 500 c "
                   "-276 500 -500 276 -500 0 c -500 -276 -276 -500 0 -500 c 276 -500 500 -276 500 0 c f")
    dot = pdf.add("<</Type/Font/Subtype/Type3/FontBBox[-1000 -1000 1000 1000]"
                  "/FontMatrix[.001 0 0 .001 0 0]/FirstChar 98/LastChar 98/Widths[0]"
                  f"/CharProcs<</Bullet {glyph}>>/Encoding<</Differences[98/Bullet]>>>>")
    a = stream("BT /S 9 Tf <4B> Tj /C 9 Tf <418141> Tj /D 9 Tf (b) Tj /S 9 Tf <0C> Tj ET")
    b = stream("BT /C 9 Tf <8141> Tj ET")
    pdf.bodies[root] = f"<</Type/Catalog/Pages {pages}>>"
    pdf.bodies[pages] = (f"<</Type/Pages/Kids[{first} {last}]/Count 2/MediaBox[0 0 100 100]"
                         f"/Resources<</Font<</S {tex}/C {cid}/D {dot}>>>>>>")
    for page, content in ((first, a), (last, b)):
        pdf.bodies[page] = f"<</Type/Page/Parent {pages}/Contents {content}>>"
    return pdf.render(root, None)


def cases():
    for name in ("hello", "hello-flate", "mapped"):
        data = (ROOT / "fixtures/synthetic" / (name + ".pdf")).read_bytes()
        yield name, data, ["fi" if name == "mapped" else "Hello, Blood!"], True
    for name in ("hello-linearized", "hello-linearized-stream"):
        data = (ROOT / "fixtures/synthetic" / (name + ".pdf")).read_bytes()
        yield name, data, ["Hello, Blood!"], True
        if name == "hello-linearized":
            if data.count(b"/T 1054") != 1 or data[1055:1075] != b"0000000000 65535 f \n":
                raise ValueError("Changed first row of the linearized greeting")
            yield "hello-linearized-row", data.replace(b"/T 1054", b"/T 1055"), ["Hello, Blood!"], True
    yield "path-order", two_pages("q 0 0 m 1 0 0 rg 0 w 2 3 l B Q", last_content="BT /F 9 Tf (C) Tj ET"), ["A B", "C"], True
    yield "flate-counted-cr", counted_greeting(b"\r"), ["Hello, Blood!"], True
    yield "page-order", two_pages("", last_content="BT /F 9 Tf (second) Tj ET"), ["A B", "second"], True
    yield "omitted-type", two_pages("", descriptor="<</FontName/Helvetica/Flags 4>>"), ["B A", ""], True
    yield "standard-latin", two_pages("BT /F 9 Tf <2760AE> Tj ET", standard=True), ["A ’‘ﬁB", ""], True
    yield "mixed-fonts", mixed_fonts(), ["ℏA、•⏐", "、"], True
    wrapped = ("/CIDInit /ProcSet findresource begin 256 dict begin begincmap "
               "/CMapName //fonts/test.otf,000-UTF16 def /CMapType 2 def "
               "1 begincodespacerange <00><FF> endcodespacerange "
               "1 beginbfchar <41><03C0> endbfchar endcmap "
               "CMapName currentdict /CMap defineresource pop end end")
    yield "wrapped-gap", two_pages("", cmap_source=wrapped), ["π B", ""], True
    yield "glyph-sequences", two_pages(
        "", encoding="<</BaseEncoding/WinAnsiEncoding/Differences[65/f_f_i/f_l]>>",
        last_content="BT /F 9 Tf (BA) Tj ET"), ["ffi fl", "flffi"], True
    yield "named-gap", gap_page(), ["fi ∑", ""], True
    padded = ("begincmap /CIDSystemInfo << /Registry (A) def /Ordering (UCS) def /Supplement 0 def >> def "
              "1 begincodespacerange <0000><FFFF> endcodespacerange "
              "3 beginbfchar <41><03B1> <42><03B2> <0020><0020> endbfchar endcmap")
    yield "padded-space", two_pages("", cmap_source=padded), ["α β", ""], True
    yield "wide-simple", two_pages("", wide=True), ["α β", ""], True
    yield "empty-cmap-blocks", two_pages("", empty_blocks=True), ["α β", ""], True
    for name in ("hello-xref", "hello-objects", "hello-packed", "hello-compact"):
        yield name, (HERE / "fixtures" / (name + ".pdf")).read_bytes(), ["Hello, Blood!"], True
    yield "tagged", two_pages(
        "/Span <</ActualText (xy)>> BDC BT /F 9 Tf (ignore) Tj ET EMC "
        "/ReversedChars BMC BT /F 9 Tf (123) Tj ET EMC"), ["A xy321B", ""], True
    yield "dash", two_pages("[4 2] 0 d"), ["A B", ""], False
    yield "colour", two_pages("/DeviceRGB cs 0 0 1 sc"), ["A B", ""], False
    yield "form", two_pages("/X Do"), ["A insideB", ""], False


def controls(before, after, *, tagged):
    results = []
    for name, data, expected, required in cases():
        old, new = worker(before, data), worker(after, data)
        oracle = describe(expected)
        # A pending operator may reject. Once supported it must remain correct.
        mandatory = name in ("hello", "hello-flate", "mapped", "page-order") or (tagged and required)
        failed = (old["status"] in FATAL or new["status"] in FATAL or new["status"] == "empty" or
                  (new != oracle and (mandatory or old == oracle or new["status"] in COMPLETE)))
        results.append(dict(name=name, base=old["status"], head=new["status"], failed=failed))
    # Page one shows text before the invalid operator. None of it may leak.
    broken = two_pages("InvalidOperator", last_content="BT /F 9 Tf (second) Tj ET")
    oracle = describe([{"status": "extract", "reason": "unsupported_operator"}, "second"])
    old, new = worker(before, broken), worker(after, broken)
    results.append(dict(name="after-error", base=old["status"], head=new["status"],
                        failed=old != oracle or new != oracle))
    padded = counted_greeting(b" ")
    old, new = worker(before, padded), worker(after, padded)
    oracle = describe([{"status": "decode", "reason": "flate"}])
    results.append(dict(name="flate-padding", base=old["status"], head=new["status"],
                        failed=old != oracle or new != oracle))
    # Compatibility cannot excuse a conflicting type, name or character class.
    oracle = describe([{"status": "extract", "reason": "font_metadata"}, ""])
    for name, descriptor in (
        ("wrong-type", "<</Type/Font/FontName/Helvetica/Flags 4>>"),
        ("wrong-name", "<</FontName/Courier/Flags 4>>"),
        ("bad-flags", "<</FontName/Helvetica/Flags 36>>"),
    ):
        result = worker(after, two_pages("", descriptor=descriptor))
        results.append(dict(name=name, head=result["status"], failed=result != oracle))
    for name, data, reason in (
        ("outside-gap", gap_page(high="41"), "outside_codespace"),
        ("unknown-gap", gap_page(name="UnknownOverride"), "unmapped"),
    ):
        result = worker(after, data)
        oracle = describe([{"status": "mapping", "reason": reason}, ""])
        results.append(dict(name=name, head=result["status"], failed=result != oracle))
    invalid = worker(after, b"not a PDF")
    results.append(dict(name="malformed", head=invalid["status"], failed=invalid["status"] != "open"))
    return results
