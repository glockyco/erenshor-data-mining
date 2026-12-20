"""Build a review-only text bundle. Never write to the public wiki."""

import argparse
import hashlib
import json
from pathlib import Path

from journal_baseline import LIVE_API, LOCAL, revisions
from mirror_live import _json_get

REGISTRATION = "MediaWiki:Gadgets-definition"
LINK = "Module:Erenshor/Link"
ORDER = (
    "Template:Reader navigation/styles.css",
    "Template:Zone photograph",
    "Template:Directory link",
    "Module:Erenshor/Icon",
    LINK,
    "Module:Erenshor/QuestList",
    "Template:Quest areas",
    "MediaWiki:Gadget-reader-navigation.js",
    REGISTRATION,
    "Quests",
    "Template:Quest data/Infobox",
)


def merge_registration(public, local):
    def entries(text):
        return [line for line in text.splitlines() if line.strip().startswith("* reader-navigation[")]

    [entry] = entries(local)
    if entries(public):
        raise ValueError("Check existing registration before merging")
    return public + ("" if public.endswith("\n") else "\n") + entry


def merge_item_icon(public, local):
    """Take only the opt-in item icon change, leaving map functions untouched."""
    start = 'imageLink = Icon.render(mw.getCurrentFrame(), {\n\t\t\t\tfile = image,\n\t\t\t\tkind = "item",\n'
    end = "\n\t\tlocal body"
    prefix, rest = public.split(start)
    old, suffix = rest.split(end, 1)
    _, rest = local.split(start)
    new, _ = rest.split(end, 1)
    option = "\t\t\t\tdefer = args.deferIcon == true,\n"
    if new.count(option) != 1 or new.replace(option, "") != old:
        raise ValueError("Re-review the shared item renderer")
    return prefix + start + new + end + suffix


def pinned(api, rows, side):
    ids = {t: rows[t][side]["revision"] for t in ORDER if rows[t][side]["revision"]}
    data = _json_get(
        api,
        {
            "action": "query",
            "formatversion": "2",
            "prop": "revisions",
            "rvprop": "content|ids|sha1",
            "rvslots": "main",
            "revids": "|".join(map(str, ids.values())),
        },
    )
    result = {}
    for page in data["query"]["pages"]:
        title = page["title"]
        [rev] = page["revisions"]
        if rev["revid"] != ids[title] or rev["sha1"] != rows[title][side]["text"]:
            raise ValueError(title)
        result[title] = rev["slots"]["main"]["content"]
    if result.keys() != ids.keys():
        raise ValueError("Missing source revisions")
    return result


def build(rows):
    for api, side in [(LOCAL, "local"), (LIVE_API, "public")]:
        current = revisions(api, set(ORDER))
        for title in ORDER:
            if current[title] != rows[title][side]:
                raise ValueError(f"Stale {side} revision of {title}")
    old = pinned(LIVE_API, rows, "public")
    new = pinned(LOCAL, rows, "local")
    new[REGISTRATION] = merge_registration(old[REGISTRATION], new[REGISTRATION])
    new[LINK] = merge_item_icon(old[LINK], new[LINK])
    changes = {}
    for title in ORDER:
        if new[title] == old.get(title):
            continue
        changes[title] = {
            "base": rows[title]["public"]["revision"],
            "before": old.get(title),
            "after": new[title],
            "sha256": hashlib.sha256(new[title].encode()).hexdigest(),
        }
    return {
        "review_only": True,
        "changes": changes,
        "media_review": {t: r for t, r in rows.items() if t.startswith("File:")},
        "retained": {t: r["public"] for t, r in rows.items() if t not in ORDER and not t.startswith("File:")},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    bundle = build(json.loads(args.baseline.read_text())["pages"])
    with args.output.open("x") as f:
        json.dump(bundle, f, indent=2, ensure_ascii=False)
