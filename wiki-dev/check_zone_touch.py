"""Exercise zone articles in touch-enabled WebKit on the local wiki."""

from check_hubs import INHABITANTS, ZONES
from playwright.sync_api import expect, sync_playwright
from reader_origin import reader_origin


def main() -> None:
    with sync_playwright() as pw:
        browser = pw.webkit.launch()
        page = browser.new_page(base_url=reader_origin(), **pw.devices["iPhone 13"])
        page.set_default_timeout(12000)
        for title in ZONES:
            page.goto("/index.php/" + title)
            if page.evaluate("window.innerWidth") != pw.devices["iPhone 13"]["viewport"]["width"]:
                raise AssertionError(f"Desktop viewport on {title}")
            root = page.locator(".zone-photos")
            expect(root.locator(".new,.error,.mw-broken-media")).to_have_count(0)
            for group in root.locator(".zg-group").all():
                content = group.locator(".zg-residents")
                expect(content).to_be_hidden()
                group.locator(".mw-collapsible-toggle").tap()
                expect(content).to_be_visible()
            expect(root.locator(".zg-resident:visible")).to_have_count(INHABITANTS[title])
            for group in root.locator(".zg-residents").all():
                if group.locator(".zg-resident").count() > 1:
                    tracks = group.evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ')")
                    if len(tracks) != 2:
                        raise AssertionError(f"Expected two resident columns on {title}, got {tracks}")
            for image in root.locator("img").all():
                image.scroll_into_view_if_needed()
                expect(image).to_have_js_property("complete", True)
                if not image.evaluate("el=>el.naturalWidth"):
                    raise AssertionError(image.get_attribute("src"))
            if root.evaluate("el=>el.scrollWidth>el.clientWidth+1"):
                raise AssertionError(f"Overflow on {title}")
            for pin in root.locator(".lm-photo.lm-pin a").all():
                target = pin.get_attribute("href")
                assert target
                pin.tap()
                expect(root.locator(target)).to_be_in_viewport()
                expect(pin).to_have_attribute("aria-current", "location")
                expect(root.locator(".lm-key a[aria-current]")).to_have_attribute("href", target)
            if title == "Vitheo's_Rest":
                page.goto("/index.php/Vitheo%27s_Rest#The_Abomination")
                selected = root.locator(".lm-pin a[aria-current]")
                expect(selected).to_have_attribute("href", "#The_Abomination")
                root.locator(".zg-return a").nth(2).tap()
                expect(selected).to_be_in_viewport()
                page.go_back()
                expect(root.locator("#The_Abomination")).to_be_in_viewport()
                page.go_forward()
                expect(selected).to_be_in_viewport()
                page.evaluate("location.hash='Gallery'")
                expect(selected).to_have_count(0)
            for link in root.locator(".zg-return a").all():
                link.tap()
                expect(root.locator(".lm-map")).to_be_in_viewport()
            print("PASS touch", title, flush=True)
        browser.close()


if __name__ == "__main__":
    main()
