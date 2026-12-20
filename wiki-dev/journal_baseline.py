"""Read-only comparison of the Quest Journal's observed dependencies with wiki.gg."""

import argparse
import html
import json
import re
import time
from collections import Counter
from pathlib import Path

from mirror_live import LIVE_API, _json_get

LOCAL = "http://localhost:8088/api.php"


def revisions(api, titles):
    pages = {}
    names = sorted(titles)
    for start in range(0, len(names), 40):
        result = _json_get(
            api,
            {
                "action": "query",
                "formatversion": "2",
                "titles": "|".join(names[start : start + 40]),
                "prop": "revisions|imageinfo",
                "rvprop": "ids|sha1",
                "iiprop": "sha1",
            },
        )
        if "continue" in result or "warnings" in result:
            raise ValueError(f"Incomplete inventory at {api}")
        for page in result["query"]["pages"]:
            rev = page.get("revisions", [{}])[0]
            pages[page["title"]] = {
                "revision": rev.get("revid"),
                "text": rev.get("sha1"),
                "file": page.get("imageinfo", [{}])[0].get("sha1"),
            }
        if api == LIVE_API:
            time.sleep(0.35)
    if set(pages) != titles:
        raise ValueError(f"Check normalized titles {set(pages) ^ titles}")
    return pages


def compare(title, local, public):
    if not local["text"]:
        return "missing-local"
    if not public["text"]:
        return "local-only"
    if title.startswith("File:"):
        if not local["file"] or not public["file"]:
            return "check-alias"
        if local["file"] != public["file"]:
            return "file-conflict"
        if local["text"] != public["text"]:
            return "keep-public-description"
    return "same" if local["text"] == public["text"] else "review"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    journal = _json_get(
        LOCAL,
        {"action": "parse", "page": "Quests", "formatversion": "2", "prop": "templates|images|text|limitreportdata"},
    )["parse"]
    files = set(journal["images"]) | {html.unescape(i) for i in re.findall(r'data-image="([^"]+)"', journal["text"])}
    titles = {"File:" + i.replace("_", " ") for i in files} | {t["title"] for t in journal["templates"]}
    titles.update(
        [
            "Quests",
            "Template:Quest data/Infobox",
            "Template:Directory link",
            "MediaWiki:Gadgets-definition",
            "MediaWiki:Gadget-reader-navigation.js",
            "MediaWiki:Gadget-item-tooltips.js",
        ]
    )
    local = revisions(LOCAL, titles)
    public = revisions(LIVE_API, titles)
    rows = {
        t: {"status": compare(t, local[t], public[t]), "local": local[t], "public": public[t]} for t in sorted(titles)
    }
    with args.output.open("x") as out:
        json.dump({"local_limits": journal["limitreportdata"], "pages": rows}, out, indent=2)
    print(Counter(r["status"] for r in rows.values()))


if __name__ == "__main__":
    main()
