"""Exercise directory filters, ordinary links, lazy portraits and small viewports in wiki-dev."""

import sqlite3
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from reader_origin import reader_origin


def check_details(browser):
    for width in (390, 1440):
        page = browser.new_page(viewport={"width": width, "height": 850}, base_url=reader_origin())
        for title, directory, anchor in (
            ("Acceptor", "Enemies", "Acceptor"),
            ("Tinkles", "Enemies", "Tinkles"),
            ("Plaxitheris", "Enemies", "Plaxitheris"),
            ("Alyssia_Fearnon", "NPCs", "Settlement"),
            ("Thella_Steepleton", "NPCs", "Auction_house"),
            ("Timothy_Allorn", "NPCs", "Village"),
        ):
            page.goto("/index.php/" + title)
            if page.locator(".cp-profile").count():
                nav = page.locator(".cp-nav")
                expect(nav.locator("a").first).to_have_attribute("href", "/index.php/" + directory)
                expect(page.locator(".cp-lead")).to_be_visible()
                if width == 390:
                    expect(page.locator(".cp-extra")).to_be_hidden()
                    assert page.locator(".cp-lead").bounding_box()["y"] < page.locator(".cp-card").bounding_box()["y"]
            else:
                nav = page.locator(".detail-parent")
                expect(nav.locator("a").first).to_have_attribute("href", "/index.php/" + directory)
                jump = nav.locator(".character-jump")
                expect(jump).to_have_count(1)
                if width == 390:
                    jump.click()
                    start = page.locator(".character-start")
                    expect(start).to_be_in_viewport()
                    assert start.bounding_box()["y"] >= 40, title
                else:
                    expect(jump).to_be_hidden()
            link = page.locator(f'#mw-content-text a[href$="#{anchor}"]:visible').first
            link.click()
            expect(page.locator("#" + anchor)).to_be_in_viewport(timeout=15000)
        page.close()
    print("PASS character routes")


def check_references(browser):
    path = Path(__file__).resolve().parents[1] / "variants/main/erenshor-main.sqlite"
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
        standings = dict(db.execute("SELECT wiki_page_name, default_value FROM factions WHERE is_wiki_generated=1"))
    for width in (320, 1440):
        page = browser.new_page(
            viewport={"width": width, "height": 920}, base_url=reader_origin(), java_script_enabled=False
        )
        for title in ("Factions", "Consider", "Vendors", "Enemy_mechanics", "Global_drops"):
            page.goto("/index.php/" + title)
            root = page.locator("#mw-content-text .mw-parser-output").first
            expect(root.locator(".new,.error")).to_have_count(0)
            assert root.evaluate("e=>e.scrollWidth<=e.clientWidth+1"), (title, width)
            if title == "Factions":
                entries = root.locator(".rd-factions > div > div").evaluate_all("""rows=>rows.map(r=>[
                   r.querySelector('a')?.title || r.querySelector('span').textContent,
                   Number(r.querySelector('b').textContent.replace('\u2212','-'))])""")
                assert len(entries) == len(standings) and dict(entries) == standings, entries
            elif title == "Consider":
                example = root.locator(".rd-illustration")
                expect(example).to_contain_text("green ring")
                expect(example).to_contain_text("at least five levels below")
                expect(example.locator("img")).to_have_attribute("alt", "A bright green targeting ring under a beetle")
                colors = root.locator(".rd-swatch").evaluate_all(
                    "els=>els.map(el=>getComputedStyle(el).backgroundColor)"
                )
                assert len(set(colors)) == 8 and "rgba(0, 0, 0, 0)" not in colors
            elif title == "Vendors":
                assert root.locator(".people-services img").count() >= 50
                assert root.locator(".service-jumps a").evaluate_all("""links=>links.length>0 && links.every(a=>{
                    const heading = document.getElementById(decodeURIComponent(a.hash.slice(1)));
                    return heading && heading.textContent===a.textContent;
                })""")
        for name in ("Aquilimar_Guild", "Fernalla%27s_Children", "The_Azure_Guard"):
            page.goto("/index.php/" + name)
            root = page.locator("#mw-content-text")
            box = root.locator("aside.pi-type-Faction")
            expect(box).to_be_visible()
            assert box.evaluate("""box => {
                const b = box.closest('#mw-content-text').getBoundingClientRect();
                return [box,...box.querySelectorAll('img,.pi-data')].every(node=>{
                    const r = node.getBoundingClientRect();
                    return r.left >= b.left-1 && r.right <= b.right+1;
                });
            }"""), (name, width)
            if name == "Aquilimar_Guild":
                expect(root.locator(".new,.error,.mw-broken-media")).to_have_count(0)
                changes = root.locator(".rd-standing-changes")
                expect(changes).to_contain_text("A Hidden Cause")
                expect(changes).to_contain_text("A Key to Vitheo's Rest")
        page.close()
    print("PASS static reference pages and starting standings")


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for title, count, role, term, match in (
            ("Enemies", 536, "Boss", "Eye of Plaxitheris", "Drops · Eye of Plaxitheris"),
            ("NPCs", 350, "Vendor", "Fishing Pole", "Sells · Fishing Pole"),
        ):
            for width in (320, 390, 1440):
                page = browser.new_page(viewport={"width": width, "height": 920}, base_url=reader_origin())
                errors = []
                page.on("pageerror", lambda error, target=errors: target.append(str(error)))
                page.goto(f"/index.php/{title}")
                root = page.locator(".rd-people")
                field = root.get_by_role("searchbox")
                expect(field).to_be_visible()
                expect(root.locator(".new,.error")).to_have_count(0)
                cards = root.locator(".people-card:visible")
                expect(cards).to_have_count(count)
                assert root.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
                expect(cards.first.locator("img")).to_be_visible(timeout=15000)
                assert root.locator("img").count() < count // 2
                before = cards.locator("strong a").all_text_contents()
                if title == "Enemies":
                    field.fill("Plaxitheris")
                    expect(cards.first.locator("strong a")).to_have_text("Plaxitheris")
                    field.fill("Stowaway\u2019s Step Eye of Plaxitheris")
                    expect(cards).to_have_count(1)
                    expect(cards.first).to_contain_text(match)
                else:
                    field.fill("Stowaway\u2019s Step Fishing Pole")
                    expect(cards.first).to_contain_text("Amethi Plazzo")
                    expect(cards.first).to_contain_text(match)
                root.get_by_label("Role").select_option(role)
                field.fill(term)
                expect(cards.first).to_contain_text(match)
                if title == "Enemies":
                    expect(cards).to_have_count(1)
                    expect(cards.locator("strong a")).to_have_text("Plaxitheris")
                field.fill("no matches 000")
                expect(cards).to_have_count(0)
                expect(root.get_by_text("No matches.", exact=False)).to_be_visible()
                root.get_by_role("button", name="Reset").click()
                expect(cards).to_have_count(count)
                assert before == cards.locator("strong a").all_text_contents()
                root.locator(".people-letters a").last.click()
                expect(root.locator(".people-group h2").last).to_be_in_viewport()
                expect(field).to_be_in_viewport()
                field.fill(term)
                expect(cards.first).to_be_in_viewport()
                expect(cards.first.locator("img")).to_be_visible(timeout=15000)
                assert (
                    cards.first.bounding_box()["y"]
                    >= root.locator(".rd-tools").bounding_box()["y"]
                    + root.locator(".rd-tools").bounding_box()["height"]
                    - 1
                )
                field.clear()
                expect(cards).to_have_count(count)
                assert before == cards.locator("strong a").all_text_contents()
                page.goto(f"/index.php/{title}")
                preset, value = ("Bosses", "Boss") if title == "Enemies" else ("Vendors", "Vendor")
                page.goto(f"/index.php/{title}#{preset}")
                role_field = root.get_by_label("Role")
                expect(role_field).to_have_value(value)
                expect(cards.first).to_be_in_viewport()
                page.go_back()
                expect(cards).to_have_count(count)
                page.go_forward()
                expect(role_field).to_have_value(value)
                root.get_by_role("button", name="Reset").click()
                expect(cards).to_have_count(count)
                assert "#" not in page.url
                if title == "Enemies":
                    field.fill("Blooming Sepulcher A Protected Memory")
                    level = root.get_by_label("Enemy level")
                    level.fill("26")
                    expect(cards).to_have_count(0)
                    level.fill("29")
                    expect(cards.first).to_contain_text("A Protected Memory")
                else:
                    for heading, number in (("Bankers", 4), ("Brokers", 2)):
                        page.goto(f"/index.php/{title}#{heading}")
                        expect(cards).to_have_count(number)
                assert not errors, errors
                page.close()
            plain = browser.new_page(java_script_enabled=False, base_url=reader_origin())
            plain.goto(f"/index.php/{title}")
            expect(plain.locator(".people-card strong a")).to_have_count(count)
            plain.close()
            if title == "Enemies":
                direct = browser.new_page(base_url=reader_origin())
                direct.goto("/index.php/Enemies#Global_Drops")
                expect(direct.get_by_label("Enemy level")).to_be_attached()
                expect(direct.locator("#Global_Drops")).to_be_in_viewport()
                direct.close()
            print("PASS", title, count)
        check_details(browser)
        check_references(browser)
        browser.close()


if __name__ == "__main__":
    main()
