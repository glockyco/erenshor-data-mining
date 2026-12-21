"""Follow article links in the local wiki without relying on search or the sidebar."""

import re
from urllib.parse import quote, unquote, urlsplit

from playwright.sync_api import sync_playwright
from reader_origin import reader_origin

FINAL = "The Mathers' Demise, Part 3"
PAGES = [f"Chapters of Descent, Passage {i}" for i in range(1, 9)]
PATHS = [
    ["Vitheo's Watch", "Yarren Mathers", "The Mathers' Demise", "Old Church Key", "Blacksalt Strand"],
    [FINAL, "Vitheo's Watch", "Yarren Mathers", FINAL],
    [FINAL, "Yarren Mathers", "The Mathers Note", "The Mathers' Demise"],
    ["The Mathers' Demise, Part 2", FINAL, PAGES[4], PAGES[5], FINAL, "Jaws of Sivakaya"],
    [PAGES[3], PAGES[4], PAGES[3], "The Mathers' Demise, Part 2"],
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
    ["Old Church Key", "The Mathers' Demise, Part 2", "Acceptor", "Old Church Key"],
    ["The Abomination", "The Life Flame", "The Abomination"],
]
ORIGIN = reader_origin()


def check_fragments(browser):
    """Check actual rendered fragment targets including hand-authored IDs and old links."""
    page = browser.new_page(base_url=ORIGIN, java_script_enabled=False)
    targets = {}
    for title in [
        "Yarren Mathers",
        "The Mathers Note",
        "Old Church Key",
        "The Mathers' Demise",
        "The Mathers' Demise, Part 2",
        FINAL,
        *PAGES,
    ]:
        page.goto("/index.php/" + quote(title.replace(" ", "_")))
        urls = page.locator("#mw-content-text a[href*='#']").evaluate_all(
            """links => links.filter(a => a.origin === location.origin && a.hash)
                              .map(a => [a.pathname + a.search, decodeURIComponent(a.hash.slice(1))])"""
        )
        for path, fragment in urls:
            targets.setdefault(path, {}).setdefault(fragment, []).append(title)
    assert targets, "No local fragment links found"
    for path, refs in targets.items():
        page.goto(path)
        missing = page.evaluate(
            """ids => ids.filter(id => !document.getElementById(id)
                                              && !document.getElementsByName(id).length)""",
            list(refs),
        )
        assert not missing, (path, {key: refs[key] for key in missing})
    print("PASS", sum(map(len, targets.values())), "fragment targets")
    page.close()


def run(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 920}, base_url=ORIGIN)
    for start, *targets in PATHS if width != 320 else []:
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
    for title in [
        "The Mathers Note",
        "Old Church Key",
        "The Mathers' Demise",
        "The Mathers' Demise, Part 2",
        FINAL,
        *PAGES,
    ]:
        page.goto("/index.php/" + quote(title.replace(" ", "_")))
        article = page.locator("#mw-content-text")
        assert not article.locator(
            ".new,.error,.mw-broken-media,.erenshor-link--unresolved,.erenshor-missing-data"
        ).count(), title
        card = article.locator(".cp-card")
        assert card.count() == 1, title
        if article.locator(".cp-reading").count():
            assert article.locator(".cp-item-card .cp-name").inner_text() == title
            assert article.locator(".item-tooltip").count() == 1
            if title in PAGES:
                expected = [2, 2, 1, 2, 6, 6, 6, 6][PAGES.index(title)]
                assert article.locator(".cp-sources .source-line").count() == expected, title
                if expected == 6:
                    access = article.locator(".cp-sources .access")
                    for quest in ["The Guardian Awakens", "She Sees You"]:
                        assert access.inner_text().count(quest) == 1, title
                    assert article.locator(".cp-sources .region").filter(has_text="A Pious Guest").count() == 4
                    assert article.locator(".cp-sources .source-line:visible").count() == 6

            if title == "The Mathers Note":
                assert article.locator(".cp-sources .source-line").count() == 1
        else:
            assert article.locator(".erenshor-quest-step").count() == (2 if title == FINAL else 5)
            assert article.locator(".cp-quest-card").count() == 1
            assert card.locator('[data-source="repeatable"]').is_visible()
            assert card.locator('[data-source="experience"]').is_visible()
            if width <= 760:
                card.locator(".cp-fold").press("Enter")
            assert card.locator('[data-source="bring"]').is_visible()
            assert card.locator('[data-source="opens"]').is_visible() == (title != FINAL)
        outside = article.evaluate("""root => {
            const box = root.getBoundingClientRect();
            const nodes = root.querySelectorAll(
                '.cp-card,.cp-sources .source-line,.item-tooltip,aside,.pi-data,.pi-data-value,.erenshor-quest-step');
            return Array.from(nodes).filter(node=>{
                const r = node.getBoundingClientRect();
                return r.width && (r.left < box.left-1 || r.right > box.right+1);
            }).map(n=>n.className);
        }""")
        assert not outside, (width, title, outside)
        print("PASS", width, title, flush=True)
    page.close()
    with browser.new_page(
        base_url=ORIGIN, viewport={"width": width, "height": 920}, java_script_enabled=False
    ) as plain:
        for title, count in [("The Mathers' Demise", 1), ("The Mathers' Demise, Part 2", 4), (FINAL, 4)]:
            plain.goto("/index.php/" + quote(title.replace(" ", "_")))
            card = plain.locator(".cp-quest-card")
            assert card.locator('[data-source="bring"] .erenshor-link--item').count() == count
            for key in ["start", "bring", "turnin", "opens", "experience", "repeatable"]:
                assert card.locator(f'[data-source="{key}"]').is_visible() == (title != FINAL or key != "opens"), (
                    title,
                    key,
                )
            print("PASS", width, title, "without scripts", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        for engine, width in [(pw.chromium, 1440), (pw.webkit, 390), (pw.chromium, 320)]:
            browser = engine.launch()
            if width == 1440:
                check_fragments(browser)
            run(browser, width)
            browser.close()
