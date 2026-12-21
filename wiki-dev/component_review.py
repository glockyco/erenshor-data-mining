"""Build an offline visual reference from rendered, saved wiki-dev pages only."""

import argparse
from html import escape
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright
from reader_origin import reader_origin

# A comparison should exercise the skin and gadgets, including mobile folding.
EXAMPLES = [
    ("Acceptor", ".cp-card", "Character portrait and locator"),
    ("The Mathers' Demise, Part 3", ".cp-card", "Quest with four hand-ins"),
    ("Chapters of Descent, Passage 5", ".cp-card", "Unsellable book"),
    ("Chapters of Descent, Passage 5", ".item-tooltip", "Game text"),
    ("Chapters of Descent, Passage 5", ".cp-sources", "Shared and conditional access"),
    ("The Mathers Note", ".cp-sources", "Single source"),
    ("The Abomination", ".cp-braziers", "Recipes and quantities"),
    ("Blacksalt Strand", ".zg-chart", "Landmark map and entrances"),
    ("Quests", ".jr-row:visible", "Journal entry"),
    ("Joan Jetty", ".cp-shop", "Vendor stock"),
]


def capture(page, title, selector, path):
    url = reader_origin() + "/index.php/" + quote(title.replace(" ", "_"))
    page.goto(url)
    root = page.locator("#mw-content-text")
    if root.locator(".error,.mw-broken-media,.erenshor-link--unresolved,.erenshor-missing-data").count():
        raise ValueError(f"Check markup on {title}")
    if title == "Quests":
        field = root.locator(".jr-tools input[type=search]")
        field.fill("mathers")
        root.locator(".jr-suggestions").wait_for(state="visible")
        field.press("Escape")
        root.locator(".jr-suggestions").wait_for(state="hidden")
    sample = root.locator(selector).first
    sample.wait_for(state="visible", timeout=10000)
    # Fit the whole example under the skin's fixed masthead, even for long inventories.
    height = int(sample.bounding_box()["height"]) + 300
    if height > page.viewport_size["height"]:
        page.set_viewport_size({"width": page.viewport_size["width"], "height": height})
    sample.evaluate("el=>el.scrollIntoView({block:'center'})")
    sample.evaluate("""async el=>{
        await document.fonts.ready;
        await Promise.all([...el.querySelectorAll('img')].filter(i=>i.offsetWidth).map(i=>{
            i.loading='eager';
            return i.decode();
        }));
    }""")
    if sample.evaluate("el=>el.scrollWidth>el.clientWidth+1"):
        raise ValueError(f"Horizontal overflow on {title} {selector}")
    sample.screenshot(path=path, animations="disabled")
    return url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    folder = parser.parse_args().output
    folder.mkdir(parents=True, exist_ok=False)
    cards = []
    with sync_playwright() as pw:
        for engine, width in [(pw.chromium, 1440), (pw.webkit, 390), (pw.chromium, 320)]:
            browser = engine.launch()
            page = browser.new_page(viewport={"width": width, "height": 920})
            for i, (title, selector, label) in enumerate(EXAMPLES):
                name = f"{i}-{width}.png"
                url = capture(page, title, selector, folder / name)
                if width == 1440:
                    cards.append([f'<h2>{escape(label)}</h2><a href="{url}">{escape(title)}</a>'])
                cards[i].append(
                    f'<figure><figcaption>{engine.name} at {width}px</figcaption><a href="{name}">'
                    f'<img loading="lazy" src="{name}" alt="{escape(label)}"></a></figure>'
                )
                print(width, title, selector, flush=True)
            browser.close()
    html = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Saved wiki-dev components</title>
<style>body{color:#eee;background:#191919;font:1rem system-ui;margin:2vw}a{color:#ffda69}
figure{margin:1rem 0}img{max-width:100%;height:auto}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:1rem}
h2{border-top:1px solid #816933;padding-top:1rem}</style>
<h1>Saved wiki-dev components</h1><p>Open any image at its original size. Article links open the local wiki.</p>"""
    for head, *shots in cards:
        html += head + "<section>" + "".join(shots) + "</section>"
    (folder / "index.html").write_text(html + "</html>")


if __name__ == "__main__":
    main()
