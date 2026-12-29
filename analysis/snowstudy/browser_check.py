"""Optional local Chromium smoke test and synthetic screenshot generator."""
import json
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright

from .ledger import qualify

HERE = Path(__file__).parent


def check():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        for width, height, name in [(1360, 980, "desktop"), (390, 844, "mobile")]:
            page = browser.new_page(viewport=dict(width=width, height=height), offline=True)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            origin = "http://localhost/"
            assets = {origin+f: HERE/f for f in ("board.html", "board.css", "board.js")}

            def serve(route):
                url = route.request.url
                if url not in assets:
                    errors.append(url)
                    return route.abort()
                route.fulfill(path=assets[url])

            page.route("**/*", serve)
            page.set_default_timeout(4000)
            page.goto(origin+"board.html")
            assert page.locator("#count").inner_text() == "1", errors
            page.get_by_label("Depth reading").check()
            page.locator("[name=low]").fill("12")
            page.locator("[name=continuous]").check()
            page.locator("[name=low]").blur()
            page.evaluate("window.scrollTo(0,0)")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=HERE/(name+".png"), full_page=True)
            page.get_by_text("Add entry", exact=True).click()
            page.get_by_text("Correct", exact=True).first.click()
            page.locator("[name=low]").fill("13")
            page.get_by_text("Append correction").click()
            with page.expect_download() as dl:
                page.locator("#export").click()
            book = json.loads(dl.value.path().read_text())
            assert len(book["events"]) == 3 and book["events"][1]["low"] == 12, book
            result = qualify(book)
            assert [r["low"] for r in result if r["usable"]] == [13]
            page.locator("aside summary").click()
            for field, value in zip(("site", "instrument", "lat", "lon", "height"),
                                    ("Test", "board", "49", "-117", "1700")):
                page.locator(f"#add [name={field}]").fill(value)
            page.locator("#add button").click()
            assert page.locator("#form [name=site]").input_value() == "Test"
            page.reload()
            assert page.locator("#count").inner_text() == "1" and not errors, errors
            print(name, "passed")
            page.close()
        browser.close()


if __name__ == "__main__":
    check()
