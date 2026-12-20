"""Preview native wiki-dev components in a browser. No wiki edits."""

import json
import sys
from pathlib import Path
from urllib.parse import quote

import httpx
from playwright.sync_api import Error, expect, sync_playwright

HERE = Path(__file__).parent
ORIGIN = "http://localhost:8088"
CSS = (HERE.parent / "profiles/Profile.css").read_text() + (HERE / "article.css").read_text()
JS = (HERE / "article.js").read_text()
ARTICLES = json.loads((HERE / "articles.json").read_text())


def parse(client, title, text):
    if not text:
        return None
    data = client.post(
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
    return data["parse"]["text"]


def capture(page, path):
    page.evaluate(
        """async () => {
            await document.fonts.ready;
            const images = [...document.querySelectorAll('#mw-content-text img')];
            await Promise.all(images.map(i => { i.loading='eager'; return i.decode(); }));
            window.scrollTo(0,0);
        }"""
    )
    page.screenshot(path=path, full_page=True, animations="disabled")


def character_details(client, page, title):
    """Use the same render and zones that wiki-dev uses on each character page."""
    details = {}
    anchors = page.locator(
        "aside [data-source=source] .erenshor-link--character, "
        "aside [data-source=vendorsource] .erenshor-link--character"
    )
    if page.locator("aside .item-more").count():
        return details
    for name in anchors.evaluate_all("nodes => nodes.map(n => n.dataset.erenshorPage)"):
        raw = client.get("/index.php/" + quote(name.replace(" ", "_")), params={"action": "raw"})
        raw.raise_for_status()
        fields = dict(line[1:].split("=", 1) for line in raw.text.splitlines() if line.startswith("|") and "=" in line)
        zones = fields["zones"].replace("<br>", " · ")
        render = fields.get("render")
        photo = f"[[File:{render}|80x84px|link=|alt=]]" if render else ""
        details[name] = parse(client, title, f'<div class="portrait">{photo}</div><div class="region">{zones}</div>')
    return details


def review(client, page, title, parts, path):
    page.goto("/index.php/" + quote(title.replace(" ", "_")))
    page.set_default_timeout(15000)
    root = page.locator("#mw-content-text")
    expect(root.locator("aside.portable-infobox")).to_have_count(1)
    if root.locator(".item-tooltip-quality-set").count():
        expect(root.locator("[role=tablist]").first).to_be_visible()
    controls = (
        ".erenshor-quest-step,.erenshor-quest-step-map,.erenshor-quest-foldout,.item-tooltip,.erenshor-quest-chain-part"
    )
    counts = {selector: root.locator(selector).count() for selector in controls.split(",")}
    if parts["layout"] == "reference-first":
        capture(page, path.with_name("before-" + path.name))
    missing = root.locator(".new").all_text_contents()
    expanded = root.locator("aside .pi-data-value:has(.item-more)")
    original = expanded.evaluate_all("""values=>values.map(el=>({
        text:el.textContent.replace(/\\s+/g,'').replace(el.querySelector('button')?.textContent.replace(/\\s+/g,'')||'',''),
        links:[...el.querySelectorAll('a')].map(a=>a.href)
    }))""")
    page.add_style_tag(content=CSS)
    if "people" not in parts:
        parts["people"] = character_details(client, page, title)
    page.evaluate(JS, parts)
    for selector, count in counts.items():
        expect(root.locator(selector)).to_have_count(count)
    if root.locator(".new").all_text_contents() != missing:
        raise ValueError(("Changed red links", root.locator(".new").all_text_contents()))
    if missing:
        print("Existing red links", title, missing, flush=True)
    issues = root.locator(".error,.erenshor-link--unresolved,.erenshor-missing-data").all_text_contents()
    if issues:
        raise ValueError(("LINK", title, issues))
    capture(page, path)
    groups = root.locator(".catalogue")
    expect(groups).to_have_count(len(original))
    for group, source in zip(groups.all(), original, strict=True):
        group.locator("summary").click()
        expect(group.locator("details ul")).to_be_visible()
        links = group.locator("a").evaluate_all("nodes=>nodes.map(a=>a.href)")
        entries = "".join(group.locator("li").all_text_contents())
        if links != source["links"] or "".join(entries.split()) != source["text"]:
            raise ValueError("Source conditions or destinations changed")
    ref = root.locator(".reference")
    if ref.count() and ref.get_attribute("open") is None:
        ref.locator("summary").click()
    problem = root.evaluate(
        """n => {
            const selectors = '.article-study,.cp-card,.cp-row,.study-body,.game,.item-tooltip,'
                + '.erenshor-quest-step,.erenshor-quest-chain,.ledger,.conditions';
            return [n,...n.querySelectorAll(selectors)].filter(e => e.scrollWidth > e.clientWidth+2)
                .map(e => [e.className,e.scrollWidth,e.clientWidth]);
        }"""
    )
    if problem:
        raise ValueError(("WIDTH", title, problem[:4]))
    if title == "Sylvan Giant's Blood" and page.viewport_size["width"] == 1440:
        root.locator(".overview .erenshor-link--item a").last.hover()
        expect(page.locator("#erenshor-tooltip[data-state=ready]")).to_be_visible(timeout=12000)
        page.keyboard.press("Escape")
    tabs = root.locator(".game [role=tab]")
    if tabs.count():
        tabs.last.click()
        expect(tabs.last).to_have_attribute("aria-selected", "true")
        tabs.first.click()
    fold = root.locator(".erenshor-quest-foldout .mw-collapsible-toggle").first
    if fold.count():
        fold.click()
        expect(root.locator(".erenshor-quest-foldout .mw-collapsible-content").first).to_be_visible()
    print(path.name, title, flush=True)


def main():
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True, parents=True)
    failures = []
    with (
        sync_playwright() as pw,
        httpx.Client(base_url=ORIGIN, trust_env=False, timeout=60) as client,
    ):
        samples = {
            title: {
                **data,
                "lead": parse(client, title, data["lead"]),
                "note": parse(client, title, data.get("note")),
            }
            for title, data in ARTICLES.items()
        }
        for engine, width in [
            (pw.chromium, 1440),
            (pw.webkit, 390),
            (pw.chromium, 320),
        ]:
            browser = engine.launch()
            page = browser.new_page(base_url=ORIGIN, viewport={"width": width, "height": 920})
            for i, (title, parts) in enumerate(samples.items()):
                layouts = [("reference-first", "")]
                if parts.get("compare"):
                    layouts.append(("guide-first", "guide-"))
                for layout, prefix in layouts:
                    parts["layout"] = layout
                    try:
                        review(client, page, title, parts, out / f"{prefix}{i}-{width}.png")
                    except (AssertionError, Error, ValueError) as e:
                        failures.append((title, layout, width, str(e)[:250]))
                        print("FAIL", failures[-1], flush=True)
            browser.close()
    if failures:
        raise RuntimeError(failures)
    samples_index = [[title, data["kind"], data.get("compare")] for title, data in ARTICLES.items()]
    template = (HERE / "gallery.html").read_text()
    (out / "index.html").write_text(template.replace("__SAMPLES__", json.dumps(samples_index)))


if __name__ == "__main__":
    main()
