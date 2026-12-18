"""Exercise the local full-export wiki preview in Chromium."""

from __future__ import annotations

import argparse

from playwright.sync_api import Page, expect, sync_playwright


def layout(page: Page, title: str) -> None:
    page.goto(f"/index.php/{title}")
    root = page.locator("#mw-content-text .mw-parser-output").first
    expect(root.locator("aside, .rd, .eh-hub, .ew, .ix-armory, .ec, .ec-guide").first).to_be_visible()
    expect(root.locator(".error,.erenshor-missing-data")).to_have_count(0)
    if title in {"Zones", "Classes", "Quests"}:
        duplicates = root.locator(".eh-hub [id]").evaluate_all(
            "nodes => nodes.map(n => n.id).filter((id,i,ids) => ids.indexOf(id)!==i)"
        )
        if duplicates:
            raise AssertionError(f"Duplicate bookmarks on {title}: {duplicates}")
    for width in (320, 390, 731, 993, 1109, 1191, 1440):
        page.set_viewport_size({"width": width, "height": 920})
        overflow = root.evaluate("el => el.scrollWidth-el.clientWidth")
        if overflow > 1:
            raise AssertionError(f"{title} overflows by {overflow}px at {width}px")
    print("PASS layout", title)


def outcomes(page: Page, row: str, rewards: str) -> None:
    for quest, prize in (
        ("Journeyman: Shards to Stones", "Planar Stone"),
        ("Lighting the Nighthollow Candle", "Nighthollow Candle"),
    ):
        result = page.locator(row).filter(has_text=quest).locator(rewards)
        expect(result.get_by_text(prize, exact=True)).to_have_count(1)
        expect(result).not_to_contain_text("or ")
    expect(page.get_by_text("Older quest names", exact=True)).to_have_count(0)


def journal(page: Page) -> None:
    page.goto("/index.php/Quests/Journal")
    expect(page.locator(".jr-tools")).to_be_visible()
    outcomes(page, ".jr-row", ".jr-reward")
    panels = page.locator(".jr-panel:visible")
    expect(panels).to_have_count(0)
    page.locator(".jr-area a").first.click()
    expect(panels).to_have_count(1)
    expect(panels.locator(".jr-face img").first).to_be_visible()
    field = page.locator(".jr-tools input[type=search]")
    field.fill("bear meat")
    expect(page.locator(".jr-row:visible").first).to_contain_text("Bear Meat for Fredrick")
    field.fill("unlit nighthollow")
    expect(page.locator(".jr-row:visible").filter(has_text="Lighting the Nighthollow Candle")).to_have_count(1)
    field.fill("belt alice")
    expect(page.locator(".jr-row:visible").first).to_contain_text("Alice Hewer")
    field.fill("no such quest xyz")
    expect(page.locator(".jr-tools output")).to_have_text("No matches")
    page.locator(".jr-tools button").click()
    expect(panels).to_have_count(1)
    page.locator(".jr-tools select").select_option(value="Port_Azure")
    expect(panels.locator("h2")).to_contain_text("Port Azure")
    page.locator(".jr .rd-nav a").first.click()
    expect(panels).to_have_count(0)
    print("PASS journal")


def journeys(page: Page, width: int) -> None:
    page.set_viewport_size({"width": width, "height": 900})
    page.goto("/index.php/Erenshor_Wiki")
    page.locator(".ew-zones h2 a").click()
    expect(page.locator(".eh-controls")).to_be_visible()
    expect(page.locator(".eh-bounds").first).to_be_hidden()
    page.get_by_label("Level details", exact=True).check()
    expect(page.locator(".eh-bounds").first).to_be_visible()
    page.locator('.eh-controls input[type="number"]').fill("1")
    page.locator('.eh-controls input[type="search"]').fill("Port Azure")
    expect(page.locator(".eh-zone:visible .eh-title strong").filter(has_text="Port Azure")).to_be_visible()
    page.locator(".eh-controls button").click()
    expect(page.locator(".eh-group:visible")).to_have_count(4)
    expect(page.locator(".eh-zone")).not_to_have_count(0)
    page.locator(".eh-nav a").filter(has_text="Dungeons").click()
    expect(page.locator("#Dungeons")).to_be_in_viewport()
    page.goto("/index.php/Classes")
    controls = page.locator(".eh-controls")
    for title in ("Bard", "Reaver"):
        controls.get_by_role("button", name=title).click()
    expect(page.locator(".eh-class:visible")).to_have_count(2)
    controls.get_by_role("button", name="Show all").click()
    expect(page.locator(".eh-class:visible")).to_have_count(7)
    page.locator('[data-class="Bard"] .eh-focus a').first.click()
    expect(page.locator("#Abilities_and_Spells")).to_be_visible()
    page.goto("/index.php/Erenshor_Wiki:Community_Portal")
    page.get_by_text("Check a change after a patch", exact=True).click()
    expect(page.locator("#Patch_checks")).to_be_in_viewport()
    page.goto("/index.php/Quests")
    outcomes(page, ".eh-quest", ".eh-rewards")
    expect(page.locator(".eh-quest").filter(has_text="Activate with")).to_have_count(6)
    expect(page.locator(".eh-quest .eh-title strong a.new")).to_have_count(0)
    controls.locator("select").select_option(label="Port Azure")
    expect(page.locator(".eh-group:visible")).to_have_count(1)
    controls.locator("button").click()
    page.get_by_label("Repeatable", exact=True).check()
    expect(page.locator(".eh-quest:visible")).not_to_have_count(0)
    expect(page.locator('.eh-quest[data-repeat="no"]:visible')).to_have_count(0)
    controls.locator("button").click()
    controls.locator('input[type="search"]').fill("braided belt")
    expect(page.locator(".eh-quest:visible")).to_contain_text(["Alice Hewer"])
    page.locator(".eh-quest:visible .eh-title strong a").first.click()
    expect(page.locator("aside.portable-infobox").first).to_contain_text("All quests")
    page.goto("/index.php/Category:Items")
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
    print("PASS journeys", width)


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
            "Zones/Reference",
            "Zones/Atlas",
            "Classes/Directory",
            "Quests/Journal",
            "Zones",
            "Classes",
            "Quests",
            "Erenshor_Wiki:Community_Portal",
            "Erenshor_Wiki:Game_Data",
            "Erenshor_Wiki:Game_Data/Maintenance",
            "Azynthian_Lute",
            "Armorer_Nell",
            "Port_Azure",
            "Dazzle",
            "Arcane_Recovery",
            "Alice_Hewer's_Necklace",
        ):
            layout(page, title)
        for width in (1440, 390):
            journeys(page, width)
            journal(page)
        if errors:
            raise AssertionError(errors)
        plain = browser.new_page(base_url=origin, java_script_enabled=False)
        for title, selector in (
            ("Zones", ".eh-zone"),
            ("Classes", ".eh-class"),
            ("Quests", ".eh-quest"),
            ("Quests/Journal", ".jr-row"),
            ("Category:Items", ".ix-tile"),
        ):
            plain.goto("/index.php/" + title)
            expect(plain.locator(selector).first).to_be_visible()
        browser.close()
        print("PASS static navigation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8088)
    main(parser.parse_args().port)
