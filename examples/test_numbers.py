"""Optional offline check for the page created by make number-demo."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

PAGE = Path(__file__).resolve().parents[1] / ".reports/numbers.html"
READINGS = [
    ("4", "[0, 1)", "Integer", "4", []),
    ("4.", "[2, 4)", "Real", "4 × 10", ["0"]),
    ("-.002", "[5, 10)", "Real", "-2 × 10", ["-3"]),
    ("+120.00", "[11, 18)", "Real", "12 × 10", ["1"]),
    ("4.x", "[19, 22)", "Malformed", "No value", []),
]


def check(browser, width):
    page = browser.new_page(offline=True, viewport={"width": width, "height": 720})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(PAGE.as_uri())
    selected = page.locator("button[aria-pressed=true]")
    expect(selected).to_have_text("-.002")
    for word, span, kind, value, power in READINGS:
        page.get_by_role("button", name=word, exact=True).click()
        expect(selected).to_have_text(word)
        expect(page.locator("#span")).to_have_text(span)
        expect(page.locator("#kind")).to_have_text(kind)
        expect(page.locator("#value")).to_have_text(value + "".join(power))
        expect(page.locator("#value sup")).to_have_text(power)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    with sync_playwright() as tools:
        chrome = tools.chromium.launch(channel=os.environ.get("PLAYGROUND_BROWSER", "chrome"))
        for width in (360, 960):
            check(chrome, width)
            print(f"Number walkthrough passed offline at {width}px")
        chrome.close()
