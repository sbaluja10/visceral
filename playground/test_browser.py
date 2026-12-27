"""Exercise the generated file in an offline browser. Run with make test-playground."""

import os
from pathlib import Path
import tempfile
import unittest

from playwright.sync_api import expect, sync_playwright

from build import OUTPUT, ROOT


def split_page(length, separator=b""):
    """Original synthetic page for the browser tests, redistributable with Visceral."""
    # The LF is part of the first stream. A separate EOL before endstream
    # is optional. The two decoded streams must concatenate to BT LF ET.
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 100] /Resources <<>> /Contents [4 0 R 5 0 R] >>",
        b"<< " + length + b" >>\nstream\nBT\n" + separator + b"endstream",
        b"<< /Length 2 >>\nstream\nET\nendstream",
        b"3",
    ]
    pdf = b"%PDF-1.7\n"
    xref = b"xref\n0 7\n0000000000 65535 f \n"
    for i, obj in enumerate(objects, 1):
        xref += b"%010d 00000 n \n" % len(pdf)
        pdf += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    return pdf + xref + b"trailer\n<< /Size 7 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % len(pdf)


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
            if index == 6:
                expect(self.get(".lit")).to_have_text(["(Hello, Blood!)"])
        expect(self.get("#playText")).to_have_text("Replay")
        expect(self.get("#nextStep")).to_be_disabled()
        self.page.click("#play")
        expect(self.get("#stepNumber")).to_have_text("Step 2 of 10")
        self.page.click('[data-view="race"]')
        self.page.click('[data-view="tour"]')
        expect(self.get("#playText")).to_have_text("Play")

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

    def test_broken_reference_blocks_startup(self):
        self.inject_fault("reference[b] = 1", "reference[b] = 3")
        expect(self.get("#error")).to_contain_text("Mismatch at byte 0")
        expect(self.get("#play")).to_be_disabled()
        self.page.click('[data-view="explore"]')
        self.page.select_option("#examples", "all")
        expect(self.get("#error")).to_contain_text("Mismatch")
        expect(self.get(".cell")).to_have_count(0)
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
