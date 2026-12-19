"""Exercise zone articles in touch-enabled WebKit on the local wiki."""

from check_hubs import ZONES
from playwright.sync_api import expect, sync_playwright


def main() -> None:
    with sync_playwright() as pw:
        browser = pw.webkit.launch()
        page = browser.new_page(base_url="http://localhost:8088", **pw.devices["iPhone 13"])
        page.set_default_timeout(12000)
        for title in ZONES:
            page.goto("/index.php/" + title)
            if page.evaluate("window.innerWidth") != pw.devices["iPhone 13"]["viewport"]["width"]:
                raise AssertionError(f"Desktop viewport on {title}")
            root = page.locator(".zone-photos")
            expect(root.locator(".new,.error,.mw-broken-media")).to_have_count(0)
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
            for link in root.locator(".zg-return a").all():
                link.tap()
                expect(root.locator(".lm-map")).to_be_in_viewport()
            print("PASS touch", title, flush=True)
        browser.close()


if __name__ == "__main__":
    main()
