"""Check saved character pages and interactions against the local export."""

import json
import sqlite3
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
from playwright.sync_api import Browser, expect, sync_playwright
from preview_hubs import call
from reader_origin import reader_origin

HERE = Path(__file__).parent
ORIGIN = reader_origin()


def check(browser: Browser, title: str, info: dict, db: sqlite3.Connection) -> None:
    page = browser.new_page(base_url=ORIGIN, viewport={"width": 1440, "height": 920}, device_scale_factor=2)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("/index.php/" + title.replace(" ", "_"))
    root = page.locator(".cp-profile")
    expect(root.locator(".cp-card")).to_have_attribute("data-ready", "1")
    expect(
        root.locator(".new,.error,.mw-broken-media,.erenshor-link--unresolved,.erenshor-missing-data")
    ).to_have_count(0)
    expect(root.locator(".cp-lead")).to_contain_text(title)
    assert root.evaluate(
        """n=>[...n.querySelectorAll('.cp-nav a[href^="#"]')]
            .every(a=>document.getElementById(decodeURIComponent(a.hash.slice(1))))"""
    )
    top = root.locator(".cp-nav span a").get_attribute("href")
    selection = parse_qs(urlsplit(top).query)["sel"][0]
    if info.get("terrain"):
        destination = root.locator(".cp-map a").get_attribute("href")
        if destination != top:
            assert destination and urlsplit(destination).fragment
            zone = browser.new_page(base_url=ORIGIN)
            zone.goto(destination)
            expect(zone.locator(".lm-pin a[aria-current]")).to_have_attribute(
                "href", "#" + urlsplit(destination).fragment
            )
            zone.close()
        expect(root.locator(".cp-caption a").last).to_have_attribute("href", top)
        expect(root.locator(".cp-pin")).to_be_visible()
        assert selection == "npc:Lucian Revald" if title == "Lucian Revald" else selection.startswith("marker:spawn:")
    else:
        expect(root.locator(".cp-map")).to_have_count(0)
    if title in {"A Skeleton Soldier", "Sylvan Giant"}:
        assert selection == "enemy:" + title
    single = (
        title in {"Breena Carpenter", "Joan Jetty", "Summoned: Pocket Vendor"} or root.locator(".cp-scene").count() > 0
    )
    if single:
        expect(root.locator(".cp-tabs")).to_have_count(0)
        expect(root.locator('.cp-photo[data-label="Render"] img')).to_be_visible()
    for label in () if single else ("Screenshot", "Render"):
        root.get_by_role("button", name=label, exact=True).click()
        photo = root.locator(".cp-photo:visible img")
        photo.evaluate("i=>i.decode()")
        assert label.lower() in photo.get_attribute("src").lower()
    if root.locator(".cp-npc-combat").count():
        combat = root.locator(".cp-npc-combat")
        expect(combat).to_be_hidden()
        root.locator(".cp-always").click()
        expect(combat).to_be_visible()
        root.locator(".cp-always").click()
    for scene in root.locator(".cp-scene img").all():
        scene.evaluate("i=>i.decode()")
        assert scene.evaluate("i=>i.naturalWidth>=i.clientWidth*devicePixelRatio"), title
    for w in (320, 390, 731, 900, 901, 1024, 1440):
        page.set_viewport_size({"width": w, "height": 920})
        assert root.evaluate(
            """n=>[n,...n.querySelectorAll('table,.cp-card,.cp-body,.cp-items')].every(i=>i.scrollWidth<=i.clientWidth+1)"""
        ), (title, w)
        if w <= 390:
            broken = root.locator(".cp-sites th").evaluate_all(r"""cells => cells.flatMap(cell => {
                const words = [], walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
                for (let node; (node = walker.nextNode());) {
                    for (const match of node.data.matchAll(/\S+/g)) {
                        const range = document.createRange();
                        range.setStart(node, match.index);
                        range.setEnd(node, match.index + match[0].length);
                        if (range.getClientRects().length > 1) words.push(match[0]);
                    }
                }
                return words;
            })""")
            assert not broken, (title, w, broken)
        if w == 390 and root.locator(".cp-extra > *").count():
            details = root.locator(".cp-extra")
            expect(details).to_be_hidden()
            root.locator(".cp-fold:not(.cp-always)").click()
            expect(details).to_be_visible()
            root.locator(".cp-fold:not(.cp-always)").click()
    if root.locator(".cp-extra > *").count():
        expect(root.locator(".cp-extra")).to_be_visible()
    else:
        expect(root.locator(".cp-fold:not(.cp-always)")).to_have_count(0)
    if root.locator(".cp-switch").count():
        items = root.locator(".cp-item")
        original = sorted(items.all_text_contents())
        root.locator(".cp-switch").click()
        expect(root.locator(".cp-rates")).to_be_visible()
        root.locator(".cp-rates th").last.click()
        chances = root.locator(".cp-rates tbody td:last-child").evaluate_all(
            "cells=>cells.map(c=>Number(c.dataset.sortValue))"
        )
        assert chances and chances == sorted(chances)
        root.locator(".cp-switch").click()
        assert sorted(items.all_text_contents()) == original
        assert root.evaluate(
            """n=>[...n.querySelectorAll('sup.reference a')]
            .every(a=>document.getElementById(a.hash.slice(1)))"""
        )
    if title in ("Breena Carpenter", "Alyssia Fearnon", "Joan Jetty", "Summoned: Pocket Vendor"):
        shop = root.locator(".cp-shop")
        count, locked = db.execute(
            """SELECT count(distinct item_stable_key),
                   count(distinct case when quest_stable_key is not null then item_stable_key end)
        FROM vendor_offers JOIN characters c ON vendor_stable_key=c.stable_key WHERE c.wiki_page_name=?""",
            (title,),
        ).fetchone()
        expect(shop.locator("tbody tr")).to_have_count(count)
        if title == "Summoned: Pocket Vendor":
            expect(root.locator(".cp-card")).not_to_contain_text("Position")
            memberships = db.execute(
                """SELECT DISTINCT s.furniture_item_stable_key, v.copy_stable_key, i.wiki_page_name
                   FROM vendor_offers v JOIN characters c ON v.vendor_stable_key=c.stable_key
                   JOIN wiki_character_spawns s ON s.character_stable_key=v.copy_stable_key
                   JOIN items i ON i.stable_key=v.item_stable_key WHERE c.wiki_page_name=?""",
                (title,),
            )
            inventories = {}
            for furniture, copy, item in memberships:
                inventories.setdefault((furniture, copy), set()).add(item)
            assert len(inventories) == 16
            wood = [items for (f, _), items in inventories.items() if f == "item:furniture - wood vendor"]
            stone = [items for (f, _), items in inventories.items() if f == "item:furniture - stone vendor"]
            assert len(wood) == len(stone) == 8
            assert all(items == wood[0] for items in wood) and all(items == stone[0] for items in stone)
            assert wood[0] < stone[0]
            locked = len(stone[0] - wood[0])
            expect(shop.locator("td", has_text="Stone Vendor Set")).to_have_count(locked)
        expect(shop.locator("td", has_text="Requires")).to_have_count(locked)
        shop.locator("th").last.click()
        prices = [int(v.strip().replace(",", "")) for v in shop.locator("tbody tr td:last-child").all_text_contents()]
        assert prices == sorted(prices)
        shop.locator("th").last.click()
        descending = [int(v.strip().replace(",", "")) for v in shop.locator("td:last-child").all_text_contents()]
        assert descending == list(reversed(prices))
    if title in ("Alyssia Fearnon", "Captain Kilkay", "Breena Carpenter"):
        lines = root.locator(".cp-quote").all_text_contents()
        assert lines and all(s.strip() for s in lines)
    if title == "The Abomination":
        recipes = root.locator(".cp-braziers")
        expect(recipes.locator("th")).to_have_text(["The Life Flame", "The Dark Flame"])
        expect(recipes.locator("img")).to_have_count(9)
        expect(recipes).to_contain_text("Blight Crystals ×2")
        for cell in recipes.locator("td").all():
            icons = cell.locator(".erenshor-icon").evaluate_all("aa=>aa.map(i=>i.getBoundingClientRect().left)")
            assert max(icons) - min(icons) < 1
    if title == "Lucian Revald":
        prompt = root.locator(".cp-label .cp-keyword").first
        expect(prompt).to_have_text("[Hawthorne]")
        expect(prompt).to_have_css("color", "rgb(22, 236, 0)")
        expect(root.locator(".cp-label").first).not_to_have_css("color", "rgb(22, 236, 0)")
    if title == "Joan Jetty":
        harmony = root.locator(".cp-shop td:first-child").filter(has_text="Chord: Elemental Harmony")
        assert harmony.locator(".erenshor-link > a").evaluate(
            "a=>a.offsetHeight<=parseFloat(getComputedStyle(a).lineHeight)+1"
        )
    if title in {"Breena Carpenter", "Summoned: Pocket Vendor"}:
        page.set_viewport_size({"width": 320, "height": 920})
        shop = root.locator(".cp-shop")
        shop.locator("th").nth(1).click()
        row = shop.locator("tbody tr").first
        assert row.evaluate(
            """r=>r.cells[1].getBoundingClientRect().top>=r.cells[0].getBoundingClientRect().bottom-1"""
        )
        assert row.evaluate("r=>r.scrollWidth<=r.clientWidth+1")
    if title == "Captain Kilkay":
        expect(root.locator(".cp-start").first).to_contain_text("Sivakayans in Port Azure")
    if info.get("map_key") and not info.get("terrain"):
        from character_maps import sites, world_positions
        from landmark_maps import rotation

        groups = sites(db, info["map_key"])
        expected = {
            db.execute("select wiki_page_name from zones where scene_name=?", (scene,)).fetchone()[0]: (scene, coords)
            for scene, coords in groups.items()
        }
        maps = root.locator(".cp-area")
        expect(maps).to_have_count(len(groups))
        for area in maps.all():
            zone = area.locator("..").locator(".cp-area + a").inner_text()
            scene, coords = expected.pop(zone)
            count = len(coords)
            if len(groups) > 3:
                root.get_by_role("combobox", name="Spawn map").select_option(label=zone)
                expect(root.locator(".cp-area:visible")).to_have_count(1)
            expect(area).to_be_visible()
            expect(area.locator(".cp-pin")).to_have_count(count)
            expect(area.locator("..").locator(".cp-site-count")).to_have_text(
                "· 1 spawn point" if count == 1 else f"· {count} spawn points"
            )
            if count > 20:
                toggle = area.locator("..").locator(".cp-magnify")
                toggle.press("Enter")
                expect(toggle).to_have_attribute("aria-expanded", "true")
                expect(area.locator(".cp-canvas .cp-pin")).to_have_count(count)
                assert area.evaluate("""a => {
                    const view = a.getBoundingClientRect();
                    return a.scrollWidth > a.clientWidth && [...a.querySelectorAll('.cp-pin')].some(pin=>{
                        const r = pin.getBoundingClientRect();
                        return r.left >= view.left && r.right <= view.right &&
                            r.top >= view.top && r.bottom <= view.bottom;
                    });
                }""")
                area.focus()
                area.press("ArrowRight")
                toggle.click()
                expect(area.locator(":scope > .cp-pin")).to_have_count(count)
                expect(toggle).to_have_attribute("aria-expanded", "false")
            target = area.locator("a").get_attribute("href")
            assert target and top and target.startswith(top + "&x=")
            query = parse_qs(urlsplit(target).query)
            x, y, zoom = (float(query[k][0]) for k in ("x", "y", "z"))
            offset = world_positions()[scene]
            c, s = rotation(db, scene)
            for gx, gz in coords:
                dx = offset["worldX"] + c * gx + s * gz - x
                dy = offset["worldY"] + s * gx - c * gz - y
                assert max(abs(dx), abs(dy)) * 2**zoom <= 141, (title, scene, gx, gz)
            area.locator("img").evaluate("i=>i.decode()")
            assert area.evaluate("""map=>[...map.querySelectorAll('.cp-pin')].every(pin=>{
                const r=pin.getBoundingClientRect(), m=map.getBoundingClientRect();
                return r.left>=m.left && r.right<=m.right && r.top>=m.top && r.bottom<=m.bottom;
            })""")
    if title == "A Brittle Skeleton":
        expect(root.locator(".cp-body tbody tr")).to_have_count(8)
        expect(root.locator(".cp-card")).not_to_contain_text("Position")
    if title in {"Soluna", "Lucian Revald"}:
        spoiler = root.locator(".mw-collapsible-content")
        expect(spoiler).to_be_hidden()
        root.locator(".mw-collapsible-toggle").click()
        expect(spoiler).to_be_visible()
        if title == "Lucian Revald":
            expect(spoiler.locator(".cp-quote")).to_have_count(9)
            expect(spoiler).to_contain_text("nightmare")
            for width in (320, 390):
                page.set_viewport_size({"width": width, "height": 850})
                last = spoiler.locator(".cp-quote").last
                last.scroll_into_view_if_needed()
                expect(last).to_be_visible()
                assert spoiler.locator(".cp-quote").evaluate_all(
                    "nodes=>nodes.every(n=>n.scrollWidth<=n.clientWidth+1)"
                )
    assert not errors, errors
    page.close()
    print("PASS", title, flush=True)


def check_fallbacks(browser: Browser) -> None:
    """Parse the real template without editing article text or removing any wiki files."""
    with httpx.Client(base_url=ORIGIN, trust_env=False, timeout=60) as client:
        for missing, expected in [(False, 1), (True, 0)]:
            screenshot = "" if missing else "Acceptor screenshot.png"
            text = (
                "{{Character profile|name=Acceptor|stablekey=character:acceptor|type=Boss|illustrated=yes"
                "|render=Missing portrait for preview test.png|screenshot=" + screenshot + "}}"
            )
            result = call(client, "parse", title="Acceptor", text=text, contentmodel="wikitext", prop="text")
            page = browser.new_page(java_script_enabled=False)
            page.set_content(result["text"])
            expect(page.locator(".cp-photo")).to_have_count(expected)
            expect(page.locator(".cp-name")).to_have_text("Acceptor")
            expect(page.locator(".new,.error,.mw-broken-media")).to_have_count(0)
            if expected:
                expect(page.locator(".cp-photo")).to_have_attribute("data-label", "Screenshot")
            page.close()
    print("PASS portrait fallback and image-free card")


def main():
    with (
        sync_playwright() as pw,
        sqlite3.connect(f"file:{HERE.parent}/variants/main/erenshor-main.sqlite?mode=ro", uri=True) as db,
    ):
        browser = pw.chromium.launch()
        check_fallbacks(browser)
        profiles = json.loads((HERE / "hubs/profiles/review.json").read_text())
        for title, info in profiles.items():
            check(browser, title, info, db)
        page = browser.new_page(base_url=ORIGIN, java_script_enabled=False)
        for title, selector in (
            ("Acceptor", ".cp-rates"),
            ("Joan_Jetty", ".cp-shop"),
            ("Sylvan_Giant", ".cp-areas"),
            ("A_Brittle_Skeleton", ".cp-areas"),
        ):
            page.goto("/index.php/" + title)
            expect(page.locator(selector)).to_be_visible()
            expect(page.locator(".cp-card .cp-row").first).to_be_visible()
            expect(page.locator(".cp-fold,.cp-tabs,.cp-switch,.cp-map-choice")).to_have_count(0)
            if title == "A_Brittle_Skeleton":
                expect(page.locator(".cp-area:visible")).to_have_count(8)
        browser.close()
        browser = pw.webkit.launch()
        for title, info in profiles.items():
            if title == "Lucian Revald" or (info.get("map_key") and not info.get("terrain")):
                check(browser, title, info, db)
        browser.close()


if __name__ == "__main__":
    main()
