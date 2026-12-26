"""Optional offline smoke test. Install Playwright and a local Chromium browser."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=sys.argv[1] if len(sys.argv) > 1 else None)
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto((Path(__file__).resolve().parents[1] / "dist" / "offline.html").as_uri())
    assert not errors, errors
    page.locator("#sample").click()
    assert page.locator("#results strong").first.inner_text() == "值得注意的是"
    page.locator("#results button").first.click()
    assert page.evaluate("draft.value.slice(draft.selectionStart,draft.selectionEnd)") == "值得注意的是"
    page.locator("#draft").fill("“值得注意的是”")
    page.locator("#run").click()
    assert page.locator("#results button").count() == 0
    page.locator("#omit").uncheck()
    assert page.locator("#results button").count() == 1
    page.locator("#draft").fill("⭐")
    page.locator("#run").click()
    assert page.locator("#results button").count() > 0
    page.locator("#clear").click()
    assert not page.locator("#draft").input_value()
    page.set_viewport_size({"width": 360, "height": 750})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors, errors
    browser.close()
    print("Offline browser smoke test passed")
