"""Audit reader pages without changing pages or importing files."""

from __future__ import annotations

import argparse
import html
import json
import re
from collections.abc import Callable
from functools import partial
from pathlib import Path

import character_profiles as profiles
import httpx
import standing
from preview_hubs import (
    DEFINITION,
    EXPLORER,
    FILES,
    LANDMARKS,
    MATHERS_FILES,
    MATHERS_ORIGINALS,
    PASSAGES,
    REDIRECTS,
    WIKI,
    call,
    registration,
)

ROUTE = (
    "Hidden Hills",
    "The Bonepits",
    "Clearing the Bonepits",
    "An Apparition of Sivakaya",
    "Ritual Stone",
    "William Cardigo",
    "Sivakrux",
    "A Key to Vitheo's Rest",
    "Vitheo's Rest",
)


# Include tools documented on the Game Data pages even when no reader article
# transcludes them yet. Keep test modules and example galleries outside the pilot.
CONTRIBUTOR_FILES = {
    "Category:Incomplete walkthroughs": WIKI / "content/Category/Incomplete walkthroughs.wiki",
    "Category:Item data calls with invalid identities": WIKI
    / "content/Category/Item data calls with invalid identities.wiki",
    "Category:Item data calls with unsupported parameters": WIKI
    / "content/Category/Item data calls with unsupported parameters.wiki",
    "Category:Item data notes covered by game data": WIKI
    / "content/Category/Item data notes covered by game data.wiki",
    "Category:Pages needing verification": WIKI / "content/Category/Pages needing verification.wiki",
    "Category:Pages with missing Erenshor class abilities data": WIKI
    / "content/Category/Pages with missing Erenshor class abilities data.wiki",
    "Category:Pages with missing Erenshor game board data": WIKI
    / "content/Category/Pages with missing Erenshor game board data.wiki",
    "Category:Pages with missing Erenshor progression data": WIKI
    / "content/Category/Pages with missing Erenshor progression data.wiki",
    "Category:Pages with missing Erenshor quest data": WIKI
    / "content/Category/Pages with missing Erenshor quest data.wiki",
    "Category:Pages with missing Erenshor quest list data": WIKI
    / "content/Category/Pages with missing Erenshor quest list data.wiki",
    "Category:Pages with missing Erenshor zone list data": WIKI
    / "content/Category/Pages with missing Erenshor zone list data.wiki",
    "Category:Pages with missing Erenshor zone roster data": WIKI
    / "content/Category/Pages with missing Erenshor zone roster data.wiki",
    "Category:Pages with script errors": WIKI / "content/Category/Pages with script errors.wiki",
    "Category:Pages with unknown Erenshor zone notes": WIKI
    / "content/Category/Pages with unknown Erenshor zone notes.wiki",
    "Module:Erenshor/ClassAbilities": WIKI / "modules/Erenshor/ClassAbilities.lua",
    "Module:Erenshor/GameBoard": WIKI / "modules/Erenshor/GameBoard.lua",
    "Module:Erenshor/ItemData": WIKI / "modules/Erenshor/ItemData.lua",
    "Module:Erenshor/Progression": WIKI / "modules/Erenshor/Progression.lua",
    "Module:Erenshor/ZoneList": WIKI / "modules/Erenshor/ZoneList.lua",
    "Module:Erenshor/ZoneRoster": WIKI / "modules/Erenshor/ZoneRoster.lua",
    "Template:Class abilities": WIKI / "templates/Class abilities.wiki",
    "Template:Game board": WIKI / "templates/Game board.wiki",
    "Template:ItemData": WIKI / "templates/ItemData.wiki",
    "Template:ItemData/SourceNote": WIKI / "templates/ItemData/SourceNote.wiki",
    "Template:ItemData/styles.css": WIKI / "templates/ItemData/styles.css",
    "Template:Progression graph": WIKI / "templates/Progression graph.wiki",
    "Template:Progression graph/styles.css": WIKI / "templates/Progression graph/styles.css",
    "Template:Quest list": WIKI / "templates/Quest list.wiki",
    "Template:Zone list": WIKI / "templates/Zone list.wiki",
    "Template:Zone roster": WIKI / "templates/Zone roster.wiki",
}


def audit(client: httpx.Client, titles: list[str], report: Path | None = None) -> None:
    audit_readers(partial(call, client), titles, report)


def audit_readers(read: Callable[..., dict], titles: list[str], report: Path | None = None) -> None:
    pages = {}
    fallback = set()
    failures = set()
    images: dict[str, set[str]] = {}
    optional: dict[str, set[str]] = {}
    modules = set()
    for title in titles:
        data = read("parse", page=title, prop="templates|images|limitreportdata|text|links|wikitext|revid")
        for template in data["templates"]:
            modules.add(template["title"])
            if not template["exists"]:
                failures.add(f"Missing dependency {template['title']} on {title}")
        # MediaWiki records #ifexist probes as dependencies. Accept only the
        # optional screenshot field when the infobox actually rendered a fallback.
        if 'class="pi-image-thumbnail"' in data["text"]:
            for name in re.findall(r"^\|screenshot=([^|\n{}]+)$", data["wikitext"], re.M):
                optional.setdefault("File:" + name.strip().replace("_", " "), set()).add(title)
        # On-demand images are deliberately absent from the parser's file list.
        for image in re.findall(r'data-image="([^"]+)"', data["text"]):
            images.setdefault("File:" + html.unescape(image).replace("_", " "), set()).add(title)
        for image in data["images"]:
            images.setdefault("File:" + image.replace("_", " "), set()).add(title)
        if 'class="error' in data["text"] or 'class="erenshor-missing-data' in data["text"]:
            failures.add(f"Check parser or data errors on {title}")
        missing = [link["title"] for link in data["links"] if link["ns"] == 0 and not link["exists"]]
        pages[title] = {
            "revision": data["revid"],
            "dependencies": sorted(t["title"] for t in data["templates"]),
            "links": sorted(link["title"] for link in data["links"] if link["ns"] in (0, 4, 10, 14)),
            "red_links": missing,
        }
        if missing:
            print(f"Review links on {title} ({len(missing)}):", ", ".join(sorted(missing)[:5]))
        for metric in data["limitreportdata"]:
            if metric["name"] in {"scribunto-limitreport-memusage", "limitreport-postexpandincludesize"}:
                fraction = float(metric["0"]) / float(metric["1"])
                print(f"{title} {metric['name']} {fraction:.1%}")
                if fraction >= 0.8:
                    failures.add(f"Review parser headroom on {title}: {metric['name']}")
    components = set(CONTRIBUTOR_FILES) | (
        set(FILES) | set(MATHERS_FILES) | set(profiles.FILES) | {EXPLORER, LANDMARKS, standing.DATA, DEFINITION}
    )
    required = sorted(set(images) | {name for name in components if name.startswith("MediaWiki:")})
    for i in range(0, len(required), 50):
        batch = required[i : i + 50]
        result = read("query", titles="|".join(batch), redirects=1, prop="imageinfo", iiprop="size")
        if "redirects" in result:
            for redirect in result["redirects"]:
                if redirect["from"] in images:
                    images.setdefault(redirect["to"], set()).update(images[redirect["from"]])
        for page in result["pages"]:
            if page.get("missing") or (page["ns"] == 6 and not page.get("imageinfo")):
                name = page["title"]
                if name in optional and images.get(name) == optional[name]:
                    fallback.add(name)
                    print(f"Using infobox fallback for {name}")
                else:
                    failures.add(f"Missing {name}")
    definitions = read("query", titles=DEFINITION, prop="revisions", rvprop="content", rvslots="main")
    current = definitions["pages"][0]["revisions"][0]["slots"]["main"]["content"]
    if current.strip() != registration(current).strip():
        failures.add("Reader gadget registration differs from the preview manifest")
    print(f"Checked {len(titles)} pages, {len(modules)} transclusions, {len(images)} images")
    if failures:
        raise SystemExit("\n".join(sorted(failures)))

    if report:
        with report.open("x") as stream:
            json.dump(
                {
                    "pages": pages,
                    "components": sorted(components),
                    "images": {name: sorted(users) for name, users in sorted(images.items())},
                    "optional_missing": sorted(fallback),
                },
                stream,
                indent=2,
                ensure_ascii=False,
            )


def compare_readers(expected, actual):
    """Revision ids are local to each mirror. Compare reader-visible dependencies."""
    for key in ("components", "images", "optional_missing"):
        if expected[key] != actual[key]:
            raise ValueError(f"Different {key} on the rehearsal wiki")
    if expected["pages"].keys() != actual["pages"].keys():
        raise ValueError("Different reader scope")
    for title, page in expected["pages"].items():
        for key in ("dependencies", "links", "red_links"):
            if sorted(page[key]) != sorted(actual["pages"][title][key]):
                raise ValueError(f"Different {key} on {title}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8088)
    parser.add_argument("--report", type=Path, help="Record reader dependencies and image consumers")
    parser.add_argument("--compare", type=Path, help="Require the same reader dependencies as this report")
    parser.add_argument("titles", nargs="*")
    args = parser.parse_args()
    if args.compare and not args.report:
        parser.error("--compare requires --report")
    defaults = sorted(standing.ARTICLES) + [
        name for name in FILES if not name.startswith(("Template:", "MediaWiki:", "Module:"))
    ]
    with httpx.Client(base_url=f"http://localhost:{args.port}", trust_env=False, timeout=60) as client:
        audit(
            client,
            args.titles
            or list(
                dict.fromkeys(
                    [
                        *defaults,
                        *(t for t in CONTRIBUTOR_FILES if not t.startswith("Module:") and not t.endswith(".css")),
                        *PASSAGES,
                        *ROUTE,
                        *profiles.REVIEW,
                        *MATHERS_ORIGINALS,
                        *REDIRECTS,
                        "The Corpse of Brice Mathers",
                        "The Corpse of Cyndreela Mathers",
                        "A Skeleton Captain",
                        "Zashlyn Bloodbane",
                        "Bard",
                        "Braided Belt",
                    ]
                )
            ),
            args.report,
        )
    if args.compare:
        compare_readers(json.loads(args.compare.read_text()), json.loads(args.report.read_text()))
