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
            plain = browser.new_page(java_script_enabled=False, base_url="http://localhost:8088")
            plain.goto(f"/index.php/{title}")
            expect(plain.locator(".people-card strong a")).to_have_count(count)
            plain.close()
            if title == "Enemies":
                direct = browser.new_page(base_url="http://localhost:8088")
                direct.goto("/index.php/Enemies#Global_Drops")
                expect(direct.get_by_label("Enemy level")).to_be_attached()
                expect(direct.locator("#Global_Drops")).to_be_in_viewport()
                direct.close()
            print("PASS", title, count)
        browser.close()


if __name__ == "__main__":
    main()
