"""Exercise the generated file in an offline browser. Run with make test-playground."""

import json
import os
from pathlib import Path
import tempfile
import unittest
import zlib

from playwright.sync_api import expect, sync_playwright

from benchmark_classify import check_classification
from build import OUTPUT, ROOT
from pdf_cases import classic_pdf, double_bar_pdf, lasy_pdf, mapsto_pdf, payload


def split_page(length, separator=b"", first=b"BT\n", *, extra_pages=False, refs=b"4 0 R 5 0 R", sixth=b"3",
               resources=b"<<>>"):
    """Original synthetic page for the browser tests, redistributable with Visceral."""
    # By default the LF is part of the first stream. A separate EOL before endstream
    # is optional. The two decoded streams must concatenate to BT LF ET.
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 100] /Resources " + resources + b" /Contents [" + refs + b"] >>",
        b"<< " + length + b" >>\nstream\n" + first + separator + b"endstream",
        b"<< /Length 2 >>\nstream\nET\nendstream",
        sixth,
    ]
    if extra_pages:
        objects[1] = b"<</Type/Pages/Count 3/Kids[3 0 R 8 0 R 7 0 R]/Resources<<>>/MediaBox[0 0 50 60]>>"
        objects.extend([b"<</Type/Page/Parent 2 0 R/Contents 5 0 R>>", b"<</Type/Page/Parent 2 0 R>>"])
    return classic_pdf(objects)


def tagged_page_objects():
    cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
    stream = next(c["stream"] for c in cases if c["id"] == "tagged-page-text").encode("ascii")
    cmap = (b"begincmap 1 begincodespacerange <0000><00ff> endcodespacerange "
            b"1 beginbfchar <0021><0041> endbfchar endcmap")

    return stream, identity_objects(stream, cmap)


def identity_objects(stream, cmap):
    return [
        b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Count 1/Kids[3 0 R]>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 100 100]/Resources<</Font<</F 5 0 R>>>>/Contents 4 0 R>>",
        payload(stream), b"<</Type/Font/Subtype/Type0/Encoding/Identity-H/ToUnicode 6 0 R>>", payload(cmap),
    ]


def type3_font_data():
    cmap = (b"begincmap 1 begincodespacerange <00><ff> endcodespacerange "
            b"2 beginbfchar <41><0041> <42><0042> endbfchar endcmap")
    latin = b"<</Type/Font/Subtype/Type1/BaseFont/Courier/Encoding/WinAnsiEncoding>>"
    glyph_font = (b"<</Type/Font/Subtype/Type3/FontBBox[0 0 500 700]/FontMatrix[.001 0 0 .001 0 0]"
                  b"/FirstChar 65/LastChar 66/Widths[500 500]/Encoding<</Type/Encoding/Differences[65/A/B]>>"
                  b"/CharProcs<</A 7 0 R/B 7 0 R>>/Resources<<>>/ToUnicode 6 0 R>>")
    return cmap, latin, glyph_font


def ts1_objects(stream):
    objects = identity_objects(stream, type3_font_data()[0])
    # 600 dpi pdfTeX output from Knappen and Schwarz's EC fonts, see docs/page-text.md.
    mask = bytes.fromhex("001fe000 00fffc00 01fffe00 07ffff80 0fffffc0 1fffffe0 3ffffff0 3ffffff0"
                         " 7ffffff8 7ffffff8 7ffffff8") + bytes.fromhex("fffffffc") * 5
    rows = [mask[i:i+4] for i in range(0, len(mask), 4)]
    glyph = (b"41.52 0 5 5 36 37 d1\nq\n30 0 0 32 5 5 cm\nBI\n/W 30\n/H 32\n/IM true\n"
             b"/BPC 1\n/D [1 0]\nID " + mask + b"".join(reversed(rows)) + b"\nEI\nQ\n")
    objects[4] = (b"<</Type/Font/Subtype/Type3/Name/F51/Resources<</ProcSet[/PDF/ImageB]>>"
                  b"/FontBBox[5 5 36 37]/FontMatrix[.01204 0 0 .01204 0 0]/FirstChar 136/LastChar 136"
                  b"/Widths 7 0 R/Encoding 8 0 R/CharProcs 9 0 R>>")
    objects.extend([b"[41.52]", b"<</Type/Encoding/Differences[136/a136]>>", b"<</a136 10 0 R>>",
                    payload(zlib.compress(glyph), b"/Filter/FlateDecode")])
    return objects


def type3_form_pdf():
    source = b"/F 9 Tf 7 Tr /ReversedChars BMC /X Do BT(AB)Tj ET /F 9 Tf /X Do BT(AB)Tj ET EMC"
    body = b"BT(AB)Tj ET q /F 8 Tf BT(CD)Tj ET Q BT(AB)Tj ET /F 8 Tf BT(EF)Tj ET"
    cmap, latin, glyph_font = type3_font_data()
    objects = identity_objects(source, cmap)
    objects[2] = objects[2].replace(b"/F 5 0 R>>", b"/F 5 0 R>>/XObject<</X 8 0 R>>")
    objects[4] = glyph_font.replace(b"/Type3", b" 9 0 R")
    objects.append(payload(b"500 0 d0 0 0 450 700 re f"))
    objects.append(payload(body, b"/Subtype/Form/BBox[0 0 100 100]/Resources<</Font<</F" + latin + b">>>>"))
    objects.append(b"/Type#33")
    return classic_pdf(objects)


class PlaygroundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tools = sync_playwright().start()
        cls.addClassCleanup(tools.stop)
        cls.browser = tools.chromium.launch(channel=os.environ.get("PLAYGROUND_BROWSER", "chrome"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(offline=True, locale="en-US")
        self.addCleanup(self.page.close)
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.on("request", lambda req: self.errors.append(req.url) if req.url.startswith("http") else None)
        self.get = self.page.locator
        self.page.goto(OUTPUT.as_uri())
        expect(self.get("#status")).to_have_text("Wasm ready")
        expect(self.get("#length")).to_have_text("44 bytes")

    def tearDown(self):
        self.assertEqual([], self.errors)

    def test_filter_chain_live_decode(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "chain")
        expect(self.get("#source")).to_have_value("GapQj0N#nk#R184M?/M~>")
        output = self.get("#decoded")
        expect(output).to_have_text("Input [0, 21) → 7 bytes 33 20 34 20 6D 20 53 3 4 m S")
        self.page.fill("#source", "z~>")
        expect(output).to_contain_text("Chain rejected")
        self.page.fill("#source", 'Ganj9!!!!"~>')
        expect(output).to_have_text("Input [0, 12) → 0 bytes")
        self.page.select_option("#examples", "ascii85")
        expect(output).to_contain_text("q 2 3 m Q")

    def test_png_filter_chain_live_decode(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "png")
        expect(self.get("#source")).to_have_value(r"Gar8!<\RCl<FB9F?t/oW!!!M7!^$~>")
        expect(self.get("#pngHint")).to_contain_text("/Predictor 12 /Columns 6")
        output = self.get("#decoded")
        expect(output).to_have_text("Input [0, 30) → 12 bytes 33 20 34 20 6D 20 35 20 36 20 6C 20 3 4 m 5 6 l")
        # A valid zlib stream with selector 5 on the second row.
        self.page.fill("#source", r"Gar8!<\RCl<FBBI?t/oW!!!ML!^?~>")
        expect(output).to_contain_text("Chain rejected")
        self.page.select_option("#examples", "chain")
        expect(self.get("#pngHint")).to_be_hidden()
        expect(output).to_contain_text("3 4 m S")

    def test_ascii85_live_decode(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "ascii85")
        expect(self.get("#source")).to_have_value('E?I"Z1E^NW;#~>')
        output = self.get("#decoded")
        expect(output).to_have_text("Input [0, 14) → 9 bytes 71 20 32 20 33 20 6D 20 51 q 2 3 m Q")
        self.page.fill("#source", "zzrr~>")
        expect(output).to_contain_text("Input [0, 6) → 9 bytes 00 00 00 00 00 00 00 00 FF")
        self.page.fill("#source", "~>z")
        expect(output).to_have_text("Rejected after 3 input bytes.")
        self.page.fill("#source", "~>")
        expect(output).to_have_text("Input [0, 2) → 0 bytes")
        self.page.select_option("#examples", "space")
        expect(output).to_be_hidden()

    def test_xref_stream_locations_and_bytes(self):
        self.page.set_viewport_size({"width": 340, "height": 780})
        self.page.click("#xrefStream summary")
        expect(self.get("#xrefObject option")).to_have_text(["0", "7", "8", "9"])
        for obj, label, row in (
            ("0", "Free · next 0 · generation 65535 · bytes [0, 5)", "00 00 00 FF FF"),
            ("7", "File byte 4660 · generation 4 · bytes [5, 10)", "01 12 34 00 04"),
            ("8", "Object stream 3 · index 2 · bytes [10, 15)", "02 00 03 00 02"),
            ("9", "Null · unknown type 9 · bytes [15, 20)", "09 00 00 00 00"),
        ):
            self.page.select_option("#xrefObject", label=obj)
            expect(self.get("#xrefResult")).to_have_text(label)
            expect(self.get("#xrefBytes mark")).to_have_text(row)
        self.page.check("#xrefClip")
        expect(self.get("#xrefObject option")).to_have_text(["0", "7"])
        self.page.select_option("#xrefObject", label="7")
        expect(self.get("#xrefBytes mark")).to_have_text("01 12 34 00 04")
        expect(self.get("#xrefBytes")).to_contain_text("02 00 03 00 02 09 00 00 00 00")
        self.page.uncheck("#xrefClip")
        expect(self.get("#xrefObject option")).to_have_text(["0", "7", "8", "9"])
        self.assertTrue(self.page.evaluate("document.body.scrollWidth <= innerWidth"))

    def test_complete_xref_document_and_corrupt_checksum(self):
        self.page.click("#xrefStream summary")
        result = self.get("#xrefDocumentResult")
        expect(result).to_have_text("7 entries · startxref 441 · Root 1 0 R")
        expect(self.get("#xrefHeaders")).to_contain_text("[441, 529) 6 0 obj << /Type /XRef")
        expect(self.get("#xrefHeaders")).to_contain_text("[15, 22)")
        expect(self.get("#xrefHeaders mark")).to_have_text("1 0 obj")
        self.page.check("#xrefDamage")
        expect(result).to_have_text("Blood rejected the file. No index returned.")
        expect(self.get("#xrefHeaders")).to_be_empty()
        self.page.uncheck("#xrefDamage")
        expect(self.get("#xrefHeaders mark")).to_have_text("1 0 obj")

    def test_packed_catalog_selects_the_right_page(self):
        self.page.set_viewport_size({"width": 340, "height": 780})
        self.page.click("#xrefStream summary")
        result = self.get("#packedResult")
        out = self.get("#packedOutput")
        expect(result).to_have_text("Catalog 1 · object stream 6 · slot 1 · page 3")
        expect(out).to_contain_text("File [281, 419) · decoded catalog [112, 141)")
        expect(out).to_contain_text("Content [144, 188)")
        expect(self.get("#packedOutput mark")).to_have_text("BT /F1 18 Tf 72 720 Td (Hello, Blood!) Tj ET")
        self.assertTrue(self.page.evaluate("document.body.scrollWidth <= innerWidth"))
        self.page.check("#packedDamage")
        expect(result).to_have_text("Blood rejected the file. No page returned.")
        expect(out).to_be_empty()
        self.page.uncheck("#packedDamage")
        expect(out).to_contain_text("Hello, Blood!")

    def test_object_stream_members(self):
        self.page.set_viewport_size({"width": 340, "height": 780})
        self.page.click("#objectStream summary")
        expect(self.get("#memberId option")).to_have_text(["7 0 R", "8 0 R", "7 0 R · offset before space"])
        expect(self.get("#memberResult")).to_have_text(
            "Index 1 · First 8 + 8 · bytes [16, 48) · Title “A+B” · Subject 8 0 R")
        expect(self.get("#memberBytes mark")).to_have_text(r"<</Title(A\053B)/Subject 8 0 R>>")
        self.page.select_option("#memberId", label="8 0 R")
        expect(self.get("#memberResult")).to_have_text("Index 0 · First 8 + 0 · bytes [8, 15) · String “Blood”")
        expect(self.get("#memberBytes mark")).to_have_text("(Blood)")
        self.assertEqual(self.get("#memberBytes").text_content(), r"8 0 7 8 (Blood) <</Title(A\053B)/Subject 8 0 R>>")
        self.page.select_option("#memberId", "space")
        expect(self.get("#memberResult")).to_have_text(
            "Index 1 · First 8 + 7 · bytes [16, 48) · Title “A+B” · Subject 8 0 R")
        expect(self.get("#memberBytes mark")).to_have_text(r"<</Title(A\053B)/Subject 8 0 R>>")
        self.assertEqual(self.get("#memberBytes").text_content(), r"8 0 7 7 (Blood) <</Title(A\053B)/Subject 8 0 R>>")
        self.assertTrue(self.page.evaluate("document.body.scrollWidth <= innerWidth"))

    def test_indirect_reference_uses_the_indexed_generation(self):
        self.page.click("#lookup summary")
        expect(self.get("#resolved")).to_have_text("Object [9, 37) · body [19, 22)")
        expect(self.get("#objectSource mark")).to_have_text("-76")
        self.assertEqual(self.get("#objectSource").text_content(), "%PDF-1.7\n29 4 obj\r\n-76 %endobj\nendobj\n")
        self.page.select_option("#reference", "3")
        expect(self.get("#resolved")).to_have_text("Null · stale generation")
        expect(self.get("#objectSource mark")).to_have_count(0)
        self.page.select_option("#reference", "4")
        expect(self.get("#objectSource mark")).to_have_text("-76")

    def test_page_local_xobject(self):
        self.page.set_viewport_size({"width": 340, "height": 780})
        self.page.click("#xobjects summary")
        result = self.get("#xobjectResult")
        selected = self.get("#xobjectSource mark")
        image = "Resources from 2 0 R · 8 0 R · Image · 2 × 1 · bytes [570, 572)"
        expect(result).to_have_text(image)
        expect(selected).to_have_text("AB")
        self.page.select_option("#xobjectPage", "2")
        expect(result).to_have_text("Resources from 4 0 R · 9 0 R · Form · BBox [-1 0 12 20] · bytes [663, 666)")
        expect(selected).to_have_text("q Q")
        self.page.select_option("#xobjectPage", "3")
        expect(result).to_have_text(image)
        self.page.evaluate('samples.xobjects = btoa(atob(samples.xobjects).replace("/Width 2", "/Width 3"))')
        self.page.select_option("#xobjectPage", "1")
        expect(result).to_contain_text("Image · 3 × 1")
        self.assertTrue(self.page.evaluate("document.body.scrollWidth <= innerWidth"))
        self.page.evaluate('samples.xobjects = btoa(atob(samples.xobjects).replace("/Width 3", "/Width 0"))')
        self.page.select_option("#xobjectPage", "3")
        expect(result).to_have_text("Could not resolve the XObject.")
        expect(selected).to_have_count(0)

    def test_page_tree_order_and_sources(self):
        self.page.set_viewport_size({"width": 340, "height": 780})
        self.page.click("#pageTree summary")
        pages = self.get("#treeResults li")
        expect(pages).to_have_count(3)
        expect(pages.nth(0)).to_contain_text("-90° from 2 3 R")
        expect(pages.nth(0)).to_contain_text("2 streams")
        expect(pages.nth(1)).to_contain_text("Resources from 7 0 R")
        expect(pages.nth(1)).to_contain_text("0 streams")
        expect(pages.nth(2)).to_contain_text("90° from 8 0 R")
        expect(pages.nth(2)).to_contain_text("1 stream")
        expect(self.get("#treeSource")).to_contain_text("Bytes [0, 63)")
        expect(self.get("#treeSource")).to_contain_text("/Contents [9 1 R 4 0 R]")
        pages.first.locator("button").nth(2).click()
        expect(self.get("#treeSource")).to_contain_text("/Rotate -90")
        self.page.check("#reverseKids")
        expect(self.get("#treeResults strong")).to_have_text(["Page 3 0 R", "Page 6 4 R", "Page 7 0 R"])
        pages.first.locator("button").nth(1).click()
        expect(self.get("#treeSource")).to_contain_text("/Kids[3 0 R 2 3 R]")
        self.assertTrue(self.page.evaluate("document.body.scrollWidth <= innerWidth"))

    def test_page_tree_reads_dictionary_bytes(self):
        self.page.evaluate("""samples.pageTree = btoa(atob(samples.pageTree)
            .replace("[9 1 R 4 0 R]", "[4 0 R 9 1 R]").replace("/Rotate -90", "/Rotate 0"))""")
        self.page.click("#pageTree summary")
        first = self.get("#treeResults li").first
        expect(first).to_contain_text("2 streams · 4 0 R, 9 1 R")
        expect(first).to_contain_text("0° from 2 3 R")
        expect(self.get("#treeSource")).to_contain_text("/Contents [4 0 R 9 1 R]")
        self.page.evaluate('samples.pageTree = btoa(atob(samples.pageTree).replace("/Count 3", "/Count 2"))')
        self.page.check("#reverseKids")
        expect(self.get("#treeResults li")).to_have_count(0)
        expect(self.get("#treeSource")).to_have_text("Walk failed.")

    def test_root_parent_uses_pdf_null_semantics(self):
        self.page.evaluate('samples.pageTree = btoa(atob(samples.pageTree).replace("/Count 3", "/Count 3 /Parent 10 1 R"))')
        self.page.click("#pageTree summary")
        expect(self.get("#treeResults li")).to_have_count(3)
        self.page.evaluate('samples.pageTree = btoa(atob(samples.pageTree).replace("/Parent 10 1 R", "/Parent 10 0 R"))')
        self.page.check("#reverseKids")
        expect(self.get("#treeResults li")).to_have_count(0)
        expect(self.get("#treeSource")).to_have_text("Walk failed.")

    def test_explore_all_bytes_and_keyboard(self):
        self.page.click('[data-view="explore"]')
        expect(self.get("#highlight mark")).to_have_text("/")
        self.page.select_option("#examples", "all")
        expect(self.get("#length")).to_have_text("256 bytes")
        expect(self.get("#whitespace")).to_have_text("6")
        expect(self.get("#delimiter")).to_have_text("10")
        expect(self.get("#regular")).to_have_text("240")
        expect(self.get("#category")).to_have_text("Whitespace")
        self.page.click('[data-index="11"]')
        expect(self.get("#category")).to_have_text("Regular")
        expect(self.get("#name")).to_have_text("Vertical tab")
        self.page.click('[data-index="47"]')
        expect(self.get("#category")).to_have_text("Delimiter")
        self.page.keyboard.press("ArrowRight")
        expect(self.get("#position")).to_have_text("Byte 48")
        self.page.fill("#offset", "255")
        self.page.press("#offset", "Enter")
        expect(self.get("#highlight mark")).to_have_text("FF")
        expect(self.get("#nextPage")).to_be_disabled()
        self.page.click("#text")
        expect(self.get("#error")).to_contain_text("losslessly")
        expect(self.get("#hex")).to_have_attribute("aria-pressed", "true")

    def test_object_ranges_follow_edits(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "objects")
        nodes = self.get("#objectNodes button")
        expect(nodes).to_have_count(8)
        expect(nodes.nth(4)).to_have_text("Reference 9 2 R [11, 16)")
        nodes.nth(4).click()
        expect(self.get("#position")).to_have_text("Byte 11")
        expect(self.get("#highlight mark")).to_have_text("9")
        self.page.fill("#source", "[6 124%gap\n7 R]")
        expect(nodes).to_have_text(["Array [0, 15)", "Integer 6 [1, 2)", "Reference 124 7 R [3, 14)"])
        self.page.fill("#source", "[/F#31(A)<4>]")
        expect(nodes).to_have_text(["Array [0, 13)", "Name [1, 6)", "String [6, 9)", "String [9, 12)"])
        self.page.fill("#source", "<</A null/#41 false>>")
        expect(self.get("#objects")).to_be_hidden()
        expect(nodes).to_have_count(0)

    def test_xref_handoff(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "file")
        expect(self.get("#rowCount")).to_have_text("6 entries")
        self.page.click("#xrefOffset")
        expect(self.get("#position")).to_have_text("Byte 441")
        expect(self.get("#highlight mark")).to_have_text("78")
        self.page.click("#dictionaryOffset")
        expect(self.get("#position")).to_have_text("Byte 578")
        expect(self.get("#highlight mark")).to_have_text("3C")
        expect(self.get("#hexBytes")).to_have_text("Dictionary opener (<<)")
        # Change the layout, then corrupt the row flag. Never retain stale jumps.
        pdf = split_page(b"/Length 2", b"")
        self.page.fill("#source", pdf.hex(" "))
        expect(self.get("#rowCount")).to_have_text("7 entries")
        self.page.click("#xrefOffset")
        expect(self.get("#position")).to_have_text(f"Byte {pdf.index(b'xref')}")
        self.page.fill("#source", pdf.replace(b"65535 f", b"65535 x").hex(" "))
        expect(self.get("#length")).to_have_text(f"{len(pdf)} bytes")
        expect(self.get("#xref")).to_be_hidden()

    def test_xref_blank_line_before_trailer(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "xrefGap")
        expect(self.get("#rowCount")).to_have_text("1 entry")
        self.page.click("#xrefOffset")
        expect(self.get("#position")).to_have_text("Byte 9")
        self.page.click("#dictionaryOffset")
        expect(self.get("#position")).to_have_text("Byte 47")
        expect(self.get("#highlight mark")).to_have_text("<")

    def test_document_root_follows_revision(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "file")
        expect(self.get("#indexStatus")).to_have_text("1 revision · 6 indexed")
        expect(self.get("#rootOffset")).to_have_text("Root 1 0 R · 15")
        pdf = split_page(b"/Length 2")
        previous, address = pdf.index(b"xref"), len(pdf)
        pdf += b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        pdf += (b"xref\n1 1\n%010d 00000 n \ntrailer\n<< /Size 7 /Root 1 0 R /Prev %d >>\n"
                b"startxref\n%d\n%%%%EOF\n" % (address, previous, len(pdf)))
        self.page.fill("#source", pdf.hex(" "))
        expect(self.get("#indexStatus")).to_have_text("2 revisions · 7 indexed")
        self.page.click("#rootOffset")
        expect(self.get("#position")).to_have_text(f"Byte {address}")
        expect(self.get("#highlight mark")).to_have_text("31")
        self.page.fill("#source", pdf.replace(b"/Root 1", b"/Root 8").hex(" "))
        expect(self.get("#indexStatus")).to_contain_text("index unavailable")
        expect(self.get("#rootOffset")).to_be_hidden()
        expect(self.get("#xrefOffset")).to_be_visible()

    def test_document_rejects_new_catalog_with_nonzero_generation(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "file")
        for reuse, generation in [(False, 0), (False, 42), (True, 0), (True, 42)]:
            pdf = (ROOT / "fixtures/synthetic/hello.pdf").read_bytes()
            prev = 441
            if reuse:
                prev = len(pdf)
                pdf += (b"xref\n0 1\n0000000006 65535 f \n6 1\n0000000000 %05d f \ntrailer\n"
                        b"<< /Size 7 /Root 1 0 R /Prev 441 >>\nstartxref\n624\n%%%%EOF\n" % generation)
            address = len(pdf)
            pdf += b"6 %d obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n" % generation
            xref = len(pdf)
            pdf += b"xref\n"
            if reuse:
                pdf += b"0 1\n0000000000 65535 f \n"
            pdf += (b"6 1\n%010d %05d n \ntrailer\n<< /Size 7 /Root 6 %d R /Prev %d >>\n"
                    b"startxref\n%d\n%%%%EOF\n" % (address, generation, generation, prev, xref))
            self.page.fill("#source", pdf.hex(" "))
            if generation == 0:
                expect(self.get("#rootOffset")).to_have_text(f"Root 6 0 R · {address}")
            else:
                expect(self.get("#indexStatus")).to_contain_text("index unavailable")
                expect(self.get("#rootOffset")).to_be_hidden()

    def test_hex_string_at_selected_opener(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "hexString")
        expect(self.get("#source")).to_have_value("<41 4> Tj")
        expect(self.get("#hexSpan")).to_have_text("Source [0, 6) · 2 decoded")
        expect(self.get("#hexBytes")).to_have_text("41 40")
        expect(self.get(".hex-source")).to_have_count(6)
        expect(self.get('.hex-source[data-index="5"]')).to_be_visible()
        self.page.click('[data-index="6"]')
        expect(self.get("#hexResult")).to_be_hidden()
        expect(self.get(".hex-source")).to_have_count(0)

        self.page.click("#hex")
        self.page.fill("#source", "71 3C 30 00 30 66 46 3E 3E")
        expect(self.get("#position")).to_have_text("Byte 8")
        self.page.click('[data-index="1"]')
        expect(self.get("#hexSpan")).to_have_text("Source [1, 8) · 2 decoded")
        expect(self.get("#hexBytes")).to_have_text("00 FF")
        expect(self.get("#highlight mark")).to_have_text("3C")
        for source, result in [("3C 3E", "Empty string"), ("3C 3C", "Dictionary opener (<<)"),
                               ("3C 0B 3E", "Invalid hex digit"), ("3C 41", "Missing closing >")]:
            self.page.fill("#source", source)
            self.page.click('[data-index="0"]')
            expect(self.get("#hexBytes")).to_have_text(result)
        self.page.fill("#source", "")
        expect(self.get("#hexResult")).to_be_hidden()

    def test_tj_array_and_source_links(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "tj")
        expect(self.get("#source")).to_have_value("[(A) -120 <42>] TJ")
        rows = self.get("#tjItems button")
        expect(rows).to_have_text(["TJ array [0, 15)", "Bytes 41 [1, 4)",
                                   "Integer -120 [5, 9)", "Bytes 42 [10, 14)"])
        for i, glyph in enumerate(["[", "(", "-", "<"]):
            rows.nth(i).click()
            expect(self.get("#highlight mark")).to_have_text(glyph)
            if glyph == "(":
                expect(self.get("#literalSpan")).to_have_text("Source [1, 4) · 1 decoded byte")
                expect(self.get("#literalBytes")).to_have_text("41")
            else:
                expect(self.get("#literal")).to_be_hidden()
            if glyph == "<":
                expect(self.get("#hexSpan")).to_have_text("Source [10, 14) · 1 decoded")
                expect(self.get("#hexBytes")).to_have_text("42")
            else:
                expect(self.get("#hexResult")).to_be_hidden()
        self.page.fill("#source", "[]")
        expect(self.get("#tjLesson")).to_be_hidden()
        expect(self.get("#hexResult")).to_be_hidden()
        # Change all three values in the fixed layout to check the data path.
        self.page.evaluate('samples.tj = btoa("[(C) 1.25 <44>] TJ")')
        self.page.select_option("#examples", "tj")
        expect(rows).to_have_text(["TJ array [0, 15)", "Bytes 43 [1, 4)",
                                   "Real 125e-2 [5, 9)", "Bytes 44 [10, 14)"])
        self.page.select_option("#examples", "all")
        expect(self.get("#tjLesson")).to_be_hidden()

    def test_content_token_spans(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "signed")
        expect(self.get("#source")).to_have_value("+2 -3 m .5 -1.25 l S")
        expect(self.get("#contentTokens small")).to_have_text([
            "Integer [0, 2)", "Integer [3, 5)", "Operator [6, 7)", "Real [8, 10)",
            "Real [11, 16)", "Operator [17, 18)", "Operator [19, 20)",
        ])
        self.get("#contentTokens button").nth(4).click()
        expect(self.get("#position")).to_have_text("Byte 11")
        expect(self.get("#highlight mark")).to_have_text("-")
        self.page.click("#hex")
        self.page.click('[data-index="14"]')
        expect(self.get('#contentTokens [aria-pressed="true"]')).to_contain_text("-1.25")
        self.page.fill("#source", "2D 31")
        expect(self.get("#contentLesson")).to_be_hidden()

    def test_literal_source_and_decoded_bytes(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "literal")
        expect(self.get("#literalSpan")).to_have_text("Source [0, 6) · 3 decoded bytes")
        expect(self.get("#literalBytes")).to_have_text("58 0A 59")
        expect(self.get(".inLiteral")).to_have_count(6)
        expect(self.get('[data-index="5"].inLiteral')).to_have_text(")29")
        self.page.click('[data-index="6"]')
        expect(self.get("#literal")).to_be_hidden()
        expect(self.get(".inLiteral")).to_have_count(0)

        cases = json.loads((ROOT / "tests/specification/content.json").read_text())
        for case in cases:
            if case["clause"] != "7.3.4.2":
                continue
            with self.subTest(case=case["id"]):
                source = b"q " + case["stream"].encode("latin-1")
                expected = bytes.fromhex(case["expect"][0][1][0]["bytes"])
                self.page.fill("#source", source.hex(" "))
                self.page.click('[data-index="2"]')
                expect(self.get("#literalBytes")).to_have_text(expected.hex(" ").upper())
                expect(self.get("#literalSpan")).to_contain_text(f"Source [2, {source.index(b' Tj')})")

        for raw, result in [(b"(\\7X\\777)Tj", "07 58 FF"), (b"(\x00\xff)", "00 FF"), (b"()", "")]:
            self.page.fill("#source", raw.hex(" "))
            self.page.click('[data-index="0"]')
            expect(self.get("#literalSpan")).to_contain_text("Source [0,")
            expect(self.get("#literalBytes")).to_have_text(result)
        self.page.fill("#source", "28 41 5C 29")
        self.page.click('[data-index="0"]')
        expect(self.get("#literalSpan")).to_have_text("Unfinished string starting at byte 0.")
        expect(self.get("#literalBytes")).to_be_empty()

    def test_marked_content_ranges(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "marked")
        expect(self.get("#spanHint")).to_contain_text("FE FF 00 41")
        expect(self.get("#contentTokens small")).to_have_text([
            "Tag [0, 5)", "ActualText [21, 31)", "Begin [35, 38)", "End [39, 42)",
        ])
        self.get("#contentTokens button").nth(1).click()
        expect(self.get("#position")).to_have_text("Byte 21")
        self.page.evaluate('samples.marked = btoa("/Span<</ActualText(EMC)>>BDC")')
        self.page.select_option("#examples", "moves")
        self.page.select_option("#examples", "marked")
        expect(self.get("#error")).to_contain_text("Invalid marked content")
        expect(self.get("#contentLesson")).to_be_hidden()

    def test_pipeline_operand_groups(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "moves")
        expect(self.get("#spanTitle")).to_have_text("Operand groups")
        expect(self.get("#contentTokens small")).to_have_text([
            "0 operands [0, 2)", "2 operands [3, 12)", "2 operands [16, 22)", "0 operands [23, 25)",
        ])
        self.get("#contentTokens button").nth(2).click()
        expect(self.get("#position")).to_have_text("Byte 16")
        expect(self.get("#highlight mark")).to_have_text("33")
        self.page.click('[data-index="12"]')
        expect(self.get('#contentTokens [aria-pressed="true"]')).to_have_count(0)
        self.page.click('[data-index="8"]')
        expect(self.get('#contentTokens [aria-pressed="true"]')).to_contain_text("12 -.5 Td")
        self.page.fill("#source", "42 54")
        expect(self.get("#contentLesson")).to_be_hidden()

    def test_pipeline_shows_and_invalid_word(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "shows")
        expect(self.get("#contentTokens small")).to_have_text([
            "0 operands [0, 2)", "2 operands [2, 12)", "1 operand [12, 17)", "1 operand [17, 23)",
            "1 operand [23, 46)", "0 operands [47, 49)",
        ])
        self.get("#contentTokens button").nth(4).click()
        expect(self.get("#position")).to_have_text("Byte 23")
        expect(self.get("#highlight mark")).to_have_text("[")
        self.page.click('[data-index="34"]')
        expect(self.get('#contentTokens [aria-pressed="true"]')).to_contain_text("3.5")
        self.page.evaluate('samples.moves = btoa("BT 1 2 XX ET")')
        self.page.select_option("#examples", "moves")
        expect(self.get("#error")).to_contain_text("Invalid text instructions")
        expect(self.get("#contentLesson")).to_be_hidden()

    def test_pipeline_extended_is_opt_in(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "extended")
        expect(self.get("#spanHint")).to_contain_text("Extended profile")
        expect(self.get("#contentTokens small")).to_have_text([
            "0 operands [0, 1)", "6 operands [2, 21)", "2 operands [22, 32)", "0 operands [33, 35)",
            "6 operands [36, 50)", "1 operand [51, 55)", "1 operand [56, 60)", "3 operands [61, 72)",
            "1 operand [73, 87)", "0 operands [88, 90)", "0 operands [91, 92)",
        ])
        self.get("#contentTokens button").nth(4).click()
        expect(self.get("#position")).to_have_text("Byte 36")
        self.page.click("#nextPage")
        self.page.click('[data-index="71"]')
        expect(self.get('#contentTokens [aria-pressed="true"]')).to_contain_text('2 .25 <42>"')
        self.page.evaluate("samples.moves = samples.extended")
        self.page.select_option("#examples", "moves")
        expect(self.get("#error")).to_contain_text("Invalid text instructions")
        expect(self.get("#contentLesson")).to_be_hidden()
        self.page.evaluate('samples.extended = btoa("q /X GS Q")')
        self.page.select_option("#examples", "extended")
        expect(self.get("#error")).to_contain_text("unsupported extended instructions")
        expect(self.get("#contentLesson")).to_be_hidden()

    def test_shading_paint_keeps_the_following_text_group(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "shading")
        groups = self.get("#contentTokens button")
        expect(groups).to_have_count(5)
        shade = groups.nth(1)
        expect(shade).to_contain_text("/S#31 sh")
        expect(shade.locator("small")).to_have_text("1 operand [8, 16)")
        shade.click()
        expect(self.get("#position")).to_have_text("Byte 8")
        self.page.click('[data-index="15"]')
        expect(shade).to_have_attribute("aria-pressed", "true")
        expect(groups.nth(3)).to_contain_text("(A)Tj")
        expect(groups.nth(3).locator("small")).to_have_text("1 operand [19, 24)")

    def test_named_graphics_state_requires_a_known_font(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "extgstate")
        expect(self.get("#spanHint")).to_contain_text("unresolved")
        group = self.get("#contentTokens button").nth(2)
        expect(group).to_contain_text("/a#30 gs")
        expect(group.locator("small")).to_have_text("1 operand [10, 18)")
        group.click()
        expect(self.get("#position")).to_have_text("Byte 10")
        self.page.click('[data-index="17"]')
        expect(group).to_have_attribute("aria-pressed", "true")
        for invalid in ["/A 9 Tf BT /a0 gs (x)Tj ET", "0 0 4 5 re W* /a0 gs n"]:
            self.page.select_option("#examples", "moves")
            self.page.evaluate("input => samples.extgstate = btoa(input)", invalid)
            self.page.select_option("#examples", "extgstate")
            expect(self.get("#error")).to_contain_text("unsupported extended instructions")
            expect(self.get("#contentLesson")).to_be_hidden()

    def test_pipeline_dash_groups(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "dashes")
        expect(self.get("#spanHint")).to_contain_text("dash and gap lengths")
        expect(self.get("#contentTokens small")).to_have_text([
            "0 operands [0, 1)", "2 operands [2, 17)", "2 operands [18, 24)", "0 operands [25, 26)",
        ])
        self.get("#contentTokens button").nth(2).click()
        expect(self.get("#position")).to_have_text("Byte 18")
        expect(self.get("#highlight mark")).to_have_text("[")
        self.page.click('[data-index="11"]')
        expect(self.get('#contentTokens [aria-pressed="true"]')).to_contain_text("[3 0 .5] 1.25 d")
        self.page.select_option("#examples", "hello")
        self.page.evaluate('samples.dashes = btoa("[0 0] 0 d")')
        self.page.select_option("#examples", "dashes")
        expect(self.get("#error")).to_contain_text("unsupported extended instructions")
        expect(self.get("#contentLesson")).to_be_hidden()

    def test_colour_spaces_use_extended_groups_and_original_bytes(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "colourSpaces")
        expect(self.get("#spanHint")).to_contain_text("DeviceRGB")
        expect(self.get("#contentTokens small")).to_have_text([
            "1 operand [0, 15)", "3 operands [16, 25)", "0 operands [26, 27)",
            "1 operand [28, 36)", "0 operands [37, 39)", "2 operands [40, 47)",
            "1 operand [48, 55)", "1 operand [56, 62)", "0 operands [63, 65)",
            "0 operands [66, 67)", "1 operand [68, 72)",
        ])
        self.page.click('[data-index="8"]')
        expect(self.get('#contentTokens [aria-pressed="true"]')).to_contain_text("/DeviceR#47B cs")
        self.get("#contentTokens button").nth(3).click()
        expect(self.get("#position")).to_have_text("Byte 28")
        expect(self.get("#highlight mark")).to_have_text("/")
        self.page.select_option("#examples", "moves")
        self.page.evaluate('samples.colourSpaces = btoa("/DeviceR#47B cs 1 sc")')
        self.page.select_option("#examples", "colourSpaces")
        expect(self.get("#error")).to_contain_text("unsupported extended instructions")
        expect(self.get("#contentLesson")).to_be_hidden()

    def test_editing_and_invalid_input(self):
        self.page.click('[data-view="explore"]')
        self.page.fill("#source", "é/😀")
        expect(self.get("#length")).to_have_text("7 bytes")
        self.page.click('[data-index="5"]')
        expect(self.get("#highlight mark")).to_have_text("😀")
        self.page.click("#hex")
        expect(self.get("#source")).to_have_value("C3 A9 2F F0 9F 98 80")
        expect(self.get("#highlight mark")).to_have_text("98")
        self.page.fill("#source", "00 09 2")
        expect(self.get("#error")).to_contain_text("complete hexadecimal pairs")
        expect(self.get(".cell")).to_have_count(0)
        self.page.fill("#source", "00 09 2F")
        expect(self.get("#whitespace")).to_have_text("2")
        expect(self.get("#delimiter")).to_have_text("1")
        self.page.fill("#source", "")
        expect(self.get("#detail")).to_be_hidden()
        self.page.click("#text")
        self.page.fill("#source", "x" * 16385)
        expect(self.get("#error")).to_contain_text("16 KiB")
        expect(self.get(".cell")).to_have_count(0)

    def test_tounicode_empty_blocks_opt_in(self):
        self.page.set_viewport_size({"width": 320, "height": 720})
        self.page.click("#cmap summary")
        result = self.get("#cmapResult")
        mark = self.get("#cmapData mark")
        expect(result).to_contain_text("U+03B2")
        self.page.select_option("#cmapMode", "strict")
        expect(result).to_have_text("CMap rejected")
        expect(mark).to_have_count(0)
        unchanged = self.get("#cmapData").text_content()
        self.page.select_option("#cmapMode", "allow")
        expect(result).to_have_text("ד · U+05D3 · bytes [104, 117)")
        expect(mark).to_have_text("<0022> <05D3>")
        self.assertEqual(unchanged, self.get("#cmapData").text_content())
        self.page.select_option("#cmapMode", "strict")
        expect(result).to_have_text("CMap rejected")
        expect(mark).to_have_count(0)
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_tounicode_identity_and_legacy_headers(self):
        self.page.set_viewport_size({"width": 320, "height": 720})
        self.page.click("#cmap summary")
        result = self.get("#cmapResult")
        mark = self.get("#cmapData mark")
        for mode, start in (("inline", 159), ("bare", 146)):
            self.page.select_option("#cmapMode", mode)
            expect(result).to_have_text(f"fi · U+0066 U+0069 · bytes [{start}, {start + 17})")
            expect(mark).to_have_text("<0022> <00660069>")
        self.page.fill("#cmapCode", "03b2")
        self.page.select_option("#cmapMode", "bmpStrict")
        expect(result).to_have_text("CMap rejected")
        self.page.select_option("#cmapMode", "bmp")
        expect(result).to_have_text("β · U+03B2 · bytes [143, 163)")
        expect(mark).to_have_text("<0300> <03ff> <0300>")
        self.page.fill("#cmapCode", "d800")
        expect(result).to_have_text("Unmapped")
        expect(mark).to_have_count(0)
        self.page.fill("#cmapCode", "e000")
        expect(mark).to_have_text("<e000> <e0ff> <e000>")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_tounicode_wrapper_capacity(self):
        self.page.click("#cmap summary")
        result = self.get("#cmapResult")
        mark = self.get("#cmapData mark")
        self.page.select_option("#cmapMode", "capacityStrict")
        expect(result).to_have_text("CMap rejected")
        expect(mark).to_have_count(0)
        stream = self.get("#cmapData").text_content()
        self.assertIn("256 dict begin", stream)
        self.page.select_option("#cmapMode", "capacity")
        expect(result).to_have_text("π · U+03C0 · bytes [242, 255)")
        expect(mark).to_have_text("<0022> <03C0>")
        self.assertEqual(stream, self.get("#cmapData").text_content())
        self.page.fill("#cmapCode", "0023")
        expect(result).to_have_text("Unmapped")
        expect(mark).to_have_count(0)

    def test_tounicode_font_path_name(self):
        self.page.click("#cmap summary")
        result = self.get("#cmapResult")
        mark = self.get("#cmapData mark")
        self.page.select_option("#cmapMode", "pathStrict")
        expect(result).to_have_text("CMap rejected")
        expect(mark).to_have_count(0)
        stream = self.get("#cmapData").text_content()
        self.assertIn("/CMapName //fonts/demo.otf,000-UTF16 def", stream)
        self.page.select_option("#cmapMode", "path")
        expect(result).to_have_text("Ω · U+03A9 · bytes [259, 272)")
        expect(mark).to_have_text("<0022> <03A9>")
        self.assertEqual(stream, self.get("#cmapData").text_content())
        self.page.fill("#cmapCode", "0023")
        expect(result).to_have_text("Unmapped")
        expect(mark).to_have_count(0)

    def test_tounicode_registration_trailer(self):
        self.page.click("#cmap summary")
        self.page.fill("#cmapCode", "41")
        self.page.select_option("#cmapMode", "trailerStrict")
        expect(self.get("#cmapResult")).to_have_text("CMap rejected")
        stream = self.get("#cmapData").text_content()
        self.assertIn("CMapName currendict /CMap", stream)
        self.page.select_option("#cmapMode", "trailer")
        expect(self.get("#cmapResult")).to_have_text("Ω · U+03A9 · bytes [124, 134)")
        expect(self.get("#cmapData mark")).to_have_text("<41><03A9>")
        self.assertEqual(stream, self.get("#cmapData").text_content())

    def test_tounicode_spaced_font_name(self):
        self.page.click("#cmap summary")
        result = self.get("#cmapResult")
        mark = self.get("#cmapData mark")
        self.page.select_option("#cmapMode", "wrapperStrict")
        expect(result).to_have_text("CMap rejected")
        expect(mark).to_have_count(0)
        stream = self.get("#cmapData").text_content()
        self.assertIn("/-Library-Fonts-Demo Bold.ttf,000-UTF16", stream)
        self.page.select_option("#cmapMode", "wrapper")
        expect(result).to_have_text("Ω · U+03A9 · bytes [272, 285)")
        expect(mark).to_have_text(stream[272:285])
        self.assertEqual(stream, self.get("#cmapData").text_content())
        self.page.fill("#cmapCode", "0023")
        expect(result).to_have_text("Unmapped")
        expect(mark).to_have_count(0)

    def test_tounicode_wasm_lookups(self):
        self.page.set_viewport_size({"width": 320, "height": 720})
        self.page.click("#cmap summary")
        result = self.get("#cmapResult")
        mark = self.get("#cmapData mark")
        expect(result).to_have_text("β · U+03B2 · bytes [121, 141)")
        expect(mark).to_have_text("<0021> <0023> <03B1>")
        self.page.fill("#cmapCode", "0041")
        expect(result).to_contain_text("e\u0301 · U+0065 U+0301")
        expect(mark).to_have_text("<00650301>")
        self.page.fill("#cmapCode", "0007")
        expect(result).to_contain_text("🚀 · U+1F680")
        expect(mark).to_have_text("<0007> <D83DDE80>")
        for code, message in [("00a1", "Unmapped"), ("07", "Outside codespace"), ("x", "Enter")]:
            self.page.fill("#cmapCode", code)
            expect(result).to_contain_text(message)
            expect(mark).to_have_count(0)
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_text_runs_from_stream(self):
        self.page.set_viewport_size({"width": 320, "height": 720})
        self.get("#textRuns summary").click()
        expect(self.get("#runText")).to_have_text("αfi ★")
        buttons = self.get("#runPieces button")
        expect(buttons).to_have_text(["α", "fi", "Adjustment", "Empty", "Space", "★"])
        for i, (source, detail) in enumerate([
            (r"(A\041)", "Code 41 · Bytes [16, 23)"),
            (r"(A\041)", "Code 21 · Bytes [16, 23)"),
            ("-2.5", "Adjustment · Bytes [24, 28)"),
            ("<>", "Empty · Bytes [29, 31)"),
            ("<00>", "Code 00 · Bytes [32, 36)"),
            ("(!)", "Code 21 · Bytes [49, 52)"),
        ]):
            buttons.nth(i).click()
            expect(self.get("#runSource mark")).to_have_text(source)
            prefix = "Run 2 · Font 9" if i == 5 else "Run 1 · Font 7"
            expect(self.get("#runDetail")).to_have_text(f"{prefix} · {detail}")

    def test_winansi_price(self):
        self.page.set_viewport_size({"width": 320, "height": 720})
        self.page.click("#winansi summary")
        expect(self.get("#winSource mark")).to_have_text("7F")
        self.assertEqual(self.get("#winText").text_content(), "“Café” • 5\u00a0€")
        buttons = self.get("#winCodes button")
        expect(buttons).to_have_count(12)
        for i, code, point in [(4, "E9", "00E9"), (7, "7F", "2022"), (10, "A0", "00A0"), (11, "80", "20AC")]:
            buttons.nth(i).click()
            expect(self.get("#winSource mark")).to_have_text(code)
            expect(self.get("#winDetail")).to_have_text(f"{code} → U+{point} · Bytes [{14+2*i}, {16+2*i})")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_text_after_empty_path(self):
        self.get("#textRuns summary").click()
        self.get("#runExample").select_option("emptyPathRuns")
        expect(self.get("#runText")).to_have_text("α")
        expect(self.get("#runSource")).to_have_text("/F1 9 Tf n n BT (A) Tj ET")
        expect(self.get("#runSource mark")).to_have_text("(A)")
        expect(self.get("#runDetail")).to_have_text("Run 1 · Font 7 · Code 41 · Bytes [16, 19)")

    def test_text_after_empty_stroke(self):
        self.get("#textRuns summary").click()
        self.get("#runExample").select_option("emptyStrokeRuns")
        expect(self.get("#runText")).to_have_text("α")
        expect(self.get("#runSource")).to_have_text("/F1 9 Tf S S BT (A) Tj ET")
        expect(self.get("#runSource mark")).to_have_text("(A)")
        expect(self.get("#runDetail")).to_have_text("Run 1 · Font 7 · Code 41 · Bytes [16, 19)")

    def test_identity_h_runs_from_stream(self):
        self.page.set_viewport_size({"width": 320, "height": 720})
        self.get("#textRuns summary").click()
        self.get("#runExample").select_option("identityRuns")
        expect(self.get("#runText")).to_have_text("ﬁsh 🌊")
        buttons = self.get("#runPieces button")
        expect(buttons).to_have_text(["ﬁ", "s", "h", "Adjustment", "Empty", "Space", "🌊"])
        for i, (run, source, detail) in enumerate([
            (1, "<0001>", "Code 0001 · Bytes [15, 21)"),
            (2, "<00 73 0068>", "Code 0073 · Bytes [26, 38)"),
            (2, "<00 73 0068>", "Code 0068 · Bytes [26, 38)"),
            (2, "-25", "Adjustment · Bytes [39, 42)"),
            (2, "<>", "Empty · Bytes [43, 45)"),
            (3, r"(\000 )", "Code 0020 · Bytes [50, 57)"),
            (4, "<8140>", "Code 8140 · Bytes [64, 70)"),
        ]):
            buttons.nth(i).click()
            expect(self.get("#runSource mark")).to_have_text(source)
            expect(self.get("#runDetail")).to_have_text(f"Run {run} · Font 11 · {detail}")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.get("#runExample").select_option("simpleRuns")
        expect(self.get("#runText")).to_have_text("αfi ★")
        expect(buttons).to_have_count(6)

    def test_runs_restore_identity_h_after_graphics_state(self):
        self.get("#textRuns summary").click()
        stream = "/f-1-1 9 Tf q 0 0 4 5 re W* n 1 0 0 rg /G gs BT /F1 8 Tf (A) Tj ET Q BT <0001> Tj ET"
        self.page.evaluate("input => samples.identityRuns = btoa(input)", stream)
        self.get("#runExample").select_option("identityRuns")
        expect(self.get("#runText")).to_have_text("αﬁ")
        for i, source, detail in [(0, "(A)", "Run 1 · Font 7 · Code 41 · Bytes [57, 60)"),
                                  (1, "<0001>", "Run 2 · Font 11 · Code 0001 · Bytes [72, 78)")]:
            self.get("#runPieces button").nth(i).click()
            expect(self.get("#runSource mark")).to_have_text(source)
            expect(self.get("#runDetail")).to_have_text(detail)

    def test_extraction_tracks_font_and_source(self):
        self.page.set_viewport_size({"width": 320, "height": 720})
        self.assertEqual(self.get("#fontText").text_content(), "山fi 🚲")
        buttons = self.get("#fontPieces button")
        expect(buttons).to_have_text(["山", "Position", "fi", "Space", "🚲"])
        for i, (source, detail) in enumerate([
            ("8140", "/East · U+5C71"), ("-350", "Position adjustment"),
            ("21", "/East · U+0066 U+0069"), ("7E", "/East · U+0020"), ("!", "/West · U+1F6B2"),
        ]):
            buttons.nth(i).click()
            expect(self.get("#fontStream mark")).to_have_text(source)
            expect(self.get("#fontDetail")).to_contain_text(detail)
            if i != 1:
                objects = "Font 2 0 R → ToUnicode 5 0 R" if i == 4 else "Font 1 0 R → ToUnicode 4 0 R"
                expect(self.get("#fontDetail")).to_contain_text(objects)
            self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_guided_playback_on_small_screen(self):
        self.page.set_viewport_size({"width": 320, "height": 720})
        expect(self.get("#headline")).to_have_text("How a PDF says hello")
        expect(self.get(".part")).to_have_text(
            ["BT", "/F1", "18", "Tf", "72", "720", "Td", "(Hello, Blood!)", "Tj", "ET"]
        )
        self.assertTrue(self.get("#paper img").evaluate("img => img.naturalWidth > 0"))
        self.page.select_option("#speed", "2")
        self.page.click("#play")
        expect(self.get("#playText")).to_have_text("Pause")
        expect(self.get("#stage")).to_have_text("Reading bytes", timeout=6000)
        self.page.click("#play")
        expect(self.get("#playText")).to_have_text("Play")
        expect(self.get("#focus small")).to_have_text(["Regular", "Regular", "Whitespace"])
        self.page.click("#nextStep")
        expect(self.get("#focus b")).to_have_text(["B", "T", "BT"])
        self.page.click("#previousStep")
        expect(self.get("#stage")).to_have_text("Reading bytes")
        for index in range(10):
            self.get("#steps button").nth(index).click()
            self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            if index == 4:
                expect(self.get(".lit")).to_have_text(["/F1", "18", "Tf"])
                expect(self.get("#focus b")).to_have_text(["/F1", "/F#31", "46 31"])
                expect(self.get("#focus small")).to_have_text(["Page [3, 6)", "Example [0, 5)", "Name (hex)"])
            if index == 6:
                expect(self.get(".lit")).to_have_text(["(Hello, Blood!)"])
                expect(self.get("#focus b")).to_have_text("Hello, Blood!")
                expect(self.get("#focus small")).to_have_text("13 decoded bytes")
        expect(self.get("#playText")).to_have_text("Replay")
        expect(self.get("#nextStep")).to_be_disabled()
        self.page.click("#play")
        expect(self.get("#stepNumber")).to_have_text("Step 2 of 10")
        self.page.click('[data-view="race"]')
        self.page.click('[data-view="tour"]')
        expect(self.get("#playText")).to_have_text("Play")

    def test_stream_ranges_link_to_the_original_bytes(self):
        self.page.click("#sources summary")
        links = self.get("#sources button")
        expect(links).to_have_text(["Unfiltered · bytes 379–422 → 44 decoded · next 433 · object ends at 440",
                                   "FlateDecode · bytes 400–451 → 44 decoded · next 462 · object ends at 469"])
        for index, (sample, start, value) in enumerate([("file", 379, "42"), ("flate", 400, "78")]):
            links.nth(index).click()
            expect(self.get("#examples")).to_have_value(sample)
            expect(self.get("#position")).to_have_text(f"Byte {start}")
            expect(self.get("#highlight mark")).to_have_text(value)
            self.page.click('[data-view="tour"]')
        self.inject_fault("347, 1, bytes.length", "347, 1, bytes.length - 1")
        expect(self.get("#error")).to_contain_text("Blood rejected the sample stream")
        expect(self.get("#play")).to_be_disabled()

    def test_assembled_instructions_highlight_their_source(self):
        for step, parts, span in [
            (3, ["BT"], "0–1"),
            (4, ["/F1", "18", "Tf"], "3–11"),
            (5, ["72", "720", "Td"], "13–21"),
            (7, ["(Hello, Blood!)", "Tj"], "23–40"),
            (8, ["ET"], "42–43"),
        ]:
            self.get("#steps button").nth(step).click()
            expect(self.get(".lit")).to_have_text(parts)
            expect(self.get("#byteCount")).to_have_text("Bytes " + span)

        # Swapping the emitted name and size must stop the lesson even
        # when the original scanner marks are still correct.
        self.inject_fault("instructions = readInstructions(offsets);",
                          "offsets[2] = 7; offsets[3] = 3; instructions = readInstructions(offsets);")
        expect(self.get("#error")).to_contain_text("Unexpected instruction offset.")
        expect(self.get("#play")).to_be_disabled()

    def test_saved_matrices_follow_blood_offsets(self):
        self.page.set_viewport_size({"width": 360, "height": 800})
        self.page.click("#matrices summary")
        buttons = self.get("#matrixOps button")
        expect(buttons).to_have_text(["q", "cm", "re", "W", "n", "BT", "Tm", "TL", "ET", "Q", "rg", "K"])
        for index, span, source in [
            (1, "Bytes 2–16", "2 0 0 3 17 9 cm"),
            (2, "Bytes 18–29", "0 0 40 20 re"),
            (3, "Byte 31", "W"), (4, "Byte 33", "n"),
            (6, "Bytes 38–51", "1 0 0 1 8 4 Tm"),
            (0, "Byte 0", "q"), (7, "Bytes 53–57", "14 TL"), (9, "Byte 62", "Q"),
            (10, "Bytes 64–71", "0 1 0 rg"), (11, "Bytes 73–81", "1 0 0 1 K"),
        ]:
            buttons.nth(index).click()
            expect(self.get("#matrixSource mark")).to_have_text(source)
            expect(self.get("#matrixReading")).to_contain_text(span + " ·")
            if source == "W":
                expect(self.get("#matrixReading")).to_contain_text("still pending")
            if source == "n":
                expect(self.get("#matrixReading")).to_contain_text("without painting")
            self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.inject_fault("const groups = readInstructions(offsets, items);",
                          "offsets[8] = 13; const groups = readInstructions(offsets, items);")
        expect(self.get("#error")).to_contain_text("Unexpected instruction offset.")

    def test_pending_clip_rejects_colour_before_termination(self):
        self.inject_fault("matrices: decode(samples.matrices)",
                          'matrices: encoder.encode("0 0 40 20 re W 0 1 0 rg n")')
        expect(self.get("#error")).to_contain_text("Invalid text instructions.")
        expect(self.get("#play")).to_be_disabled()

    def test_file_input_and_limits(self):
        self.page.click('[data-view="explore"]')
        self.page.set_input_files("#upload", ROOT / "fixtures/synthetic/hello.pdf")
        expect(self.get("#length")).to_have_text("624 bytes")
        expect(self.get("#glyph")).to_have_text("%")
        expect(self.get("#source")).to_be_hidden()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "limit.pdf"
            with path.open("wb") as file:
                file.truncate(8 * 1024 * 1024)
            self.page.set_input_files("#upload", path)
            expect(self.get("#whitespace")).to_have_text("8,388,608")
            with path.open("ab") as file:
                file.write(b"!")
            self.page.set_input_files("#upload", path)
            expect(self.get("#error")).to_contain_text("8 MiB")
            expect(self.get("#length")).to_have_text("8,388,608 bytes")
        self.page.click("#clear")
        expect(self.get("#length")).to_have_text("44 bytes")

    def test_decoded_page_links_and_raw_round_trip(self):
        self.page.set_viewport_size({"width": 360, "height": 800})
        self.page.click('[data-view="explore"]')
        for pdf, size in [("hello.pdf", 624), ("hello-flate.pdf", 653)]:
            self.page.set_input_files("#upload", ROOT / "fixtures/synthetic" / pdf)
            expect(self.get("#length")).to_have_text(f"{size} bytes")
            self.page.click("#rootOffset")
            raw_position = self.get("#position").inner_text()
            self.page.click("#inspectPage", timeout=1500)
            expect(self.get("#length")).to_have_text("44 bytes")
            expect(self.get("#xref")).to_be_hidden()
            expect(self.get("#filesize")).to_contain_text("Blood · Page 1 of 1 · 3 0 R")
            expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
            expect(self.get("#pageTextLinks button")).to_contain_text("WinAnsi · Decoded [23, 38)")
            span = "[379, 423)" if size == 624 else "[400, 452)"
            expect(self.get("#pageSources button")).to_have_text(f"5 0 R · Decoded [0, 44) → file {span}")
            expect(self.get("#contentTokens small")).to_have_text([
                "Operator [0, 2)", "Name [3, 6)", "Integer [7, 9)", "Operator [10, 12)",
                "Integer [13, 15)", "Integer [16, 19)", "Operator [20, 22)",
                "Literal [23, 38)", "Operator [39, 41)", "Operator [42, 44)",
            ])
            self.get("#contentTokens button").nth(7).click()
            expect(self.get("#position")).to_have_text("Byte 23")
            expect(self.get("#glyph")).to_have_text("(")
            self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            self.page.click("#inspectPage")
            expect(self.get("#length")).to_have_text(f"{size} bytes")
            expect(self.get("#position")).to_have_text(raw_position)
            expect(self.get("#contentLesson")).to_be_hidden()
            expect(self.get("#xref")).to_be_visible()

    def document_pdf(self, *streams):
        kids = b" ".join(b"%d 0 R" % (3 + 2 * i) for i in range(len(streams)))
        objects = [
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/MediaBox[0 0 100 100]/Resources<</Font<</F<</Type/Font/Subtype/Type1"
            b"/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>>>>>/Count %d/Kids[%s]>>" % (len(streams), kids),
        ]
        for stream in streams:
            objects.extend([b"<</Type/Page/Parent 2 0 R/Contents %d 0 R>>" % (len(objects) + 2), stream])
        return classic_pdf(objects)

    def test_entire_pdf_download_from_race(self):
        raw = self.document_pdf(payload(b"BT /F 9 Tf (First) Tj ET"), payload(b""),
                                payload(b"BT /F 9 Tf <4180> Tj ET"))
        self.page.set_input_files("#raceUpload", {"name": "Three.PDF", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractRace").click(timeout=5000)
        expect(self.get("#documentStatus")).to_contain_text("3 of 3 pages")
        expect(self.get("#documentStatus")).to_contain_text("1 without text")
        expect(self.get("#documentStatus")).to_contain_text("Scanned pages need OCR")
        expected = "First\n\f\n\n\f\nA€"
        self.assertEqual(self.get("#documentValue").text_content(), expected)
        with self.page.expect_download() as download:
            self.get("#downloadText").click()
        self.assertEqual(download.value.suggested_filename, "Three.txt")
        self.assertEqual(download.value.path().read_bytes(), expected.encode())
        self.page.check("#allowHybrid")
        expect(self.get("#downloadText")).to_be_hidden()
        self.assertEqual(self.get("#documentValue").text_content(), "")

    def test_entire_pdf_partial_pages(self):
        raw = self.document_pdf(payload(b"", b"/F (external)"), payload(b"BT /Absent 9 Tf (X) Tj ET"),
                                payload(b"BT /F 9 Tf <4101> Tj ET"), payload(b"BT /F 9 Tf (Last) Tj ET"))
        self.page.set_input_files("#upload", {"name": "mixed.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click(timeout=3000)
        expect(self.get("#documentStatus")).to_contain_text("4 of 4 pages")
        expect(self.get("#documentIssues li")).to_contain_text(["Page 1", "Page 2", "Page 3"])
        expect(self.get("#documentStatus")).to_contain_text("Incomplete extraction")
        self.assertIn("External streams", self.get("#documentIssues").text_content())
        self.assertIn("unmapped", self.get("#documentIssues").text_content())
        with self.page.expect_download() as download:
            self.get("#downloadText").click()
        self.assertEqual(download.value.suggested_filename, "mixed.partial.txt")
        pages = download.value.path().read_text().split("\n\f\n")
        self.assertEqual(len(pages), 4)
        self.assertIn("Page 1", pages[0])
        self.assertIn("Page 2", pages[1])
        self.assertIn("unmapped", pages[2])
        self.assertTrue(pages[2].endswith("A"))
        self.assertEqual(pages[3], "Last")

    def test_entire_pdf_short_preview_keeps_all_download_bytes(self):
        text = b"x" * 15000
        raw = self.document_pdf(*([payload(b"BT /F 9 Tf (" + text + b") Tj ET")] * 9))
        self.page.set_input_files("#upload", {"name": "long.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#documentStatus")).to_contain_text("Preview shortened", timeout=15000)
        self.assertEqual(len(self.get("#documentValue").text_content()), 128 * 1024)
        with self.page.expect_download() as download:
            self.get("#downloadText").click()
        self.assertEqual(download.value.path().read_bytes(), b"\n\f\n".join([text] * 9))

    def test_text_race_compatible_compact_file(self):
        self.page.goto(OUTPUT.as_uri() + "#text-race")
        expect(self.get("#textMode")).to_have_attribute("aria-pressed", "true")
        self.page.set_input_files("#raceUpload", ROOT / "fixtures/synthetic/hello-compact.pdf")
        expect(self.get("#raceName")).to_have_text("hello-compact.pdf")
        expect(self.get(".blood .raceText")).to_have_text("Hello, Blood!")

    def test_document_indirect_filter(self):
        stream = zlib.compress(b"BT /F 9 Tf (A B) Tj ET")
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F<</Type/Font"
            b"/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>>>>>>>",
            payload(stream, b"/Filter 5 0 R"), b"[/FlateDecode]",
        ])
        file = {"name": "indirect.pdf", "mimeType": "application/pdf", "buffer": raw}
        self.page.set_input_files("#upload", file)
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "A B")
        self.page.goto(OUTPUT.as_uri() + "#text-race")
        self.page.set_input_files("#raceUpload", file)
        expect(self.get(".blood .raceText")).to_have_text("A B")

    def test_document_indirect_null_decode_parameters_on_pages_and_forms(self):
        data = zlib.compress(b"BT /F1 12 Tf (AB) Tj ET")
        for form in (False, True):
            with self.subTest(form=form):
                fields = b"/Filter 6 0 R/DecodeParms 7 0 R"
                if form:
                    fields += b"/Subtype/Form/BBox[0 0 100 100]/Resources<</Font<</F1 5 0 R>>>>"
                objects = [
                    b"<</Type/Catalog/Pages 2 0 R>>",
                    b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
                    b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</XObject<</X 8 0 R>>/Font<</F1 5 0 R>>>>>>"
                    if form else b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
                    payload(b"/X Do") if form else payload(data, fields),
                    b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>",
                    b"/FlateDecode", b"null",
                ]
                if form:
                    objects.append(payload(data, fields))
                file = {"name": f"parameters-{form}.pdf", "mimeType": "application/pdf", "buffer": classic_pdf(objects)}
                self.page.set_input_files("#upload", file)
                self.get("#extractAll").click()
                expect(self.get("#downloadText")).to_be_visible()
                self.assertEqual(self.get("#documentValue").text_content(), "AB")

    def test_document_outside_named_codes(self):
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F<</Type/Font"
            b"/Subtype/Type1/BaseFont/Helvetica/Encoding<</Differences[2/angbracketleft/angbracketright 65/X]>>"
            b"/ToUnicode 5 0 R>>>>>>>>",
            payload(b"BT /F 9 Tf <024103> Tj ET"),
            payload(b"begincmap 1 begincodespacerange <41><41> endcodespacerange "
                    b"1 beginbfchar <41><005A> endbfchar endcmap"),
        ])
        self.page.set_input_files("#upload", {"name": "partial-map.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "⟨Z⟩")

    def test_document_omitted_self_and_adjustment_cell(self):
        source = (b"/F 9 Tf /P<</MCID 0>>BDC q 1 2 3 4 re W n "
                  b"BT 1 0 0 1 1 2 Tm [-250] TJ ET EMC Q BT(Recovered)Tj ET")
        objects = [
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F<</Type/Font"
            b"/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>>>>>>>",
            payload(source),
        ]
        raw = classic_pdf(objects).split(b"xref\n", 1)[0]
        rows = bytes(4) + b"".join(b"\x01" + raw.index(b"%d 0 obj" % i).to_bytes(3, "big")
                                  for i in range(1, 5))
        offset = len(raw)
        raw += b"5 0 obj\n" + payload(zlib.compress(rows),
                b"/Type/XRef/Size 6/Root 1 0 R/Index[0 5]/W[1 3 0]/Filter/FlateDecode")
        raw += b"\nendobj\nstartxref\n%d\n%%%%EOF\n" % offset
        self.page.set_input_files("#upload", {"name": "compact.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        expect(self.get("#documentValue")).to_have_text("Recovered")

    def test_document_sparse_stream_updates(self):
        raw = self.document_pdf(payload(b"BT /F 9 Tf (Original) Tj ET")).split(b"xref\n", 1)[0]
        previous = len(raw)
        offsets = [raw.index(b"%d 0 obj" % i) for i in range(1, 5)] + [previous]
        rows = bytes(4) + b"".join(b"\x01" + offset.to_bytes(2, "big") + b"\0" for offset in offsets)
        raw += b"5 0 obj\n" + payload(rows, b"/Type/XRef/Size 6/Root 1 0 R/W[1 2 1]")
        raw += b"\nendobj\nstartxref\n%d\n%%%%EOF\n" % previous
        # Both saves replace the page stream and leave a new number unused.
        for number, word in ((7, b"Earlier"), (9, b"Latest")):
            address = len(raw)
            raw += b"4 0 obj\n" + payload(b"BT /F 9 Tf (" + word + b") Tj ET") + b"\nendobj\n"
            at = len(raw)
            rows = b"".join(b"\x01" + offset.to_bytes(3, "big") for offset in (address, at))
            fields = (b"/Type/XRef/Size %d/Root 1 0 R/Prev %d/Index[4 1 %d 1]/W[1 3 0]"
                      % (number + 1, previous, number))
            raw += b"%d 0 obj\n" % number + payload(rows, fields) + b"\nendobj\nstartxref\n%d\n%%%%EOF\n" % at
            previous = at
        self.page.set_input_files("#upload", {"name": "saves.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        expect(self.get("#documentValue")).to_have_text("Latest")
        self.get("#usePageSettings").check()
        self.get("#allowCompactObjectZero").check()
        self.get("#extractAll").click()
        expect(self.get("#documentStatus")).to_contain_text("malformed")
        expect(self.get("#documentValue")).to_be_empty()

    def test_document_rgb_adjustment_cell(self):
        source = (b"/F 9 Tf /Span<</MCID 5/Lang(en)>>BDC q 1 2 3 4 re W* n BT "
                  b"1 0 0 1 1 2 Tm 0 .5 1 rg [-250] TJ ET Q EMC BT(Label)Tj ET")
        raw = self.document_pdf(payload(source))
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        start = raw.index(source)
        expect(self.get("#pageSources button")).to_have_text(
            f"4 0 R · Decoded [0, {len(source)}) → file [{start}, {start + len(source)})")
        expect(self.get("#pageTextStatus")).to_contain_text("Unicode unavailable")
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        expect(self.get("#documentValue")).to_have_text("Label")

    def test_document_adjacent_empty_flate_form(self):
        self.page.click('[data-view="explore"]')
        source = b"/X Do /X Do BT /F 9 Tf (Complete) Tj ET"
        resources = (b"<</XObject<</X 4 0 R>>/Font<</F<</Type/Font/Subtype/Type1"
                     b"/BaseFont/Courier/Encoding/WinAnsiEncoding>>>>>>")
        raw = split_page(b"/Length 4/Subtype/Form/BBox[0 0 1 1]/Filter/FlateDecode",
                         first=b"\x48\x89\x03\x00", refs=b"6 0 R", sixth=payload(source), resources=resources)
        self.open_for_inspection(raw)
        offset = raw.index(source)
        expect(self.get("#pageSources button")).to_have_text(
            f"6 0 R · Decoded [0, {len(source)}) → file [{offset}, {offset + len(source)})")
        expect(self.get("#pageTextStatus")).to_contain_text("Couldn’t decode a form XObject")
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "Complete")

    def test_document_visits_the_last_large_form_binding(self):
        bindings = b"".join(b"/Pt%d 6 0 R" % i for i in range(4096))
        form = b"/Type/XObject/Subtype/Form/BBox[0 0 100 100]"
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</XObject<</Plot 5 0 R>>"
            b"/Font<</F<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>>>>>>>",
            payload(b"/F 9 Tf /Plot Do"),
            payload(b"/Pt4095 Do", form + b"/Resources<</XObject<<" + bindings + b">>>>"),
            payload(b"BT(Point)Tj ET", form),
        ])
        self.page.set_input_files("#upload", {"name": "plot.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        expect(self.get("#documentValue")).to_have_text("Point")

    def test_document_reencoded_cff(self):
        # Original empty-outline CFFs. The two 1F codes have different
        # meanings in their respective font dictionaries.
        italic = bytes.fromhex(
            "01000401 0001010116 4142434445462b43616c696272692d4974616c6963 "
            "0001010111 f81d0c15 f81e0c16 1c00600f 1c006511 0004010105091624 "
            "67343135 67343237 2f465354797065203820646566 43616c696272692d4974616c6963 "
            "0000 0001870188 000301010203040e0e0e"
        )
        symbol = bytes.fromhex(
            "01000401 0001010110 4142434445462b53796d626f6c4d54 "
            "0001010115 f81c0c15 f81d0c16 1c00530f 1c005610 1c005911 0003010105121a "
            "67313133 2f465354797065203820646566 53796d626f6c4d54 "
            "0000 000187 0001b0 0002010102030e0e"
        )
        source = b"BT /I 9 Tf [(A)<1F>(c 20)] TJ /S 9 Tf <1F> Tj ET"
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</I 5 0 R/S 6 0 R>>>>>>",
            payload(source),
            b"<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+Calibri-Italic"
            b"/Encoding<</BaseEncoding/WinAnsiEncoding/Differences[31/g427]>>"
            b"/FontDescriptor<</Type/FontDescriptor/FontName/ABCDEF+Calibri-Italic/Flags 32/FontFile3 7 0 R>>>>",
            b"<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+SymbolMT/Encoding<</Differences[31/g113]>>"
            b"/FontDescriptor<</Type/FontDescriptor/FontName/ABCDEF+SymbolMT/Flags 4/FontFile3 8 0 R>>>>",
            payload(italic, b"/Subtype/Type1C"),
            payload(symbol, b"/Subtype/Type1C"),
        ])
        self.page.set_input_files("#upload", {"name": "attic.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "Attic 20°")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextStatus")).to_contain_text("2 unmapped codes")
        links = self.get("#pageTextLinks button")
        for index, start in ((1, source.index(b"<1F>")), (3, source.rindex(b"<1F>"))):
            expect(links.nth(index)).to_contain_text(f"Unmapped · Decoded [{start}, {start + 4})")

    def test_document_page_image_bindings(self):
        # Original example. An escaped name at the end resolves a Form.
        names = b"".join(b"/Tile%d 5 0 R" % i for i in range(1024))
        paints = b"".join(b"/Tile%d Do " % i for i in reversed(range(1024)))
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]"
            b"/Resources<</XObject<<" + names + b"/Late 6 0 R>>"
            b"/Font<</F<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>>>>>>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R>>",
            payload(b"/F 9 Tf " + paints + b"/L#61te Do"),
            payload(b"x", b"/Subtype/Image/Width 1/Height 1/ImageMask true"),
            payload(b"BT(Caption)Tj ET", b"/Subtype/Form/BBox[0 0 100 100]"),
        ])
        self.page.set_input_files("#upload", {"name": "tiles.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        expect(self.get("#documentValue")).to_have_text("Caption")

    def test_document_radical(self):
        source = b"BT /F 10 Tf [(v)]TJ 0 -5.6 Td [(u)]TJ 0 -6 Td [(u)]TJ 0 -6 Td [(t)]TJ ET"
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F<</Type/Font"
            b"/Subtype/Type1/BaseFont/CMEX10/FirstChar 116/LastChar 118/Widths[1055.6 1055.6 1055.6]"
            b"/Encoding<</Differences[116/radicalbt/radicalvertex/radicaltp]>>>>>>>>>>",
            payload(source),
        ])
        self.page.set_input_files("#upload", {"name": "root.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "√")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        links = self.get("#pageTextLinks button")
        expect(links).to_have_count(4)
        for i, part in enumerate((b"(v)", b"(u)", b"(u)", b"(t)")):
            start = source.index(part, start + 3 if i else 0)
            expect(links.nth(i)).to_contain_text(f"Decoded [{start}, {start + 3})")

    def test_document_math_assembly(self):
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</B<</Type/Font"
            b"/Subtype/Type1/BaseFont/CMEX10/FirstChar 122/LastChar 125/Widths[450 450 450 450]"
            b"/Encoding<</Differences[122/bracehtipdownleft/bracehtipdownright/bracehtipupleft/bracehtipupright]>>>>>>>>>>",
            payload(b"BT /B 10 Tf <7a7d7c7b> Tj 0 -20 Td <7c7b7a7d> Tj ET"),
        ])
        self.page.set_input_files("#upload", {"name": "braces.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "⏞\n⏟")

    def test_document_font_marks(self):
        self.page.click('[data-view="explore"]')
        streams = {c["id"]: c["stream"].encode("ascii") for c in json.loads(
            (ROOT / "tests/specification/content.json").read_text()) if c["id"] in
            ("type3-envelope", "cid-font-marks", "cff-private-latin")}
        cid = bytes.fromhex(
            "01000401000101011d4142434445462b4a616e736f6e546578744c545374642d526f6d616e0001010128"
            "f81bf81c8b0c1e1c01890c151c018a0c161c008a0f1c009311f7070c221c008f0c251c00c00c24000401"
            "01060e1b3041646f62654964656e746974792f4653547970652034206465664a616e736f6e546578744c"
            "545374642d526f6d616e0000000072000100000000000301010224270ef89bf76df7e501e6f7e503f840"
            "f81615e840d72e2e3f3f2e2ed740e8e8d6d6e81e0ef7970e00010101068b1c00ca12"
        )
        latin = bytes.fromhex(
            "0100040100010101204142434445462b48656c7665746963614e6575654c54436f6d2d526f6d616e0001"
            "0101131c018b0c151c018c0c161c007c0f1c0080110006010103070a0d1a326733673131356734306736"
            "382f46535479706520342064656648656c7665746963614e6575654c54436f6d2d526f6d616e00000101"
            "87030005010102030405060e0e0e0e0e"
        )
        mask = bytearray(b"83.06 0 -2 -2 86 60 d1\nq\n87 0 0 62 -2 -2 cm\nBI\n/W 87\n/H 62\n/IM true\n/BPC 1\n/D [1 0]\nID ")
        for row in range(62):
            y = min(row, 61 - row)
            bits = 0
            for x in range(44):
                seam = y - 2 + (y + 2) // 13 <= x <= y + 2 + (y + 6) // 13
                flap = row >= 31 and row - 2 + (row + 1) // 13 <= x <= row + 2 + (row + 5) // 13
                if (x < 4 or y < 4 or seam or flap) and (x or y):
                    bits |= (1 << (87 - x)) | (1 << (x + 1))
            mask.extend(bits.to_bytes(11, "big"))
        mask.extend(b"\nEI\nQ\n")
        for key, objects, expected in [
            ("cid-font-marks", [
                b"<</Type/Font/Subtype/Type0/BaseFont/JansonTextLTStd-Roman-Identity-H/Encoding/Identity-H"
                b"/DescendantFonts[<</Type/Font/Subtype/CIDFontType0/BaseFont/ABCDEF+JansonTextLTStd-Roman"
                b"/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/W[1[259]114[519]]"
                b"/FontDescriptor<</Type/FontDescriptor/FontName/ABCDEF+JansonTextLTStd-Roman/Flags 6/FontFile3 6 0 R>>>>]>>",
                payload(zlib.compress(cid), b"/Subtype/CIDFontType0C/Filter/FlateDecode")], "• •"),
            ("cff-private-latin", [
                b"<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+HelveticaNeueLTCom-Roman"
                b"/FontDescriptor<</Type/FontDescriptor/FontName/ABCDEF+HelveticaNeueLTCom-Roman/Flags 4/FontFile3 6 0 R>>"
                b"/Encoding<</Differences[65/g115/g3/g40/g68/g41/g040]>>>>", payload(latin, b"/Subtype/Type1C")], "[Page 1 · 2 unmapped character codes]\n• Ea"),
            ("type3-envelope", [
                b"<</Type/Font/Subtype/Type3/Name/F9/Resources<</ProcSet[/PDF/ImageB]>>"
                b"/FontMatrix[.01204 0 0 .01204 0 0]/FontBBox[-2 -2 86 60]/FirstChar 0/LastChar 0"
                b"/Widths 6 0 R/Encoding 7 0 R/CharProcs 8 0 R>>", b"[83.06]",
                b"<</Type/Encoding/Differences[0/a0]>>", b"<</a0 9 0 R>>",
                payload(zlib.compress(mask), b"/Filter/FlateDecode")], "✉✉"),
        ]:
            source = streams[key]
            raw = classic_pdf(identity_objects(source, b"")[:4] + objects)
            self.open_for_inspection(raw)
            offset = raw.index(source)
            expect(self.get("#pageSources button")).to_have_text(
                f"4 0 R · Decoded [0, {len(source)}) → file [{offset}, {offset + len(source)})")
            self.get("#extractAll").click()
            expect(self.get("#downloadText")).to_be_visible()
            self.assertEqual(self.get("#documentValue").text_content(), expected, key)

    def test_document_type3_scaled_hyphen(self):
        # A GID-shaped name alone is ambiguous. The complete drawing matches.
        name = b"ABCDEF+TimesNewRomanPSMT"
        drawing = b" 333 0 41 188 293 261 d1\n41 261 m\n293 261 l\n293 188 l\n41 188 l\n41 261 l\nh\nf\n"
        font = (b"<</Type/Font/Subtype/Type3/BaseFont/" + name + b"/FontDescriptor 5 0 R"
                b"/FontBBox[-600 -330 2100 1100]/FontMatrix[.001 0 0 .001 0 0]"
                b"/FirstChar 40/LastChar 43/Widths 6 0 R/CharProcs 7 0 R"
                b"/Encoding<</Type/Encoding/Differences[40/uni00000010 43/uni00000011]>>>>")
        source = b"BT /F 9 Tf <2828> Tj ET"
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Kids[3 0 R]/Count 1/MediaBox[0 0 100 100]/Resources<</Font<</F" + font + b">>>>>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R>>", payload(source),
            b"<</Type/FontDescriptor/FontName/" + name + b"/Flags 32/FontBBox[-600 -330 2100 1100]>>",
            b"[333 0 0 250]", b"<</uni00000010 8 0 R/uni00000011 8 0 R>>", payload(drawing),
        ])
        self.page.set_input_files("#upload", {"name": "hyphen.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "--")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        start = raw.index(source)
        expect(self.get("#pageSources button")).to_contain_text(f"file [{start}, {start + len(source)})")

    def test_document_type3_evidence(self):
        self.page.click('[data-view="explore"]')
        streams = {case["id"]: case["stream"].encode("latin-1")
                   for case in json.loads((ROOT / "tests/specification/content.json").read_text())}
        # Independent transcriptions of the CC BY drawings in docs/page-text.md.
        rows = (bytes.fromhex("fffffc7fff fffff07fff ffffc07fff fffe007fff fff0087fff 0000387fff")
                + bytes.fromhex("0001f87fff") * 2 + bytes.fromhex("ffe1f87fff") * 43
                + bytes.fromhex("ffe1f07fff ff80003fff") + bytes.fromhex("800000001f") * 3)
        mask = (b"50 0 8 -1 43 55 d1\nq\n35 0 0 56 8 -1 cm\nBI\n/W 35\n/H 56\n/IM true\n/BPC 1\nID "
                + rows + b"\nEI\nQ")
        four = b"1024 0 32 0 953 1384 d1\n0.01 0 0 0.01 0 0 cm\n"
        for path in [[(953, 500), (953, 358), (771, 358), (771, 0), (606, 0), (606, 358),
                      (32, 358), (32, 486), (661, 1384), (771, 1384), (771, 500)],
                     [(606, 500), (606, 1173), (130, 500)]]:
            for i, (x, y) in enumerate(path + path[:1]):
                four += b"%d %d %s\n" % (100 * x, 100 * y, b"l" if i else b"m")
        four += b"f*\n"
        cmap = (b"begincmap 1 begincodespacerange <00><ff> endcodespacerange "
                b"1 beginbfchar <00><0058> endbfchar endcmap")
        for case, font, encoding, a, b, expected in [
            ("type3-named-gap", b"/FontBBox[0 0 500 700]/FontMatrix[.001 0 0 .001 0 0]"
             b"/FirstChar 0/LastChar 1/Widths[500 500]/CharProcs<</minus 7 0 R/one 7 0 R>>/ToUnicode 8 0 R",
             b"/BaseEncoding/WinAnsiEncoding/Differences[0/minus/one]", payload(b"500 0 d0 200 0 100 700 re f"),
             payload(cmap), "X1"),
            ("type3-outlines", b"/FontBBox[-1164 -628 4190 2129]/FontMatrix[.004883 0 0 .004883 0 0]"
             b"/FirstChar 0/LastChar 1/Widths[512 1024]/CharProcs<</uni00000003 7 0 R/uni00000017 8 0 R>>",
             b"/BaseEncoding/WinAnsiEncoding/Differences[0/uni00000003/uni00000017/uni00000003]",
             payload(b"512 0 0 0 0 0 d1\n0.01 0 0 0.01 0 0 cm\n"), payload(zlib.compress(four), b"/Filter/FlateDecode"), "4 4"),
            ("type3-image-mask", b"/FontBBox[8 -1 43 55]/FontMatrix[.012045 0 0 .012045 0 0]"
             b"/FirstChar 49/LastChar 49/Widths[50]/CharProcs 7 0 R/Resources<</ProcSet[/PDF/ImageB]>>",
             b"/Differences[49/x31]", b"<</x31 8 0 R>>", payload(zlib.compress(mask), b"/Filter/FlateDecode"), "𝟙"),
        ]:
            source = streams[case]
            raw = classic_pdf(identity_objects(source, cmap)[:4] + [
                b"<</Type/Font/Subtype/Type3/Encoding 6 0 R" + font + b">>",
                b"<</Type/Encoding" + encoding + b">>", a, b])
            self.open_for_inspection(raw)
            offset = raw.index(source)
            expect(self.get("#pageSources button")).to_have_text(
                f"4 0 R · Decoded [0, {len(source)}) → file [{offset}, {offset + len(source)})")
            expect(self.get("#pageTextStatus")).to_contain_text("unmapped code")
            self.get("#extractAll").click()
            expect(self.get("#downloadText")).to_be_visible()
            self.assertEqual(self.get("#documentValue").text_content(), expected)

    def test_document_bookmaster_gap(self):
        data = bytes.fromhex(
            "01000401 000101010b 426f6f6b4d6173746572 000101010e f81c0c16 cc0f ca10 cf11 8bd712 "
            "000201010913 534d353930303030 426f6f6b4d6173746572 0000 0000 000187 000201010203 0e0e"
        )
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F<</Type/Font"
            b"/Subtype/Type1/BaseFont/BookMaster/Encoding<</Differences[1/SM590000/SM590000/SM590000]>>"
            b"/FontDescriptor<</Type/FontDescriptor/FontName/BookMaster/Flags 6/FontFile3 6 0 R>>"
            b"/ToUnicode 5 0 R>>>>>>>>",
            payload(b"BT /F 9 Tf <020301> Tj ET"),
            payload(b"begincmap 1 begincodespacerange <02><03> endcodespacerange "
                    b"1 beginbfchar <02><0058> endbfchar endcmap"),
            payload(data, b"/Subtype/Type1C"),
        ])
        self.page.set_input_files("#upload", {"name": "bookmaster.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "X►►")

    def test_document_lines_keep_words_separate(self):
        raw = self.document_pdf(payload(b"BT /F 9 Tf 12 TL (Now) Tj T* (he) Tj (re) Tj ET"))
        self.page.set_input_files("#upload", {"name": "lines.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "Now\nhere")

    def test_document_lines_in_scaled_reflections(self):
        stream = b" ".join(
            b"q .8 0 0 -.8 %d %d cm BT 14 0 0 -14 0 0 Tm /F 1 Tf [(%s)] TJ ET Q" % position
            for position in [(5, 90, b"Alpha"), (5, 71, b"B"), (70, 71, b"C"), (78, 71, b"D")]
        )
        raw = self.document_pdf(payload(stream))
        self.page.set_input_files("#upload", {"name": "frames.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "Alpha\nB\tCD")

    def test_entire_pdf_long_page_without_inspection_records(self):
        text = b"0123456789" * 4000
        raw = self.document_pdf(payload(b"BT /F 9 Tf (" + text + b") Tj ET"))
        self.page.set_input_files("#upload", {"name": "wide.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#documentValue")).to_have_text(text.decode(), timeout=10000)

    def test_opening_profile_exact_version_and_repeated_siblings(self):
        greeting = (ROOT / "fixtures/synthetic/hello-linearized.pdf").read_bytes()
        real = greeting.replace(b"1 /L 1212 /H", b"1.0/L 1212/H")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(real)
        self.page.check("#allowLinearized")
        self.page.click("#inspectPage")
        expect(self.get("#pageSources button")).to_have_text("7 0 R · Decoded [0, 44) → file [926, 970)")
        expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")

        a = payload(b"BT /F 9 Tf (A) Tj ET")
        b = payload(b"BT /F 9 Tf (B) Tj ET")
        raw = self.document_pdf(a, b, b"null").replace(b"5 0 R 7 0 R]", b"5 0 R 3 0 R]")
        self.open_for_inspection(raw.replace(b"65535 f", b"65536 f"))
        expect(self.get("#error")).to_contain_text("malformed PDF")
        self.get("#extractAll").click()
        expect(self.get("#documentStatus")).to_contain_text("3 of 3 pages")
        self.assertEqual(self.get("#documentValue").text_content(), "A\n\f\nB\n\f\nA")

    def test_entire_pdf_options_and_view_change(self):
        self.page.set_input_files("#upload", ROOT / "fixtures/synthetic/hello-compact.pdf")
        self.get("#extractAll").click()
        expect(self.get("#documentValue")).to_have_text("Hello, Blood!")
        expect(self.get("#allowCompactObjectZero")).not_to_be_checked()
        self.get("#usePageSettings").check()
        expect(self.get("#downloadText")).to_be_hidden()
        self.get("#extractAll").click()
        expect(self.get("#documentStatus")).to_contain_text("malformed")
        self.page.check("#allowCompactObjectZero")
        self.get("#extractAll").click()
        expect(self.get("#documentValue")).to_have_text("Hello, Blood!")
        self.page.evaluate("""() => {
          $("extractAll").click();
          if (!documentJob) throw Error("Expected a document read");
          show("tour");
          show("explore");
        }""")
        self.assertTrue(self.page.evaluate("documentJob === null"))
        self.assertIsNone(self.get("#downloadText").get_attribute("href"))
        expect(self.get("#downloadText")).to_be_hidden()
        expect(self.get("#extractAll")).to_be_enabled()

    def test_entire_pdf_cancel_replace_and_invalid(self):
        raw = self.document_pdf(payload(b"BT /F 9 Tf (Secret) Tj ET"))
        self.page.set_input_files("#upload", {"name": "first.pdf", "mimeType": "application/pdf", "buffer": raw})
        expect(self.get("#extractAll")).to_be_enabled(timeout=2000)
        self.page.evaluate("""() => {
          document.getElementById('extractAll').click();
          if (document.getElementById('documentProgress').hidden) throw Error('No progress');
          document.getElementById('cancelExtraction').click();
        }""")
        expect(self.get("#documentStatus")).to_contain_text("Cancelled")
        expect(self.get("#downloadText")).to_be_hidden()
        self.get("#extractAll").click()
        expect(self.get("#documentValue")).to_have_text("Secret")
        self.page.set_input_files("#upload", {"name": "bad.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-bad"})
        expect(self.get("#filename")).to_have_text("bad.pdf")
        self.get("#extractAll").click()
        expect(self.get("#documentStatus")).to_contain_text("malformed")
        expect(self.get("#downloadText")).to_be_hidden()
        self.assertEqual(self.get("#documentValue").text_content(), "")

    def open_for_inspection(self, raw):
        self.page.set_input_files("#upload", {"name": "custom.pdf", "mimeType": "application/pdf", "buffer": raw})
        expect(self.get("#length")).to_have_text(f"{len(raw):,} bytes")
        self.page.click("#inspectPage")

    def test_packed_winansi_after_device_colour(self):
        self.page.click('[data-view="explore"]')
        pdf = bytearray((ROOT / "fixtures/synthetic/hello-packed.pdf").read_bytes())
        pdf[144:188] = b"q BT 0 0 0 rg /F1 18 Tf 24 TL <4180> Tj ET Q"
        self.open_for_inspection(bytes(pdf))
        expect(self.get("#pageTextValue")).to_have_text("A€")
        expect(self.get("#pageTextLinks button")).to_have_text("WinAnsi · Decoded [30, 36) → scalars [0, 2)")
        expect(self.get("#pageSources button")).to_have_text("5 0 R · Decoded [0, 44) → file [144, 188)")

    def test_only_ordinary_objects_may_reuse_free_numbers(self):
        self.page.click('[data-view="explore"]')
        raw = (ROOT / "fixtures/synthetic/hello-reuse.pdf").read_bytes()
        for number, offset in [(7, 441), (8, 459)]:
            with self.subTest(number=number):
                self.open_for_inspection(raw)
                expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
                expect(self.get("#pageSources button")).to_have_text("5 0 R · Decoded [0, 44) → file [379, 423)")
                broken = bytearray(raw)
                broken[offset:offset + 18] = b"% unused number  \n"
                broken[547] = number
                at = 545 + 5 * number
                broken[at:at + 5] = bytes.fromhex("0000090000")
                self.open_for_inspection(bytes(broken))
                for allow in (False, True):
                    if allow:
                        self.page.check("#allowCompactObjectZero")
                        self.page.click("#inspectPage")
                    expect(self.get("#error")).to_contain_text("malformed PDF")
                    expect(self.get("#pageText")).to_be_hidden()
                    expect(self.get("#pageSources")).to_be_hidden()

    def test_page_text_from_a_cross_reference_stream(self):
        self.page.click('[data-view="explore"]')
        for name, offset in [("hello-xref", 379), ("hello-objects", 379), ("hello-packed", 144)]:
            with self.subTest(name=name):
                self.open_for_inspection((ROOT / f"fixtures/synthetic/{name}.pdf").read_bytes())
                expect(self.get("#filesize")).to_contain_text("Blood · Page 1 of 1 · 3 0 R")
                expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
                expect(self.get("#pageSources button")).to_have_text(
                    f"5 0 R · Decoded [0, 44) → file [{offset}, {offset + 44})")
                self.get("#pageSources button").click()
                expect(self.get("#position")).to_have_text(f"Byte {offset}")
        # A wrong catalog slot must clear both the previous text and the source link.
        damaged = bytearray((ROOT / "fixtures/synthetic/hello-packed.pdf").read_bytes())
        damaged[513] = 0
        self.open_for_inspection(bytes(damaged))
        expect(self.get("#error")).to_contain_text("Blood")
        expect(self.get("#pageText")).to_be_hidden()
        expect(self.get("#pageSources")).to_be_hidden()

    def test_tagged_replacement_after_the_last_code_slot(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf (" + b"x" * 16384 + b") Tj /Span<</ActualText(!)>>BDC EMC "
        fonts = b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>>>>>"
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, resources=fonts))
        expect(self.get("#pageTextStatus")).to_have_text("Unicode in content order · 16385 scalars · 1 replacement")
        expect(self.get("#pageTextValue")).to_have_text("x" * 16384 + "!")
        expect(self.get("#pageTextLinks button").last).to_contain_text("scalars [16384, 16385)")

    def test_counted_flate_eol_is_scoped_to_page_inspection(self):
        self.page.click('[data-view="explore"]')
        option = self.get("#flateEol")
        pdf = (ROOT / "fixtures/synthetic/hello-flate.pdf").read_bytes().replace(b"/Length 52", b"/Length 53")
        for ending in (b"\n", b"\r"):
            self.open_for_inspection(pdf[:452] + ending + pdf[453:])
            expect(option).to_have_value("strict")
            expect(self.get("#error")).to_contain_text("malformed stream or filter")
            option.select_option("lines")
            self.page.click("#inspectPage")
            if ending == b"\r":
                expect(self.get("#error")).to_contain_text("malformed stream or filter")
                option.select_option("all")
                self.page.click("#inspectPage")
            expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
            expect(self.get("#pageTextLinks button")).to_have_text("WinAnsi · Decoded [23, 38) → scalars [0, 13)")
            source = self.get("#pageSources button")
            expect(source).to_have_text("5 0 R · Decoded [0, 44) → file [400, 453)")
            source.click()
            expect(self.get("#position")).to_have_text("Byte 400")
            self.page.click("#inspectPage")
            expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
            option.select_option("strict")
            expect(self.get("#pageTextValue")).to_be_empty()
            expect(source).to_have_count(0)
            self.page.click("#inspectPage")
            expect(self.get("#error")).to_contain_text("malformed stream or filter")
            option.select_option("all")
        member = pdf[400:453]
        self.open_for_inspection(split_page(b"/Length 53 /Filter/FlateDecode", b"\r\n", member))
        expect(option).to_have_value("strict")
        expect(self.get("#error")).to_contain_text("malformed stream or filter")
        option.select_option("all")
        self.page.click("#inspectPage")
        expect(self.get("#error")).to_contain_text("malformed stream or filter")
        expect(self.get("#pageText")).to_be_hidden()

    def test_flate_lf_before_eol_requires_explicit_selection(self):
        self.page.click('[data-view="explore"]')
        option = self.get("#flateEol")
        pdf = (ROOT / "fixtures/synthetic/hello-flate.pdf").read_bytes().replace(
            b"/Length 52 /Filter /FlateDecode >>", b"/Length 53/Filter /FlateDecode>>"
        ).replace(b"\nendstream", b"\n\r\nendstream")
        self.open_for_inspection(pdf)
        expect(option).to_have_value("strict")
        expect(self.get("#error")).to_contain_text("malformed stream or filter")
        option.select_option("all")
        self.page.click("#inspectPage")
        expect(self.get("#error")).to_contain_text("malformed stream or filter")
        option.select_option("lf-before-eol")
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
        source = self.get("#pageSources button")
        expect(source).to_have_text("5 0 R · Decoded [0, 44) → file [398, 451)")
        source.click()
        expect(self.get("#position")).to_have_text("Byte 398")
        self.open_for_inspection(pdf[:450] + b" " + pdf[451:])
        expect(option).to_have_value("strict")
        option.select_option("lf-before-eol")
        self.page.click("#inspectPage")
        expect(self.get("#error")).to_contain_text("malformed stream or filter")
        expect(self.get("#pageText")).to_be_hidden()

    def test_tagged_then_compact_then_strict_in_one_session(self):
        self.page.click('[data-view="explore"]')
        option = self.get("#allowCompactObjectZero")
        links = self.get("#pageTextLinks button")
        sources = self.get("#pageSources button")

        # Fill every source slot. The last span ends just before the text header in Wasm.
        _, objects = tagged_page_objects()
        objects.append(payload(b""))
        refs = b"[" + b"7 0 R " * 63 + b"4 0 R]"
        objects[2] = objects[2].replace(b"/Contents 4 0 R", b"/Contents " + refs)
        self.open_for_inspection(classic_pdf(objects))
        expect(option).not_to_be_checked()
        expect(sources).to_have_count(64)
        expect(sources.last).to_contain_text("4 0 R · Decoded [0, 95)")
        expect(self.get("#pageTextValue")).to_have_text("AfiA")
        expect(self.get("#pageTextStatus")).to_contain_text("4 scalars · 1 replacement")
        expect(links).to_have_count(5)
        expect(links.nth(1)).to_have_text("ActualText · Decoded [39, 53) → scalars [1, 3)")

        raw = (ROOT / "fixtures/synthetic/hello-compact.pdf").read_bytes()
        self.open_for_inspection(raw)
        expect(self.get("#error")).to_contain_text("malformed PDF")
        expect(links).to_have_count(0)
        expect(sources).to_have_count(0)
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#filesize")).to_contain_text("Object 0 free, generation 255")
        expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
        expect(self.get("#pageTextStatus")).to_have_text("Unicode in content order · 13 scalars")
        expect(links).to_have_text(["WinAnsi · Decoded [23, 38) → scalars [0, 13)"])
        expect(sources).to_have_text(["5 0 R · Decoded [0, 44) → file [144, 188)"])

        # The same name, object IDs and bytes must not reuse the opt-in or its result.
        self.page.set_input_files("#upload", {"name": "custom.pdf", "mimeType": "application/pdf", "buffer": raw})
        expect(option).not_to_be_checked()
        self.page.click("#inspectPage")
        expect(self.get("#error")).to_contain_text("malformed PDF")
        expect(self.get("#filesize")).not_to_contain_text("generation 255")
        expect(self.get("#pageText")).to_be_hidden()
        expect(self.get("#pageTextValue")).to_be_empty()
        expect(self.get("#pageTextStatus")).to_be_empty()
        expect(links).to_have_count(0)
        expect(sources).to_have_count(0)
        self.open_for_inspection((ROOT / "fixtures/synthetic/mapped.pdf").read_bytes())
        expect(self.get("#pageTextValue")).to_have_text("fi")
        expect(links).to_have_text(["ToUnicode · Decoded [15, 19) → scalars [0, 2)"])
        expect(self.get("#error")).to_be_hidden()

    def test_hybrid_index_links_visible_stream_and_resets(self):
        self.page.click('[data-view="explore"]')
        raw = (ROOT / "fixtures/synthetic/hello-hybrid.pdf").read_bytes()
        option = self.get("#allowHybrid")
        self.open_for_inspection(raw)
        expect(option).not_to_be_checked()
        expect(self.get("#error")).to_contain_text("hybrid file")
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
        expect(self.get("#pageSources button")).to_have_text("5 0 R · Decoded [0, 44) → file [379, 423)")
        self.open_for_inspection(raw)
        expect(option).not_to_be_checked()
        expect(self.get("#error")).to_contain_text("hybrid file")

    def test_hybrid_null_info_keeps_the_original_greeting(self):
        self.page.click('[data-view="explore"]')
        raw = (ROOT / "fixtures/synthetic/hello-hybrid.pdf").read_bytes()
        raw = raw.replace(b"/Length 40>>", b"/Length 40/Info null>>")
        self.open_for_inspection(raw.replace(b"643", b"653").replace(b"883", b"893"))
        expect(self.get("#error")).to_contain_text("hybrid file")
        self.get("#allowHybrid").check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
        expect(self.get("#pageSources button")).to_have_text("5 0 R · Decoded [0, 44) → file [379, 423)")

    def test_saved_indexes_link_the_replacement_stream(self):
        self.page.click('[data-view="explore"]')
        for kind, option, number, size, root, prev in (
            ("linearized", "#allowLinearized", 7, 8, 3, 216),
            ("hybrid", "#allowHybrid", 5, 9, 1, 883),
        ):
            with self.subTest(kind=kind):
                base = (ROOT / f"fixtures/synthetic/hello-{kind}.pdf").read_bytes()
                text = b"BT /F1 18 Tf 72 720 Td (Revised) Tj ET"
                raw = base + b"%d 0 obj\n" % number + payload(text) + b"\nendobj\n"
                start = raw.index(text, len(base))
                raw += (b"xref\n%d 1\n%010d 00000 n \ntrailer\n<</Size %d/Root %d 0 R/Prev %d>>\n"
                        b"startxref\n%d\n%%%%EOF\n") % (number, len(base), size, root, prev, len(raw))
                self.open_for_inspection(raw)
                self.get(option).check()
                self.page.click("#inspectPage")
                expect(self.get("#pageTextValue")).to_have_text("Revised")
                expect(self.get("#pageSources button")).to_have_text(
                    f"{number} 0 R · Decoded [0, 38) → file [{start}, {start + len(text)})")

    def test_document_classic_boundaries_and_unused_empty_map(self):
        cmap = (b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap "
                b"1 begincodespacerange <00><ff> endcodespacerange endcmap "
                b"CMapName currentdict /CMap defineresource pop end end")
        source = b"BT /F 10 Tf /G 10 Tf (Original) Tj ET"
        objects = identity_objects(source, cmap)
        objects[2] = objects[2].replace(b"/F 5 0 R", b"/F 5 0 R/G 7 0 R")
        objects[4] = b"<</Type/Font/Subtype/TrueType/ToUnicode 6 0 R>>"
        objects.append(type3_font_data()[1])
        base = classic_pdf(objects).rstrip(b"\n")
        prev = int(base.splitlines()[-2])
        updated = base + b"4 0 obj\n" + payload(source.replace(b"Original", b"Updated")) + b"\nendobj\n"
        updated += (b"xref\n4 1\n%010d 00000 n \ntrailer\n<</Size 8/Root 1 0 R/Prev %d>>\n"
                    b"startxref\n%d\n%%%%EOF\n") % (len(base), prev, len(updated))
        for raw, answer in [(classic_pdf(objects, leading_lf=True), "Original"), (updated, "Updated")]:
            self.page.set_input_files("#upload", {"name": answer + ".pdf", "mimeType": "application/pdf",
                                                   "buffer": raw})
            self.get("#extractAll").click()
            expect(self.get("#downloadText")).to_be_visible()
            expect(self.get("#documentValue")).to_have_text(answer)

    def test_document_reads_indexed_font_in_an_object_collection(self):
        self.check_collection_font(shared=False)

    def test_document_reads_collection_with_shared_indirect_length(self):
        self.check_collection_font(shared=True)

    def test_collection_shared_null_on_parent(self):
        self.check_collection_font(shared=True, null_parent=True)

    def test_collection_undefined_optional_parent_fields(self):
        self.check_collection_font(shared=True, undefined_parent=True)

    def check_collection_font(self, shared, null_parent=False, undefined_parent=False):
        objects = {
            1: b"<</Type/Catalog/Pages 2 0 R>>",
            2: b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            3: b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F 5 0 R>>>>>>",
            4: payload(b"BT /F 9 Tf (Current) Tj ET"),
            6: payload(b"5 0 <</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>",
                       b"/Type/ObjStm/N 1/First 4/Extends 7 0 R"),
            7: payload(b"8 0 42", b"/Type/ObjStm/N 1/First 4"),
        }
        if shared:
            # Both owners use the same ordinary integer for /Length.
            for owner in (6, 7):
                header, body = objects[owner].split(b">>\nstream\n")
                data = body.removesuffix(b"\nendstream").ljust(80)
                self.assertEqual(len(data), 80)
                objects[owner] = header.split(b"/Length")[0] + b"/Length 9 0 R>>\nstream\n" + data + b"\nendstream"
            objects[9] = b"80"
        xref = 10 if shared else 9
        if null_parent:
            objects[7] = objects[7].replace(b"/Length", b"/F 10 0 R/Extends 10 0 R/Length")
            objects[10] = b"null"
            xref = 11
        if undefined_parent:
            fields = b"/F 9 1 R/FFilter 11 0 R/FDecodeParms 9 1 R/Extends 11 0 R"
            objects[7] = objects[7].replace(b"/Length", fields + b"/Length")
        raw = b"%PDF-1.7\n"
        rows = [b"\0\0\0\xff\xff"]
        for number in range(1, xref + 1):
            if number in (5, 8):
                rows.append(b"\x02\0" + bytes([6 if number == 5 else 7]) + b"\0\0")
            else:
                rows.append(b"\x01" + len(raw).to_bytes(2, "big") + b"\0\0")
                if number != xref:
                    raw += b"%d 0 obj\n" % number + objects[number] + b"\nendobj\n"
        offset = len(raw)
        fields = b"/Type/XRef/Size %d/Root 1 0 R/W[1 2 2]" % (xref + 1)
        raw += b"%d 0 obj\n" % xref + payload(b"".join(rows), fields)
        raw += b"\nendobj\nstartxref\n%d\n%%%%EOF\n" % offset
        self.page.set_input_files("#upload", {"name": "collection.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "Current")

    def test_document_mixed_size_title_and_mapped_list_marker(self):
        source = (b"BT /H 26 Tf 55 95 Td (AB) Tj /T 11 Tf -42 -15 Td (CD) Tj "
                  b"/S 7 Tf 0 -20 Td <0f> Tj /T 11 Tf 10 -1.8 Td (CD) Tj ET")
        mapping = (b"begincmap 1 begincodespacerange <00><ff> endcodespacerange "
                   b"5 beginbfchar <0f><2022> <41><0041> <42><0042> <43><0043> <44><0044> endbfchar endcmap")
        objects = identity_objects(source, mapping)
        objects[2] = objects[2].replace(b"/F 5 0 R", b"/H 5 0 R/T 7 0 R/S 8 0 R")
        objects[4] = b"<</Type/Font/Subtype/Type1/FirstChar 65/LastChar 66/Widths[700 600]/ToUnicode 6 0 R>>"
        objects.append(b"<</Type/Font/Subtype/TrueType/FirstChar 67/LastChar 68/Widths[600 500]/ToUnicode 6 0 R>>")
        objects.append(b"<</Type/Font/Subtype/Type1/FirstChar 15/LastChar 15/Widths[500]/ToUnicode 6 0 R>>")
        raw = classic_pdf(objects)
        self.page.set_input_files("#upload", {"name": "sizes.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "AB\nCD\n• CD")

        # In separate text objects the row pass must keep the title first.
        objects[3] = payload(b"BT /H 26 Tf 55 95 Td (AB) Tj ET BT /T 11 Tf 20 80 Td (CD) Tj ET "
                             b"BT /H 26 Tf 20 50 Td (BA) Tj ET BT /T 11 Tf 30.85 36 Td (DC) Tj ET")
        self.page.set_input_files("#upload", {"name": "titles.pdf", "mimeType": "application/pdf",
                                               "buffer": classic_pdf(objects)})
        self.get("#extractAll").click()
        expect(self.get("#documentValue")).to_have_text("AB\nCD\nBA\nDC", use_inner_text=False)
        self.assertEqual(self.get("#documentValue").text_content(), "AB\nCD\nBA\nDC")

    def test_document_type3_advances(self):
        objects = ts1_objects(b"BT /F 10 Tf 8 80 Td [<88>] TJ /B 10 Tf 9 0 Td (Go) Tj ET")
        objects[2] = objects[2].replace(b"/F 5 0 R", b"/F 5 0 R/B 11 0 R")
        objects.append(type3_font_data()[1])
        self.page.set_input_files("#upload", {"name": "marker.pdf", "mimeType": "application/pdf",
                                               "buffer": classic_pdf(objects)})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "• Go")

    def test_document_encoding_stream_and_figure_replacement(self):
        self.check_encoding_stream(b"/Type/CMap/CMapName/Local", [])

    def test_document_encoding_indirect_metadata_and_null_mode(self):
        self.check_encoding_stream(b"/Type 9 0 R/CMapName 10 0 R/WMode 11 0 R",
                                   [b"/CM#61p", b"/Lo#63al", b"12 0 R", b"null"])

    def test_document_encoding_padded_operands_and_literal_name(self):
        self.check_encoding_stream(b"/Type/CMap/CMapName 9 0 R", [b"/Use#43Map"],
                                   b"/CMapName /UseCMap def /CMapType 01 def /WMode 00 def 01")

    def test_document_encoding_signed_wrapper_and_supplement(self):
        header = (b"/CIDSystemInfo +3 dict dup begin /Registry (Adobe) def /Ordering (Identity) def "
                  b"/Supplement -0 def end def /CMapName /Local def /CMapType 1 def 1")
        self.check_encoding_stream(b"/Type/CMap/CMapName 9 0 R", [b"/Lo#63al"], header, wrapped=True)

    def test_release_layout_position_inside_actual_text(self):
        start = b"BT /F 10 Tf 10 80 Td (A) Tj ET BT /F 10 Tf "
        mark = b"/Span<</ActualText(X)>>BDC "
        streams = [start + prefix + b"(C) Tj EMC (B) Tj ET"
                   for move in (b"17 80 Td ", b"1 0 0 1 17 80 Tm ")
                   for prefix in (move + mark, mark + move, mark + b"() Tj " + move)]
        raw = self.document_pdf(*(payload(s) for s in streams))
        self.page.set_input_files("#upload", {"name": "position.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "\n\f\n".join(["AXB"] * len(streams)))

    def test_document_fragments_at_font_size_change(self):
        start = b"BT /F 10 Tf 10 80 Td (A) Tj /F 20 Tf "
        mark = b" /Span<</ActualText(X)>>BDC () Tj EMC /F 10 Tf 1 0 0 1 10 "
        streams = [start + origin + mark + y + b" Tm (B) Tj ET"
                   for origin in (b"", b"6.67 0 Td") for y in (b"73", b"68.1", b"68")]
        streams.append(start + b"/Span<</ActualText(X)>>BDC EMC /F 10 Tf [-200 (B)] TJ ET")
        raw = self.document_pdf(*(payload(s) for s in streams))
        self.page.set_input_files("#upload", {"name": "height.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "\n\f\n".join(["AXB", "AXB", "AX\nB"] * 2 + ["AX B"]))

    def check_form_labels(self, first, second, matrix=b"1 0 0 1", expected="First\nSecond"):
        form = b"/Subtype/Form/BBox[0 0 100 100]"
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Kids[3 0 R]/Count 1/MediaBox[0 0 100 100]/Resources"
            b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>>>"
            b"/XObject<</X 5 0 R/Y 6 0 R>>>>>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R>>",
            payload(b"/X Do /Y Do"),
            payload(b"BT /F 10 Tf " + matrix + b" 10 80 Tm " + first + b" ET", form),
            payload(b"BT /F 10 Tf " + matrix + b" 10 30 Tm " + second + b" ET", form),
        ])
        self.page.set_input_files("#upload", {"name": "labels.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), expected)

    def test_coincident_boundaries_preserve_later_advances(self):
        self.check_form_labels(
            b"(First) Tj",
            b"12 TL /Span<</ActualText()>>BDC EMC 0 -6 Td (S) Tj (econd) Tj T* (Next) Tj (End) '",
            expected="First\nSecond\nNext\nEnd",
        )

    def test_position_continuity_rotated_and_empty_form_fragments(self):
        self.check_form_labels(b"(Firs) Tj (t) Tj", b"(S) Tj (econd) Tj", b"0 1 -1 0")
        self.check_form_labels(b"(First) Tj", b"(S) Tj /Span<</ActualText()>>BDC EMC (econd) Tj")

    def test_position_continuity_after_explicit_line_move(self):
        start = b"BT /F 10 Tf 12 TL 10 80 Td (A) Tj "
        tail = b" /Span<</ActualText(X)>>BDC EMC [-200 (B)] TJ ET"
        moves = (b"T*", b"0 -12 Td", b"() '", b'0 0 () "')
        raw = self.document_pdf(*(payload(start + move + tail) for move in moves))
        self.page.set_input_files("#upload", {"name": "cursor.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "\n\f\n".join(["A\nXB"] * len(moves)))

    def test_release_layout_sibling_form_labels(self):
        self.check_form_labels(b"(First) Tj", b"(Second) Tj")

    def test_document_fragments_split_form_labels(self):
        self.check_form_labels(b"(Firs) Tj (t) Tj", b"(S) Tj () Tj (econd) Tj")

    def test_release_equivalence_at_implicit_text_origins(self):
        start = b"BT /F 10 Tf 10 80 Td (A) Tj ET 1 0 0 1 10 68 cm BT /F 10 Tf "
        mark = b" /Span<</ActualText(X)>>BDC EMC "
        streams = [start + origin + mark + tail + b" ET"
                   for origin in (b"", b"0 0 Td", b"1 0 0 1 0 0 Tm") for tail in (b"(B) Tj", b"")]
        streams.extend([b"BT /F 10 Tf (A) Tj () Tj [-250 (B)] TJ ET",
                        b"BT /F 10 Tf 10 80 Td (A) Tj 0 5 Td" + mark + b"0 -10 Td (B) Tj ET"])
        raw = self.document_pdf(*(payload(s) for s in streams))
        self.page.set_input_files("#upload", {"name": "origins.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        expected = ["A\nXB", "A\nX"] * 3 + ["A B", "AX\nB"]
        self.assertEqual(self.get("#documentValue").text_content(), "\n\f\n".join(expected))

    def test_release_equivalence_in_classic_main_trailer(self):
        base = (ROOT / "fixtures/synthetic/hello-linearized.pdf").read_bytes()
        self.assertEqual(base[1114:1117], b"/ID")
        base = base[:1114] + b"/Root null/Info null".ljust(74) + base[1188:]
        saved = base + (b"7 0 obj\n<</Length 38>>\nstream\nBT /F1 18 Tf 72 720 Td (Revised) Tj ET\nendstream\nendobj\n"
                        b"xref\n7 1\n0000001212 00000 n \ntrailer\n<</Size 8/Root 3 0 R/Prev 216>>\nstartxref\n1298\n%%EOF\n")
        for raw, expected in ((base, "Hello, Blood!"), (saved, "Revised")):
            self.page.set_input_files("#upload", {"name": "linear.pdf", "mimeType": "application/pdf", "buffer": raw})
            self.get("#extractAll").click()
            expect(self.get("#documentValue")).to_have_text(expected)
            expect(self.get("#downloadText")).to_be_visible()

    def test_document_record_free_replacement_baselines(self):
        start = b"BT /F 10 Tf 10 80 Td 12 TL (A) Tj "
        end = b" /Span<</ActualText(X)>>BDC "
        streams = [start + move + end + body + b" EMC " + tail + b" ET"
                   for move in (b"T*", b"0 -12 Td", b"0 -12 TD")
                   for body, tail in ((b"", b"(B) Tj"), (b"() Tj", b""), (b"[] TJ", b"(B) Tj"))]
        raw = self.document_pdf(*(payload(s) for s in streams))
        self.page.set_input_files("#upload", {"name": "lines.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "\n\f\n".join(["A\nXB", "A\nX", "A\nXB"] * 3))

    def test_document_marked_replacement_and_null_properties(self):
        streams = [
            b"BT /F 10 Tf /Span<</ActualText(A)>>BDC (a) Tj EMC /Span<</ActualText(B)>>BDC [-200 (b)] TJ EMC ET",
            b"BT /F 10 Tf 10 80 Td 12 TL (A) Tj T* /Span<</ActualText(X)>>BDC () Tj (C) Tj EMC (B) Tj ET",
            b"/Span<</MCID 7/ActualText null>>BDC q 0 0 10 10 re W n EMC BT /F 10 Tf (OK) Tj ET Q",
            b"/OCR<</Lang null/Score 80>>BDC BT /F 10 Tf 3 Tr (one) Tj EMC (two) Tj ET",
        ]
        raw = self.document_pdf(*(payload(s) for s in streams))
        self.page.set_input_files("#upload", {"name": "marks.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "AB\n\f\nA\nXB\n\f\nOK\n\f\nonetwo")

    def test_document_encoding_hex_collection_strings(self):
        for info in (b"<</Registry<41646F6265>/Ordering<4964656E74697479>/Supplement -0>>",
                     b"+3 dict dup begin /Registry <41 64 6f 62 65> def /Ordering (Identity) def /Supplement -0 def end"):
            header = b"/CIDSystemInfo " + info + b" def /CMapName /Local def /CMapType 1 def 1"
            self.check_encoding_stream(b"/Type/CMap/CMapName/Local", [], header, wrapped=True)
            self.check_encoding_stream(b"/Type/CMap/CMapName/Local", [], header.replace(b"<41", b"<4Z"),
                                       wrapped=True, invalid=True)

    def check_encoding_stream(self, fields, targets, header=b"/CMapName /Local def /CMapType 1 def 1", *,
                              wrapped=False, invalid=False):
        source = b"BT /F 9 Tf <0021> Tj ET /Figure<</ActualText(Map)>>BDC 0 0 10 5 re f EMC"
        codes = b" begincodespacerange <0000><ffff> endcodespacerange "
        mapping = b"begincmap 1" + codes + b"1 beginbfchar <0021><0041> endbfchar endcmap"
        program = (b"begincmap " + header + codes +
                   b"1 begincidchar <0021> 4 endcidchar endcmap")
        if wrapped:
            program = (b"/CIDInit /ProcSet findresource begin +12 dict begin " + program +
                       b" CMapName currentdict /CMap defineresource pop end end")
        objects = identity_objects(source, mapping)
        objects[4] = objects[4].replace(b"/Identity-H", b" 7 0 R/DescendantFonts[8 0 R]")
        system = b"/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>"
        objects.append(payload(program, fields + system))
        objects.append(b"<</Type/Font/Subtype/CIDFontType2/BaseFont/Local" + system + b">>")
        objects.extend(targets)
        raw = classic_pdf(objects)
        self.page.set_input_files("#upload", {"name": "map.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        if invalid:
            expect(self.get("#documentIssues")).to_contain_text("Couldn’t load this font")
            self.assertEqual(self.get("#documentValue").text_content().strip(),
                             "[Page 1 · Couldn’t load this font or its ToUnicode map.]")
            return
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "AMap")

    def test_document_restores_style_passes_with_adjusted_words(self):
        stream = (b"BT /F 15 Tf 10 95 Td (H) Tj ET BT 10 50 Td (J) Tj ET "
                  b"BT /F 10 Tf 10 75 Td [(a) -250 (b)] TJ ET BT 10 30 Td (d) Tj ET "
                  b"BT /F 8 Tf 70 75 Td (1) Tj ET BT 70 30 Td (2) Tj ET")
        raw = self.document_pdf(payload(stream))
        self.page.set_input_files("#upload", {"name": "labels.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "H\na b\t1\nJ\nd\t2")

    def test_document_preserves_text_around_escaped_inline_filters(self):
        stream = (b"BT /F 9 Tf (A) Tj ET\nBI /W 1 /H 1 /IM true /F [/AH#78] ID FF> EI\n"
                  b"BI/IM true/W 8/H 2/F/CC#46/DP<</K -1/Columns 8>> ID \xc0\x04\x00\x40 EI\n"
                  b"BT /F 9 Tf (B) Tj ET")
        raw = self.document_pdf(payload(stream))
        self.page.set_input_files("#upload", {"name": "filters.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "AB")

    def test_document_inline_device_arrays_preserve_only_valid_pages(self):
        samples = (b"BT /F 9 Tf (A) Tj ET BI/W 1/H 1/CS[/G]/BPC 8 ID X EI "
                   b"BI/W 1/H 1/D[0 1 0 1 0 1]/CS[/DeviceRGB]/BPC 8 ID abc EI "
                   b"BI/W 1/H 1/CS[/CMYK]/BPC 8 ID abcd EI BT /F 9 Tf (B) Tj ET")
        raw = self.document_pdf(payload(samples), payload(samples.replace(b"[/G]", b"[/G /RGB]")))
        self.page.set_input_files("#upload", {"name": "arrays.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#documentIssues li")).to_contain_text(["Page 2"])
        self.assertEqual(self.get("#documentValue").text_content().strip(),
                         "AB\n\f\n[Page 2 · Unsupported or malformed page instructions.]")

    def test_document_reads_named_device_samples_and_default_decode(self):
        data = (b"BT /F 9 Tf (A) Tj ET BI/W 1/H 1/CS/#50/BPC 8 ID X EI "
                b"BI/W 1/H 1/D[0 1 0 1 0 1]/CS/Q/BPC 8 ID abc EI "
                b"BI/W 1/H 1/CS/R/BPC 8 ID abcd EI BT /F 9 Tf (B) Tj ET")
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F 5 0 R>>/ColorSpace<<"
            b"/P /DeviceGray /Q 6 0 R /R [/DeviceCMYK]>>>>>>",
            payload(data),
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>",
            b"[7 0 R]", b"/DeviceRGB",
        ])
        self.page.set_input_files("#upload", {"name": "devices.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "AB")

    def test_document_reads_indexed_device_arrays_and_undefined_file(self):
        data = (b"BT /F 9 Tf (A) Tj ET BI/W 1/H 1/BPC 1/CS/#49 ID X EI "
                b"BI/W 1/H 1/BPC 1/CS/Indexed ID X EI BT /F 9 Tf (B) Tj ET")
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F 5 0 R>>/ColorSpace<<"
            b"/I [/Indexed [/DeviceGray] 1 (ab)] /Indexed [/Indexed 6 0 R 1 8 0 R]>>>>>>",
            payload(data),
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>",
            b"[7 0 R]", b"/DeviceRGB", payload(b"abcdef", b"/F 9 0 R"),
        ])
        self.page.set_input_files("#upload", {"name": "device.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "AB")

    def test_document_uses_named_string_and_internal_stream_palettes(self):
        data = (b"BT /F 9 Tf (A) Tj ET\nBI/W 1/H 1/BPC 1/CS/ ID X EI\n"
                b"BI/W 1/H 1/BPC 1/CS/P ID X EI\nBI/W 1/H 1/BPC 1/CS/Q ID X EI\nBT /F 9 Tf (B) Tj ET")
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F 5 0 R>>/ColorSpace<<"
            b"/ [/Indexed /DeviceRGB 1 (abcdef)]/P [/Indexed /DeviceRGB 1 6 0 R]"
            b"/Q [/Indexed /DeviceRGB 1 7 0 R]>>>>>>",
            payload(data),
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>",
            b"<616263646566>", payload(b"abcdef", b"/F 8 0 R"), b"null",
        ])
        self.page.set_input_files("#upload", {"name": "palettes.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "AB")

    def test_document_reads_indirect_indexed_elements_and_empty_filters(self):
        data = (b"BT /F 9 Tf (A) Tj ET\nBI/W 1/H 1/BPC 1/CS/P/F[] ID \x80 EI\n"
                b"BI/W 1/H 1/IM true/Filter[% no stages\n]/Intent null ID X EI\n"
                b"BI/W 1/H 1/IM true/F/AHx/DP<<>> ID FF> EI\nBT /F 9 Tf (B) Tj ET")
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Count 1/Kids[3 0 R]/MediaBox[0 0 100 100]>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F 5 0 R>>/ColorSpace<</P 6 0 R>>>>>>",
            payload(data),
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>",
            b"[7 0 R 8 0 R 9 0 R 10 0 R]", b"/Indexed", b"/DeviceRGB", b"1", payload(b"abcdef"),
        ])
        self.page.set_input_files("#upload", {"name": "indexed.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "AB")

    def test_document_preserves_text_with_inline_image_defaults(self):
        stream = (b"BT /F 9 Tf (A) Tj ET\n"
                  b"BI/W 1/H 1/CS/G/BPC 8/IM false/D[0.0 1.0] ID a EI\n"
                  b"BI/W 1/H 1/D[0 1 0 1 0 1]/CS/RGB/BPC 8 ID abc EI\n"
                  b"BI/W 1/H 1/CS/CMYK/BPC 8/D[0 1 0 1 0 1 0 1] ID abcd EI\n"
                  b"BI/W 1/H 1/IM true/DP null/F/AHx ID FF> EI\n"
                  b"BI/IM true/W 8/H 2/F/CCF/DP<</K -1/Rows null/Columns 8>> ID \xc0\x04\x00\x40 EI\n"
                  b"BT /F 9 Tf (B) Tj ET")
        raw = self.document_pdf(payload(stream))
        self.page.set_input_files("#upload", {"name": "defaults.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "AB")

    def test_document_reads_group4_singleton_arrays(self):
        stream = (b"BT /F 9 Tf (A) Tj ET\n"
                  b"BI/IM true/W 8/H 2/F[/CCF]/DP<</K -1/Columns 8>> ID \xc0\x04\x00\x40 EI\n"
                  b"BI/IM true/W 8/H 2/F[/CC#46]/DP[<</K -1/Columns 8>>] ID \xc0\x04\x00\x40 EI\n"
                  b"BT /F 9 Tf (B) Tj ET")
        raw = self.document_pdf(payload(stream))
        self.page.set_input_files("#upload", {"name": "fax.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "AB")

    def test_document_inherited_clip_reset(self):
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "inherited-clip-reset").encode("ascii")
        raw = self.document_pdf(payload(stream))
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        start = raw.index(stream)
        expect(self.get("#pageSources button")).to_have_text(
            f"4 0 R · Decoded [0, 51) → file [{start}, {start + 51})")
        expect(self.get("#pageTextStatus")).to_contain_text("Unicode unavailable")
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        expect(self.get("#documentValue")).to_have_text("AB")

    def test_document_spacing_with_nearby_advances(self):
        source = b"BT /F 10 Tf [(Hi)-198(there)-202(my)-201(friend)] TJ ET"
        raw = self.document_pdf(payload(source))
        self.page.set_input_files("#upload", {"name": "spaces.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "Hi there my friend")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("Hitheremyfriend")
        start = source.index(b"(there)")
        expect(self.get("#pageTextLinks")).to_contain_text(f"Decoded [{start}, {start + 7}) → scalars [2, 7)")

    def test_document_labels_above_title(self):
        source = (b"BT /F 8 Tf 10 180 Td (L) Tj (eft) Tj /F 18 Tf 25 -25 Td (A) Tj "
                  b"20 TL T* (B) Tj T* (C) Tj T* (D) Tj /F 8 Tf 125 85 Td (Right) Tj ET")
        raw = self.document_pdf(payload(source)).replace(b"0 0 100 100", b"0 0 250 250")
        self.page.set_input_files("#upload", {"name": "labels.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "Left\tRight\nA\nB\nC\nD")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("LeftABCDRight")
        start = source.index(b"(Right)")
        expect(self.get("#pageTextLinks button").last).to_contain_text(
            f"Decoded [{start}, {start + 7}) → scalars [8, 13)")

    def test_document_column_note(self):
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "column-note").encode("ascii")
        raw = self.document_pdf(payload(stream)).replace(b"0 0 100 100", b"0 0 250 250")
        self.page.set_input_files("#upload", {"name": "note.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "AA\nBB\nCC\nDD.\nN\nO\nEE\nff\ngg\nhh\nii\njj\nkk\nll\nmm")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("AABBCCDD.EEffgghhiijjkkllmmNO")
        start = stream.index(b"(N)")
        expect(self.get("#pageTextLinks button").nth(13)).to_contain_text(
            f"Decoded [{start}, {start + 3}) → scalars [27, 28)")

    def test_document_running_matter(self):
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "running-matter").encode("ascii")
        raw = self.document_pdf(payload(stream)).replace(b"0 0 100 100", b"0 0 250 200")
        self.page.set_input_files("#upload", {"name": "matter.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "Top\nOne\nTwo\nSix\nTen\nEnd\t7")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("7EndOneTwoSixTenTop")
        expect(self.get("#pageTextLinks button").nth(6)).to_contain_text("Decoded [132, 137) → scalars [16, 19)")

    def test_document_running_head(self):
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "running-head").encode("ascii")
        raw = self.document_pdf(payload(stream)).replace(b"0 0 100 100", b"0 0 250 200")
        self.page.set_input_files("#upload", {"name": "header.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "LL\tRR\nBody\nEnd")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("BodyRRLLEnd")
        start = stream.index(b"(L)")
        expect(self.get("#pageTextLinks button").nth(3)).to_contain_text(
            f"Decoded [{start}, {start + 3}) → scalars [6, 7)")

    def test_document_script_spacing_and_clipped_replay(self):
        label = b"BT /F 8 Tf 10 80 Td (Monthly average rate) Tj ET"
        stream = (label + b" q 10 10 20 20 re W n " + label +
                  b" Q BT /F 7 Tf 10 60 Td (1) Tj /F 10 Tf 12 -3 Td (Lab) Tj ET")
        raw = self.document_pdf(payload(stream))
        self.page.set_input_files("#upload", {"name": "chart.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "Monthly average rate\n1 Lab")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("Monthly average rateMonthly average rate1Lab")

    def test_document_visible_replay_with_retreating_cursor(self):
        stream = (b"BT /F 5 Tf 10 80 Td (abcdefghijklmnop ) Tj ET q 35 35 60 30 re W n "
                  b"BT /F 5 Tf 40 50 Td [(abcdefghijklmnop) 12000 ( )] TJ ET Q")
        raw = self.document_pdf(payload(stream))
        self.page.set_input_files("#upload", {"name": "labels.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "abcdefghijklmnop \nabcdefghijklmnop ")

    def test_document_translated_lasy_underline(self):
        raw = lasy_pdf(b"q 1 0 0 1 20 20 cm BT /A 9 Tf (ab) Tj /F 6 Tf 0 -3 Td [(::)] TJ ET Q")
        self.page.set_input_files("#upload", {"name": "translated.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "ab\ufe4f")

    def test_document_displaced_lasy_underline(self):
        raw = lasy_pdf(b"BT /A 9 Tf 20 20 Td 3 Ts [2000(ab)] TJ 0 Ts /F 6 Tf -18 0 Td [(::)] TJ ET")
        self.page.set_input_files("#upload", {"name": "lasy.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "ab\ufe4f")

    def test_document_assembly_rounding(self):
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        for key, build, expected in (("mapsto-scale", mapsto_pdf, "↦"), ("stack-endpoint", double_bar_pdf, "‖")):
            stream = next(c["stream"] for c in cases if c["id"] == key).encode("ascii")
            raw = build(stream)
            self.page.set_input_files("#upload", {"name": "piece.pdf", "mimeType": "application/pdf", "buffer": raw})
            self.get("#extractAll").click()
            expect(self.get("#downloadText")).to_be_visible()
            self.assertEqual(self.get("#documentValue").text_content(), expected)
            self.page.click('[data-view="explore"]')
            self.open_for_inspection(raw)
            offset = raw.index(stream)
            expect(self.get("#pageSources button")).to_have_text(
                f"4 0 R · Decoded [0, {len(stream)}) → file [{offset}, {offset + len(stream)})")

    def test_document_mapsto(self):
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "mapsto-split").encode("ascii")
        raw = mapsto_pdf(stream)
        self.page.set_input_files("#upload", {"name": "arrow.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "↦")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        for token in (b"(7)", b"(!)"):
            start = stream.index(token)
            label = f"{token.decode('ascii')} Literal [{start}, {start + 3})"
            expect(self.page.get_by_role("button", name=label, exact=True)).to_be_visible()
        offset = raw.index(stream)
        expect(self.get("#pageSources button")).to_have_text(
            f"4 0 R · Decoded [0, {len(stream)}) → file [{offset}, {offset + len(stream)})")

    def test_document_quote_and_compensated_spacing(self):
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        pages = [c["stream"].encode("ascii") for c in cases if c["id"] in ("lasy-quote", "lasy-spacing")]
        self.assertEqual(len(pages), 2)
        for stream in pages:
            raw = lasy_pdf(stream)
            self.page.set_input_files("#upload", {"name": "wave.pdf", "mimeType": "application/pdf", "buffer": raw})
            self.get("#extractAll").click()
            expect(self.get("#downloadText")).to_be_visible()
            self.assertEqual(self.get("#documentValue").text_content(), "ab\ufe4f")
            self.page.click('[data-view="explore"]')
            self.open_for_inspection(raw)
            start = stream.index(b"(:")
            end = stream.index(b")", start) + 1
            # The strict inspector leaves the private slot unmapped.
            # Its token ranges still identify the original literal.
            label = f"{stream[start:end].decode('ascii')} Literal [{start}, {end})"
            expect(self.page.get_by_role("button", name=label, exact=True)).to_be_visible()
            offset = raw.index(stream)
            expect(self.get("#pageSources button")).to_have_text(
                f"4 0 R · Decoded [0, {len(stream)}) → file [{offset}, {offset + len(stream)})")

    def test_document_signed_cursor_wave(self):
        stream = b"BT /A 9 Tf 20 20 Td -9 Tc [(a) -400] TJ 0 Tc /F 6 Tf -3 Ts (:) Tj ET"
        raw = lasy_pdf(stream)
        self.page.set_input_files("#upload", {"name": "cursor.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "a\ufe4f")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        start = stream.index(b"(:)")
        expect(self.page.get_by_role("button", name=f"(:) Literal [{start}, {start + 3})", exact=True)).to_be_visible()

    def test_document_late_margin(self):
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "late-margin").encode("ascii")
        raw = self.document_pdf(payload(stream)).replace(b"0 0 100 100", b"0 0 250 200")
        self.page.set_input_files("#upload", {"name": "margin.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "a\nb\nc\nd\ne\nWWWWWWWW\nWWWWWWWW\nC\nD\nE")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("WWWWWWWWWWWWWWWWCDEabcde")
        start = stream.index(b"(a)")
        expect(self.get("#pageTextLinks button").nth(6)).to_contain_text(
            f"Decoded [{start}, {start + 3}) → scalars [19, 20)")

    def test_document_overlapping_passes(self):
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "overlapping-passes").encode("ascii")
        raw = self.document_pdf(payload(stream)).replace(b"0 0 100 100", b"0 0 250 200")
        self.page.set_input_files("#upload", {"name": "paragraph.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "A\nB\nC\nD\nE")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("ADEBC")
        start = stream.index(b"(B)")
        expect(self.get("#pageTextLinks button").nth(3)).to_contain_text(f"Decoded [{start}, {start + 3})")

    def test_document_delayed_columns(self):
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "delayed-columns").encode("ascii")
        raw = self.document_pdf(payload(stream)).replace(b"0 0 100 100", b"0 0 250 180")
        self.page.set_input_files("#upload", {"name": "fields.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "A\tx\nB\ty\nC\tz\nZ")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("ABCZxyz")
        start = stream.index(b"(x)")
        expect(self.get("#pageTextLinks button").nth(4)).to_contain_text(f"Decoded [{start}, {start + 3})")

    def test_document_painted_panel(self):
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "painted-panel").encode("ascii")
        raw = self.document_pdf(payload(stream)).replace(b"0 0 100 100", b"0 0 250 180")
        self.page.set_input_files("#upload", {"name": "panel.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "A\nC\nB\nD")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("ABCD")
        start = stream.index(b"(C)")
        expect(self.get("#pageTextLinks button").nth(2)).to_contain_text(f"Decoded [{start}, {start + 3})")

    def test_document_order_after_marked_clip_and_group4_mask(self):
        stream = (b"/Point MP /Span<</MCID 7>>BDC q 0 0 m 50 0 l 50 40 l 0 40 l h W n EMC "
                  b"BI/IM true/W 8/H 2/F/CCF/DP<</K -1/Columns 8>> ID \xc0\x04\x00\x40 EI Q "
                  b"BT /F 10 Tf 5 10 Td (C) Tj ET BT 5 30 Td (B) Tj ET BT 5 50 Td (A) Tj ET")
        raw = self.document_pdf(payload(stream))
        self.page.set_input_files("#upload", {"name": "order.pdf", "mimeType": "application/pdf", "buffer": raw})
        self.get("#extractAll").click()
        expect(self.get("#downloadText")).to_be_visible()
        self.assertEqual(self.get("#documentValue").text_content(), "A\nB\nC")

    def test_linearized_tables_need_opt_in_and_link_the_original_stream(self):
        self.page.click('[data-view="explore"]')
        raw = (ROOT / "fixtures/synthetic/hello-linearized.pdf").read_bytes()
        option = self.get("#allowLinearized")
        self.open_for_inspection(raw)
        expect(option).not_to_be_checked()
        expect(self.get("#error")).to_contain_text("malformed PDF")
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
        expect(self.get("#pageSources button")).to_have_text("7 0 R · Decoded [0, 44) → file [926, 970)")
        self.open_for_inspection(raw)
        expect(option).not_to_be_checked()
        expect(self.get("#error")).to_contain_text("malformed PDF")

    def test_linearized_classic_row_start_is_separate(self):
        self.page.click('[data-view="explore"]')
        raw = (ROOT / "fixtures/synthetic/hello-linearized.pdf").read_bytes()
        self.open_for_inspection(raw.replace(b"/T 1054", b"/T 1055"))
        option = self.get("#allowLinearizedRowStart")
        expect(option).not_to_be_checked()
        self.get("#allowLinearized").check()
        self.page.click("#inspectPage")
        expect(self.get("#error")).to_contain_text("malformed PDF")
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
        expect(self.get("#pageSources button")).to_have_text("7 0 R · Decoded [0, 44) → file [926, 970)")
        self.open_for_inspection(raw)
        expect(option).not_to_be_checked()

    def test_linearized_streams_require_both_options_for_an_empty_head(self):
        self.page.click('[data-view="explore"]')
        raw = (ROOT / "fixtures/synthetic/hello-linearized-stream.pdf").read_bytes()
        linear = self.get("#allowLinearized")
        compact = self.get("#allowCompactObjectZero")
        self.open_for_inspection(raw)
        expect(self.get("#error")).to_contain_text("malformed PDF")
        linear.check()
        self.page.click("#inspectPage")
        expect(self.get("#error")).to_contain_text("malformed PDF")
        compact.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
        expect(self.get("#filesize")).to_contain_text("Object 0 free, generation 0")
        expect(self.get("#pageSources button")).to_have_text("7 0 R · Decoded [0, 44) → file [836, 880)")
        self.open_for_inspection(raw)
        expect(linear).not_to_be_checked()
        expect(compact).not_to_be_checked()
        expect(self.get("#error")).to_contain_text("malformed PDF")

    def test_compact_object_zero_is_explicit_and_scoped_to_one_file(self):
        self.page.set_viewport_size({"width": 360, "height": 800})
        self.page.click('[data-view="explore"]')
        raw = (ROOT / "fixtures/synthetic/hello-compact.pdf").read_bytes()
        option = self.page.get_by_role("checkbox", name="Allow compact object zero")
        self.open_for_inspection(raw)
        expect(option).not_to_be_checked()
        expect(self.get("#error")).to_contain_text("malformed PDF")
        expect(self.get("#pageText")).to_be_hidden()
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#filesize")).to_contain_text("Object 0 free, generation 255")
        expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
        expect(self.get("#pageSources button")).to_have_text("5 0 R · Decoded [0, 44) → file [144, 188)")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        option.uncheck()
        expect(self.get("#pageText")).to_be_hidden()
        expect(self.get("#pageSources")).to_be_hidden()
        expect(self.get("#length")).to_have_text("590 bytes")
        self.page.click("#inspectPage")
        expect(self.get("#error")).to_contain_text("malformed PDF")

        # A new upload starts strict even with the same name, length and bytes.
        option.check()
        self.page.set_input_files("#upload", {"name": "custom.pdf", "mimeType": "application/pdf", "buffer": raw})
        expect(option).not_to_be_checked()
        self.page.click("#inspectPage")
        expect(self.get("#error")).to_contain_text("malformed PDF")
        option.check()
        self.page.evaluate("""() => {
          $("inspectPage").click();
          if (!pageJob) throw Error("Expected an in-flight page read");
          $("allowCompactObjectZero").click();
        }""")
        self.assertTrue(self.page.evaluate("pageJob === null && !showingPage()"))
        expect(self.get("#inspectPage")).to_be_enabled()

    def test_compact_object_zero_with_shorter_offsets(self):
        self.check_short_offsets(255)

    def test_initial_zero_generation_with_shorter_offsets(self):
        self.check_short_offsets(0)

    def check_short_offsets(self, generation):
        self.page.click('[data-view="explore"]')
        raw = (ROOT / "fixtures/synthetic/hello-compact.pdf").read_bytes()
        for width in (2, 3):
            with self.subTest(width=width, generation=generation):
                # Keep every object offset, rewriting only the final xref stream.
                rows = b"".join(raw[i:i+1] + raw[i+5-width:i+6] for i in range(504, 552, 6))
                rows = rows[:width+1] + bytes([generation]) + rows[width+2:]
                header = b"/W[1 %d 1]/Length %d>>\nstream\n" % (width, len(rows))
                pdf = raw[:raw.index(b"/W[1 4 1]")] + header + rows + raw[552:]
                self.open_for_inspection(pdf)
                expect(self.get("#allowCompactObjectZero")).not_to_be_checked()
                expect(self.get("#error")).to_contain_text("malformed PDF")
                expect(self.get("#allowLinearized")).not_to_be_checked()
                self.get("#allowCompactObjectZero").check()
                self.page.click("#inspectPage")
                expect(self.get("#filesize")).to_contain_text(f"Object 0 free, generation {generation}")
                expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
                self.get("#pageSources button").click()
                expect(self.get("#position")).to_have_text("Byte 144")

    def test_linked_compact_object_zero(self):
        self.page.click('[data-view="explore"]')
        raw = (ROOT / "fixtures/synthetic/hello-compact.pdf").read_bytes()
        rows = bytes.fromhex("0000000009ff") + raw[510:552] + bytes.fromhex("000000000001 000000000800")
        pdf = (raw[:437] + b"7 0 obj\n<</Type/XRef/Size 10/Root 1 0 R/W[1 4 1]/Length 60>>\nstream\n"
               + rows + raw[552:])
        self.open_for_inspection(pdf)
        expect(self.get("#error")).to_contain_text("malformed PDF")
        self.get("#allowCompactObjectZero").check()
        self.page.click("#inspectPage")
        expect(self.get("#filesize")).to_contain_text("Object 0 free, generation 255")
        expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
        self.get("#pageSources button").click()
        expect(self.get("#position")).to_have_text("Byte 144")

    def test_zero_generation_linked_head_for_four_byte_offsets(self):
        self.page.click('[data-view="explore"]')
        raw = (ROOT / "fixtures/synthetic/hello-compact.pdf").read_bytes()
        header = b"7 0 obj\n<</Type/XRef/Size 10/Root 1 0 R/W[1 4 1]/Length 60>>\nstream\n"
        rows = bytes.fromhex("000000000900") + raw[510:552] + bytes(12)
        self.open_for_inspection(raw[:437] + header + rows + raw[552:])
        expect(self.get("#error")).to_contain_text("malformed PDF")
        self.get("#allowCompactObjectZero").check()
        self.page.click("#inspectPage")
        expect(self.get("#filesize")).to_contain_text("Object 0 free, generation 0")
        expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
        self.get("#pageSources button").click()
        expect(self.get("#position")).to_have_text("Byte 144")

    def test_compact_object_zero_rejects_a_live_link_and_resets_on_clear(self):
        self.page.click('[data-view="explore"]')
        raw = bytearray((ROOT / "fixtures/synthetic/hello-compact.pdf").read_bytes())
        raw[508] = 1
        self.open_for_inspection(bytes(raw))
        expect(self.get("#error")).to_contain_text("malformed PDF")
        self.get("#allowCompactObjectZero").check()
        self.page.click("#inspectPage")
        expect(self.get("#error")).to_contain_text("malformed PDF")
        expect(self.get("#pageText")).to_be_hidden()
        self.page.click("#clear")
        expect(self.get("#allowCompactObjectZero")).not_to_be_checked()
        self.open_for_inspection((ROOT / "fixtures/synthetic/hello-packed.pdf").read_bytes())
        expect(self.get("#pageTextValue")).to_have_text("Hello, Blood!")
        expect(self.get("#filesize")).not_to_contain_text("generation 255")

    def test_page_png_prediction_after_an_indirect_null_file_specification(self):
        self.page.click('[data-view="explore"]')
        # One Up row reconstructs BT LF before the second stream supplies ET.
        def page(selector):
            encoded = zlib.compress(bytes([selector]) + b"BT\n")
            fields = (b"/Length %d /F 6 0 R /Filter /FlateDecode "
                      b"/DecodeParms << /Predictor 12 /Columns 3 >>" % len(encoded))
            return split_page(fields, b"\n", encoded, sixth=b"null")

        self.open_for_inspection(page(2))
        expect(self.get("#contentTokens small")).to_have_text(["Operator [0, 2)", "Operator [3, 5)"])
        self.open_for_inspection(page(5))
        expect(self.get("#error")).to_contain_text("Unsupported or malformed stream or filter")
        expect(self.get("#pageSources")).to_be_hidden()

    def test_named_bdc_links_the_decoded_name(self):
        self.page.click('[data-view="explore"]')
        stream = b"/Span /P#31 BDC EMC"
        resources = b"<</Properties<</P1 6 0 R>>>>"
        raw = split_page(b"/Length 19", b"\n", stream, refs=b"4 0 R", resources=resources,
                         sixth=b"<</ActualText(fi)>>")
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("fi")
        expect(self.get("#pageTextStatus")).to_have_text("Unicode in content order · 2 scalars · 1 replacement")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("ActualText · property name · Decoded [6, 11) → scalars [0, 2)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 6")
        self.open_for_inspection(raw.replace(b"/P1 6 0 R", b"/P1 9 0 R"))
        expect(self.get("#pageTextStatus")).to_contain_text("Unicode unavailable")
        expect(self.get("#pageTextValue")).to_be_empty()

    def test_tagged_page_text_links_replacements_and_covered_codes(self):
        self.page.click('[data-view="explore"]')
        stream, objects = tagged_page_objects()
        raw = classic_pdf(objects)
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("AfiA")
        expect(self.get("#pageTextStatus")).to_have_text("Unicode in content order · 4 scalars · 1 replacement")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "Identity-H · ToUnicode · Decoded [11, 17) → scalars [0, 1)",
            "ActualText · Decoded [39, 53) → scalars [1, 3)",
            "Covered by ActualText · Decoded [59, 65) → scalars [3, 3)",
            "Covered by ActualText · Decoded [69, 75) → scalars [3, 3)",
            "Identity-H · ToUnicode · Decoded [83, 89) → scalars [3, 4)",
        ])
        for index, offset in [(1, 39), (2, 59)]:
            links.nth(index).click()
            expect(self.get("#position")).to_have_text(f"Byte {offset}")
        self.open_for_inspection(raw.replace(b"FEFF00660069", b"FEFFD8000069"))
        expect(self.get("#pageTextStatus")).to_contain_text("Unicode unavailable")
        expect(self.get("#pageTextValue")).to_be_empty()
        expect(self.get("#length")).to_have_text("95 bytes")
        many = stream.replace(b"<0021> Tj", b"<0021> Tj " * 129, 1) + b" /Span<</ActualText(!)>>BDC EMC"
        objects[3] = payload(many)
        self.open_for_inspection(classic_pdf(objects))
        expect(self.get("#pageTextValue")).to_have_text("A" * 129 + "fiA!")
        expect(links).to_have_count(128)
        expect(links.last).to_contain_text("ActualText · Decoded")
        expect(links.last).to_contain_text("scalars [132, 133)")

    def test_marked_clipping_keeps_excluded_text_and_links_in_output_order(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "marked-clipping").encode("ascii")

        def inspect(source):
            objects = identity_objects(source, b"")[:5]
            objects[4] = b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"
            self.open_for_inspection(classic_pdf(objects))

        inspect(stream)
        expect(self.get("#pageTextValue")).to_have_text("ABDC")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "WinAnsi · Decoded [35, 39) → scalars [0, 2)",
            "WinAnsi · Decoded [54, 58) → scalars [2, 4)",
        ])
        actual = stream.replace(b"/ReversedChars BMC", b"/Span <</ActualText(X)>> BDC")
        inspect(actual)
        expect(self.get("#pageTextValue")).to_have_text("ABX")
        self.page.click("#pageTextSummary")
        expect(links).to_have_text([
            "WinAnsi · Decoded [45, 49) → scalars [0, 2)",
            "ActualText · Decoded [19, 22) → scalars [2, 3)",
            "Covered by ActualText · Decoded [64, 68) → scalars [3, 3)",
        ])
        links.nth(1).click()
        expect(self.get("#position")).to_have_text("Byte 19")
        inspect(actual.replace(b"7 Tr", b"(EF) Tj 7 Tr"))
        expect(self.get("#pageTextStatus")).to_contain_text("Unicode unavailable")
        expect(self.get("#pageTextValue")).to_be_empty()
        expect(links).to_have_count(0)

    def test_compatibility_sections_keep_text_and_offsets(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "compatibility-sections").encode("ascii")

        def inspect(source):
            objects = identity_objects(source, b"")[:5]
            objects[4] = b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"
            self.open_for_inspection(classic_pdf(objects))

        inspect(stream)
        expect(self.get("#pageTextValue")).to_have_text("ABC")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "WinAnsi · Decoded [14, 17) → scalars [0, 1)",
            "WinAnsi · Decoded [43, 46) → scalars [1, 2)",
            "WinAnsi · Decoded [53, 56) → scalars [2, 3)",
        ])
        links.nth(1).click()
        expect(self.get("#position")).to_have_text("Byte 43")
        inspect(stream + b" ZZ")
        expect(self.get("#pageTextStatus")).to_contain_text("Unicode unavailable")
        expect(self.get("#pageTextValue")).to_be_empty()
        expect(links).to_have_count(0)

    def test_inline_mask_skips_embedded_ei_and_links_both_strings(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "inline-mask").encode("ascii")

        def inspect(source):
            objects = identity_objects(source, b"")[:5]
            objects[4] = b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"
            self.open_for_inspection(classic_pdf(objects))

        inspect(stream)
        expect(self.get("#pageTextValue")).to_have_text("AB")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "WinAnsi · Decoded [11, 14) → scalars [0, 1)",
            "WinAnsi · Decoded [67, 70) → scalars [1, 2)",
        ])
        links.last.click()
        expect(self.get("#position")).to_have_text("Byte 67")
        inspect(stream.replace(b" ID ", b"/D[+0 +1] ID "))
        expect(self.get("#pageTextValue")).to_have_text("AB")
        self.page.click("#pageTextSummary")
        expect(links.last).to_have_text("WinAnsi · Decoded [76, 79) → scalars [1, 2)")
        inspect(stream.replace(b"a EI b", b"a EI"))
        expect(self.get("#pageTextStatus")).to_contain_text("Unicode unavailable")
        expect(self.get("#pageTextValue")).to_be_empty()
        expect(links).to_have_count(0)

    def test_empty_shows_retain_links_without_painting_or_clipping(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "empty-text-show").encode("ascii")

        def inspect(source):
            objects = identity_objects(source, b"")[:5]
            objects[4] = b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"
            self.open_for_inspection(classic_pdf(objects))

        inspect(stream)
        expect(self.get("#pageTextValue")).to_have_text("X")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "ActualText · Decoded [19, 22) → scalars [0, 1)",
            "Covered by ActualText · Decoded [40, 44) → scalars [1, 1)",
            "Empty string · Decoded [60, 62) → scalars [1, 1)",
            "Adjustment · Decoded [63, 65) → scalars [1, 1)",
            "Empty string · Decoded [66, 68) → scalars [1, 1)",
            "Covered by ActualText · Decoded [84, 88) → scalars [1, 1)",
        ])
        links.nth(3).click()
        expect(self.get("#position")).to_have_text("Byte 63")
        inspect(b"/ReversedChars BMC BT /F 9 Tf 7 Tr (AB) Tj ET 0 Tr BT () Tj ET EMC")
        expect(self.get("#pageTextValue")).to_have_text("BA")
        self.page.click("#pageTextSummary")
        expect(links.last).to_have_text("Empty string · Decoded [54, 56) → scalars [2, 2)")
        inspect(stream.replace(b"<>", b"<41>"))
        expect(self.get("#pageTextStatus")).to_contain_text("Unicode unavailable")
        expect(self.get("#pageTextValue")).to_be_empty()
        expect(links).to_have_count(0)

    def test_resolved_graphics_state_preserves_page_text_links(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "opacity-after-font").encode("ascii")
        objects = identity_objects(stream, b"")
        objects[2] = objects[2].replace(b"/Font<<", b"/ExtGState<</a0 6 0 R>>/Font<<")
        objects[4] = b"<</Type/Font/Subtype/Type1/BaseFont/Courier/Encoding/WinAnsiEncoding>>"
        objects[5] = b"<</Type/ExtGState/ca .5>>"
        self.open_for_inspection(classic_pdf(objects))
        expect(self.get("#pageTextValue")).to_have_text("A")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("WinAnsi · Decoded [20, 23) → scalars [0, 1)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 20")
        objects[5] = b"<</Font[5 0 R 8]>>"
        self.open_for_inspection(classic_pdf(objects))
        expect(self.get("#pageTextStatus")).to_contain_text("Unicode unavailable")
        expect(link).to_have_count(0)

    def test_type3_differences_link_and_tounicode_precedence(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "type3-differences").encode("ascii")
        cmap, _, font = type3_font_data()
        objects = identity_objects(stream, cmap)
        objects.append(payload(b"500 0 d0 0 0 450 700 re f"))
        font = font.replace(b"65/A/B", b"65/B/A")
        for declaration, expected, label in [
            (font.replace(b"/ToUnicode 6 0 R", b""), "BA", "Type 3 Differences"),
            (font, "AB", "ToUnicode"),
        ]:
            objects[4] = declaration
            self.open_for_inspection(classic_pdf(objects))
            expect(self.get("#pageTextValue")).to_have_text(expected)
            self.page.click("#pageTextSummary")
            link = self.get("#pageTextLinks button")
            expect(link).to_have_text(f"{label} · Decoded [11, 15) → scalars [0, 2)")
            link.click()
            expect(self.get("#position")).to_have_text("Byte 11")

    def test_type3_cork_pair_option_and_source(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "type3-ec-typewriter").encode("ascii")
        objects = identity_objects(stream, type3_font_data()[0])
        # EC Typewriter 10 pt by Knappen and Schwarz, see docs/page-text.md.
        bar = "7ffffff8" + "fffffffc" * 3 + "7ffffff8"
        capital = (b"43.59 0 7 0 38 51 d1\nq\n30 0 0 51 7 0 cm\nBI\n/W 30\n/H 51\n/IM true\n"
                   b"/BPC 1\n/D [1 0]\nID " + bytes.fromhex(bar + "000fc000" * 41 + bar) + b"\nEI\nQ\n")
        pixels = ("7fffe00000" + "fffff00000" * 3 + "7ffff00000" + "0003f00000" * 41
                  + "7fffffff80" + "ffffffffc0" * 3 + "7fffffff80")
        sibling = (b"43.59 0 5 0 40 51 d1\nq\n34 0 0 51 5 0 cm\nBI\n/W 34\n/H 51\n/IM true\n"
                   b"/BPC 1\n/D [1 0]\nID " + bytes.fromhex(pixels) + b"\nEI\nQ\n")
        objects[4] = (b"<</Type/Font/Subtype/Type3/Name/F51/Resources<</ProcSet[/PDF/ImageB]>>"
                      b"/FontBBox[5 0 40 51]/FontMatrix[.01204 0 0 .01204 0 0]/FirstChar 73/LastChar 108"
                      b"/Widths 7 0 R/Encoding 8 0 R/CharProcs 9 0 R>>")
        objects.extend([b"[43.59" + b" 0" * 34 + b" 43.59]",
                        b"<</Type/Encoding/Differences[73/a73 74/.notdef 108/a108]>>",
                        b"<</a73 10 0 R/a108 11 0 R>>", payload(zlib.compress(capital), b"/Filter/FlateDecode"),
                        payload(zlib.compress(sibling), b"/Filter/FlateDecode")])
        self.open_for_inspection(classic_pdf(objects))
        option = self.get("#allowEcTypewriter")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("I")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 3 Differences · Decoded [11, 15) → scalars [0, 1)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")
        objects[-1] = payload(zlib.compress(sibling + b" "), b"/Filter/FlateDecode")
        self.open_for_inspection(classic_pdf(objects))
        expect(option).not_to_be_checked()
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")

    def test_type3_ts1_bullet_option_and_source(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "type3-ts1-bullet").encode("ascii")
        objects = ts1_objects(stream)
        self.open_for_inspection(classic_pdf(objects))
        option = self.get("#allowTs1")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("•")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 3 Differences · Decoded [11, 15) → scalars [0, 1)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")
        objects[6] = b"[41.53]"
        self.open_for_inspection(classic_pdf(objects))
        expect(option).not_to_be_checked()
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")

    def test_type3_pstricks_bullet_option_and_source(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "type3-pstricks-bullet").encode("ascii")
        cmap, _, _ = type3_font_data()
        objects = identity_objects(stream, cmap)
        glyph = (b"0 0 -1000 -1000 1000 1000 d1\n500 0 m 500 276 276 500 0 500 c "
                 b"-276 500 -500 276 -500 0 c -500 -276 -276 -500 0 -500 c 276 -500 500 -276 500 0 c f")
        objects.append(payload(zlib.compress(glyph), b"/Filter/FlateDecode"))
        font = (b"<</Type/Font/Subtype/Type3/FontBBox[-1000 -1000 1000 1000]/FontMatrix[.001 0 0 .001 0 0]"
                b"/FirstChar 98/LastChar 98/Widths[0]/CharProcs<</Bullet 7 0 R>>/Encoding<</Differences[98/Bullet]>>>>")
        objects[4] = font
        self.open_for_inspection(classic_pdf(objects))
        option = self.get("#allowPstricksBullet")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("•")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 3 Differences · Decoded [11, 14) → scalars [0, 1)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")
        objects[4] = font[:-2] + b"/ToUnicode 6 0 R>>"
        self.open_for_inspection(classic_pdf(objects))
        expect(option).not_to_be_checked()
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")
        expect(self.get("#pageTextValue")).to_be_empty()

    def test_type3_marked_rendering_uses_the_selected_font(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "type3-marked").encode("ascii")
        cmap, latin, glyph_font = type3_font_data()

        def inspect(source, font, expected):
            objects = identity_objects(source, cmap)
            objects[2] = objects[2].replace(b"/F 5 0 R", b"/F 5 0 R/G" + latin)
            objects[4] = font
            objects.append(payload(b"500 0 d0 0 0 450 700 re f"))
            self.open_for_inspection(classic_pdf(objects))
            expect(self.get("#pageTextValue")).to_have_text(expected)
            self.page.click("#pageTextSummary")

        links = self.get("#pageTextLinks button")
        actual = stream.replace(b"/ReversedChars BMC", b"/Span <</ActualText(X)>> BDC")
        inspect(stream, glyph_font, "BADC")
        expect(links).to_have_text([
            "ToUnicode · Decoded [35, 39) → scalars [0, 2)",
            "WinAnsi · Decoded [62, 66) → scalars [2, 4)",
        ])
        inspect(actual, glyph_font, "X")
        expect(links).to_have_text([
            "ActualText · Decoded [19, 22) → scalars [0, 1)",
            "Covered by ActualText · Decoded [45, 49) → scalars [1, 1)",
            "Covered by ActualText · Decoded [72, 76) → scalars [1, 1)",
        ])
        links.nth(1).click()
        expect(self.get("#position")).to_have_text("Byte 45")
        inspect(stream.replace(b"0 Tr ", b""), glyph_font, "BACD")
        inspect(actual.replace(b"0 Tr ", b""), glyph_font, "XCD")
        expect(links.last).to_have_text("WinAnsi · Decoded [67, 71) → scalars [1, 3)")
        inspect(stream, latin, "ABDC")
        inspect(actual, latin, "ABX")
        expect(links.first).to_have_text("WinAnsi · Decoded [45, 49) → scalars [0, 2)")

    def test_type3_form_inherits_and_shadows_the_page_font_on_each_invocation(self):
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(type3_form_pdf())
        expect(self.get("#pageTextValue")).to_have_text("BACDBAEFBABACDBAEFBA")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        starts = [81, 103, 117, 137, 40, 148, 170, 184, 204, 66]
        mappings = ["ToUnicode", "WinAnsi", "ToUnicode", "WinAnsi", "ToUnicode"] * 2
        expect(links).to_have_text([
            f"{mapping} · Decoded [{at}, {at + 4}) → scalars [{2 * i}, {2 * i + 2})"
            for i, (at, mapping) in enumerate(zip(starts, mappings))
        ])
        for i in (3, 4, 5, 8, 9):
            links.nth(i).click()
            expect(self.get("#position")).to_have_text(f"Byte {starts[i]}")
        sources = self.get("#pageSources button")
        expect(sources).to_have_count(3)
        expect(sources.nth(1)).to_contain_text("Form 8 0 R · Decoded [79, 146)")
        expect(sources.last).to_contain_text("Form 8 0 R · Decoded [146, 213)")

    def test_marked_clipping_links_follow_form_return_and_clear_on_disjoint_coverage(self):
        self.page.click('[data-view="explore"]')

        def inspect(source, body):
            self.open_for_inspection(classic_pdf([
                b"<</Type/Catalog/Pages 2 0 R>>",
                b"<</Type/Pages/Kids[3 0 R]/Count 1/MediaBox[0 0 100 100]/Resources"
                b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Courier/Encoding/WinAnsiEncoding>>>>"
                b"/XObject<</X 5 0 R/I 6 0 R>>>>>>",
                b"<</Type/Page/Parent 2 0 R/Contents 4 0 R>>",
                payload(source),
                payload(body, b"/Subtype/Form/BBox[0 0 1 1]"),
                payload(b"x", b"/Subtype/Image/Width 1/Height 1/ImageMask true"),
            ]))

        for target in (b"/I", b"/X"):
            inspect(b"/F 9 Tf /ReversedChars BMC 7 Tr BT(AB)Tj ET " + target + b" Do EMC", b"")
            expect(self.get("#pageTextValue")).to_have_text("AB")

        begin = b"/F 9 Tf /Span<</ActualText(X)>>BDC "
        inspect(begin + b"7 Tr BT(AB)Tj ET 0 Tr /X Do BT(EF)Tj ET EMC", b"BT(CD)Tj ET")
        expect(self.get("#pageTextValue")).to_have_text("ABX")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "WinAnsi · Decoded [42, 46) → scalars [0, 2)",
            "ActualText · Decoded [26, 29) → scalars [2, 3)",
            "Covered by ActualText · Decoded [80, 84) → scalars [3, 3)",
            "Covered by ActualText · Decoded [65, 69) → scalars [3, 3)",
        ])
        for index, byte in enumerate((42, 26, 80, 65)):
            links.nth(index).click()
            expect(self.get("#position")).to_have_text(f"Byte {byte}")

        caller = begin + b"BT(AB)Tj ET /X Do BT(EF)Tj ET EMC"
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        body = next(c["stream"] for c in cases if c["id"] == "form-empty-clip").encode("ascii")
        inspect(caller, body)
        expect(self.get("#pageTextValue")).to_have_text("X")
        self.page.click("#pageTextSummary")
        expect(links).to_have_text([
            "ActualText · Decoded [26, 29) → scalars [0, 1)",
            "Covered by ActualText · Decoded [37, 41) → scalars [1, 1)",
            "Empty string · Decoded [77, 79) → scalars [1, 1)",
            "Adjustment · Decoded [80, 83) → scalars [1, 1)",
            "Empty string · Decoded [84, 86) → scalars [1, 1)",
            "Covered by ActualText · Decoded [55, 59) → scalars [1, 1)",
        ])
        for index, byte in enumerate((26, 37, 77, 80, 84, 55)):
            links.nth(index).click()
            expect(self.get("#position")).to_have_text(f"Byte {byte}")

        inspect(b"/F 9 Tf /X Do", b"/ReversedChars BMC 7 Tr BT(AB)Tj ET 0 Tr BT [() -12 <>] TJ ET EMC")
        expect(self.get("#pageTextValue")).to_have_text("BA")
        inspect(caller, b"7 Tr BT(CD)Tj ET")
        expect(self.get("#pageTextStatus")).to_contain_text("Unicode unavailable")
        expect(self.get("#pageTextValue")).to_be_empty()
        expect(links).to_have_count(0)
        expect(self.get("#pageSources button").last).to_contain_text("Form 5 0 R · Decoded [68, 84)")

    def test_reversed_chars_links_each_string_in_content_order(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "reversed-chars").encode("ascii")
        cmap = (b"begincmap 1 begincodespacerange <0000><00ff> endcodespacerange "
                b"3 beginbfchar <0021><0041> <0022><00660069> <0023><0042> endbfchar endcmap")
        self.open_for_inspection(classic_pdf(identity_objects(stream, cmap)))
        expect(self.get("#pageTextValue")).to_have_text("fiAABBfiAfi")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "Identity-H · ToUnicode · Decoded [30, 40) → scalars [0, 3)",
            "Identity-H · ToUnicode · Decoded [45, 55) → scalars [3, 5)",
            "Adjustment · Decoded [56, 58) → scalars [5, 5)",
            "Empty string · Decoded [59, 61) → scalars [5, 5)",
            "Identity-H · ToUnicode · Decoded [62, 72) → scalars [5, 8)",
            "Identity-H · ToUnicode · Decoded [81, 91) → scalars [8, 11)",
        ])
        links.nth(4).click()
        expect(self.get("#position")).to_have_text("Byte 62")

    def test_adobe_cid_collections_and_code_spans(self):
        self.page.click('[data-view="explore"]')
        option = self.get("#allowAdobeCid")
        for stream, encoding, order, text, end in (
            (b"BT /F 9 Tf <0F06041A> Tj ET", b"Identity-H", b"GB1", "西北", 21),
            (b"BT /F 9 Tf <07F508F8> Tj ET", b"Identity-H", b"CNS1", "英格", 21),
            (b"BT /F 9 Tf <034F0350> Tj ET", b"Identity-H", b"Korea1", "₁₂", 21),
            (b"BT /F 9 Tf <418141> Tj ET", b"90ms-RKSJ-H", b"Japan1", "A、", 19),
        ):
            objects = identity_objects(stream, b"font")
            objects[4] = (b"<</Type/Font/Subtype/Type0/BaseFont/Example/Encoding/" + encoding
                          + b"/DescendantFonts[7 0 R]>>")
            objects.extend([
                b"<</Type/Font/Subtype/CIDFontType2/BaseFont/Example/CIDSystemInfo 8 0 R/FontDescriptor"
                b"<</Type/FontDescriptor/FontName/Example/Flags 4/FontFile2 6 0 R>>>>",
                b"<</Registry(Adobe)/Ordering(" + order + b")/Supplement 5>>",
            ])
            self.open_for_inspection(classic_pdf(objects))
            expect(option).not_to_be_checked()
            expect(self.get("#pageTextStatus")).to_contain_text("Unsupported Type 0")
            option.check()
            self.page.click("#inspectPage")
            expect(self.get("#pageTextValue")).to_have_text(text)
            self.page.click("#pageTextSummary")
            link = self.get("#pageTextLinks button")
            expect(link).to_have_text(f"Adobe-{order.decode()} · Decoded [11, {end}) → scalars [0, 2)")
            link.click()
            expect(self.get("#position")).to_have_text("Byte 11")

    def test_standard_symbolic_faces_have_separate_byte_links(self):
        self.page.click('[data-view="explore"]')
        source = b"BT /S 9 Tf <4161B780> Tj /Z 9 Tf <4133D580> Tj ET"
        objects = identity_objects(source, b"")
        objects[2] = objects[2].replace(b"/F 5 0 R", b"/S 5 0 R/Z 6 0 R")
        objects[4] = b"<</Type/Font/Subtype/Type1/BaseFont/Symbol>>"
        objects[5] = b"<</Type/Font/Subtype/Type1/BaseFont/ZapfDingbats>>"
        data = classic_pdf(objects)
        self.open_for_inspection(data)
        option = self.get("#allowStandardSymbolic")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextValue")).to_be_empty()
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("Αα•✡✓→")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "Symbol · Decoded [11, 21) → scalars [0, 3)",
            "Unmapped · Decoded [11, 21) → scalars [3, 3)",
            "ZapfDingbats · Decoded [33, 43) → scalars [3, 6)",
            "Unmapped · Decoded [33, 43) → scalars [6, 6)",
        ])
        links.nth(2).click()
        expect(self.get("#position")).to_have_text("Byte 33")
        self.open_for_inspection(data)
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextValue")).to_be_empty()

    def test_standard_type1_is_scoped_to_one_file(self):
        self.page.click('[data-view="explore"]')
        objects = identity_objects(b"BT /F 9 Tf <2760AE> Tj ET", b"")[:5]
        objects[4] = b"<</Type/Font/Subtype/Type1/BaseFont/Times-Roman>>"
        self.open_for_inspection(classic_pdf(objects))
        option = self.get("#allowStandardType1")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextValue")).to_be_empty()
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("’‘ﬁ")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("StandardEncoding · Decoded [11, 19) → scalars [0, 3)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")
        objects[4] = b"<</Type/Font/Subtype/Type1/BaseFont/Courier/FontDescriptor 6 0 R>>"
        objects.extend([b"7 0 R", b"null"])
        self.open_for_inspection(classic_pdf(objects))
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextValue")).to_be_empty()
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("’‘ﬁ")

    def test_missing_descriptor_type_is_scoped_to_the_current_file(self):
        self.page.set_viewport_size({"width": 360, "height": 800})
        self.page.click('[data-view="explore"]')
        objects = identity_objects(b"BT /F 9 Tf <4142> Tj ET", b"")
        objects[4] = (b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding<</Differences[65/B/fi]>>"
                      b"/FontDescriptor 6 0 R>>")
        objects[5] = b"<</FontName/Helvetica/Flags 4>>"
        self.open_for_inspection(classic_pdf(objects))
        option = self.get("#allowMissingDescriptorType")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextStatus")).to_contain_text("Unsupported or unverified font encoding")
        option.check()
        expect(self.get("#allowWideSimpleCodespace")).not_to_be_checked()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("Bﬁ")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 Differences · Decoded [11, 17) → scalars [0, 2)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")
        option.uncheck()
        expect(link).to_have_count(0)
        expect(self.get("#pageTextValue")).to_be_empty()
        option.check()
        objects[5] = b"<</Type/Page/FontName/Helvetica/Flags 4>>"
        self.open_for_inspection(classic_pdf(objects))
        expect(option).not_to_be_checked()
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextStatus")).to_contain_text("Unsupported or unverified font encoding")

    def test_adobe_glyph_sequences_keep_source_bytes_and_reset_on_upload(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        stream = next(c["stream"] for c in cases if c["id"] == "adobe-glyph-sequences").encode("ascii")
        objects = identity_objects(stream, b"")[:5]
        objects[4] = (b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding<</BaseEncoding/WinAnsiEncoding"
                      b"/Differences[65/f_f/f#5Fi/f_f_i#2Eliga/fi/f_unknown/f_f_l]>>>>")
        raw = classic_pdf(objects)
        self.open_for_inspection(raw)
        option = self.get("#allowGlyphSequences")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextValue")).to_have_text("ﬁ")
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("fffiffiﬁffl")
        expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "Type 1 Differences · Decoded [11, 25) → scalars [0, 8)",
            "Unmapped · Decoded [11, 25) → scalars [8, 8)",
            "Type 1 Differences · Decoded [11, 25) → scalars [8, 11)",
        ])
        links.nth(2).click()
        expect(self.get("#position")).to_have_text("Byte 11")
        self.open_for_inspection(raw)
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextValue")).to_have_text("ﬁ")

    def test_path_recovery_keeps_byte_links_and_resets_on_upload(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        option = self.get("#allowPathRecovery")
        links = self.get("#pageTextLinks button")
        for name, at in (("empty-fill", 15), ("path-style", 42), ("leading-clip", 29)):
            stream = next(c["stream"] for c in cases if c["id"] == name).encode("ascii")
            objects = identity_objects(stream, b"")[:5]
            objects[4] = b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"
            self.open_for_inspection(classic_pdf(objects))
            expect(option).not_to_be_checked()
            expect(self.get("#pageTextStatus")).to_contain_text("Unicode unavailable")
            expect(links).to_have_count(0)
            option.check()
            self.page.click("#inspectPage")
            expect(self.get("#pageTextValue")).to_have_text("A")
            if not links.is_visible():
                self.page.click("#pageTextSummary")
            expect(links).to_have_text(f"WinAnsi · Decoded [{at}, {at + 3}) → scalars [0, 1)")
            links.click()
            expect(self.get("#position")).to_have_text(f"Byte {at}")

    def test_tounicode_gaps_keep_individual_sources(self):
        self.page.click('[data-view="explore"]')
        cmap = (b"begincmap 1 begincodespacerange <41><43> endcodespacerange "
                b"1 beginbfchar <41><00660069> endbfchar endcmap")
        objects = identity_objects(b"BT /F 9 Tf <41424344> Tj ET", cmap)
        objects[4] = (b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding<</BaseEncoding/WinAnsiEncoding"
                      b"/Differences[65/X/asteriskmath]>>/ToUnicode 6 0 R>>")
        raw = classic_pdf(objects)
        self.open_for_inspection(raw)
        option = self.get("#allowToUnicodeGaps")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextValue")).to_have_text("fi")
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("fi∗C")
        expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "ToUnicode · Decoded [11, 21) → scalars [0, 2)",
            "ToUnicode gap · Type 1 Differences · Decoded [11, 21) → scalars [2, 3)",
            "ToUnicode gap · WinAnsi · Decoded [11, 21) → scalars [3, 4)",
            "Outside codespace · Decoded [11, 21) → scalars [4, 4)",
        ])
        links.nth(1).click()
        expect(self.get("#position")).to_have_text("Byte 11")
        self.open_for_inspection(raw)
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextValue")).to_have_text("fi")

    def test_tounicode_gap_uses_embedded_program_only_after_a_miss(self):
        self.page.click('[data-view="explore"]')
        cmap = (b"begincmap 1 begincodespacerange <41><42> endcodespacerange "
                b"1 beginbfchar <41><00660069> endbfchar endcmap")
        objects = identity_objects(b"BT /F 9 Tf <41424243> Tj ET", cmap)
        objects[4] = (b"<</Type/Font/Subtype/Type1/BaseFont/Sample/ToUnicode 6 0 R/FontDescriptor"
                      b"<</Type/FontDescriptor/FontName/Sample/Flags 4/FontFile3 7 0 R>>>>")
        data = bytes.fromhex(
            "01000401 0001010107 53616d706c65 000101010a ba0fb610c1118bcd12 "
            "0001010108 657073696c6f6e 0000 01014102 00003b01870024 "
            "0004010102030405 0e0e0e0e"
        )
        objects.append(payload(zlib.compress(data), b"/Subtype/Type1C/Filter/FlateDecode"))
        self.open_for_inspection(classic_pdf(objects))
        option = self.get("#allowToUnicodeGaps")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextValue")).to_have_text("fi")
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("fiεε")
        expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "ToUnicode · Decoded [11, 21) → scalars [0, 2)",
            "ToUnicode gap · Type 1 program · Decoded [11, 21) → scalars [2, 4)",
            "Outside codespace · Decoded [11, 21) → scalars [4, 4)",
        ])
        links.nth(1).click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_wide_simple_codespace_is_scoped_and_preserves_byte_links(self):
        self.page.set_viewport_size({"width": 360, "height": 800})
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        cmap = next(c["stream"] for c in cases if c["id"] == "wide-simple-codespace").encode("ascii")
        objects = identity_objects(b"BT /F 9 Tf <208081ff> Tj ET", cmap)
        composite = classic_pdf(objects)
        objects[4] = b"<</Type/Font/Subtype/TrueType/Encoding/WinAnsiEncoding/ToUnicode 6 0 R>>"
        raw = classic_pdf(objects)
        self.open_for_inspection(raw)
        option = self.get("#allowWideSimpleCodespace")
        links = self.get("#pageTextLinks button")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextStatus")).to_contain_text("Couldn’t load this font")
        expect(links).to_have_count(0)
        option.check()
        expect(self.get("#allowCompactObjectZero")).not_to_be_checked()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("fiαβ")
        expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")
        self.page.click("#pageTextSummary")
        expect(links).to_have_text([
            "ToUnicode · repaired codespace · Decoded [11, 21) → scalars [0, 4)",
            "Unmapped · Decoded [11, 21) → scalars [4, 4)",
        ])
        links.first.click()
        expect(self.get("#position")).to_have_text("Byte 11")
        expect(self.get("#glyph")).to_have_text("<")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        option.uncheck()
        expect(links).to_have_count(0)
        expect(self.get("#pageTextValue")).to_be_empty()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextStatus")).to_contain_text("Couldn’t load this font")
        option.check()
        self.open_for_inspection(composite)
        expect(option).not_to_be_checked()
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextStatus")).to_contain_text("Couldn’t load this font")
        expect(links).to_have_count(0)

    def test_wrapped_split_simple_font_keeps_the_declared_byte_zero(self):
        self.page.click('[data-view="explore"]')
        cmap = (b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap "
                b"2 begincodespacerange <00><FF> <0100><FFFF> endcodespacerange "
                b"3 beginbfchar <00><FFFD> <00><2212> <02><00D7> endbfchar "
                b"endcmap CMapName currentdict /CMap defineresource pop end end")
        objects = identity_objects(b"BT /F 9 Tf <0002> Tj ET", cmap)
        objects[4] = b"<</Type/Font/Subtype/Type1/ToUnicode 6 0 R>>"
        self.open_for_inspection(classic_pdf(objects))
        expect(self.get("#pageTextStatus")).to_contain_text("Couldn’t load this font")
        self.get("#allowWideSimpleCodespace").check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("−×")
        self.page.click("#pageTextSummary")
        expect(self.get("#pageTextLinks button")).to_have_text(
            "ToUnicode · repaired codespace · Decoded [11, 17) → scalars [0, 2)")

    def test_unused_wide_space_keeps_high_bytes_outside_gap_recovery(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        cmap = next(c["stream"] for c in cases if c["id"] == "tounicode-unused-codespace")
        objects = identity_objects(b"BT /F 9 Tf <41eeeff0ff> Tj ET", cmap.encode("ascii"))
        objects[4] = b"<</Type/Font/Subtype/TrueType/Encoding/WinAnsiEncoding/ToUnicode 6 0 R>>"
        self.open_for_inspection(classic_pdf(objects))
        option = self.get("#allowWideSimpleCodespace")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextStatus")).to_contain_text("Couldn’t load this font")
        option.check()
        self.get("#allowToUnicodeGaps").check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("fiαβ")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "ToUnicode · repaired codespace · Decoded [11, 23) → scalars [0, 4)",
            "Outside codespace · Decoded [11, 23) → scalars [4, 4)",
        ])
        links.last.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_padded_simple_sources_require_opt_in_and_link_the_original_show(self):
        self.page.click('[data-view="explore"]')
        cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
        for name, codes, expected in [("space", "412041", "fi fi"), ("ranges", "4142ff", "αβ🚀")]:
            with self.subTest(name=name):
                cmap = next(c["stream"] for c in cases if c["id"] == f"tounicode-padded-{name}")
                objects = identity_objects(f"BT /F 9 Tf <{codes}> Tj ET".encode("ascii"), cmap.encode("ascii"))
                objects[4] = b"<</Type/Font/Subtype/Type1/Encoding/WinAnsiEncoding/ToUnicode 6 0 R>>"
                self.open_for_inspection(classic_pdf(objects))
                option = self.get("#allowWideSimpleCodespace")
                expect(option).not_to_be_checked()
                expect(self.get("#pageTextStatus")).to_contain_text("Couldn’t load this font")
                option.check()
                self.page.click("#inspectPage")
                expect(self.get("#pageTextValue")).to_have_text(expected)
                self.page.click("#pageTextSummary")
                link = self.get("#pageTextLinks button")
                expect(link).to_have_text(
                    f"ToUnicode · repaired codespace · Decoded [11, 19) → scalars [0, {len(expected)})"
                )
                link.click()
                expect(self.get("#position")).to_have_text("Byte 11")
                expect(self.get("#glyph")).to_have_text("<")

    def test_counted_tounicode_eol_preserves_the_text_link(self):
        self.page.click('[data-view="explore"]')
        raw = (ROOT / "fixtures/synthetic/mapped.pdf").read_bytes()
        self.open_for_inspection(raw[:520] + b"224" + raw[523:778] + b"\r" + raw[779:])
        option = self.get("#flateEol")
        expect(option).to_have_value("strict")
        for mode in ("lines", "all"):
            expect(self.get("#pageTextStatus")).to_contain_text("Couldn’t load this font")
            option.select_option(mode)
            self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("fi")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("ToUnicode · Decoded [15, 19) → scalars [0, 2)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 15")
        option.select_option("strict")
        expect(link).to_have_count(0)
        self.page.click("#inspectPage")
        expect(self.get("#pageTextStatus")).to_contain_text("Couldn’t load this font")

    def test_page_text_map_precedence_sources_and_missing_mapping(self):
        self.page.set_viewport_size({"width": 360, "height": 800})
        self.page.click('[data-view="explore"]')
        raw = (ROOT / "fixtures/synthetic/mapped.pdf").read_bytes()
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("fi")
        expect(self.get("#pageTextStatus")).to_contain_text("2 scalars")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("ToUnicode · Decoded [15, 19) → scalars [0, 2)")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        link.click()
        expect(self.get("#position")).to_have_text("Byte 15")
        expect(self.get("#glyph")).to_have_text("<")
        self.page.click("#inspectPage")
        expect(self.get("#pageText")).to_be_hidden()
        for pdf, label in [(raw.replace(b"<21>", b"<22>"), "Unmapped"),
                           (raw.replace(b"/ToUnicode", b"/NoUnicode"), "Missing map")]:
            self.open_for_inspection(pdf)
            expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")
            expect(self.get("#pageTextValue")).to_be_empty()
            self.page.click("#pageTextSummary")
            expect(link).to_contain_text(label)

    def test_type1c_pstricks_source(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <62> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+PSTricksDotFont"
                     b"/Encoding<</Differences[98/Bullet]>>/FontDescriptor"
                     b"<</Type/FontDescriptor/FontName/ABCDEF+PSTricksDotFont/Flags 4/FontFile3 6 0 R>>>>>>>>")
        data = bytes.fromhex(
            "01000401 0001010110 5053547269636b73446f74466f6e74 0001010110 f81c02 f81d03 e50fe210e8118bf012 "
            "00030101071423 42756c6c6574 5053547269636b7320446f7473 5053547269636b73446f74466f6e74 "
            "0000 000162 000187 0002010102030e0e"
        )
        stream = payload(zlib.compress(data), b"/Subtype/Type1C/Filter/FlateDecode")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources))
        expect(self.get("#pageTextValue")).to_be_empty()
        self.get("#allowPstricksBullet").check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("•")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 Differences · Decoded [11, 15) → scalars [0, 1)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_bookmaster_pointer_source(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <02> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/BookMaster"
                     b"/Encoding<</Differences[2/SM590000]>>/FontDescriptor"
                     b"<</Type/FontDescriptor/FontName/BookMaster/Flags 6/FontFile3 6 0 R>>>>>>>>")
        data = bytes.fromhex(
            "01000401 000101010b 426f6f6b4d6173746572 000101010e f81c0c16 cc0f ca10 cf11 8bd712 "
            "000201010913 534d353930303030 426f6f6b4d6173746572 0000 0000 000187 000201010203 0e0e"
        )
        stream = payload(zlib.compress(data), b"/Subtype/Type1C/Filter/FlateDecode")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("►")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 Differences · Decoded [11, 15) → scalars [0, 1)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_type1c_exact_symbol_sources(self):
        self.page.click('[data-view="explore"]')
        for name, codes, value, font in [
            (b"CMEX10", b"0c320e", "⏐⎡",
             "01000401 000101010e 4142434445462b434d45583130 "
             "000101011e f81b00 f81c02 f81d03 f81704 1c00810f 1c007910 1c008611 8b1c009012 "
             "00050101080e1d2a37 3030332e303032 434d45583130 436f6d7075746572204d6f6465726e "
             "76657874656e6473696e676c65 627261636b65746c6566747470 0000 80020c32010e018a "
             "00018a018b 000301010203040e0e0e"),
            (b"Dingbats", b"2b332c", "☞✓",
             "01000401 0001010110 4142434445462b44696e6762617473 "
             "000101011e f81b00 f81c02 f81d03 f81804 1c006b0f 1c006310 1c007011 8b1c007a12 "
             "000501010811191c1f 3030312e303035 44696e676261747320 44696e6762617473 613132 613139 "
             "0000 80022b33012c018a 00018a018b 000301010203040e0e0e"),
        ]:
            first = b"BT /F 9 Tf <%s> Tj\n" % codes
            resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+%s/FontDescriptor"
                         b"<</Type/FontDescriptor/FontName/ABCDEF+%s/Flags 6/FontFile3 6 0 R>>>>>>>>" % (name, name))
            stream = payload(zlib.compress(bytes.fromhex(font)), b"/Subtype/Type1C/Filter/FlateDecode")
            self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources))
            expect(self.get("#pageTextValue")).to_have_text(value)
            expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")
            self.page.click("#pageTextSummary")
            links = self.get("#pageTextLinks button")
            expect(links).to_have_text([
                "Type 1 program · Decoded [11, 19) → scalars [0, 2)",
                "Unmapped · Decoded [11, 19) → scalars [2, 2)",
            ])
            links.first.click()
            expect(self.get("#position")).to_have_text("Byte 11")
            expect(self.get("#glyph")).to_have_text("<")

    def test_type1c_subset_sources(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf (ABC) Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+Sample/FontDescriptor"
                     b"<</Type/FontDescriptor/FontName/ABCDEF+Sample/Flags 4/FontFile3 6 0 R>>>>>>>>")
        data = bytes.fromhex(
            "01000401 000101010e 4142434445462b53616d706c65 000101010e f81c0c16 cc0fc810d3118bdf12 "
            "00020101080e 657073696c6f6e 53616d706c65 0000 01014102 00003b01870024 "
            "0004010102030405 0e0e0e0e"
        )
        stream = payload(zlib.compress(data), b"/Subtype/Type1C/Filter/FlateDecode")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("ZεC")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 program · Decoded [11, 16) → scalars [0, 3)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_type1c_compressed_range_sources(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf (ABC) Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+Sample/FontDescriptor"
                     b"<</Type/FontDescriptor/FontName/ABCDEF+Sample/Flags 4/FontFile3 6 0 R>>>>>>>>")
        data = bytes.fromhex(
            "01000401 0001010107 53616d706c65 000101010a ba0fb610c1118bcd12 "
            "0001010108 657073696c6f6e 0000 01014102 00003b01870024 "
            "0004010102030405 0e0e0e0e"
        )
        stream = payload(zlib.compress(data), b"/Subtype/Type1C/Filter/FlateDecode")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("ZεC")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 program · Decoded [11, 16) → scalars [0, 3)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

        resources = resources.replace(b"/FontDescriptor<<", b"/Encoding/WinAnsiEncoding/FontDescriptor<<")
        pdf = split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources)
        self.open_for_inspection(pdf)
        option = self.get("#allowConfirmedWinAnsi")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextStatus")).to_contain_text("Unsupported or unverified font encoding")
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("C")
        expect(self.get("#pageTextStatus")).to_contain_text("2 unmapped codes omitted")
        self.page.click("#pageTextSummary")
        expect(link.nth(0)).to_contain_text("Missing map")
        expect(link.nth(1)).to_have_text("Type1C-confirmed WinAnsi · Decoded [11, 16) → scalars [0, 1)")
        link.nth(1).click()
        expect(self.get("#position")).to_have_text("Byte 11")
        self.open_for_inspection(pdf)
        expect(option).not_to_be_checked()

    def test_manfnt_bend_links_to_the_original_code(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <7F> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+manfnt/FontDescriptor"
                     b"<</Type/FontDescriptor/FontName/ABCDEF+manfnt/Flags 4/FontFile 6 0 R>>>>>>>>")
        clear = (b"%!PS-AdobeFont-1.0: manfnt 1.0\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /ABCDEF+manfnt def\n/FontInfo 14 dict dup begin\n/version (1.0) readonly def\n"
                 b"/FamilyName (manfnt) readonly def\n/FullName (manfnt) readonly def\n"
                 b"/Weight (Medium) readonly def\nend readonly def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\ndup 127 /char7f put\n"
                 b"readonly def\ncurrentdict end\ncurrentfile eexec\n")
        stream = (b"<</Length %d/Length1 %d/Length2 4/Length3 0>>\nstream\n"
                  % (len(clear) + 4, len(clear))) + clear + b"xxxx\nendstream"
        pdf = split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources)
        self.open_for_inspection(pdf)
        expect(self.get("#pageTextValue")).to_have_text("☡")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 program · Decoded [11, 15) → scalars [0, 1)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_wasy_signs_links_to_the_original_code(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <191A> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+wasy10/FontDescriptor"
                     b"<</Type/FontDescriptor/FontName/ABCDEF+wasy10/Flags 4/FontFile 6 0 R>>>>>>>>")
        clear = (b"%!PS-AdobeFont-1.0: wasy10 001.001\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /ABCDEF+wasy10 def\n/FontInfo 10 dict dup begin\n/version (001.001) readonly def\n"
                 b"/FamilyName (wasy) readonly def\n/FullName (wasy10) readonly def\n"
                 b"/Weight (Regular) readonly def\nend readonly def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\ndup 25 /female put\ndup 26 /male put\n"
                 b"readonly def\ncurrentdict end\ncurrentfile eexec\n")
        stream = (b"<</Length %d/Length1 %d/Length2 4/Length3 0>>\nstream\n"
                  % (len(clear) + 4, len(clear))) + clear + b"xxxx\nendstream"
        pdf = split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources)
        self.open_for_inspection(pdf)
        expect(self.get("#pageTextValue")).to_have_text("♀♂")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 program · Decoded [11, 17) → scalars [0, 2)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_picture_symbols_keep_supplementary_heads_and_source_bytes(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <1B362D3F0040> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+LINE10/FontDescriptor"
                     b"<</Type/FontDescriptor/FontName/ABCDEF+LINE10/Flags 4/FontFile 6 0 R>>>>>>>>")
        clear = (b"%!PS-AdobeFont-1.0: LINE10 003.002\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /ABCDEF+LINE10 def\n/UniqueID 5011940 def\n"
                 b"/FontInfo 7 dict dup begin\n/version (003.002) readonly def\n"
                 b"/FamilyName (LaTeX) readonly def\n/FullName (LINE10) readonly def\n"
                 b"/Weight (Medium) readonly def\nend readonly def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\ndup 27 /a27 put\ndup 54 /a54 put\n"
                 b"dup 45 /a45 put\ndup 63 /a63 put\ndup 0 /a0 put\ndup 64 /a64 put\n"
                 b"readonly def\ncurrentdict end\ncurrentfile eexec\n")
        stream = (b"<</Length %d/Length1 %d/Length2 4/Length3 0>>\nstream\n"
                  % (len(clear) + 4, len(clear))) + clear + b"xxxx\nendstream"
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("\U0001f890\U0001f891\U0001f892\U0001f893")
        expect(self.get("#pageTextStatus")).to_contain_text("2 unmapped codes omitted")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button").first
        expect(link).to_have_text("Type 1 program · Decoded [11, 25) → scalars [0, 4)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_pfa_symbols_follow_the_fontfile_separator_and_descriptor_options(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <0C1D21> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+bbding/FontDescriptor"
                     b"<</FontName/ABCDEF+bbding/Flags 4/FontFile 6 0 R>>>>>>>>")
        clear = (b"%!PS-AdobeFont-1.0: bbding 001.000\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /ABCDEF+bbding def\n/XUID [1021 815 1457696305 14564588] def\n"
                 b"/FontInfo 5 dict dup begin\n/version (001.000) readonly def\n"
                 b"/FamilyName (bbding) readonly def\n/FullName (bbding) readonly def\n"
                 b"/Weight (Medium) readonly def\nend readonly def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\ndup 12 /enc-12 put\n"
                 b"dup 29 /enc-29 put\ndup 33 /enc-33 put\nreadonly def\ncurrentdict end\ncurrentfile eexec\n")
        data = zlib.compress(clear + b"xxxx") + b"\n"
        stream = (b"<</Filter/FlateDecode/Length %d/Length1 %d/Length2 4/Length3 0>>\nstream\n"
                  % (len(data), len(clear))) + data + b"endstream"
        pdf = split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources)
        self.open_for_inspection(pdf)
        option = self.get("#allowMissingDescriptorType")
        expect(option).not_to_be_checked()
        expect(self.get("#pageTextStatus")).to_contain_text("3 unmapped codes omitted")
        option.check()
        self.page.click("#inspectPage")
        expect(self.get("#pageTextStatus")).to_contain_text("3 unmapped codes omitted")
        self.get("#flateEol").select_option("lines")
        self.page.click("#inspectPage")
        expect(self.get("#pageTextValue")).to_have_text("✉✑✓")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 program · Decoded [11, 19) → scalars [0, 3)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")
        self.open_for_inspection(pdf)
        expect(option).not_to_be_checked()
        expect(self.get("#flateEol")).to_have_value("strict")

    def test_type1_dingbat_names_are_font_specific(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <212B49D5> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+Dingbats/FontDescriptor"
                     b"<</Type/FontDescriptor/FontName/ABCDEF+Dingbats/Flags 4/FontFile 6 0 R>>>>>>>>")
        clear = (b"%!PS-AdobeFont-1.0: Dingbats 001.005\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /ABCDEF+Dingbats def\n/FontInfo 5 dict dup begin\n"
                 b"/FamilyName (Dingbats) readonly def\n/FullName (Dingbats ) readonly def\n"
                 b"/Weight (Regular) readonly def\nend readonly def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\ndup 33 /a1 put\ndup 43 /a12 put\n"
                 b"dup 73 /a36 put\ndup 213 /a161 put\nreadonly def\ncurrentdict end\ncurrentfile eexec\n")
        stream = payload(clear + b"xxxx", b"/Length1 %d/Length2 4/Length3 0" % len(clear))
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("✁☞✩→")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 program · Decoded [11, 21) → scalars [0, 4)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_type1_embedded_program_sources(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf (AB) Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Sample/FontDescriptor"
                     b"<</Type/FontDescriptor/FontName/Sample/Flags 4/FontFile 6 0 R>>>>>>>>")
        clear = (b"%!PS-AdobeFont-1.0: Sample 1.0\n11 dict begin\n/FontType 1 def\n"
                 b"/FontName /Sample def\n/PaintType 0 def\n/Encoding 256 array\n"
                 b"0 1 255 {1 index exch /.notdef put} for\ndup 65 /Z put\ndup 66 /epsilon put\n"
                 b"readonly def\ncurrentdict end\ncurrentfile eexec\n")
        stream = payload(clear + b"xxxx", b"/Length1 %d/Length2 4/Length3 0" % len(clear))
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("Zε")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 program · Decoded [11, 15) → scalars [0, 2)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

        tex = clear.replace(b"/Encoding", b"/FontInfo 8 dict dup begin\n/ascent 750 def\nend readonly def\n/Encoding")
        tex = tex.replace(b"/Z put", b"/visiblespace put").replace(b"/epsilon put", b"/u1040C.alt put")
        stream = payload(tex + b"xxxx", b"/Length1 %d/Length2 4/Length3 0" % len(tex))
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("␣𐐌")
        self.page.click("#pageTextSummary")
        expect(link).to_have_text("Type 1 program · Decoded [11, 15) → scalars [0, 2)")

        commented = clear.replace(b"11 dict begin", "\n% Créateur\n13 dict dup begin".encode())
        info = b"/FontInfo 10 dict dup begin\n% dup 65 /A put\n/FSType 8 def\nend readonly def\n"
        commented = commented.replace(b"/Encoding", info + b"/Encoding")
        stream = payload(commented + b"xxxx", b"/Length1 %d/Length2 4/Length3 0" % len(commented))
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=stream, resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("Zε")
        self.page.click("#pageTextSummary")
        expect(link).to_have_text("Type 1 program · Decoded [11, 15) → scalars [0, 2)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_type1_cmex_differences_sources(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf (WXYZ) Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Times-Roman/Encoding"
                     b"<</Differences[87/parenleftbigg/summationdisplay/uniontext.alt/parenrightbigg]>>>>>>>>")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=b"null", resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("(∑⋃)")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 Differences · Decoded [11, 17) → scalars [0, 4)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_type1_tex_relation_sources(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <611B7F0A17BE> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Times-Roman/Encoding"
                     b"<</Differences[97/turnstileright 27/simequal 127/tie 10/harpoonleftright 23/cwm 190/arrowhorizex]>>>>>>>>")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=b"null", resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("⊣≅\u0361⇌\u200c⎯")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 Differences · Decoded [11, 25) → scalars [0, 6)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_type1_math_slot_sources(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <783F797E7FC47C> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Times-Roman/Encoding"
                     b"<</Differences[120/arrowtp/arrowbt 63/arrowvertex 126/arrowdbltp/arrowdblbt 196/arrowdblbt 124/dotlessj]>>>>>>>>")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=b"null", resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("↑⏐↓⇑⇓⇓𝚥")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 Differences · Decoded [11, 27) → scalars [0, 7)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_type1_ts1_sign_sources(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <9395> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Times-Roman/Encoding"
                     b"<</Differences[147/recipe 149/gnaborretni]>>>>>>>>")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=b"null", resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("℞⸘")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 Differences · Decoded [11, 17) → scalars [0, 2)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_type1_tex_slot_sources(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <0C1120313F74> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Times-Roman/Encoding"
                     b"<</Differences[12/vextendsingle 17/dotlessj 32/suppress 49/oneoldstyle 63/arrowvertex 116/radicalbt]>>>>>>>>")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=b"null", resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("⏐ȷ̷1⏐⎷")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 Differences · Decoded [11, 25) → scalars [0, 6)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_type1_tex_symbol_sources(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf (KLMN) Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Times-Roman/Encoding"
                     b"<</Differences[75/planckover2pi1/lessmuch/similarequal/circleminus]>>>>>>>>")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=b"null", resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("ℏ≪≃⊖")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 Differences · Decoded [11, 17) → scalars [0, 4)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_type1_component_sources(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf (ABCD) Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Times-Roman/Encoding"
                     b"<</Differences[65/parenlefttp/parenleftex/parenleftbt/braceex]>>>>>>>>")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, sixth=b"null", resources=resources))
        expect(self.get("#pageTextValue")).to_have_text("⎛⎜⎝⎪")
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button")
        expect(link).to_have_text("Type 1 Differences · Decoded [11, 17) → scalars [0, 4)")
        link.click()
        expect(self.get("#position")).to_have_text("Byte 11")

    def test_truetype_macroman_indirect_descriptor(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 12 Tf <80DBCAADDE> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/TrueType/BaseFont/Sample"
                     b"/FontDescriptor 6 0 R/Encoding/MacRomanEncoding>>>>>>")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, resources=resources,
                                            sixth=b"<</Type/FontDescriptor/FontName/Sample/Flags 32>>"))
        expect(self.get("#pageTextStatus")).to_contain_text("4 scalars · 1 unmapped code omitted")
        self.assertEqual(self.get("#pageTextValue").text_content(), "Ä¤\u00a0ﬁ")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "MacRoman · Decoded [12, 24) → scalars [0, 3)",
            "Unmapped · Decoded [12, 24) → scalars [3, 3)",
            "MacRoman · Decoded [12, 24) → scalars [3, 4)",
        ])
        links.first.click()
        expect(self.get("#position")).to_have_text("Byte 12")

    def test_truetype_macroman_differences(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 12 Tf <4180DBCA> Tj\n"
        resources = (b"<</Font<</F<</Type/Font/Subtype/TrueType/BaseFont/Sample"
                     b"/FontDescriptor 6 0 R/Encoding<</BaseEncoding/MacRomanEncoding/Differences[65/B 219/Euro]>>>>>>>>")
        self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first, resources=resources,
                                            sixth=b"<</Type/FontDescriptor/FontName/Sample/Flags 32>>"))
        expect(self.get("#pageTextStatus")).to_contain_text("4 scalars")
        self.assertEqual(self.get("#pageTextValue").text_content(), "BÄ€\u00a0")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "TrueType Differences · Decoded [12, 22) → scalars [0, 1)",
            "MacRoman · Decoded [12, 22) → scalars [1, 2)",
            "TrueType Differences · Decoded [12, 22) → scalars [2, 3)",
            "MacRoman · Decoded [12, 22) → scalars [3, 4)",
        ])
        links.first.click()
        expect(self.get("#position")).to_have_text("Byte 12")

    def test_type1_macroman_currency_hole_and_sources(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /M 12 Tf <80DBCAADDE> Tj\n"

        def inspect(declaration, target=b"null"):
            resources = (b"<</Font<</M<</Type/Font/Subtype/Type1/BaseFont/Times-Roman/Encoding"
                         + declaration + b">>>>>>")
            self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first,
                                                sixth=target, resources=resources))

        for declaration, target in [(b"/MacRomanEncoding", b"null"), (b" 6 0 R", b"/Mac#52omanEncoding"),
                                    (b"<</BaseEncoding 6 0 R>>", b"/MacRomanEncoding")]:
            inspect(declaration, target)
            expect(self.get("#pageTextStatus")).to_contain_text("4 scalars · 1 unmapped code omitted")
            self.assertEqual(self.get("#pageTextValue").text_content(), "Ä¤\u00a0ﬁ")
            self.page.click("#pageTextSummary")
            links = self.get("#pageTextLinks button")
            expect(links).to_have_text([
                "MacRoman · Decoded [12, 24) → scalars [0, 3)",
                "Unmapped · Decoded [12, 24) → scalars [3, 3)",
                "MacRoman · Decoded [12, 24) → scalars [3, 4)",
            ])
            links.nth(1).click()
            expect(self.get("#position")).to_have_text("Byte 12")
            expect(self.get("#glyph")).to_have_text("<")
        inspect(b" 6 0 R")
        expect(self.get("#pageTextStatus")).to_contain_text("5 unmapped codes omitted")
        expect(self.get("#pageTextLinks button")).to_contain_text("Missing map")
        inspect(b" 6 0 R", b"(MacRomanEncoding)")
        expect(self.get("#pageTextStatus")).to_contain_text("unverified font encoding")
        expect(self.get("#pageTextValue")).to_be_empty()
        expect(self.get("#pageTextLinks button")).to_have_count(0)

    def test_type1_differences_sources_misses_and_invalid_runs(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf (AB) Tj <0203274380> Tj\n"

        def inspect(changes, base=b""):
            resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Times-Roman/Encoding<<"
                         + base + b"/Differences 6 0 R>>>>>>>>")
            self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first,
                                                sixth=changes, resources=resources))

        runs = b"[65/B/A/.notdef 2/fi/fl]"
        inspect(runs)
        expect(self.get("#pageTextValue")).to_have_text("BAﬁﬂ’")
        expect(self.get("#pageTextStatus")).to_contain_text("5 scalars · 2 unmapped codes omitted")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "Type 1 Differences · Decoded [11, 15) → scalars [0, 2)",
            "Type 1 Differences · Decoded [19, 31) → scalars [2, 4)",
            "StandardEncoding · Decoded [19, 31) → scalars [4, 5)",
            "Unmapped · Decoded [19, 31) → scalars [5, 5)",
        ])
        links.nth(1).click()
        expect(self.get("#position")).to_have_text("Byte 19")
        expect(self.get("#glyph")).to_have_text("<")
        inspect(runs, b"/BaseEncoding/WinAnsiEncoding")
        expect(self.get("#pageTextValue")).to_have_text("BAﬁﬂ'€")
        expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")
        expect(links.last).to_contain_text("WinAnsi")
        inspect(runs, b"/BaseEncoding/MacRomanEncoding")
        expect(self.get("#pageTextValue")).to_have_text("BAﬁﬂ'Ä")
        expect(links.last).to_contain_text("MacRoman")
        inspect(runs, b"/BaseEncoding/MacExpertEncoding")
        expect(self.get("#pageTextValue")).to_have_text("BAﬁﬂ")
        expect(self.get("#pageTextStatus")).to_contain_text("3 unmapped codes omitted")
        expect(links.last).to_contain_text("Missing map")
        inspect(b"[65/angbracketleft/epsilon 2/angbracketright/asteriskmath]")
        expect(self.get("#pageTextValue")).to_have_text("⟨ε⟩∗’C")
        self.page.click("#pageTextSummary")
        expect(links.first).to_have_text("Type 1 Differences · Decoded [11, 15) → scalars [0, 2)")
        links.first.click()
        expect(self.get("#position")).to_have_text("Byte 11")
        inspect(b"[65/Aogonek/afii10017#2Ealt.2 2/ahiragana/Delta.alt]")
        expect(self.get("#pageTextValue")).to_have_text("ĄАあ∆’C")
        self.page.click("#pageTextSummary")
        expect(links.first).to_have_text("Type 1 Differences · Decoded [11, 15) → scalars [0, 2)")
        links.first.click()
        expect(self.get("#position")).to_have_text("Byte 11")
        inspect(b"[65/B/A 66/C]")
        expect(self.get("#pageTextValue")).to_be_empty()
        expect(self.get("#pageTextStatus")).to_contain_text("unverified font encoding")
        expect(links).to_have_count(0)

    def test_indirect_font_names_link_to_the_original_code(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <80> Tj "
        resources = (b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont 6 0 R/Encoding/WinAnsiEncoding"
                     b"/FontDescriptor<</Type/FontDescriptor/FontName/Helvetica/Flags 32>>>>>>>>")
        for name in (b"/Helvet#69ca", b"/ABCDEF+Helvetica"):
            self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first,
                                                sixth=name, resources=resources))
            links = self.get("#pageTextLinks button")
            if name == b"/Helvet#69ca":
                expect(self.get("#pageTextValue")).to_have_text("€")
                self.page.click("#pageTextSummary")
                expect(links).to_have_text("WinAnsi · Decoded [11, 15) → scalars [0, 1)")
                links.first.click()
                expect(self.get("#position")).to_have_text("Byte 11")
            else:
                expect(self.get("#pageTextStatus")).to_contain_text("unverified font encoding")
                expect(self.get("#pageTextValue")).to_be_empty()
                expect(links).to_have_count(0)

    def test_page_text_encoding_type_and_indirect_null(self):
        self.page.click('[data-view="explore"]')
        first = b"BT /F 9 Tf <80> Tj\n"

        def inspect(fields, target):
            resources = b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Helvetica/" + fields + b">>>>>>"
            self.open_for_inspection(split_page(b"/Length %d" % len(first), first=first,
                                                sixth=target, resources=resources))
            expect(self.get("#length")).to_have_text(f"{len(first) + 2} bytes")

        inspect(b"Encoding/WinAnsiEncoding/FontDescriptor 6 0 R", b"null")
        expect(self.get("#pageTextValue")).to_have_text("€")
        expect(self.get("#pageTextLinks button")).to_have_text("WinAnsi · Decoded [11, 15) → scalars [0, 1)")
        inspect(b"Encoding 6 0 R", b"<</Type/Encoding/BaseEncoding/WinAnsiEncoding>>")
        expect(self.get("#pageTextValue")).to_have_text("€")
        inspect(b"Encoding<</Type 6 0 R/BaseEncoding/WinAnsiEncoding>>", b"/Encoding")
        expect(self.get("#pageTextStatus")).to_contain_text("unverified font encoding")
        inspect(b"Encoding 6 0 R", b"<</Type/Page/BaseEncoding/WinAnsiEncoding>>")
        expect(self.get("#pageTextValue")).to_be_empty()
        expect(self.get("#pageTextStatus")).to_contain_text("unverified font encoding")
        expect(self.get("#pageTextLinks button")).to_have_count(0)
        # An absent encoding must bypass even an unresolved descriptor.
        inspect(b"Encoding 6 0 R/FontDescriptor 90 0 R", b"null")
        expect(self.get("#pageTextStatus")).to_contain_text("1 unmapped code omitted")
        expect(self.get("#pageTextLinks button")).to_contain_text("Missing map")

    def test_tagged_form_returns_keep_text_links_in_invocation_order(self):
        source = (b"/F 9 Tf /X Do /Span<</ActualText(P)>>BDC /Y Do EMC "
                  b"/ReversedChars BMC BT(DC)Tj ET EMC /X Do BT(E)Tj ET")
        outer = (b"/F 8 Tf /ReversedChars BMC BT<00210022>Tj ET EMC "
                 b"/Span<</ActualText(!)>>BDC BT<0021>Tj ET EMC")
        form = b"/Subtype/Form/BBox[0 0 1 1]"
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Kids[3 0 R]/Count 1/MediaBox[0 0 100 100]/Resources"
            b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Courier/Encoding/WinAnsiEncoding>>>>"
            b"/XObject<</X 5 0 R/Y 6 0 R>>>>>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R>>",
            payload(source),
            payload(outer, form + b"/Resources<</Font<</F<</Type/Font/Subtype/Type0"
                    b"/Encoding/Identity-H/ToUnicode 7 0 R>>>>>>"),
            payload(b"BT(Z)Tj ET", form),
            payload(b"begincmap 1 begincodespacerange <0000><00ff> endcodespacerange "
                    b"2 beginbfchar <0021><0041> <0022><0042> endbfchar endcmap"),
        ])
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("BA!PCDBA!E")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "Identity-H · ToUnicode · Decoded [131, 141) → scalars [0, 2)",
            "ActualText · Decoded [169, 172) → scalars [2, 3)",
            "Covered by ActualText · Decoded [180, 186) → scalars [3, 3)",
            "ActualText · Decoded [32, 35) → scalars [3, 4)",
            "Covered by ActualText · Decoded [197, 200) → scalars [4, 4)",
            "WinAnsi · Decoded [72, 76) → scalars [4, 6)",
            "Identity-H · ToUnicode · Decoded [234, 244) → scalars [6, 8)",
            "ActualText · Decoded [272, 275) → scalars [8, 9)",
            "Covered by ActualText · Decoded [283, 289) → scalars [9, 9)",
            "WinAnsi · Decoded [94, 97) → scalars [9, 10)",
        ])
        for index, offset in [(3, 32), (4, 197), (5, 72), (6, 234), (9, 94)]:
            links.nth(index).click()
            expect(self.get("#position")).to_have_text(f"Byte {offset}")
        sources = self.get("#pageSources button")
        expect(sources).to_have_count(4)
        expect(sources.last).to_contain_text("Form 5 0 R · Decoded [205, 298)")
        sources.last.click()
        expect(self.get("#position")).to_have_text(f"Byte {raw.index(outer)}")

    def test_tagged_forms_inherit_colours_across_dashed_paths(self):
        source = (b"/F 9 Tf BT(A)Tj ET [3 1] 0 d /DeviceRGB cs 0 1 1 0 K /X Do "
                  b"0 0 1 sc 0 0 0 1 SC BT(D)Tj ET")
        outer = (b"1 0 0 sc 0 0 0 1 SC q .5 g 0 sc 1 G 1 SC Q 0 1 0 sc 0 0 1 0 SC "
                 b"[] 0 d 1 2 m 3 4 l S /F 8 Tf BT(B)Tj ET /Y Do 0 g 0 G")
        inner = b"0 1 0 scn 1 0 0 0 SCN /Span<</ActualText(C)>>BDC BT(X)Tj ET EMC"
        form = b"/Subtype/Form/BBox[0 0 1 1]/Resources"
        raw = classic_pdf([
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Kids[3 0 R]/Count 1/MediaBox[0 0 100 100]/Resources"
            b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Courier/Encoding/WinAnsiEncoding>>>>"
            b"/XObject<</X 5 0 R>>>>>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R>>",
            payload(source),
            payload(outer, form + b"<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Helvetica"
                    b"/Encoding/WinAnsiEncoding>>>>/XObject<</Y 6 0 R>>>>"),
            payload(inner, form + b"<<>>"),
        ])
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("ABCD")
        self.page.click("#pageTextSummary")
        links = self.get("#pageTextLinks button")
        expect(links).to_have_text([
            "WinAnsi · Decoded [10, 13) → scalars [0, 1)",
            "WinAnsi · Decoded [183, 186) → scalars [1, 2)",
            "ActualText · Decoded [245, 248) → scalars [2, 3)",
            "Covered by ActualText · Decoded [256, 259) → scalars [3, 3)",
            "WinAnsi · Decoded [81, 84) → scalars [3, 4)",
        ])
        for index, offset in enumerate([10, 183, 245, 256, 81]):
            links.nth(index).click()
            expect(self.get("#position")).to_have_text(f"Byte {offset}")
        sources = self.get("#pageSources button")
        expect(sources).to_have_count(3)
        expect(sources.last).to_contain_text("Form 6 0 R · Decoded [205, 268)")
        sources.last.click()
        expect(self.get("#position")).to_have_text(f"Byte {raw.index(inner)}")

    def test_page_text_links_repeated_forms_without_joining_their_tokens(self):
        def stream(fields, data):
            return (b"<<" + fields + b"/Length %d>>\nstream\n" % len(data) + data + b"\nendstream")

        # Original one-page PDF. The page invokes an image and the same
        # outer form twice. The inner form inherits its selected font.
        source = b"/I Do /X Do /X Do"
        outer = b"/F 9 Tf /Y Do"
        inner = zlib.compress(b"BT(A)Tj ET")
        objects = [
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 100 100]/Contents 4 0 R/Resources<</XObject<</I 5 0 R/X 6 0 R>>>>>>",
            stream(b"", source),
            stream(b"/Subtype/Image/Width 1/Height 1/ImageMask true", b"x"),
            stream(b"/Subtype/Form/BBox[0 0 1 1]/Resources<</XObject<</Y 7 0 R>>"
                   b"/Font<</F<</Type/Font/Subtype/Type1/BaseFont/Courier/Encoding/WinAnsiEncoding>>>>>>", outer),
            stream(b"/Subtype/Form/BBox[0 0 1 1]/Resources<<>>/Filter/FlateDecode", inner),
        ]
        raw = classic_pdf(objects)
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(raw)
        expect(self.get("#pageTextValue")).to_have_text("AA")
        expect(self.get("#contentTokens button")).to_have_count(6)
        expect(self.get("#pageSources button")).to_have_count(5)
        self.page.click("#pageTextSummary")
        link = self.get("#pageTextLinks button").last
        start = len(source) + 2 * len(outer) + 10
        expect(link).to_contain_text(f"Decoded [{start + 2}, {start + 5})")
        link.click()
        expect(self.get("#position")).to_have_text(f"Byte {start + 2}")
        expect(self.get("#glyph")).to_have_text("(")
        form = self.get("#pageSources button").last
        expect(form).to_contain_text(f"Form 7 0 R · Decoded [{start}, {start + 10})")
        form.click()
        expect(self.get("#position")).to_have_text(f"Byte {raw.index(inner)}")
        self.open_for_inspection(raw.replace(b"/Y 7 0 R", b"/Y 6 0 R"))
        expect(self.get("#pageTextStatus")).to_contain_text("Recursive form XObject")
        expect(self.get("#pageTextValue")).to_be_empty()

    def test_page_text_uses_each_pages_resources_for_a_shared_stream(self):
        # Same incremental update as the independent page font reference.
        pdf = (ROOT / "fixtures/synthetic/mapped.pdf").read_bytes()
        pdf += (ROOT / "tests/specification/font_pages.txt").read_bytes()
        pdf += (b"xref\n2 1\n0000001019 00000 n \n8 3\n0000001134 00000 n \n0000001214 00000 n \n0000001324 00000 n \n"
                b"trailer\n<< /Size 11 /Root 1 0 R /Prev 796 >>\nstartxref\n1479\n%%EOF\n")
        self.page.click('[data-view="explore"]')
        self.open_for_inspection(pdf)
        expect(self.get("#pageTextValue")).to_have_text("fi")
        self.page.select_option("#pageChoice", "2")
        expect(self.get("#pageTextValue")).to_have_text("λ")
        expect(self.get("#pageTextLinks button")).to_have_text("ToUnicode · Decoded [15, 19) → scalars [0, 1)")
        self.page.select_option("#pageChoice", "1")
        expect(self.get("#pageTextValue")).to_have_text("fi")

    def test_page_text_does_not_hide_decoded_bytes_on_failure(self):
        self.page.click('[data-view="explore"]')
        pdf = (ROOT / "fixtures/synthetic/hello.pdf").read_bytes()
        self.open_for_inspection(pdf.replace(b"/Helvetica", b"/Symbol   "))
        expect(self.get("#pageTextStatus")).to_contain_text("unverified font encoding")
        expect(self.get("#pageTextValue")).to_be_empty()
        expect(self.get("#length")).to_have_text("44 bytes")
        self.open_for_inspection(split_page(b"/Length 65537", first=b" " * 65536 + b"\n"))
        expect(self.get("#pageTextStatus")).to_contain_text("exceeds a text extraction limit")
        expect(self.get("#length")).to_have_text("65,539 bytes")

    def test_blood_selects_pages_and_links_raw_sources(self):
        self.page.click('[data-view="explore"]')
        # pdf-lib loses the final LF here. The native reader resolves object 6.
        raw = split_page(b"/Length 6 0 R", extra_pages=True)
        self.open_for_inspection(raw)
        expect(self.get("#filesize")).to_contain_text("Blood · Page 1 of 3 · 3 0 R")
        expect(self.get("#contentTokens small")).to_have_text(["Operator [0, 2)", "Operator [3, 5)"])
        first, second = raw.index(b"BT\n"), raw.index(b"ET\n")
        expect(self.get("#pageSources button")).to_have_text([
            f"4 0 R · Decoded [0, 3) → file [{first}, {first+3})",
            f"5 0 R · Decoded [3, 5) → file [{second}, {second+2})",
        ])
        self.get("#pageSources button").last.click()
        expect(self.get("#position")).to_have_text(f"Byte {second}")
        expect(self.get("#glyph")).to_have_text("E")
        self.page.select_option("#pageChoice", "2")
        expect(self.get("#filesize")).to_contain_text("Blood · Page 2 of 3 · 8 0 R · No /Contents")
        expect(self.get("#length")).to_have_text("0 bytes")
        expect(self.get("#pageSources")).to_be_hidden()
        expect(self.get("#spanHint")).to_contain_text("No tokens")
        expect(self.get("#pageTextStatus")).to_have_text("No text on this page")
        self.page.select_option("#pageChoice", "3")
        expect(self.get("#filesize")).to_contain_text("Blood · Page 3 of 3 · 7 0 R")
        expect(self.get("#spanTitle")).to_have_text("Page 3 tokens")
        expect(self.get("#contentTokens small")).to_have_text(["Operator [0, 2)"])
        self.page.click("#inspectPage")
        expect(self.get("#position")).to_have_text(f"Byte {second}")
        self.page.set_input_files("#upload", ROOT / "fixtures/synthetic/hello.pdf")
        expect(self.get("#pagePicker")).to_be_hidden()
        expect(self.get("#inspectPage")).to_have_text("Inspect page 1")

    def test_blood_resolves_file_specifications_before_decoding(self):
        self.page.click('[data-view="explore"]')
        for field, target in [(b"null", b"3"), (b"6 0 R", b"null"), (b"99 0 R", b"3")]:
            with self.subTest(field=field):
                self.open_for_inspection(split_page(b"/Length 3 /F " + field, sixth=target))
                expect(self.get("#filesize")).to_contain_text("Blood · Page 1 of 1")
                expect(self.get("#contentTokens small")).to_have_text(["Operator [0, 2)", "Operator [3, 5)"])
        self.open_for_inspection(split_page(b"/Length 3 /F 6 0 R", sixth=b"(elsewhere.pdf)"))
        expect(self.get("#error")).to_contain_text("External streams")
        expect(self.get("#pageSources")).to_be_hidden()

    def test_blood_inspection_fails_closed_but_allows_another_page(self):
        self.page.click('[data-view="explore"]')
        raw = split_page(b"/Length 3 /F (elsewhere)", extra_pages=True)
        self.open_for_inspection(raw)
        expect(self.get("#error")).to_contain_text("Blood · Couldn’t decode page 1. External streams")
        expect(self.get("#length")).to_have_text(f"{len(raw)} bytes")
        self.page.select_option("#pageChoice", "3")
        expect(self.get("#filesize")).to_contain_text("Page 3 of 3")
        self.page.select_option("#pageChoice", "1")
        expect(self.get("#error")).to_contain_text("External streams")
        expect(self.get("#pageSources")).to_be_hidden()
        expect(self.get("#contentLesson")).to_be_hidden()
        for pdf, message in [
            (split_page(b"/Length 3", refs=b"5 0 R " * 65), "64 streams"),
            (split_page(b"/Length 3 /Filter /LZWDecode"), "stream or filter"),
            (raw.replace(b"startxref", b"startxreF"), "malformed PDF"),
            (raw.replace(b"/Root 1 0 R >>", b"/Root 1 0 R /Encrypt 6 0 R >>"), "Encrypted files"),
        ]:
            with self.subTest(message=message):
                self.open_for_inspection(pdf)
                expect(self.get("#error")).to_contain_text(message)
                expect(self.get("#length")).to_have_text(f"{len(pdf)} bytes")
                expect(self.get("#glyph")).to_have_text("%")

    def test_inspect_page_outside_race_grammar(self):
        raw = (ROOT / "fixtures/synthetic/hello.pdf").read_bytes().replace(b"/F1 18", b"/F1 -1")
        self.page.set_input_files("#raceUpload", {"name": "signed.pdf", "mimeType": "application/pdf",
                                                 "buffer": raw})
        expect(self.get("#raceNote")).to_contain_text("syntax outside")
        self.page.click("#inspectRace")
        expect(self.get("#contentTokens button").nth(2)).to_contain_text("-1")
        expect(self.get("#contentTokens small").nth(2)).to_have_text("Integer [7, 9)")
        self.page.click("#raceFile")
        expect(self.get("#workload")).to_have_text("Whole file · byte classes · 624 bytes")
        expect(self.get("#raceNote")).to_contain_text("syntax outside")

    def inspect_stream(self, first):
        raw = split_page(b"/Length %d" % len(first), b"\n", first)
        self.page.set_input_files("#upload", {"name": "split.pdf", "mimeType": "application/pdf",
                                             "buffer": raw})
        expect(self.get("#length")).to_have_text(f"{len(raw):,} bytes")
        self.page.click("#inspectPage")

    def test_page_token_kinds_offsets_and_stop(self):
        self.page.click('[data-view="explore"]')
        self.inspect_stream(b" " * 65536 + b"[(A\x00) -1.5 <42>] TJ << /K true /N null >> BI ")
        expect(self.get("#contentTokens small")).to_have_text([
            "Array open [65536, 65537)", "Literal [65537, 65541)", "Real [65542, 65546)",
            "Hex string [65547, 65551)", "Array close [65551, 65552)", "Operator [65553, 65555)",
            "Dictionary open [65556, 65558)", "Name [65559, 65561)", "Boolean [65562, 65566)",
            "Name [65567, 65569)", "Null [65570, 65574)", "Dictionary close [65575, 65577)",
        ])
        expect(self.get("#spanHint")).to_contain_text("stopped at byte 65578")
        expect(self.get("#contentTokens button").nth(1)).to_contain_text(r"(A\x00)")
        self.get("#contentTokens button").nth(3).click()
        expect(self.get("#position")).to_have_text("Byte 65547")
        expect(self.get("#glyph")).to_have_text("<")
        self.page.fill("#offset", "65578")
        self.page.press("#offset", "Enter")
        expect(self.get("#glyph")).to_have_text("B")

    def test_page_preview_distinguishes_binary_from_escape_text(self):
        self.page.click('[data-view="explore"]')
        self.inspect_stream(b"(\x00) (\\x00) ")
        buttons = self.get("#contentTokens button")
        expect(buttons.nth(0)).to_contain_text(r"(\x00)")
        expect(buttons.nth(1)).to_contain_text(r"(\\x00)")

    def test_page_preview_limit_and_decode_failure(self):
        self.page.click('[data-view="explore"]')
        self.inspect_stream(b"q " * 127)
        expect(self.get("#contentTokens button")).to_have_count(128)
        expect(self.get("#contentTokens small").last).to_have_text("Operator [254, 256)")
        expect(self.get("#spanHint")).to_contain_text("Select a token")
        self.inspect_stream(b"q " * 128)
        expect(self.get("#contentTokens button")).to_have_count(128)
        expect(self.get("#spanHint")).to_contain_text("next starts at byte 256")
        self.page.set_viewport_size({"width": 360, "height": 800})
        self.inspect_stream(b" " * (1024 * 1024 - 2))
        expect(self.get("#length")).to_have_text("1,048,576 bytes")
        expect(self.get("#contentTokens small")).to_have_text("Operator [1048574, 1048576)")
        links = self.get("#pageSources button")
        expect(links).to_have_count(2)
        self.assertTrue(links.evaluate_all(
            "buttons => buttons.every(b => b.scrollHeight <= b.clientHeight && b.scrollWidth <= b.clientWidth)"
        ))
        self.inspect_stream(b" " * (1024 * 1024 - 1))
        expect(self.get("#error")).to_contain_text("Couldn’t decode page 1")
        expect(self.get("#contentLesson")).to_be_hidden()
        expect(self.get("#glyph")).to_have_text("%")
        expect(self.get("#inspectPage")).to_be_enabled()

    def test_cancel_page_inspection(self):
        self.page.click('[data-view="explore"]')
        self.page.set_input_files("#upload", ROOT / "fixtures/synthetic/hello.pdf")
        expect(self.get("#length")).to_have_text("624 bytes")
        self.page.evaluate("""() => {
          $("inspectPage").click();
          $("clear").click();
        }""")
        expect(self.get("#length")).to_have_text("44 bytes")
        expect(self.get("#source")).to_be_visible()
        expect(self.get("#contentLesson")).to_be_hidden()
        self.page.set_input_files("#upload", ROOT / "fixtures/synthetic/hello-flate.pdf")
        expect(self.get("#length")).to_have_text("653 bytes")
        self.page.evaluate("""() => {
          $("inspectPage").click();
          show("tour");
          show("explore");
        }""")
        expect(self.get("#inspectPage")).to_be_enabled()
        expect(self.get("#length")).to_have_text("653 bytes")
        self.page.click("#inspectPage")
        expect(self.get("#contentTokens button")).to_have_count(10)

    def test_engine_failure_stops_page_inspection(self):
        self.page.click('[data-view="explore"]')
        self.page.set_input_files("#upload", ROOT / "fixtures/synthetic/hello.pdf")
        expect(self.get("#length")).to_have_text("624 bytes")
        self.page.evaluate("""() => {
          $("inspectPage").click();
          if (!pageJob) throw Error("Expected page reader");
          engineError("Lost Wasm");
          inspectPage();
        }""")
        expect(self.get("#error")).to_contain_text("Lost Wasm")
        expect(self.get("#inspectPage")).to_be_disabled(timeout=1000)
        expect(self.get("#inspectRace")).to_be_disabled()
        self.assertTrue(self.page.evaluate("pageJob === null && !showingPage()"))

    def test_text_race_document_budgets(self):
        self.page.goto(OUTPUT.as_uri() + "#text-race")
        expect(self.get("#textMode")).to_have_attribute("aria-pressed", "true")
        # Exactly 16 MiB of decoded content, plus the PDF envelope.
        text = b"BT /F 9 Tf (At limit) Tj ET"
        raw = self.document_pdf(payload(text.rjust(16 << 20)))
        self.page.set_input_files("#raceUpload", {"name": "large.pdf", "mimeType": "application/pdf",
                                                   "buffer": raw})
        expect(self.get(".raceText")).to_have_text(["At limit", "At limit"], timeout=15000)
        expect(self.get("#inspectRace")).to_be_hidden()
        self.get("#extractRace").click()
        expect(self.get("#documentValue")).to_have_text("At limit")
        expect(self.get("#inspectPage")).to_be_hidden()
        expect(self.get("#usePageSettings")).to_be_hidden()
        self.page.set_input_files("#upload", ROOT / "fixtures/synthetic/hello.pdf")
        expect(self.get("#inspectPage")).to_be_visible()
        expect(self.get("#usePageSettings")).to_be_visible()
        self.page.click('[data-view="race"]')
        self.page.evaluate("() => compareFile(new File([new Uint8Array((32 << 20) + 1)], 'large.pdf'))")
        expect(self.get("#error")).to_contain_text("32 MiB")

    def test_text_race_compares_all_pages_offline(self):
        self.page.set_viewport_size({"width": 360, "height": 800})
        self.page.goto(OUTPUT.as_uri() + "#text-race")
        expect(self.get("#textMode")).to_have_attribute("aria-pressed", "true", timeout=1800)
        expect(self.get("#race .intro")).to_contain_text("PDF.js")
        raw = self.document_pdf(payload(b"BT /F 9 Tf (Page one) Tj ET"), payload(b""),
                                payload(b"BT /F 9 Tf <4180> Tj ET"))
        self.page.set_input_files("#raceUpload", {"name": "three.pdf", "mimeType": "application/pdf", "buffer": raw})
        expect(self.get("#matchStatus")).to_have_text("3 of 3 pages matched exactly")
        expect(self.get("#verdict")).to_contain_text("Extraction may be incomplete")
        expect(self.get("#verdict")).to_contain_text("No winner")
        expect(self.get(".laneName h2")).to_have_text(["Visceral", "PDF.js"])
        expect(self.get(".raceText")).to_have_text(["Page one", "Page one"])
        self.page.select_option("#resultPage", index=1)
        expect(self.get(".raceText")).to_have_text(["No text", "No text"])
        self.page.select_option("#resultPage", index=2)
        expect(self.get(".raceText")).to_have_text(["A€", "A€"])
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.assertEqual(len(self.get(".elapsed").all_text_contents()), 2)
        for elapsed in self.get(".elapsed").all_text_contents():
            self.assertRegex(elapsed, r"^\d+\.\d ms$")
        self.page.click("#scanMode")
        expect(self.get("#scanPlot")).to_be_visible()
        expect(self.get("#textResults")).to_be_hidden()
        expect(self.get("#raceName")).to_have_text("three.pdf")
        expect(self.get("#workload")).to_contain_text("Page 1")
        self.page.click("#start")

    def test_text_race_later_difference_and_incomplete_page(self):
        self.page.click('[data-view="race"]')
        self.get("#textMode").click(timeout=2000)
        expect(self.get("#verdict")).to_contain_text("Text matched")
        first = payload(b"BT /F 9 Tf (Same) Tj ET")
        spaced = payload(b"BT /F 9 Tf (A) Tj 100 0 Td (B) Tj ET")
        raw = self.document_pdf(first, spaced)
        self.page.set_input_files("#raceUpload", {"name": "space.pdf", "mimeType": "application/pdf", "buffer": raw})
        expect(self.get("#verdict")).to_contain_text("No winner")
        expect(self.get("#matchStatus")).to_have_text("1 of 2 pages matched exactly")
        self.assertEqual(self.get(".raceText").all_text_contents(), ["A\tB", "A B"])
        raw = self.document_pdf(payload(b"", b"/F (external)"), first)
        self.page.set_input_files("#raceUpload", {"name": "partial.pdf", "mimeType": "application/pdf", "buffer": raw})
        expect(self.get(".blood .batch")).to_contain_text("External streams")
        expect(self.get("#verdict")).to_contain_text("No winner")
        expect(self.get("#resultPage option")).to_have_text(["1 · Incomplete", "2 · Match"])
        self.page.select_option("#resultPage", index=1)
        expect(self.get(".raceText")).to_have_text(["Same", "Same"])

    def test_text_race_stop_switch_and_failed_open(self):
        self.page.click('[data-view="race"]')
        expect(self.get("#textMode")).to_be_enabled(timeout=2000)
        self.page.evaluate("""() => {
          $("textMode").click();
          if (!raceRunning) throw Error('Expected text race');
          $("start").click();
        }""")
        expect(self.get("#verdict")).to_contain_text("stopped")
        self.assertTrue(self.page.evaluate("lanes.every(lane => !lane.worker && !lane.result)"))
        self.page.set_input_files("#raceUpload", {"name": "bad.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-bad"})
        expect(self.get("#verdict")).to_contain_text("Neither reader")
        expect(self.get("#textResults")).to_be_hidden()
        self.page.click("#useSample")
        self.page.click("#start")
        expect(self.get(".raceText")).to_have_text(["Hello, Blood!", "Hello, Blood!"])
        self.page.click("#scanMode")
        expect(self.get("#textResults")).to_be_hidden()
        expect(self.get(".copies").first).not_to_have_text("0")
        self.page.click("#start")

    def test_scan_speed_link_opens_the_scan_race(self):
        self.page.goto(OUTPUT.as_uri() + "#text-race")
        expect(self.get("#textMode")).to_have_attribute("aria-pressed", "true")
        self.page.goto(OUTPUT.as_uri() + "#scan-speed")
        expect(self.get("#race")).to_be_visible()
        expect(self.get("#scanMode")).to_have_attribute("aria-pressed", "true")

    def test_race_custom_page_and_whole_file(self):
        self.page.goto(OUTPUT.as_uri() + "#compare")
        expect(self.get("#race")).to_be_visible(timeout=1500)
        # Keep the fixture's offsets and lengths. The race must use these new bytes.
        raw = (ROOT / "fixtures/synthetic/hello.pdf").read_bytes().replace(b"Hello, Blood!", b"Another file!")
        self.page.set_input_files("#raceUpload", {"name": "example.pdf", "mimeType": "application/pdf", "buffer": raw})
        expect(self.get("#raceName")).to_have_text("example.pdf")
        expect(self.get("#workload")).to_contain_text("44 bytes")
        for lane in (".blood", ".js"):
            expect(self.get(lane + " .trace span").nth(7)).to_have_text("(Another file!)")
        expect(self.get("#verdict")).to_contain_text("Outputs matched", timeout=9000)
        self.page.click("#whole")
        expect(self.get("#workload")).to_contain_text("624 bytes")
        expect(self.get("#verdict")).to_contain_text("Outputs matched", timeout=9000)
        for lane in (".blood", ".js"):
            count = int(self.get(lane + " .copies").inner_text().replace(",", ""))
            self.assertGreater(count, 0)
            expect(self.get(lane + " .tokenTotal")).to_contain_text(f"{count * 624:,} bytes")
        self.page.click("#useSample")
        expect(self.get("#raceName")).to_have_text("hello.pdf")
        expect(self.get(".copies")).to_have_text(["0", "0"])

    def test_compare_compressed_pdf_from_inspector(self):
        self.page.click('[data-view="explore"]')
        self.page.set_input_files("#upload", ROOT / "fixtures/synthetic/hello-flate.pdf")
        expect(self.get("#length")).to_have_text("653 bytes")
        self.page.click("#raceFile")
        expect(self.get("#raceName")).to_have_text("hello-flate.pdf")
        expect(self.get("#workload")).to_have_text("Page 1 · 10 tokens · 44 bytes")
        expect(self.get(".blood .trace .s")).to_have_text("(Hello, Blood!)")
        self.page.click('[data-view="explore"]')
        expect(self.get("#length")).to_have_text("653 bytes")

    def test_drop_unsupported_syntax_and_replace_file(self):
        self.page.set_viewport_size({"width": 360, "height": 800})
        # A signed number is legal in a PDF but outside the plain grammar.
        self.page.evaluate("""() => {
          const transfer = new DataTransfer();
          const raw = decode(samples.file);
          raw.set(encoder.encode("-1"), 379 + 7);
          transfer.items.add(new File([raw], "decimal.pdf", { type: "application/pdf" }));
          document.dispatchEvent(new DragEvent("drop", { dataTransfer: transfer }));
        }""")
        expect(self.get("#workload")).to_have_text("Whole file · byte classes · 624 bytes")
        expect(self.get("#raceNote")).to_contain_text("syntax outside")
        expect(self.get("#pickMode")).to_be_hidden()
        for lane in (".blood", ".js"):
            expect(self.get(lane + " .trace span").first).to_have_text("25")
            expect(self.get(lane + " .trace span").first).to_have_class("delimiter")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.page.set_input_files("#raceUpload", ROOT / "fixtures/synthetic/hello-flate.pdf")
        expect(self.get("#raceName")).to_have_text("hello-flate.pdf")
        expect(self.get("#workload")).to_contain_text("10 tokens")
        expect(self.get(".js .trace .s")).to_have_text("(Hello, Blood!)")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.page.click("#useSample")
        expect(self.get("#pickMode")).to_be_hidden()
        expect(self.get("#verdict")).to_have_text("Ready to race")

    def test_bad_files_and_cancel_during_preparation(self):
        for content, warning in [(b"", "non-empty"), (b"not a PDF", "header"), (bytes(8388609), "8 MiB")]:
            self.page.set_input_files("#raceUpload", {"name": "bad.pdf", "mimeType": "application/pdf",
                                                       "buffer": content})
            expect(self.get("#error")).to_contain_text(warning)
            expect(self.get(".copies")).to_have_text(["0", "0"])
        self.page.evaluate("""() => {
          compareFile(new File([decode(samples.file)], "cancel.pdf"));
          show("tour");
        }""")
        self.page.click('[data-view="race"]')
        expect(self.get("#raceName")).to_have_text("hello.pdf")
        expect(self.get("#verdict")).to_contain_text("stopped")
        expect(self.get(".copies")).to_have_text(["0", "0"])

    def test_mismatch_beyond_preview_in_whole_file(self):
        self.inject_fault("const done = stamp >= deadline;",
                          "const done = stamp >= deadline; runner.output[500] = 0;")
        expect(self.get("#choose")).to_be_enabled()
        self.page.set_input_files("#raceUpload", ROOT / "fixtures/synthetic/hello.pdf")
        self.page.click("#whole")
        expect(self.get("#verdict")).to_contain_text("Mismatch at byte 500")
        expect(self.get(".copies")).to_have_text(["0", "0"])

    def test_inspector_and_race_switches_are_independent(self):
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "space")
        self.page.click('[data-view="race"]')
        expect(self.get("#pickMode")).to_be_hidden(timeout=750)
        self.page.set_input_files("#raceUpload", ROOT / "fixtures/synthetic/hello.pdf")
        expect(self.get("#pickMode")).to_be_visible()
        self.page.click('[data-view="explore"]')
        self.page.set_input_files("#upload", ROOT / "fixtures/synthetic/hello-flate.pdf")
        expect(self.get("#length")).to_have_text("653 bytes")
        expect(self.get("#hex")).to_be_hidden()
        self.page.click('[data-view="race"]')
        self.page.click("#whole")
        expect(self.get("#workload")).to_contain_text("624 bytes")
        self.page.click('[data-view="explore"]')
        self.page.click("#clear")
        expect(self.get("#hex")).to_be_visible()
        self.page.click('[data-view="race"]')
        self.page.click("#pageTokens")
        expect(self.get(".js .trace .s")).to_have_text("(Hello, Blood!)")

    def test_external_stream_does_not_use_embedded_instructions(self):
        # Derived in memory from the project's synthetic greeting. Object 5 is
        # the last object, so only the offset of the xref table changes.
        raw = (ROOT / "fixtures/synthetic/hello.pdf").read_bytes()
        raw = raw.replace(b"/Length 44", b"/Length 44 /F (external.txt)")
        raw = raw.split(b"startxref")[0] + b"startxref\n%d\n%%%%EOF\n" % raw.index(b"xref")
        self.page.set_input_files("#raceUpload", {"name": "external.pdf", "mimeType": "application/pdf",
                                                  "buffer": raw})
        expect(self.get("#workload")).to_contain_text("Whole file", timeout=2000)
        expect(self.get("#pickMode")).to_be_hidden()
        expect(self.get(".blood .trace span").first).to_have_text("25")
        self.page.click("#inspectRace")
        expect(self.get("#error")).to_contain_text("Couldn’t decode page 1")
        expect(self.get("#contentLesson")).to_be_hidden()
        expect(self.get("#length")).to_have_text(f"{len(raw)} bytes")

    def test_stream_lengths_before_concatenation(self):
        # pdf-lib 1.17.1 strips the LF when it searches for endstream
        # without a direct length. Never compare "BTET" as a single token.
        for length, separator, exact in [
            (b"/Length 3", b"", True),
            (b"/Length 6 0 R", b"\n", True),
            (b"/Length 6 0 R", b"", False),
            (b"/Length -1", b"", False),
            (b"", b"", False),
        ]:
            with self.subTest(length=length, separator=separator):
                raw = split_page(length, separator)
                self.page.set_input_files("#raceUpload", {"name": "split.pdf", "mimeType": "application/pdf",
                                                          "buffer": raw})
                if exact:
                    expect(self.get("#workload")).to_have_text("Page 1 · 2 tokens · 5 bytes")
                    expect(self.get(".blood .trace span")).to_have_text(["BT", "ET"])
                else:
                    expect(self.get("#workload")).to_contain_text("Whole file", timeout=3000)
                    expect(self.get("#pickMode")).to_be_hidden()
                self.page.click("#useSample")

    def test_live_race(self):
        self.page.click('[data-view="race"]')
        self.page.click("#start")
        for lane in (".blood", ".js"):
            expect(self.get(lane + " .copies")).not_to_have_text("0")
            expect(self.get(lane + " .trace span").first).to_have_text("BT")
        expect(self.get("#verdict")).to_contain_text("Outputs matched", timeout=9000)
        for lane in (".blood", ".js"):
            value = int(self.get(lane + " .copies").inner_text().replace(",", ""))
            self.assertGreater(value, 0)
            self.assertEqual(value % 512, 0)
            expect(self.get(lane + " .tokenTotal")).to_have_text(f"{value * 10:,} tokens")
            expect(self.get(lane + " .trace span")).to_have_count(10)
            points = self.get("polyline" + lane).get_attribute("points").split()
            self.assertGreater(len(points), 2)
            self.assertTrue(points[-1].startswith("900,"))
        expect(self.get("#clock")).to_have_text("0.0s")

    def test_whole_file_classification(self):
        cases = check_classification(self.page)
        lengths = [1, 15, 16, 17, *range(65536, 65552)] + [(1 << 20) + 13] * 3
        self.assertEqual([case["n"] for case in cases], lengths)

    def test_tokenizers_agree_across_the_byte_domain(self):
        # Exercise both readers on the same bytes from each active lexical
        # context, checking rejection as well as every successful mark.
        cases = self.page.evaluate("""async () => {
          const driver = `
            self.onmessage = ({data}) => {
              load(data);
              let cases = 0;
              for (const prefix of ["", "BT", "/F", "18", "("]) {
                for (let byte = 0; byte < 256; byte++) {
                  for (const suffix of ["", ")"]) {
                    const text = prefix + String.fromCharCode(byte) + suffix;
                    const input = Uint8Array.from(text, ch => ch.charCodeAt(0));
                    const batch = buffers(input, 1, false);
                    const out = new Uint8Array(input.length);
                    const ok = batch.scan();
                    if (ok !== scanJS(input, out, input.length)) throw Error("Acceptance mismatch " + input);
                    if (ok) checkEqual(batch.output, out);
                    batch.release();
                    cases++;
                  }
                }
              }
              self.postMessage(cases);
            };`;
          const url = URL.createObjectURL(new Blob([$("engine").textContent, driver],
              {type: "text/javascript"}));
          const worker = new Worker(url);
          URL.revokeObjectURL(url);
          try {
            return await new Promise((resolve, reject) => {
              setTimeout(() => reject(new Error("Token comparisons timed out")), 10000);
              worker.onerror = e => reject(new Error(e.message));
              worker.onmessage = e => resolve(e.data);
              worker.postMessage(decode(wasm));
            });
          } finally { worker.terminate(); }
        }""")
        self.assertEqual(cases, 5 * 256 * 2)

    def test_cancel_and_restart(self):
        self.page.click('[data-view="race"]')
        self.page.click("#start")
        expect(self.get(".copies").first).not_to_have_text("0")
        self.page.click("#start")
        expect(self.get(".copies")).to_have_text(["0", "0"])
        self.page.click("#start")
        self.page.click('[data-view="explore"]')
        self.page.click('[data-view="race"]')
        expect(self.get(".copies")).to_have_text(["0", "0"])
        expect(self.get("#verdict")).to_contain_text("stopped")

    def inject_fault(self, original, replacement):
        html = OUTPUT.read_text(encoding="utf-8")
        broken = html.replace(original, replacement)
        self.assertNotEqual(broken, html)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.html"
            path.write_text(broken, encoding="utf-8")
            self.page.goto(path.as_uri())

    def test_mismatched_font_names_block_the_lesson(self):
        self.inject_fault("escapedFont: decode(samples.escapedFont)", 'escapedFont: encoder.encode("/F#32 18 Tf")')
        expect(self.get("#error")).to_contain_text("Mismatch at byte 1")
        expect(self.get("#play")).to_be_disabled()

    def test_broken_reference_blocks_startup(self):
        self.inject_fault("reference[b] = 1", "reference[b] = 3")
        expect(self.get("#error")).to_contain_text("Mismatch at byte 0")
        expect(self.get("#play")).to_be_disabled()
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "all")
        expect(self.get("#error")).to_contain_text("Mismatch")
        expect(self.get(".cell")).to_have_count(0)
        self.page.select_option("#examples", "tj")
        self.assertTrue(self.page.evaluate("tjWorker === null && $('tjLesson').hidden"))
        self.page.set_input_files("#upload", ROOT / "fixtures/synthetic/hello.pdf")
        expect(self.get("#file")).to_be_visible()
        expect(self.get("#inspectPage")).to_be_disabled(timeout=1000)
        self.page.evaluate("inspectPage()")
        self.assertTrue(self.page.evaluate("!pageJob && !showingPage()"))
        self.page.click('[data-view="race"]')
        expect(self.get("#start")).to_be_disabled()

    def test_mismatch_after_warmup_clears_both_lanes(self):
        self.inject_fault("const done = stamp >= deadline;",
                          "const done = stamp >= deadline; if (stamp > start + 250) runner.output[7] = 0;")
        self.page.click('[data-view="race"]')
        self.page.click("#start")
        expect(self.get("#verdict")).to_contain_text("Mismatch at byte 7")
        expect(self.get(".copies")).to_have_text(["0", "0"])
        expect(self.get(".trace span")).to_have_count(0)
        expect(self.get("#start")).to_have_text("Race again")


if __name__ == "__main__":
    unittest.main(verbosity=2)
