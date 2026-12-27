"""Optional offline browser check. Build the example with make boundary-demo first."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

PAGE = Path(__file__).resolve().parents[1] / ".reports/boundaries.html"


def check(browser, width):
    page = browser.new_page(offline=True, viewport={"width": width, "height": 800})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.clock.install()
    page.goto(PAGE.as_uri())
    get = page.locator
    expect(get("#source b")).to_have_text(["%", "%"])
    get("#play").click()
    expect(get("#output code")).to_have_text(["BT0→2", "/2→3", "F13→5"])
    get("#play").click()
    page.clock.run_for(6000)
    expect(get("#count")).to_have_text("2 / 6")
    get("#next").click()
    get("#play").click()
    expect(get(".discard")).to_have_text("% choose a font")
    page.clock.run_for(12000)
    expect(get(".keep")).to_have_text("(50% off)")
    expect(get("#note")).to_contain_text("29→37")
    expect(get("#play")).to_contain_text("Replay")
    expect(get("#output code")).to_have_text([
        "BT0→2", "/2→3", "F13→5", "186→8", "Tf9→11", "(28→29", "Tj38→40", "ET41→43",
    ])
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    get("#back").click()
    expect(get("#count")).to_have_text("5 / 6")
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    with sync_playwright() as tools:
        chrome = tools.chromium.launch(channel=os.environ.get("PLAYGROUND_BROWSER", "chrome"))
        for width in (360, 960):
            check(chrome, width)
            print(f"Boundary walkthrough passed offline at {width}px")
        chrome.close()
