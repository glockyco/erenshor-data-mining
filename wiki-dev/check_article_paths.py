"""Follow article links in the local wiki without relying on search or the sidebar."""

import re
from urllib.parse import quote, unquote, urlsplit

from playwright.sync_api import sync_playwright

PATHS = [
    ["Quests", "The Mathers' Demise", "The Mathers Note", "The Corpse of Brice Mathers", "Blacksalt Strand", "Quests"],
    [
        "Fernalla's Revival Plains",
        "Sylvan Giant",
        "Sylvan Giant's Blood",
        "Mold: Nighthollow Wax",
        "Nighthollow Wax",
        "Recovering the Nighthollow Candle",
        "Lighting the Nighthollow Candle",
        "Nighthollow Candle",
    ],
    ["Sylvan Giant", "Tangle", "Sylvan Giant", "Dryad Spirit"],
    ["Vendors", "Alyssia Fearnon", "Fernalla's Children", "Alyssia Fearnon", "Spell Scroll: Blast of Thorns"],
    ["Vendors", "Breena Carpenter", "Summoned: Pocket Vendor"],
    ["The Mathers Note", "The Mathers' Demise", "Old Church Key"],
    ["The Abomination", "The Life Flame", "The Abomination"],
]
ORIGIN = "http://localhost:8088"


def run(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 920}, base_url=ORIGIN)
    for start, *targets in PATHS:
        page.goto("/index.php/" + quote(start.replace(" ", "_")))
        for target in targets:
            if start == "Quests" and target == targets[0]:
                page.locator(".jr-tools input[type=search]").fill("Mathers")
            if target == "Sylvan Giant" and start == "Sylvan Giant":
                page.locator(".pi-collapse-closed").get_by_text("Used By", exact=True).click(timeout=5000)
            links = page.locator("#mw-content-text a[href]:visible:not(.new)")
            href = links.evaluate_all(
                """(links,target)=>links.find(a=>
                a.origin===location.origin && decodeURIComponent(a.pathname).replaceAll('_',' ')==='/index.php/'+target
                && a.textContent.trim())?.getAttribute("href")""",
                target,
            )
            assert href, (width, page.url, target)
            link = page.locator(f'#mw-content-text a[href="{href}"]:visible').filter(has_text=re.compile(r"\S")).first
            link.scroll_into_view_if_needed()
            link.click(timeout=5000)
            page.wait_for_load_state()
            assert unquote(urlsplit(page.url).path).replace("_", " ") == "/index.php/" + target, (page.url, target)
            assert page.locator("#mw-content-text .noarticletext, #mw-content-text .error").count() == 0, target
        print("PASS", width, start, targets[-1], flush=True)
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        for engine, width in [(pw.chromium, 1440), (pw.webkit, 390)]:
            browser = engine.launch()
            run(browser, width)
            browser.close()
