"""Measure wiki-dev with a fresh Chromium context per visit and a shared server cache."""

import json

from playwright.sync_api import expect, sync_playwright


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width in [390, 1440]:
            for title in ["Quests", "Zones", "NPCs/Directory", "Enemies/Directory"]:
                page = browser.new_page(viewport={"width": width, "height": 920})
                page.add_init_script("performance.setResourceTimingBufferSize(3000)")
                requests = []
                page.on(
                    "request", lambda req, log=requests: log.append(req.url) if req.resource_type == "image" else None
                )
                page.goto("http://localhost:8088/index.php/" + title, timeout=90000)
                if title.endswith("/Directory"):
                    page.wait_for_function(
                        """() => {
                      const cards = [...document.querySelectorAll('.people-card[data-image]')]
                        .filter(c=>c.getBoundingClientRect().top<innerHeight);
                      return cards.length && cards.every(c=>c.querySelector('img')?.naturalWidth);
                    }""",
                        timeout=20000,
                    )
                if title == "Quests":
                    expect(page.locator(".jr-tools")).to_be_visible()
                    expect(page.locator(".jr-panel:visible")).to_have_count(0)
                    page.wait_for_function("""() => [...document.querySelectorAll('.jr-area img')].every(img => {
                        const rect = img.getBoundingClientRect();
                        return rect.top >= innerHeight || rect.bottom < 0 || img.naturalWidth;
                    })""")
                stats = page.evaluate("""()=>{
                  const nav=performance.getEntriesByType('navigation')[0];
                  return {decoded:nav.decodedBodySize, load_ms:Math.round(nav.loadEventEnd),
                  image_elements:document.images.length,
                  completed_images:performance.getEntriesByType('resource').filter(r=>r.initiatorType==='img').length};
                }""")
                stats["image_requests"] = len(requests)
                if title == "Quests":
                    field = page.locator(".jr-tools input[type=search]")
                    expect(field).to_be_visible()
                    stats["filter_ms"] = {}
                    for term in ["Braided Belt", "Vitheo", "Alice Hewer"]:
                        field.evaluate("e=>performance.mark('start-filter')")
                        field.fill(term)
                        page.wait_for_function(
                            """term=>Array.from(document.querySelectorAll('.jr-row'))
                              .some(e=>e.getClientRects().length && e.textContent.includes(term))""",
                            arg=term,
                            timeout=5000,
                        )
                        stats["filter_ms"][term] = page.evaluate(
                            "Math.round(performance.measure('filter','start-filter').duration)"
                        )
                print(title, width, json.dumps(stats), flush=True)
                page.close()
        browser.close()


if __name__ == "__main__":
    main()
