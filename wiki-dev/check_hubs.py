"""Exercise the local full-export wiki preview in Chromium."""

from __future__ import annotations

import argparse
import re
from itertools import pairwise

from check_hub_dependencies import ROUTE
from playwright.sync_api import Page, expect, sync_playwright

# Primary image, numbered entries, exits, distinct destinations, Journal area.
ZONES = {
    "Faerie's_Brake": ("Sunlight_on_the_forest_road", 3, 4, 4, "Faerie's_Brake"),
    "Blacksalt_Strand": ("The_valley", 5, 4, 4, "Blacksalt_Strand"),
    "Lost_Cellar": ("The_guard", 4, 1, 1, "Lost_Cellar"),
    "Plane_of_the_Willow": ("The_great_willow", 6, 0, 0, "Plane_of_the_Willow"),
    "Vitheo's_Rest": ("Vitheos_Rest.png", 9, 3, 2, "Vitheo's_Rest"),
    "Shivering_Step": ("Autumn_hills", 5, 3, 2, "Shivering_Step"),
    "The_Bonepits": ("Skeleton_guards", 3, 2, 2, "The_Bonepits"),
    "Port_Azure": ("The_outer_wall", 4, 7, 6, "Port_Azure"),
    "Stowaway's_Step": ("Lighthouse_at_dusk", 4, 6, 4, "Stowaway's_Step"),
    "Island_Tomb": ("Approach_to_Ghost", 5, 2, 1, "Island_Tomb"),
    "Hidden_Hills": ("The_valley", 4, 3, 3, "Hidden_Hills"),
    "Glowmere_Grotto": ("Pirate_harbor", 4, 2, 2, "Glowmere_Grotto"),
}


INHABITANTS = {
    "Port_Azure": 75,
    "Stowaway's_Step": 44,
    "Island_Tomb": 11,
    "The_Bonepits": 5,
    "Hidden_Hills": 14,
    "Glowmere_Grotto": 5,
    "Shivering_Step": 20,
    "Plane_of_the_Willow": 10,
    "Vitheo's_Rest": 8,
    "Faerie's_Brake": 26,
    "Blacksalt_Strand": 18,
    "Lost_Cellar": 7,
}
RETURN_LINKS = {
    "Shivering_Step",
    "Plane_of_the_Willow",
    "Vitheo's_Rest",
    "Faerie's_Brake",
    "Blacksalt_Strand",
    "Lost_Cellar",
}


def layout(page: Page, title: str) -> None:
    page.goto(f"/index.php/{title}")
    root = page.locator("#mw-content-text .mw-parser-output").first
    expect(
        root.locator("aside, .cp-profile, .zone-photos, .rd, .eh-hub, .ew, .ix-armory, .ec, .ec-guide").first
    ).to_be_visible()
    expect(root.locator(".error,.erenshor-missing-data")).to_have_count(0)
    if title == "Erenshor_Wiki":
        expect(root.locator('[id="Major_updates"]')).to_have_count(1)
        cards = root.locator(".ew-news")
        expect(cards.locator("h3")).to_have_text(
            [
                "Verses of Adventure",
                "The Planar March",
                "Rising Shadows",
                "Call of the Storm",
                "Erenshor enters Early Access",
            ]
        )
        expect(cards.locator(".new, .mw-broken-media")).to_have_count(0)
        destinations = set()
        for index, card in enumerate(cards.all()):
            expect(card.locator(".ew-patch img")).to_be_visible()
            links = card.locator("a.external")
            expect(links).to_have_text(
                ["First patch notes" if index == cards.count() - 1 else "Patch notes", "Announcement"]
            )
            for link in links.all():
                url = link.get_attribute("href")
                assert url and re.fullmatch(
                    r"https://steamcommunity[.]com/games/2382520/announcements/detail/[0-9]+", url
                )
                assert url not in destinations, f"Repeated release link: {url}"
                destinations.add(url)
            expect(card.locator(".ew-patch a")).to_have_attribute("href", links.last.get_attribute("href") or "")
    parents = {"Alice_Hewer": "NPCs", "Plaxitheris": "Enemies", "Vitheo's_Watch": "Zones"}
    if title in parents:
        expect(root.locator(".detail-parent a:first-child, .cp-nav > a:first-child")).to_have_attribute(
            "href", f"/index.php/{parents[title]}"
        )
    if title in {"Xjeris", "The_Crypt_Guardian", "Alice_Hewer", "Ethereal_Shell"}:
        expect(root.locator(".zg-note")).to_have_count(1)
        expect(root.locator(".zg-note .new, .zg-note .mw-broken-media")).to_have_count(0)
    if title in {"Zones", "Classes", "Quests"}:
        duplicates = root.locator(".eh-hub [id], .rd [id]").evaluate_all(
            "nodes => nodes.map(n => n.id).filter((id,i,ids) => ids.indexOf(id)!==i)"
        )
        if duplicates:
            raise AssertionError(f"Duplicate bookmarks on {title}: {duplicates}")
    if title in ZONES:
        primary, n, exits, destinations, area = ZONES[title]
        expect(root.locator('.detail-parent:has(+ .zg-lead) a[href$="/Zones"]')).to_have_text("← All zones")
        expect(root.locator(f'.zg-view img[src*="{primary}"]')).to_have_count(1)
        expect(root.locator(".zone-links a.new, .zone-photos a.new, .zone-photos .mw-broken-media")).to_have_count(0)
        expect(root.locator(".zone-photos .erenshor-link--unresolved")).to_have_count(0)
        if title == "Vitheo's_Rest":
            for part, word in enumerate(("one", "two", "three", "four"), 1):
                link = root.locator(f'.zone-photos a[href$="/A_Dying_Wish,_Part_{part}"]')
                expect(link.filter(has_text=re.compile(f"part {word}", re.I))).to_have_count(1)
        if title == "Blacksalt_Strand":
            for number, section in enumerate(("Church", "Church", "Acceptor", "Ecclesiarch"), 1):
                target = f"Chapters of Descent, Passage {number}"
                item = root.locator(f'#{section} .erenshor-link--item[data-erenshor-page="{target}"]')
                expect(item.locator("img")).to_have_count(1)
                expect(item.locator(":scope > a")).to_have_attribute("title", target)
        if title in {"Hidden_Hills", "The_Bonepits", "Stowaway's_Step", "Faerie's_Brake", "Lost_Cellar"}:
            atlas = root.locator(".zg-nav .zg-maps .zg-atlas")
            expect(atlas).to_be_visible()
            expect(atlas).to_have_attribute("title", re.compile(".+"))
            expect(atlas.locator("a")).to_have_attribute("href", re.compile(r"/File:"))
            expect(root.locator(".zg-chart .zg-atlas")).to_have_count(0)
        expect(root.locator(".zg-voice small")).to_have_count(
            int(title not in {"Glowmere_Grotto", "Plane_of_the_Willow"})
        )
        expect(root.locator(".zg-journal a")).to_have_count(int(area is not None))
        for anchor in root.locator('.zg-nav a[href^="#"]').all():
            target_id = anchor.get_attribute("href")
            expect(root.locator(target_id)).to_have_count(1)
        neighbors = root.locator(".zone-neighbors a").all_text_contents()
        if len(set(neighbors)) != destinations or len(neighbors) != len(set(neighbors)):
            raise AssertionError(f"Unexpected connections for {title}: {neighbors}")
        photos = root.locator('.zone-shots a[href*="File:"] img')
        expect(root.locator(".zone-shots > div[id]")).to_have_count(n)
        if title in {"Blacksalt_Strand", "Lost_Cellar"}:
            expect(root.locator(".zg-chart img:not(.lm-map img)")).to_have_count(0)
        if title == "Blacksalt_Strand":
            for who in ("Brice", "Cyndreela"):
                expect(root.locator(f"#Stone_house #The_Corpse_of_{who}_Mathers a")).to_have_count(1)
        names = root.locator(".zg-resident a").all_text_contents()
        if len(set(names)) != len(names) or len(names) != INHABITANTS[title]:
            raise AssertionError(f"Check duplicate or missing residents on {title}: {names}")
        expect(root.locator(".zg-resident img")).to_have_count(len(names))
        if title in RETURN_LINKS:
            expect(root.locator(".zg-encounters > div:not(:has(:is(.image, .mw-file-description) img))")).to_have_count(
                0
            )
            for link in root.locator(".zg-return a").all():
                expect(link).to_have_attribute("href", "#Gallery")
        if title == "Shivering_Step":
            expect(root.locator(".zg-phases :is(.image, .mw-file-description) img")).to_have_count(3)
        expect(photos).to_have_count(n)
        # Older MediaWiki parsers use a.image for the same file links.
        for wrapper in ("image", "mw-file-description"):
            overflow = photos.evaluate_all(
                """(images, wrapper) => images.filter(img => {
                    const link = img.closest('a');
                    const original = link.className;
                    try {
                        link.className = wrapper;
                        return img.getBoundingClientRect().right > link.getBoundingClientRect().right + 1;
                    } finally {
                        link.className = original;
                    }
                }).map(img => img.alt)""",
                wrapper,
            )
            if overflow:
                raise AssertionError(f"Landmark images overflow {wrapper} on {title}: {overflow}")
        if len(set(photos.evaluate_all("images => images.map(img => img.src)"))) != n:
            raise AssertionError(f"Repeated landmark on {title}")
        expect(root.locator(".zone-shots a.new")).to_have_count(0)
        if area:
            expect(root.locator('.zg-facts a[href*="Quests#' + area + '"]')).to_have_count(1)
            expect(root.locator(".zg-facts a")).to_have_text(re.compile(r"^\d+ quests?$"))
        expect(root.locator(".lm-layout a.new")).to_have_count(0)
        services = ["#Bank_wagon", "#Auction_house"] if title == "Port_Azure" else []
        expect(root.locator(".lm-pin a")).to_have_count(n + len(services) + exits)
        expect(root.locator(".lm-map img")).to_have_count(1)
        links = root.locator(".lm-pin a").evaluate_all("nodes => nodes.map(n => n.getAttribute('href'))")
        if links != root.locator(".lm-key a").evaluate_all("nodes => nodes.map(n => n.getAttribute('href'))"):
            raise AssertionError(f"Marker and legend targets differ on {title}")
        if links[n : n + len(services)] != services:
            raise AssertionError(f"Incorrect service markers on {title}")
        for target in services:
            expect(root.locator(target + " .zg-name small")).to_have_text(re.compile(r"X \d+, Z \d+"))
        for target in links[:n]:
            expect(root.locator(".zone-shots > " + target)).to_have_count(1)
        expect(root.locator(".lm-map .lm-north")).to_have_count(1)
        expect(root.locator('.lm-map img[src*="north-up"]')).to_have_count(1)
        expect(root.locator("#Gallery")).to_have_count(1)
        legacy = {"Stowaway's_Step": "Zone_Map", "Island_Tomb": "Dungeon_Map"}.get(title)
        if legacy:
            expect(root.locator(f"#{legacy} .lm-map")).to_have_count(1)
        expected_bosses = {
            "Faerie's_Brake": list("123"),
            "Blacksalt_Strand": list("2345"),
            "Lost_Cellar": list("1234"),
            "Plane_of_the_Willow": list("123456"),
            "Vitheo's_Rest": list("123456789"),
            "Shivering_Step": list("12345"),
            "The_Bonepits": ["1", "2", "3"],
            "Port_Azure": [],
            "Stowaway's_Step": ["3", "4"],
            "Island_Tomb": ["2", "3", "4", "5"],
            "Hidden_Hills": ["2", "3", "4"],
            "Glowmere_Grotto": ["1", "2", "3", "4"],
        }[title]
        headings = []
        if n > len(expected_bosses):
            headings.append("Landmarks")
        if expected_bosses:
            headings.append("Bosses")
        expect(root.locator(".zg-encounters small")).to_have_count(len(expected_bosses))
        for badge in root.locator(".zg-encounters small").all():
            expect(badge).to_have_text(re.compile(r"^Level \d+(?:\u2013\d+)? · X -?\d+, Z -?\d+$"))
        if exits:
            headings.append("Entrances")
        expect(root.locator(".lm-key strong")).to_have_text(headings)
        if expected_bosses:
            expect(root.locator(".zg-facts")).to_contain_text(f"{len(expected_bosses)} bosses")
        expect(root.locator(".lm-key .lm-boss span")).to_have_text(expected_bosses)
        expect(root.locator(".lm-pin.lm-boss")).to_have_count(len(expected_bosses))
        badges = root.evaluate("""root => {
            const shape = (node, pseudo) => {
                const css = getComputedStyle(node, pseudo);
                return [css.backgroundColor, css.borderRadius];
            };
            return [...root.querySelectorAll(".lm-photo.lm-pin a")].map(pin => [
                shape(pin),
                shape(root.querySelector('.lm-key a[href="' + pin.hash + '"]').previousElementSibling),
                shape(root.querySelector(pin.hash + " .zg-name"), "::before")
            ]);
        }""")
        if any(pin != key or pin != caption for pin, key, caption in badges):
            raise AssertionError("Mismatched map, key and caption markers")
        if title == "Stowaway's_Step":
            expect(root.locator("#Island_bosses")).to_have_count(1)
            if any(a == b for a, b in zip(badges[0][0], badges[2][0], strict=True)):
                raise AssertionError("Bosses and places must differ by shape and color")
            for boss in ("Plaxitheris", "Vevillo Polter"):
                expect(root.locator(".zone-shots .zg-name").get_by_text(boss, exact=True)).to_have_count(1)
        expect(root.locator('.zg-nav a[href="#Gallery"]')).to_have_count(1)
        if title in RETURN_LINKS:
            expect(root.locator(".zg-return a")).to_have_count(5 if title == "Vitheo's_Rest" else 1)
    if title in {"Zones", "Quests"}:
        for zone, (photo, *_) in ZONES.items():
            if title == "Zones" or ZONES[zone][-1] == zone:
                expect(root.locator(f'img[src*="{photo}"]').first).to_be_attached()
    for width in (320, 390, 731, 993, 1109, 1191, 1440):
        page.set_viewport_size({"width": width, "height": 920})
        if width == 390 and title in {"Alice_Hewer", "Plaxitheris", "Alice_Hewer's_Necklace"}:
            if root.locator(".cp-card").count():
                expect(root.locator(".cp-photo:visible img")).to_be_visible()
                expect(root.locator(".cp-extra")).to_be_hidden()
            else:
                expect(root.locator("aside .pi-image-thumbnail:visible").first).to_have_css("height", "190px")
        if title in ZONES:
            valid = root.locator(".lm-map").evaluate("""el => {
                const map = el.getBoundingClientRect();
                const pins = [...el.querySelectorAll('.lm-pin a, .lm-north')].map(a => a.getBoundingClientRect());
                return pins.every((a, i) => a.top >= map.top && a.bottom <= map.bottom &&
                    a.left >= map.left && a.right <= map.right &&
                    pins.slice(i+1).every(b => a.right + 3 <= b.left || b.right + 3 <= a.left ||
                        a.bottom + 3 <= b.top || b.bottom + 3 <= a.top));
            }""")
            if not valid:
                raise AssertionError(f"Overlapping or clipped markers on {title} at {width}px")
        overflow = root.evaluate("el => el.scrollWidth-el.clientWidth")
        if overflow > 1:
            raise AssertionError(f"{title} overflows by {overflow}px at {width}px")
    if title in ZONES:
        if title == "Vitheo's_Rest":
            chart = root.locator(".zg-chart")
            root.locator("#Traitors_Halls").evaluate("el => el.scrollIntoView()")
            expect(chart).to_be_in_viewport(ratio=0.98)
            root.locator("#Quests").evaluate("el => el.scrollIntoView()")
            bounds = chart.bounding_box()
            assert bounds and bounds["y"] + bounds["height"] <= root.locator("#Quests").bounding_box()["y"]
            page.evaluate("window.scrollTo(0,0)")
        pin = (
            root.locator('.lm-pin a[href="#Azure_Guard"]')
            if title == "Port_Azure"
            else root.locator(".lm-photo.lm-pin a").first
        )
        tip = root.locator(".lm-map .ex-tip")
        pin.hover()
        expect(tip).to_be_visible()
        clearance = pin.evaluate("""el => {
            const a = el.getBoundingClientRect();
            const b = el.closest('.lm-map').querySelector('.ex-tip').getBoundingClientRect();
            const style = getComputedStyle(el);
            return Math.max(a.left-b.right, b.left-a.right, a.top-b.bottom, b.top-a.bottom)
                - parseFloat(style.outlineOffset) - parseFloat(style.outlineWidth);
        }""")
        if clearance < 9:
            raise AssertionError(f"Only {clearance}px between the outlined marker and tooltip on {title}")
        expect(tip).to_contain_text(pin.locator(".lm-hidden").inner_text().strip())
        page.mouse.move(0, 0)
        expect(tip).to_be_hidden()
        pin.focus()
        expect(tip).to_be_visible()
        page.keyboard.press("Escape")
        expect(tip).to_be_hidden()
        if title == "The_Bonepits":
            for marker, label, coords in zip(
                root.locator(".lm-photo.lm-pin a").all(),
                ("Zashlyn Bloodbane", "Skeleton Captain", "Apparition of Sivakaya"),
                ("X 153, Z 277", "X 36, Z 435", "X 244, Z 280"),
                strict=True,
            ):
                marker.hover()
                expect(tip.locator("strong")).to_have_text(label)
                expect(tip).to_contain_text(coords)
                target = marker.get_attribute("href")
                assert target
                marker.click()
                expect(root.locator(target)).to_be_in_viewport()
                expect(root.locator(target + " .zg-name small")).to_contain_text(coords)
        entrances = root.locator(".lm-key .lm-exit a").all_text_contents()
        pair = "Vitheo's Rest" if title == "Port_Azure" else "Island Tomb"
        if title in {"Port_Azure", "Stowaway's_Step"} and entrances.count(pair) != (2 if title == "Port_Azure" else 3):
            raise AssertionError(f"Unexpected number of plain {pair} labels, got {entrances}")
        positions = set()
        for marker, name in zip(root.locator(".lm-pin.lm-exit a").all(), entrances, strict=True):
            marker.hover()
            expect(tip).to_be_visible()
            expect(tip.locator("strong")).to_have_text(name)
            expect(tip).to_have_text(re.compile(re.escape(name) + r"\s*X -?\d+, Z -?\d+"))
            positions.add(tip.inner_text().splitlines()[-1])
        if len(positions) != len(entrances):
            raise AssertionError(f"Expected distinct entrance positions on {title}")
    print("PASS layout", title)


def outcomes(page: Page, row: str, rewards: str) -> None:
    for quest, prize in (
        ("Journeyman: Shards to Stones", "Planar Stone"),
        ("Lighting the Nighthollow Candle", "Nighthollow Candle"),
    ):
        result = (
            page.locator(row)
            .filter(has=page.locator(".jr-name,.eh-title strong").filter(has_text=quest))
            .locator(rewards)
        )
        expect(result.get_by_text(prize, exact=True)).to_have_count(1)
        expect(result).not_to_contain_text("or ")
    expect(page.get_by_text("Older quest names", exact=True)).to_have_count(0)


def journal(page: Page) -> None:
    page.goto("/index.php/Quests")
    expect(page.locator(".jr-tools")).to_be_visible()
    outcomes(page, ".jr-row", ".jr-reward")
    panels = page.locator(".jr-panel:visible")
    expect(panels).to_have_count(0)
    expect(page.locator(".jr-row .erenshor-icon-art img")).to_have_count(0)
    # Check parsed markup before relying on native deferral. The prefetch distance
    # depends on the engine, connection and viewport, so avoid a fixed request count.
    images = page.locator(".jr-row img")
    assert images.count() > 0
    assert images.evaluate_all("imgs => imgs.every(img => img.loading === 'lazy')")
    page.locator(".jr-area a").first.click()
    expect(panels).to_have_count(1)
    portrait = panels.locator(".jr-face img").first
    portrait.scroll_into_view_if_needed()
    expect(portrait).to_be_visible()
    portrait.evaluate("img => img.decode()")
    field = page.locator(".jr-tools input[type=search]")
    rows = page.locator(".jr-row:visible")
    region = page.locator(".jr-tools select")
    expect(page.locator(".jr-next a.new")).to_have_count(0)
    expect(page.locator(".jr-next a").first).to_have_text("Passage off the Island")
    field.fill("bear meat")
    expect(rows).to_have_count(0)
    page.locator(".jr-broaden").click()
    expect(rows.first).to_contain_text("Bear Meat for Fredrick")
    expect(field).to_have_value("bear meat")
    field.fill("unlit nighthollow")
    expect(
        rows.filter(has=page.locator(".jr-name").filter(has_text="Lighting the Nighthollow Candle")).locator(
            ".jr-match"
        )
    ).to_contain_text("Required")
    expect(
        rows.filter(has=page.locator(".jr-name").filter(has_text="Recovering the Nighthollow Candle")).locator(
            ".jr-match"
        )
    ).to_contain_text("Reward")
    field.fill("mathers")
    expect(rows.locator(".jr-name a")).to_have_text(
        ["The Mathers' Demise", "The Mathers' Demise, Part 2", "The Mathers' Demise, Part 3"]
    )
    collection = rows.filter(has=page.locator(".jr-name").filter(has_text="Demise, Part 2"))
    components = collection.locator(".jr-component")
    expect(components).to_have_count(4)
    tops = components.evaluate_all("nodes => nodes.map(n => n.getBoundingClientRect().top)")
    assert all(a < b for a, b in pairwise(tops)), tops
    headings = page.locator(".jr-results .jr-columns")
    if page.viewport_size["width"] > 950:
        expect(headings).to_be_visible()
        for index, selector in enumerate((".jr-task", ".jr-benefits"), 1):
            column = headings.locator("strong").nth(index)
            assert abs(column.bounding_box()["x"] - collection.locator(selector).bounding_box()["x"]) < 1
    else:
        expect(headings).to_be_hidden()
        expect(collection.locator(".jr-label")).to_be_visible()
    field.press("Escape")
    collection.locator(".jr-name a").click()
    page.wait_for_url("**/*Mathers*")
    page.go_back()
    expect(field).to_have_value("mathers")
    expect(rows).to_have_count(3)
    expect(collection).to_be_visible()
    field.fill("wyland")
    expect(rows.filter(has_text="Whispers of Wyland").locator(".jr-finish")).to_contain_text("Marching Orders")
    passage = rows.filter(has=page.locator(".jr-name").filter(has_text="A Way To Erenshor"))
    expect(passage.locator(".jr-finish")).to_contain_text("Chance Barlow or enter Hidden Hills")
    expect(passage.locator(".jr-reward")).to_contain_text("if you don't already have it")
    field.fill("belt alice")
    expect(rows.first).to_contain_text("Alice Hewer")
    expect(page.locator(".jr-suggestions img").first).to_be_visible()
    field.press("ArrowDown")
    expect(page.locator(".jr-suggestions [aria-selected=true]")).to_contain_text("Alice Hewer")
    field.press("Escape")
    expect(page.locator(".jr-suggestions")).to_be_hidden()
    field.fill("shards to stones")
    expect(
        rows.filter(has=page.locator(".jr-name").filter(has_text="Journeyman")).locator(".jr-action")
    ).to_contain_text("10 ×")
    expect(
        rows.filter(has=page.locator(".jr-name").filter(has_text="Apprentice")).locator(".jr-action")
    ).to_contain_text("12 ×")
    field.fill("no such quest xyz")
    expect(page.locator(".jr-results")).to_be_hidden()
    expect(page.locator(".jr-tools output")).to_have_text("No matches")
    field.fill("ring")
    expect(rows.first.locator(".jr-name mark").first).to_have_text("Ring")
    expect(page.locator(".jr-results mark").filter(has_text="Bring")).to_have_count(0)
    region.select_option(value="Port_Azure")
    expect(field).to_have_value("ring")
    expect(rows.first.locator(".jr-match")).to_contain_text("Port Azure")
    page.locator(".jr-tools button").click()
    expect(panels).to_have_count(1)
    expect(panels.locator("h2")).to_contain_text("Port Azure")
    page.locator(".jr-filters summary").click()
    page.locator(".jr-tools").get_by_label("Repeatable", exact=True).check()
    expect(rows.first).to_be_visible()
    expect(page.locator(".jr-row:visible:not([data-repeat])")).to_have_count(0)
    expect(panels).to_have_count(1)
    expect(region).to_have_value("Port_Azure")
    page.locator(".jr-tools").get_by_label("Repeatable", exact=True).uncheck()
    page.locator(".jr-tools").get_by_label("Equipment rewards").check()
    expect(rows.first).to_be_visible()
    expect(page.locator(".jr-row:visible:not([data-gear])")).to_have_count(0)
    page.locator(".jr-tools button").click()
    page.locator(".jr .rd-nav a").first.click()
    expect(panels).to_have_count(0)
    expect(region).to_be_hidden()
    all_rows = page.locator(".jr-row").count()
    page.locator(".rd-nav").get_by_text("All quests", exact=True).click()
    expect(rows).to_have_count(all_rows)
    keys = rows.evaluate_all("rs => rs.map(r => r.dataset.quest)")
    assert len(set(keys)) == len(keys) == 201
    expect(rows.filter(has_text="The Great Willow's Branch")).to_have_count(1)
    expect(page.locator('.jr-panel[data-area="Malaroth\'s Nesting Grounds"]')).to_be_visible()
    expect(rows.locator(".jr-name").filter(has_text="Bellwain's Lost Letters")).to_have_count(2)
    for area, key, clue in (
        ("Port_Azure", "hiddencauseintro", "Starts in Old Krakengard"),
        ("Shivering_Tomb_(2)", "kgti", "Warded Shadow"),
        ("The_Bonepits", "clearbonepits", "Starts in Willowwatch Ridge"),
        ("Lost_Cellar", "lostcellarintel", "Aged Interrogation Note"),
        ("Island_Tomb", "islandtomb", "Starts in Stowaway's Step"),
        ("Glowmere_Grotto", "thelostsoul", "page 7"),
        ("Ripper's_Keep", "willowbranch", "Starts here"),
    ):
        region.select_option(value=area)
        local = page.locator(f'.jr-row[data-quest="quest:{key}"]:visible')
        expect(local.locator(".jr-context")).to_contain_text(clue)
        expect(panels).to_have_count(1)
    region.select_option(value="List_of_Quests")
    expect(rows).to_have_count(all_rows)
    field.fill("lost soul")
    expect(page.locator('.jr-row[data-quest="quest:thelostsoul"]:visible')).to_have_count(1)
    field.fill("glowmere page 7")
    expect(rows).to_have_count(1)
    expect(rows.locator(".jr-context")).to_contain_text("Ghostly Captain")
    field.fill("")
    expect(rows).to_have_count(all_rows)
    page.reload()
    expect(rows).to_have_count(all_rows)
    field.fill("braided belt")
    expect(rows.first).to_contain_text("Alice Hewer")
    page.locator(".jr-tools button").click()
    expect(rows).to_have_count(all_rows)
    page.locator(".rd-nav").get_by_text("By zone", exact=True).click()
    expect(panels).to_have_count(0)
    expect(page.locator(".jr-areas")).to_be_visible()
    print("PASS journal", all_rows, "listings")


def journeys(page: Page, width: int) -> None:
    page.set_viewport_size({"width": width, "height": 900})
    page.goto("/index.php/Erenshor_Wiki")
    page.locator(".ew-zones h2 a").click()
    expect(page.locator(".ex-tools")).to_be_visible()
    page.locator(".rd-nav a").filter(has_text="Dungeons").click()
    expect(page.locator("#Dungeons")).to_be_in_viewport()
    page.locator('tr[data-scene="Stowaway"] .rd-label a').first.click()
    article = page.locator("#mw-content-text")
    article.get_by_role("link", name="her necklace", exact=True).click()
    for title in ("Alice Hewer", "Stowaway's Step"):
        article.locator(f'a[title="{title}"]:visible').first.click()
        expect(page.locator("#firstHeading")).to_have_text(title)
        if title in {"Ritual Stone", "William Cardigo", "An Apparition of Sivakaya", "Sivakrux"}:
            expect(article.locator(".pi-image-thumbnail").first).to_be_visible()
            expect(article.locator('a.new[title^="File:"]')).to_have_count(0)
    article.locator("#Plaxitheris .zg-name a").first.click()
    article.locator('a[title="Eye of Plaxitheris"]:visible').first.click()
    expect(page.locator("#firstHeading")).to_have_text("Eye of Plaxitheris")
    expect(article.locator('a[title="Plaxitheris"]').first).to_be_visible()
    page.goto("/index.php/Classes")
    expect(page.locator(".eh-classes .eh-controls")).to_have_count(0)
    expect(page.locator(".eh-class:visible")).to_have_count(7)
    page.locator('[data-class="Bard"] .eh-focus a').first.click()
    expect(page.locator("#Abilities_and_Spells")).to_be_visible()
    page.goto("/index.php/Erenshor_Wiki:Community_Portal")
    page.get_by_text("Check a change after a patch", exact=True).click()
    expect(page.locator("#Patch_checks")).to_be_in_viewport()
    page.goto("/index.php/Erenshor_Wiki")
    page.locator(".ew-quests h2 a").click()
    page.locator(".jr-tools input[type=search]").fill("braided belt")
    page.locator(".jr-tools input[type=search]").press("Escape")
    reward = page.locator(".jr-row:visible").filter(has_text="Alice Hewer").first
    expect(reward).to_contain_text("Braided Belt")
    belt = reward.locator('.jr-reward a[title="Braided Belt"]')
    expect(belt.locator(".erenshor-icon img")).to_be_visible(timeout=12000)
    belt.focus()
    expect(page.locator("#erenshor-tooltip[data-state=ready]")).to_be_visible(timeout=12000)
    belt.blur()
    reward.locator(".jr-name a").first.click()
    expect(page.locator("aside.portable-infobox").first).to_contain_text("All quests")
    parent = page.locator(".detail-parent a")
    expect(parent).to_have_text("← All quests")
    parent.click()
    expect(page.locator(".jr-tools")).to_be_visible()
    page.go_back()
    expect(parent).to_have_text("← All quests")
    page.locator("aside.portable-infobox").first.get_by_role("link", name="Braided Belt", exact=True).first.click()
    belt = page.locator("aside.portable-infobox").first
    expect(belt).not_to_contain_text("{{#")
    expect(belt).to_contain_text("Alice Hewer's Necklace")
    expect(belt.get_by_role("link", name="All items", exact=True)).to_have_count(1)
    expect(parent).to_have_text("← All items")
    parent.click()
    field = page.locator(".ix-query")
    field.fill("ar")
    expect(page.locator(".ix-option").first).to_be_visible()
    field.fill("Armorer Nell")
    expect(page.locator(".ix-option")).to_have_count(0)
    field.fill("mana burst")
    expect(page.locator(".ix-removed").first).to_be_visible()
    field.fill("Arcanist Cap")
    expect(page.locator(".ix-option").first).to_have_text("Arcanist Cap")
    expect(page.locator(".ix-icon img").first).to_be_visible()
    if width > 600:
        field.press("ArrowDown")
        field.press("Enter")
    else:
        page.locator(".ix-option").first.tap()
    expect(page.locator(".item-quality-guide")).to_be_visible()
    page.locator("aside.portable-infobox").first.get_by_text("All items", exact=True).click()
    expect(field).to_be_visible()
    page.goto("/index.php/" + ROUTE[0].replace(" ", "_"))
    for title in ROUTE[1:]:
        article = page.locator("#mw-content-text")
        article.locator(f'a[title="{title}"]:visible').first.click()
        expect(page.locator("#firstHeading")).to_have_text(title)
        if title in {"Ritual Stone", "William Cardigo", "An Apparition of Sivakaya", "Sivakrux"}:
            expect(article.locator(".pi-image-thumbnail").first).to_be_visible()
            expect(article.locator('a.new[title^="File:"]')).to_have_count(0)
        expect(article.locator(".error,.erenshor-missing-data,a.new.image,a.new.mw-file-description")).to_have_count(0)
    print("PASS journeys", width)


def explorer(page: Page) -> None:
    page.goto("/index.php/Zones")
    root = page.locator(".rd-explorer")
    bar = root.locator(".ex-tools")
    expect(bar).to_be_visible()
    rows = root.locator("tr[data-scene]")
    expect(rows).to_have_count(48)
    expect(rows.locator(".rd-thumb img")).to_have_count(48)
    expect(root.locator("a.new")).to_have_count(0)
    expect(root.locator(".ex-world")).to_be_hidden()
    counts = rows.locator(".ex-quests a").evaluate_all(
        "links=>links.map(a=>[decodeURIComponent(a.hash.slice(1)),Number(a.textContent)])"
    )
    query = bar.locator("input[type=search]")
    level = bar.locator("input[type=number]")
    for term, scene in (
        ("Rippers Keep", "Ripper"),
        ("Armorer Nell", "Ripper"),
        ("Corrupted Fungal Bear", "BloomingSepulcher"),
        ("Kio's Papers", "Stowaway"),
        ("Eye of Plaxitheris", "Stowaway"),
        ("Sivakayan Axe", "Abyssal"),
    ):
        query.fill(term)
        expect(root.locator(f'tr[data-scene="{scene}"]')).to_be_visible()
        if term in {"Armorer Nell", "Corrupted Fungal Bear", "Sivakayan Axe"}:
            expect(bar.locator(".jr-suggestions img.ex-portrait").first).to_be_visible()
    expect(bar.locator(".jr-suggestions")).to_contain_text("from Darkwarden Awxa")
    query.fill("Rippers Keep")
    query.press("ArrowDown")
    expect(bar.locator("[aria-selected=true]")).to_contain_text("Ripper's Keep")
    query.press("Escape")
    query.fill("")
    brake = root.locator('tr[data-scene="Brake"]')
    graph = brake.get_by_role("slider")
    graph.focus()
    graph.press("Home")
    for _ in range(8):
        graph.press("ArrowRight")
    expect(graph).to_have_attribute("aria-valuetext", "Level 9, 8 enemy types")
    expect(root.locator(".rd-encounters")).to_contain_text("Level 9")
    graph.press("Escape")
    expect(root.locator(".rd-encounters")).to_be_hidden()
    header = root.locator(".rd-zones th.headerSort").nth(2)
    header.click()
    sorted_counts = (
        root.locator(".rd-zones")
        .first.locator(".ex-quests")
        .evaluate_all("cells=>cells.map(c=>Number(c.dataset.sortValue))")
    )
    assert sorted_counts == sorted(sorted_counts), sorted_counts
    level.fill("16")
    expect(brake).to_be_hidden()
    level.fill("9")
    expect(brake.locator("td").nth(1)).to_contain_text("8 enemy types")
    bar.locator("summary").click()
    bar.get_by_label("Quests", exact=True).check()
    expect(root.locator('tr[data-scene]:visible .ex-quests[data-sort-value="0"]')).to_have_count(0)
    expect(brake).to_be_visible()
    bar.get_by_text("Reset", exact=True).click()
    expect(root.locator("tr[data-scene]:visible")).to_have_count(48)
    azure = root.locator('tr[data-scene="Azure"]')
    azure.locator(".ex-locate").click()
    expect(root.locator('.rd-pin[data-scene="Azure"] a')).to_be_focused()
    expect(root.locator(".rd-pin:visible")).to_have_count(41)
    expect(root.locator(".ex-place:visible")).to_have_count(7)
    strand = root.locator('.rd-pin[data-scene="SaltedStrand"] a')
    # A marker without its backing disappears against detailed terrain.
    expect(strand).to_have_css("background-color", "rgba(23, 19, 17, 0.94)")
    strand.hover()
    tip = root.locator(".ex-tip")
    expect(tip).to_be_visible()
    expect(tip).to_contain_text("Blacksalt Strand")
    expect(tip).to_contain_text("Enemy levels 4\u201322")
    expect(tip).not_to_contain_text("Bosses")
    expect(strand).to_have_attribute("href", re.compile("/Blacksalt_Strand$"))
    for scene, note in (("SummerEvent", "Bellwain Island"), ("Detention", "Prison")):
        expect(root.locator(f'.rd-pin[data-scene="{scene}"] a')).to_have_accessible_name(re.compile(note))
    expect(root.locator(".ex-inset a")).to_have_count(7)
    assert root.locator(".ex-inset").evaluate(
        "el => el.getBoundingClientRect().top >= el.previousElementSibling.getBoundingClientRect().bottom"
    )
    expect(root.locator('.rd-pin[data-scene="Soluna"] a')).to_have_attribute("data-key", "Outdoors")
    root.locator('.ex-legend [data-key="Settlements"]').click()
    expect(root.locator("tr[data-scene]:visible")).to_have_count(2)
    expect(bar.get_by_label("Zone type")).to_have_value("Settlements")
    expect(azure).to_be_visible()
    expect(root.locator('tr[data-scene="Ripper"]')).to_be_visible()
    for category, size in (("Raids", 4), ("Events", 4), ("Portals", 4), ("All", 48)):
        root.locator(f'.ex-legend [data-key="{category if category != "All" else ""}"]').click()
        expect(root.locator("tr[data-scene]:visible")).to_have_count(size)
    root.locator(".ex-zoom button").nth(1).click()
    root.locator(".ex-zoom button").last.click()
    expect(root.locator('.rd-pin[data-scene="Glowmere"] a')).to_have_attribute("href", re.compile("/Glowmere_Grotto$"))
    query.fill("Port Azure")
    # Sivakayans in Port Azure Pt. 2 sends players into Vitheo's Rest.
    # Ripper can also assign Secure Port Azure.
    expect(root.locator(".rd-pin:visible")).to_have_count(3)
    for scene in ("Azure", "VitheosEnd", "Ripper"):
        expect(root.locator(f'.rd-pin[data-scene="{scene}"]')).to_be_visible()
    query.press("Escape")
    bar.get_by_text("Hide map", exact=True).click()
    world = root.locator(".ex-world")
    toggle = bar.locator('[aria-controls="World_atlas"]')
    page.reload()
    expect(toggle).to_have_attribute("aria-expanded", "false")
    toggle.click()
    page.reload()
    expect(toggle).to_have_attribute("aria-expanded", "true")
    bar.get_by_text("Reset", exact=True).click()
    expect(world).to_be_visible()
    toggle.click()
    azure.locator(".ex-locate").click()
    expect(world).to_be_visible()
    page.reload()
    expect(toggle).to_have_attribute("aria-expanded", "false")
    page.goto("/index.php/Zones#World_atlas")
    expect(world).to_be_visible()
    page.reload()
    expect(toggle).to_have_attribute("aria-expanded", "true")
    toggle.click()
    page.reload()
    expect(toggle).to_have_attribute("aria-expanded", "false")
    azure.locator(".ex-quests a").click()
    expect(page.locator(".jr-panel:visible")).to_have_count(1)
    expect(page.locator(".jr-row:visible")).to_have_count(dict(counts)["Port_Azure"])
    region = page.locator(".jr-tools select")
    for slug, count in counts:
        region.select_option(value=slug)
        expect(page.locator(".jr-panel:visible h2 .mw-headline, .jr-panel:visible h2[id]").first).to_have_id(slug)
        expect(page.locator(".jr-row:visible")).to_have_count(count)
    assert len(counts) == 46
    print("PASS zone explorer", len(counts), "journal links")


def main(port: int) -> None:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        origin = f"http://localhost:{port}"
        page = browser.new_page(base_url=origin, has_touch=True)
        page.set_default_timeout(10000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        for title in (
            "Erenshor_Wiki",
            "Category:Items",
            "Classes/Directory",
            "Zones",
            "Classes",
            "Quests",
            "Erenshor_Wiki:Community_Portal",
            "Erenshor_Wiki:Game_Data",
            "Erenshor_Wiki:Game_Data/Maintenance",
            "Azynthian_Lute",
            "Armorer_Nell",
            *ZONES,
            "Dazzle",
            "Arcane_Recovery",
            "Xjeris",
            "The_Crypt_Guardian",
            "Alice_Hewer",
            "Plaxitheris",
            "Vitheo's_Watch",
            "Ethereal_Shell",
            "Alice_Hewer's_Necklace",
        ):
            layout(page, title)
        for width in (1440, 390):
            journeys(page, width)
            journal(page)
            explorer(page)
        if errors:
            raise AssertionError(errors)
        plain = browser.new_page(base_url=origin, java_script_enabled=False)
        for title, selector in (
            ("Zones", ".ex-quests a"),
            ("Classes", ".eh-class"),
            ("Quests", ".jr-row"),
            ("Category:Items", ".ix-tile"),
        ):
            plain.goto("/index.php/" + title)
            expect(plain.locator(selector).first).to_be_visible()
        for title in ("Port_Azure", "Stowaway's_Step"):
            plain.goto("/index.php/" + title)
            expect(plain.locator(".zg-resident:visible")).to_have_count(INHABITANTS[title])
        plain.goto("/index.php/Quests")
        expect(plain.locator(".jr-row")).to_have_count(201)
        belt = plain.locator('.jr-reward a[title="Braided Belt"]').first
        expect(belt).to_be_visible()
        expect(belt).to_have_attribute("href", re.compile("/Braided_Belt$"))
        visit = plain.locator('.jr-panel[data-area="The Bonepits"] .jr-visit[data-quest="quest:clearbonepits"]')
        expect(visit.locator("a")).to_have_text("Clearing the Bonepits")
        expect(visit).to_contain_text("Ritual Stone")
        plain.goto("/index.php/Mysterious_Portal")
        expect(plain.locator('aside a[href*="Quests#Mysterious_Portal"]')).to_have_count(3)
        browser.close()
        print("PASS static navigation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8088)
    main(parser.parse_args().port)
