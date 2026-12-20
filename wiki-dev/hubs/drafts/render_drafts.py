"""Render editorial comparisons against wiki-dev without saving any wiki revisions."""

import json
import sys
from pathlib import Path
from urllib.parse import quote

import httpx
from playwright.sync_api import sync_playwright

ORIGIN = "http://localhost:8088"
CSS = """
#mw-content-text .draft {max-width: 52em; line-height:1.55; overflow-wrap:anywhere}
.draft .context {display:flex;flex-wrap:wrap;gap:.4em 1.6em;align-items:center;
padding:.5em 0 .85em;border-bottom:1px solid #85703d;color:#d7d1bf}
.draft .context p {margin:0}
.draft table.wikitable {background:transparent;border:0;color:inherit}
.draft table.wikitable tr > * {background:transparent;border:0;border-bottom:1px solid #554f40;
text-align:left;padding:.45em}
.draft table.wikitable tr > :last-child {text-align:right}
.draft .extract {border-left:2px solid #997733; padding-left:1em;
font:italic 1.08em/1.5 Georgia,serif;color:#f3e5c4;margin:1.1em 0}
.draft .word {color:#59ff65}
.draft h2 {margin-top:1.1em}
.draft ul {list-style:none;margin:0}
.draft li {padding:.25em 0}
.draft table {width:100%}
"""


def render(page, client, title, parts, path):
    context, extract, lead = parts["context"], parts["extract"], parts["lead"]
    directory = parts["directory"]
    nav = "[[" + directory + "|← All " + directory.split(":")[-1].lower() + "]]"
    text = f'<div class="draft"><div class="context"><b>{nav}</b><span>{context}</span></div>\n\n{lead}\n\n'
    if extract:
        text += f'<div class="extract">{extract}</div>\n'
    for heading, body in parts["sections"].items():
        text += f"== {heading} ==\n{body}\n"
    text += "</div>"
    result = client.post(
        "/api.php",
        data={
            "action": "parse",
            "format": "json",
            "formatversion": 2,
            "title": title,
            "text": text,
            "contentmodel": "wikitext",
            "prop": "text",
            "disableeditsection": 1,
        },
    ).json()
    page.goto("/index.php/" + quote(title.replace(" ", "_")))
    page.add_style_tag(content=CSS)
    page.locator("#mw-content-text").evaluate(
        """(root,html)=>{
        root.innerHTML=html;
    }""",
        result["parse"]["text"],
    )
    root = page.locator(".draft")
    bad = root.locator(".new,.error,.erenshor-link--unresolved,.erenshor-missing-data").all_text_contents()
    if bad:
        raise ValueError((title, bad))
    root.evaluate("""async n=>{
        await document.fonts.ready;
        await Promise.all([...n.querySelectorAll('img')].map(i=>{i.loading='eager';return i.decode()}))
    }""")
    assert root.evaluate("n=>n.scrollWidth<=n.clientWidth+1"), title
    page.evaluate("window.scrollTo(0,0)")
    top = page.locator("#firstHeading").bounding_box()
    box = root.bounding_box()
    page.screenshot(
        path=path,
        clip={
            "x": box["x"] - 10,
            "y": top["y"] - 6,
            "width": box["width"] + 20,
            "height": box["y"] + box["height"] - top["y"] + 24,
        },
    )
    print(path.name, title, flush=True)


if __name__ == "__main__":
    drafts = json.loads(Path(__file__).with_name("reader-drafts.json").read_text())
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True)
    with sync_playwright() as pw, httpx.Client(base_url=ORIGIN, trust_env=False, timeout=60) as client:
        for engine, width in [(pw.chromium, 1440), (pw.webkit, 390)]:
            browser = engine.launch()
            page = browser.new_page(base_url=ORIGIN, viewport={"width": width, "height": 1450})
            for i, (title, parts) in enumerate(drafts.items()):
                render(page, client, title, parts, out / f"{i}-{width}.png")
            browser.close()
