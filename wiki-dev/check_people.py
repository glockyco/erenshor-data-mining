"""Exercise directory filters, ordinary links, lazy portraits and small viewports in wiki-dev."""

from playwright.sync_api import expect, sync_playwright


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for title, count, role, term, match in (
            ("Enemies", 536, "Boss", "Eye of Plaxitheris", "Drops · Eye of Plaxitheris"),
            ("NPCs", 350, "Vendor", "Fishing Pole", "Sells · Fishing Pole"),
        ):
            for width in (320, 390, 1440):
                page = browser.new_page(viewport={"width": width, "height": 920}, base_url="http://localhost:8088")
                errors = []
                page.on("pageerror", lambda error, target=errors: target.append(str(error)))
                page.goto(f"/index.php/{title}/Directory")
                root = page.locator(".rd-people")
                field = root.locator(".rd-tools input")
                expect(field).to_be_visible()
                expect(root.locator(".new,.error")).to_have_count(0)
                cards = root.locator(".people-card:visible")
                expect(cards).to_have_count(count)
                assert root.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
                expect(cards.first.locator("img")).to_be_visible(timeout=15000)
                assert root.locator("img").count() < count // 2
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
                root.locator(".people-letters a").last.click()
                expect(root.locator(".people-group h2").last).to_be_in_viewport()
                assert not errors, errors
                page.close()
            plain = browser.new_page(java_script_enabled=False, base_url="http://localhost:8088")
            plain.goto(f"/index.php/{title}/Directory")
            expect(plain.locator(".people-card strong a")).to_have_count(count)
            plain.close()
            print("PASS", title, count)
        browser.close()


if __name__ == "__main__":
    main()
