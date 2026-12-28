"""Compare a disposable Journal stage with wiki-dev and flag legacy content for review."""

import argparse
import json
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def inventory(page):
    return page.locator("#mw-content-text").evaluate("""root=>{
        const text = n=>n.textContent.trim().split(/\\s+/).join(' ');
        const rows = [...root.querySelectorAll('.jr-row')].map(n=>[
            n.dataset.quest, ...[...n.querySelectorAll('.jr-name,.jr-action,.jr-reward')].map(text)
        ]);
        return {rows,areas:[...root.querySelectorAll('.jr-areas .er-find')].map(text),
            names:[...root.querySelectorAll('.jr-name a')].map(text),
            titles:[...root.querySelectorAll('.jr-name [data-erenshor-page]')].map(n=>n.dataset.erenshorPage),
            ids:[...root.querySelectorAll('[id]')].map(n=>n.id)};
    }""")


def check_media(page):
    """Check actual thumbnails, including native lazy images below the fold."""
    expect(page.locator("#mw-content-text .mw-broken-media")).to_have_count(0)
    report = page.locator("#mw-content-text").evaluate("""async root => {
        const images = [...root.querySelectorAll('img')];
        const failed = [];
        for (let i=0; i<images.length; i+=16) {
            await Promise.all(images.slice(i,i+16).map(async img => {
                img.loading = 'eager';
                try { await img.decode(); } catch { failed.push(img.src); }
            }));
        }
        return {images:images.length, urls:new Set(images.map(i=>i.currentSrc)).size, failed};
    }""")
    if not report["images"] or report["failed"]:
        raise ValueError(f"Check Journal images: {report}")
    return report


def legacy(text, current):
    headings = []
    for match in re.finditer(r"^(=+)\s*(.+?)\s*\1$", text, re.M):
        label = match[2].replace("[[", "").replace("]]", "").strip().replace(" ", "_")
        suffix = 2
        anchor = label
        while anchor in headings:
            anchor = f"{label}_{suffix}"
            suffix += 1
        headings.append(anchor)
    names = set(current["names"] + current["titles"])
    links = re.findall(r"{{QuestLink\|([^}|]+)", text.replace("{{!}}", "|"), re.I)
    return {
        "check_section_targets": [h for h in headings if h not in current["ids"]],
        "check_quest_labels": sorted({name.strip().removeprefix("link=") for name in links} - names),
        "check_categories": re.findall(r"\[\[Category:([^]\|]+)", text),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", type=int)
    parser.add_argument("original", type=Path, help="Public Quests wikitext at the reviewed revision")
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    if args.port == 8088:
        parser.error("Use a separate staging wiki")
    results = []
    media = {}
    with sync_playwright() as pw:
        for engine, width, js in [(pw.chromium, 1440, True), (pw.webkit, 390, True), (pw.chromium, 320, False)]:
            browser = engine.launch()
            pages = []
            for port in (8088, args.port):
                page = browser.new_page(
                    viewport={"width": width, "height": 850}, java_script_enabled=js, has_touch=width < 500
                )
                pages.append(page)
                page.goto(f"http://localhost:{port}/index.php/Quests", wait_until="domcontentloaded", timeout=90000)
                expect(page.locator("#mw-content-text .error,.scribunto-error")).to_have_count(0)
                if js:
                    expect(page.locator(".jr-tools")).to_be_visible()
            reference, stage = pages
            current = inventory(stage)
            other = inventory(reference)
            if not current["rows"] or current["rows"] != other["rows"] or current["areas"] != other["areas"]:
                raise ValueError(f"Different Journal data at {width}px")
            if len({r[0] for r in current["rows"]}) != len(current["rows"]):
                raise ValueError("Duplicate quest key")
            if stage.evaluate("document.documentElement.scrollWidth > innerWidth"):
                raise ValueError(f"Horizontal overflow at {width}px")
            deferred = stage.locator(".jr .erenshor-icon-art[data-image]")
            expect(deferred).to_have_count(reference.locator(".jr .erenshor-icon-art[data-image]").count())
            media[width] = check_media(stage)
            if js:
                stage.locator('.rd-nav a[href$="#List_of_Quests"]').first.click()
                expect(stage.locator(".jr-row:visible")).to_have_count(len(current["rows"]))
                # Visit every deferred icon through normal viewport intersections.
                pending = stage.locator(".jr .erenshor-icon--pending")
                media[width]["deferred"] = deferred.count()
                deferred.evaluate_all("""async nodes => {
                    let bottom = 0;
                    for (const node of nodes) {
                        const y = node.getBoundingClientRect().top + scrollY;
                        if (y < bottom) continue;
                        node.scrollIntoView({block:'start'});
                        bottom = scrollY + innerHeight;
                        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
                    }
                }""")
                expect(pending).to_have_count(0, timeout=30000)
                expect(deferred.locator("img")).to_have_count(deferred.count())
                media[width]["all_quests"] = check_media(stage)
                stage.locator('.rd-nav a[href$="#By_zone"]').first.click()
            if js:
                area = stage.locator(".jr-areas .er-find a").filter(has_text="Stowaway").first
                expect(area).to_be_in_viewport()
                if width < 500:
                    area.tap()
                else:
                    area.press("Enter")
                expect(stage.locator(".jr-panel:visible")).to_have_count(1)
                stage.locator(".jr-tools input[type=search]").fill("bear meat")
                stage.locator(".jr-broaden").click()
                expect(stage.locator(".jr-row:visible").first).to_contain_text("Bear Meat for Fredrick")
                search = stage.locator(".jr-tools input[type=search]")
                search.fill("Mathers")
                search.press("Escape")
                stage.locator(".jr-name:visible").get_by_role("link", name="The Mathers' Demise", exact=True).click()
                back = stage.locator(".detail-parent a")
                expect(back).to_have_text("← All quests")
                expect(stage.locator(".mw-broken-media,.error")).to_have_count(0)
                check_media(stage)
                back.click()
                search.fill("braided belt")
                search.press("Escape")
                # The enhanced text link contains its icon after intersection.
                belt = (
                    stage.locator(".jr-row:visible .jr-reward")
                    .get_by_role("link", name="Braided Belt", exact=True)
                    .first
                )
                belt.focus()
                expect(belt).to_be_focused()
                expect(stage.locator("#erenshor-tooltip[data-state=ready]")).to_be_visible(timeout=12000)
            else:
                expect(stage.locator(".jr-reward a[title='Braided Belt']").first).to_be_visible()
                expect(stage.locator("#List_of_Quests")).to_have_count(1)
            results.append([width, len(current["rows"]), len(current["areas"])])
            browser.close()
    report = {"media": media, "width_rows_areas": results, **legacy(args.original.read_text(), current)}
    with args.report.open("x") as out:
        json.dump(report, out, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
