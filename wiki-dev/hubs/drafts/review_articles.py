"""Preview native wiki-dev components in a browser. No wiki edits."""

import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path
from urllib.parse import quote

import httpx
from playwright.sync_api import Error, expect, sync_playwright

HERE = Path(__file__).parent
ORIGIN = "http://localhost:8088"
CSS = (HERE / "article.css").read_text()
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


def check_layout(page, path):
    """Check the rendered text, including links inside sentences and left-side clipping."""
    issues = page.locator("#mw-content-text").evaluate(
        """root => {
            const issues = [];
            const bounds = root.getBoundingClientRect();
            const study = root.querySelector('.article-study,.cp-quest');
            const item = root.querySelector('.item-article,.cp-reading');
            if (item && innerWidth<=760) {
                const picture = item.querySelector('.cp-photo').getBoundingClientRect();
                const facts = item.querySelector('.cp-photo + :is(.identity,.facts)').getBoundingClientRect();
                if (picture.right > facts.left+1 || Math.abs(picture.top-facts.top)>1)
                    issues.push(['mobile item card', picture.right, facts.left]);
            }
            if (study && study.querySelector('.erenshor-quest-step')) {
                const card = study.querySelector(':scope > .cp-card');
                if (!card || !card.querySelector('.cp-name') || !card.querySelector('.cp-photo img'))
                    issues.push(['quest card structure']);
                else if (innerWidth<=760 && Math.abs(card.getBoundingClientRect().width-bounds.width)>2)
                    issues.push(['quest card width',card.offsetWidth,bounds.width]);
            }
            const blocks = '.cp-card,.cp-row,.study-body,.item-tooltip,.recipes,.recipes li,.erenshor-quest-step,'
                + '.cp-quest aside,.pi-data-value,.ledger,.conditions,.source-line,.person,.ingredients,.cp-source';
            for (const el of root.querySelectorAll(blocks)) {
                const r = el.getBoundingClientRect();
                if (r.width && (r.left < bounds.left-1 || r.right > bounds.right+1 || el.scrollWidth>el.clientWidth+2))
                    issues.push([el.className || el.tagName, r.left, r.right, el.scrollWidth-el.clientWidth]);
            }
            // Compare glyph boxes on the same line. Checking the link container misses
            // an inline flex box whose first baseline belongs to the icon.
            for (const p of root.querySelectorAll('.article-study p,.cp-main p,.cp-quest p')) {
                if (!p.querySelector('.erenshor-link--item')) continue;
                const walker = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
                const range = document.createRange();
                const lines = [];
                while (walker.nextNode()) {
                    const node = walker.currentNode;
                    if (!node.textContent.trim() || node.parentElement.closest('small,sup,sub,style,script')) continue;
                    range.selectNodeContents(node);
                    for (const r of range.getClientRects()) {
                        if (!r.width || !r.height) continue;
                        const mid = (r.top+r.bottom)/2;
                        const line = lines.find(other=>Math.abs(mid-other.mid)<Math.min(r.height,other.height)*.85);
                        if (!line) lines.push({mid,height:r.height,text:node.textContent});
                        else if (Math.abs(mid-line.mid)>2)
                            issues.push(['baseline',line.text,node.textContent,mid-line.mid]);
                    }
                }
            }
            return issues;
        }"""
    )
    if issues:
        raise ValueError(("LAYOUT", path.name, issues[:5]))


def capture(page, path):
    page.evaluate(
        """async () => {
            await document.fonts.ready;
            const images = [...document.querySelectorAll('#mw-content-text img')];
            await Promise.all(images.map(i => { i.loading='eager'; return i.decode(); }));
            window.scrollTo(0,0);
        }"""
    )
    if not path.name.startswith("before-"):
        check_layout(page, path)
    page.screenshot(path=path, full_page=True, animations="disabled")


def character_details(client, page, title):
    """Use the same render and zones that wiki-dev uses on each character page."""
    details = {}
    anchors = page.locator(".erenshor-quest-sources .erenshor-link--character")
    names = sorted(set(anchors.evaluate_all("nodes => nodes.map(n => n.dataset.erenshorPage)")))
    long_list = page.locator("aside .item-more, .erenshor-quest-sources").count()
    for start in range(0, len(names), 40):
        response = client.post(
            "/api.php",
            data={
                "action": "query",
                "prop": "revisions",
                "rvprop": "content",
                "rvslots": "main",
                "format": "json",
                "formatversion": 2,
                "titles": "|".join(names[start : start + 40]),
            },
        )
        response.raise_for_status()
        titles = []
        markup = []
        for record in response.json()["query"]["pages"]:
            name = record["title"]
            text = record["revisions"][0]["slots"]["main"]["content"]
            fields = dict(line[1:].split("=", 1) for line in text.splitlines() if line.startswith("|") and "=" in line)
            if not fields.get("render"):
                raise ValueError(f"Check character artwork for {name}")
            photo = f"[[File:{fields['render']}|80x84px|link=|alt=]]"
            zones = "" if long_list else fields["zones"].replace("<br>", " · ")
            markup.append(f'<div class="portrait">{photo}</div><div class="region">{zones}</div>')
            titles.append(name)
        html = parse(client, title, "\n".join(markup))
        nodes = page.evaluate(
            """html=>{
            const t=document.createElement('template');
            t.innerHTML=html;
            return [...t.content.querySelectorAll('.portrait')].map(img=>
                '<div class="mw-parser-output">'+img.outerHTML+img.nextElementSibling.outerHTML+'</div>');
        }""",
            html,
        )
        details.update(zip(titles, nodes, strict=True))
    return details


def reviewed_original(client, title):
    expected = json.loads((HERE.parent / "mathers/review.json").read_text())[title]["local_sha256"]
    params = {
        "action": "query",
        "titles": title,
        "prop": "revisions",
        "rvprop": "ids|content",
        "rvslots": "main",
        "rvlimit": 10,
        "format": "json",
        "formatversion": 2,
    }
    while True:
        response = client.get("/api.php", params=params).raise_for_status().json()
        for rev in response["query"]["pages"][0]["revisions"]:
            text = rev["slots"]["main"]["content"]
            if hashlib.sha256(text.encode()).hexdigest() == expected:
                return rev["revid"]
        if "continue" not in response:
            raise ValueError(f"No reviewed predecessor for {title}")
        params.update(response["continue"])


def check_quest_card(root):
    card = root.locator(".cp-quest-card")
    expect(card.locator(".cp-fold")).to_have_count(1)
    expect(card.locator(".cp-name")).to_be_visible()
    if root.page.viewport_size["width"] <= 760:
        button = card.locator(".cp-fold")
        details = card.locator(".cp-quest-details")
        expect(details).to_be_hidden()
        button.press("Enter")
        expect(details).to_be_visible()
        button.press("Space")
        expect(details).to_be_hidden()
        button.blur()
    else:
        expect(card.locator(".cp-quest-details")).to_be_visible()


def quest_style(root):
    """Compare actual computed styles, including MediaWiki skin and TemplateStyles overrides."""
    return root.locator(".cp-quest-card").evaluate(
        """card => {
            const result = {};
            for (const selector of ['.cp-card','.cp-photo','.cp-name','.cp-row']) {
                const node = selector === '.cp-card' ? card : card.querySelector(selector);
                const style = getComputedStyle(node);
                result[selector] = [node.offsetWidth,style.fontSize,style.lineHeight,style.backgroundColor,
                    style.backgroundImage,style.borderTop,style.padding,style.gridTemplateColumns];
            }
            return result;
        }"""
    )


def review(client, page, title, parts, path):
    page.goto("/index.php/" + quote(title.replace(" ", "_")))
    page.set_default_timeout(15000)
    root = page.locator("#mw-content-text")
    if parts.get("saved"):
        expect(root.locator(".cp-quest-card")).to_have_count(1)
        check_quest_card(root)
        expect(root.locator(".new,.error,.mw-broken-media,.erenshor-missing-data")).to_have_count(0)
        expect(root.locator(".erenshor-quest-step")).to_have_count(5)
        capture(page, path)
        style = quest_style(root)
        previous = reviewed_original(client, title)
        page.goto("/index.php/" + quote(title.replace(" ", "_")) + "?oldid=" + str(previous))
        capture(page, path.with_name("before-" + path.name))
        return style
    if root.locator(".cp-reading").count():
        expect(root.locator(".cp-item-card .cp-name")).to_have_text(title)
        # A saved item is already the proposed design. Compare against its reviewed predecessor.
        if parts["layout"] == "reference-first":
            capture(page, path)
            previous = reviewed_original(client, title)
            page.goto("/index.php/" + quote(title.replace(" ", "_")) + "?oldid=" + str(previous))
            capture(page, path.with_name("before-" + path.name))
        elif parts.get("compare") == "sources":
            root.locator(".sources").evaluate("""row => {

                const tooltip = row.parentElement.querySelector('.item-tooltip');
                tooltip.before(row);
            }""")
            capture(page, path)
        else:
            raise ValueError(f"No alternate layout for saved pilot {title}")
        return None
    expect(root.locator("aside.portable-infobox")).to_have_count(1)
    if root.locator(".item-tooltip-quality-set").count():
        expect(root.locator("[role=tablist]").first).to_be_visible()
    controls = (
        ".erenshor-quest-step,.erenshor-quest-step-map,.erenshor-quest-foldout,.item-tooltip,.erenshor-quest-chain-part"
    )
    counts = {selector: root.locator(selector).count() for selector in controls.split(",")}
    if parts["layout"] == "reference-first":
        capture(page, path.with_name("before-" + path.name))

    expanded = root.locator("aside .pi-data-value:has(.item-more)")
    for row in expanded.all():
        expect(row.locator(".item-more .mw-collapsible-content")).to_have_count(1)
    original = expanded.evaluate_all("""values=>values.map(el=>{
        const lines = [];
        for (const section of [el,el.querySelector('.mw-collapsible-content')]) {
            if (!section) throw Error('Expected expanded source markup');
            let line = document.createElement('div');
            for (const child of section.childNodes) {
                if (child.nodeName==='BR') { lines.push(line); line=document.createElement('div'); }
                else if (!child.classList?.contains('item-more')) line.append(child.cloneNode(true));
            }
            lines.push(line);
        }
        for (const line of lines) line.querySelectorAll("style").forEach(style=>style.remove());
        return lines.filter(n=>n.textContent.trim()).map(n=>[
            n.textContent, [...n.querySelectorAll('a')].map(a=>a.href)
        ]);
    })""")
    quest = root.locator("aside.pi-type-Quest")
    destinations = set()
    if not quest.count():
        sources = root.locator(
            "aside [data-source=source],aside [data-source=vendorsource],aside [data-source=itemusesource]"
        )
        destinations = set(sources.locator("a[href]").evaluate_all("aa=>aa.map(a=>a.href)"))
    if quest.count():
        destinations = set(quest.locator("a[href]:not(.image)").evaluate_all("aa=>aa.map(a=>a.href)"))
        options = ""
        if parts.get("compare") == "recipes":
            options = "|recipes=[[#Recipes|Compare feeds]]"
        if parts.get("compare") == "pages" and parts["layout"] == "reference-first":
            options = "|collection=[[#Journal pages|All seven journal pages]]"
        parts["profile"] = parse(client, title, "{{Quest profile" + options + "}}")
    else:
        key = parts["itemProfile"].split("|", 1)[0]
        unit = "|unit=" + parts["unit"] if "unit" in parts else ""
        parts["profile"] = parse(
            client, title, "{{Item profile|" + parts["itemProfile"] + "}}\n{{Item sources|" + key + unit + "}}"
        )
    # Load the proposal after MediaWiki's inline TemplateStyles, in the same scope.
    root.evaluate(
        """(root,css) => {
        const style = document.createElement('style');
        style.textContent = css;
        root.append(style);
    }""",
        CSS,
    )
    if quest.count() and "people" not in parts:
        parts["people"] = character_details(client, page, title)
    page.evaluate(JS, parts)
    if not parts.get("itemProfile"):
        check_quest_card(root)
    links = root.locator(".sources a[href]" if parts.get("itemProfile") else "a[href]").evaluate_all(
        "aa=>aa.map(a=>a.href)"
    )
    if missing := destinations.difference(links):
        raise ValueError(("Missing article links", missing))
    for selector, count in counts.items():
        expect(root.locator(selector)).to_have_count(count)
    issues = root.locator(".new,.error,.erenshor-link--unresolved,.erenshor-missing-data").all_text_contents()
    if issues:
        raise ValueError(("LINK", title, issues))
    if title == "Water":
        expect(root.locator("#Sources .catalogue").first.locator("li")).to_have_count(12)
        expect(root.locator("#Sources .catalogue").last.locator("li")).to_have_count(58)
        expect(root.locator(".before-quests")).to_have_count(4)
        expect(root.locator(".cp-card a[href$='/Classes']")).to_have_text("All classes")
    if parts.get("collection"):
        expect(root.locator(".ingredients-title")).to_have_count(1)
        expect(root.locator(".erenshor-quest-sources .people")).to_have_count(3)
    if page.viewport_size["width"] <= 760:
        for label in ["Experience", "Repeatable", "Items", "Gold"]:
            for row in root.locator(".cp-row > strong").filter(has_text=re.compile(f"^{label}$")).all():
                expect(row).to_be_visible()
    capture(page, path)
    groups = root.locator(".catalogue")
    expect(groups).to_have_count(len(original))
    for group, source in zip(groups.all(), original, strict=True):
        expect(group.locator(".cp-source-extra")).to_be_hidden()
        group.locator("button.cp-fold").press("Enter")
        expect(group.locator(".cp-source-extra")).to_be_visible()
        actual = group.locator("li").evaluate_all("""rows=>rows.map(row=>{
            const name = row.querySelector('.person-info > .erenshor-link').textContent;
            const rate = row.querySelector('.rate strong');
            const quantity = row.querySelector('.rate small');
            const region = row.querySelector('.region').cloneNode(true);
            const room = region.querySelector('.room-options');
            const access = region.querySelector('.partial-access');
            const limits = region.querySelector('.before-quests');
            if (limits) {
                const zone = region.firstElementChild;
                const quests = [...limits.querySelectorAll('.erenshor-link--quest')];
                region.replaceChildren(zone,' (only before ');
                quests.forEach((q,i)=>{
                    if (i) region.append(' and only before ');
                    region.append(q);
                });
                region.append(')');
            } else if (room) {
                const zone = region.firstElementChild;
                const quest = room.querySelector('.erenshor-link--quest');
                const items = room.querySelectorAll('.erenshor-link--item');
                region.replaceChildren(zone,' (requires ',quest,' and the ',items[0],' in its room) or ',
                    zone.cloneNode(true),' (requires ',quest.cloneNode(true),' and the ',items[1],' in its room)');
            } else if (access) {
                const zone = region.firstElementChild;
                region.replaceChildren(zone,' or ',zone.cloneNode(true),' (requires ',
                    access.querySelector('.erenshor-link--item'),')');
            }
            const prefix = rate ? rate.textContent+' per kill, ' : '';
            const count = quantity ? quantity.textContent.replace(String.fromCodePoint(8211),' to ')+', ' : '';
            const links = [row.querySelector('.person-info > .erenshor-link a'),...region.querySelectorAll('a')];
            return [name+' ('+prefix+count+'in '+region.textContent+')',links.map(a=>a.href)];
        })""")
        expected = []
        for line in source:
            if line[0].startswith("Any enemy with common drops"):
                expect(group.locator(".global-rule")).to_have_text(
                    "Any enemy with common drops can also drop 1\u20138 bottles (0.917%\u20138.12% per kill)."
                )
            elif line not in expected:
                expected.append(line)
        if group.locator(".rate").count():
            expected.sort(key=lambda row: float(re.search(r"([0-9.]+)% per kill", row[0])[1]), reverse=True)
        if actual != expected:
            raise ValueError(
                (
                    "Source conditions or destinations changed",
                    next(((a, b) for a, b in zip(actual, expected, strict=True) if a != b), None),
                )
            )
    if parts.get("itemProfile") and root.locator(".item-tooltip-quality-set").count():
        expect(root.locator(".cp-item-card .cp-row").first.locator(".values")).to_have_text(parts["kind"])
        expect(root.locator(".cp-item-card .erenshor-link--class").first).to_be_visible()
    for anchor in root.locator(".cp-item-card .erenshor-link--class a").all():
        response = client.get(anchor.get_attribute("href"), follow_redirects=True)
        response.raise_for_status()
    for effect in root.locator(".game > .item-spell-details").all():
        gap = effect.evaluate(
            "e=>e.getBoundingClientRect().top-e.previousElementSibling.getBoundingClientRect().bottom"
        )
        if abs(gap) > 1:
            raise ValueError(("Effect detached", gap))
    for group in root.locator(".article-study .people, .sources .conditions").all():
        rates = group.locator("strong.rate, .rate strong").all_text_contents()
        chances = [float(rate.removesuffix("%")) for rate in rates]
        if chances != sorted(chances, reverse=True):
            raise ValueError(("Source order", title, rates))
        rows = group.locator("li")
        expect(group.locator("li img")).not_to_have_count(0)
        expect(group.locator(".portrait img, .item-source img")).to_have_count(rows.count())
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
        expect(fold.locator(".mw-collapsible-text")).to_have_css("color", "rgb(255, 213, 88)")
        fold.press("Enter")
        expect(root.locator(".erenshor-quest-foldout .mw-collapsible-content").first).to_be_visible()
    print(path.name, title, flush=True)
    if counts[".erenshor-quest-step"]:
        return quest_style(root)
    return None


def recipe_use(db, title, recipe):
    """Preview one reviewed recipe. Do not mix alternative rewards or guess a station."""
    if not recipe:
        return ""
    materials = db.execute(
        """SELECT i.wiki_page_name, sum(m.material_quantity)
           FROM crafting_recipes m LEFT JOIN items i ON i.stable_key=m.material_item_stable_key
           WHERE recipe_item_stable_key=? GROUP BY m.material_item_stable_key ORDER BY min(m.material_slot)""",
        (recipe,),
    ).fetchall()
    [(mold, result, amount)] = db.execute(
        """SELECT m.wiki_page_name, i.wiki_page_name, r.reward_quantity
           FROM crafting_rewards r JOIN items m ON m.stable_key=r.recipe_item_stable_key
           JOIN items i ON i.stable_key=r.reward_item_stable_key WHERE r.recipe_item_stable_key=?""",
        (recipe,),
    ).fetchall()
    if title not in dict(materials) or not mold or not result or not all(n and q for n, q in materials):
        raise ValueError(f"Check recipe {recipe}")

    def item(name):
        return "{{ItemLink|" + name + "}}"

    lines = [
        "",
        "",
        "== Uses ==",
        '<div class="recipes">',
        f"Use {item(mold)} to make {item(result)}" + ("." if amount == 1 else f" × {amount}."),
        "",
    ]
    lines.extend(f"* {item(name)} × {quantity}" for name, quantity in materials)
    return "\n".join([*lines, "</div>"])


def main():
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True, parents=True)
    failures = []
    with (
        sync_playwright() as pw,
        httpx.Client(base_url=ORIGIN, trust_env=False, timeout=60) as client,
    ):
        database = HERE.parents[2] / "variants/main/erenshor-main.sqlite"
        with sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True) as db:
            uses = {title: recipe_use(db, title, data.get("recipe")) for title, data in ARTICLES.items()}
        db.close()
        samples = {
            title: {
                **data,
                "lead": None if data.get("saved") else parse(client, title, data["lead"]),
                "note": parse(client, title, (data.get("note") or "") + uses[title]),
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
            reference = None
            for i, (title, parts) in enumerate(samples.items()):
                layouts = [("reference-first", "")]
                if parts.get("compare"):
                    layouts.append(("guide-first", "guide-"))
                for layout, prefix in layouts:
                    parts["layout"] = layout
                    try:
                        style = review(client, page, title, parts, out / f"{prefix}{i}-{width}.png")
                        if style:
                            if reference is None:
                                reference = style
                            for name, actual in style.items():
                                if actual != reference[name]:
                                    raise ValueError(("Quest style", name, actual, reference[name]))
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
