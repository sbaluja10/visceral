"""Exercise the generated file in an offline browser. Run with make test-playground."""

import os
from pathlib import Path
import tempfile
import unittest

from playwright.sync_api import expect, sync_playwright

from build import OUTPUT, ROOT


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

    def test_explore_all_bytes_and_keyboard(self):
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
        self.page.click('[data-view="race"]')
        expect(self.get("#start")).to_be_disabled()

    def test_replay_on_small_screen(self):
        self.page.set_viewport_size({"width": 320, "height": 720})
        self.page.click('[data-view="replay"]')
        expect(self.get(".unseen")).to_have_count(43)
        self.page.click("#next")
        expect(self.get("#progress")).to_have_text("2 / 44")
        self.page.click("#play")
        expect(self.get("#play")).to_have_text("Pause")
        self.page.click("#play")
        expect(self.get("#play")).to_have_text("Play")
        self.page.press("#scrub", "End")
        expect(self.get("#play")).to_have_text("Restart")
        expect(self.get(".unseen")).to_have_count(0)
        self.page.select_option("#examples", "space")
        expect(self.get("#whitespace")).to_have_text("6")
        self.page.select_option("#speed", "30")
        self.page.click("#play")
        expect(self.get("#play")).to_have_text("Restart")
        expect(self.get("#name")).to_have_text("Vertical tab")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_file_input_and_limits(self):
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

    def test_race_and_stale_result(self):
        self.page.click('[data-view="race"]')
        self.page.click("#start")
        expect(self.get("#verdict")).to_contain_text("Outputs match")
        for rate in ("#bloodRate", "#jsRate"):
            self.assertGreater(float(self.get(rate).inner_text()), 0)
        self.page.click("#start")
        self.page.select_option("#examples", "adjacent")
        expect(self.get("#length")).to_have_text("19 bytes")
        expect(self.get("#bloodRate")).to_have_text("—")
        expect(self.get("#start")).to_be_enabled()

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
        expect(self.get("#error")).to_contain_text("Class mismatch at byte 0")
        self.page.select_option("#examples", "all")
        expect(self.get("#error")).to_contain_text("Class mismatch")
        expect(self.get(".cell")).to_have_count(0)
        self.page.click('[data-view="race"]')
        expect(self.get("#start")).to_be_disabled()

    def test_race_rejects_mismatched_output(self):
        self.inject_fault("comparison[i] = reference[input[i]]", "comparison[i] = 0")
        self.page.click('[data-view="race"]')
        self.page.click("#start")
        expect(self.get("#error")).to_contain_text("Class mismatch at byte 0")
        expect(self.get("#bloodRate")).to_have_text("—")
        expect(self.get("#jsRate")).to_have_text("—")


if __name__ == "__main__":
    unittest.main(verbosity=2)
