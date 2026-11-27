"""Browser regression for boot-time autosave. Run: python tests/save-resume.py."""
import os
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
KEY = "desiTycoonSavedMatchV1"

with sync_playwright() as p:
    executable = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
    options = {"executable_path": executable} if executable else {}
    browser = p.chromium.launch(**options)
    for filename in ("index.html", "public/index.html"):
        context = browser.new_context(viewport={"width": 1280, "height": 844})
        page = context.new_page()
        page.goto((ROOT / filename).as_uri())
        # The deterministic local roll lands on a property in both entry points.
        page.evaluate("Math.random = () => 0.4")
        page.locator("#rollBtn").click()
        purchase = page.get_by_role("button", name="Buy property", exact=True)
        expect(purchase).to_be_visible(timeout=12000)
        purchase.click()
        page.locator("#endBtn").click()
        expect(page.locator("#turnName")).to_have_text("Player 2")
        page.locator("#saveGameBtn").click()
        saved = page.evaluate("(key) => JSON.parse(localStorage.getItem(key))", KEY)
        assert saved["players"][0]["pos"] == 6 and saved["current"] == 1
        assert any(space["owner"] == 0 for space in saved["spaces"])

        for _ in range(2):
            page.reload()
            expect(page.locator("#saveGameStatus")).to_contain_text("Saved match ready")
            # Give the initial render's debounced autosave time to run.
            page.wait_for_timeout(400)
            assert {k:v for k,v in page.evaluate("(key) => JSON.parse(localStorage.getItem(key))", KEY).items() if k != "savedAt"} == {k:v for k,v in saved.items() if k != "savedAt"}

        page.locator("#resumeGameBtn").click()
        expect(page.locator("#turnName")).to_have_text("Player 2")
        assert page.evaluate("players[0].pos") == 6
        assert "bought" in page.locator("#log div").first.inner_text()

        page.locator("#startBtn").click()
        expect(page.locator("#turnName")).to_have_text("Player 1")
        page.wait_for_function("(key) => JSON.parse(localStorage.getItem(key)).current === 0", arg=KEY)
        assert page.evaluate("(key) => JSON.parse(localStorage.getItem(key)).players[0].pos", KEY) == 0
        context.close()
        print(filename + ": saved match survives reloads, restores the correct turn, and can be replaced explicitly.")
    browser.close()
