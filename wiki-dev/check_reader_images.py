"""Check deferred images on a complete scroll through wiki-dev reader lists."""

from playwright.sync_api import expect, sync_playwright


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for title, selector in (
            ("Quests#List_of_Quests", ".jr-row .erenshor-icon-art[data-image]"),
            ("NPCs/Directory", ".people-card[data-image]"),
            ("Enemies/Directory", ".people-card[data-image]"),
        ):
            page = browser.new_page(viewport={"width": 1440, "height": 920})
            page.goto("http://localhost:8088/index.php/" + title, timeout=60000)
            expect(page.locator(".rd-tools")).to_be_visible()
            slots = page.locator(selector)
            count = slots.count()
            assert count
            slots.first.scroll_into_view_if_needed()
            # Scroll in viewport-sized steps to exercise batching and shared files.
            while True:
                page.wait_for_function(
                    """selector => [...document.querySelectorAll(selector)].every(slot => {
                    const rect=slot.getBoundingClientRect();
                    return rect.bottom < 0 || rect.top >= innerHeight || slot.querySelector('img')?.naturalWidth;
                })""",
                    arg=selector,
                    timeout=15000,
                )
                if slots.last.bounding_box()["y"] < 900:
                    break
                assert page.evaluate("""() => {
                    const y = scrollY;
                    window.scrollBy(0,700);
                    return scrollY > y;
                }"""), "Last entry unreachable"
            expect(slots.locator("img")).to_have_count(count)
            print("PASS", title, count, flush=True)
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
