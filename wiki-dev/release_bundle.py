"""Freeze the reviewed public originals, proposed source and verified media in a private directory."""

import argparse
import hashlib
import json
from pathlib import Path

import httpx
from preview_hubs import call
from release_lock import check, decisions, digest

LOCK = Path(__file__).parent / "hubs/release-lock.json"
BROWSER = ("Template:Main page/styles.css", "Erenshor Wiki")
BATCHES = ("media", "data", "components", "gadgets", "articles", "directories", "homepage", "sidebar")
DIRECTORIES = {
    "Zones",
    "Quests",
    "Classes",
    "NPCs",
    "Enemies",
    "Vendors",
    "Factions",
    "Consider",
    "Global drops",
    "Enemy mechanics",
}


def placement(title):
    if title in BROWSER:
        return "homepage", BROWSER.index(title), "browser"
    if title == "MediaWiki:Sidebar":
        return "sidebar", 0, "interface"
    if title.startswith("MediaWiki:"):
        return "gadgets", int(title == "MediaWiki:Gadgets-definition"), "interface"
    return content_placement(title)


# Shared templates are live on existing articles during rollout. Install
# their helpers first, and keep the helpers until consumers are restored.
def component_rank(title):
    if title.endswith(".css"):
        return 0
    if title in {"Module:Erenshor/GameData", "Module:Erenshor/Icon"}:
        return 1
    if title.startswith("Module:"):
        return 2 if title == "Module:Erenshor/Link" else 3
    if title in {"Template:Directory link", "Template:Zone photograph", "Template:ItemData/SourceNote"}:
        return 4
    if title in {"Template:Quest areas", "Template:Zone directory", "Template:ItemTooltip"}:
        return 5
    return 6


def content_placement(title):
    if title.startswith("Module:Erenshor/Data/"):
        return "data", 0, "bot"
    if title.startswith(("Module:", "Template:")):
        return "components", component_rank(title), "bot"
    if title.split("/")[0] in DIRECTORIES:
        return "directories", int("/" not in title), "bot"
    return "articles", 0, "bot"


def operations(review, sources):
    rows = {}
    for title, record in sources.items():
        if not title.startswith("File:") or title in review["changes"]:
            raise ValueError(title)
        rows[title] = {
            "batch": "media",
            "rank": 0,
            "role": "bot",
            "base": None,
            "before": None,
            "proposed": record["proposed_file_page"],
            "file": record["file"],
        }
    for title, record in review["changes"].items():
        batch, rank, role = placement(title)
        rows[title] = dict(
            batch=batch, rank=rank, role=role, file=None, **{key: record[key] for key in ("base", "before", "proposed")}
        )
    return dict(sorted(rows.items(), key=lambda item: (BATCHES.index(item[1]["batch"]), item[1]["rank"], item[0])))


def load(path):
    return json.loads(path.read_text())


def verified(path, sha):
    data = path.read_bytes()
    if hashlib.sha1(data, usedforsecurity=False).hexdigest() != sha:
        raise ValueError(f"Unexpected bytes in {path.name}")
    return hashlib.sha256(data).hexdigest()


def manifest(folder, *, lock=LOCK):
    inventory, review, sources = [load(folder / name) for name in ("inventory.json", "review.json", "sources.json")]
    check(load(lock), decisions(inventory, review, sources))
    rows = operations(review, sources)
    for row in rows.values():
        if row["file"]:
            row["sha256"] = verified(folder / "media" / row["file"], row["file"])
    return rows


def signature(rows):
    # Include order, so a change to the rollout sequence requires another dry run.
    return digest(list(rows.items()))


def build(folder, inventory, review, sources):
    check(load(LOCK), decisions(load(inventory), load(review), load(sources)))
    folder.mkdir(mode=0o700)
    for name, src in (("inventory", inventory), ("review", review), ("sources", sources)):
        (folder / f"{name}.json").write_bytes(src.read_bytes())
    media = folder / "media"
    media.mkdir()
    titles = list(load(sources))
    origin = "http://localhost:8088"
    with httpx.Client(base_url=origin, trust_env=False, timeout=120) as c:
        for i in range(0, len(titles), 25):
            pages = call(c, "query", titles="|".join(titles[i : i + 25]), prop="imageinfo", iiprop="url|sha1")["pages"]
            if {p["title"] for p in pages} != set(titles[i : i + 25]):
                raise ValueError("Incomplete source inventory")
            for page in pages:
                info = page["imageinfo"][0]
                if not info["url"].startswith(origin + "/"):
                    raise ValueError(page["title"])
                data = c.get(info["url"]).raise_for_status().content
                sha = hashlib.sha1(data, usedforsecurity=False).hexdigest()
                if sha != info["sha1"]:
                    raise ValueError(page["title"])
                (media / sha).write_bytes(data)
    rows = manifest(folder)
    plan = [
        {
            **{k: v for k, v in row.items() if k not in ("before", "proposed")},
            "title": t,
            "source": digest(row["proposed"]),
        }
        for t, row in rows.items()
    ]
    (folder / "plan.json").write_text(json.dumps({"signature": signature(rows), "operations": plan}, indent=2))
    print(len(rows), signature(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "inventory", "review", "sources"):
        parser.add_argument(name, type=Path)
    build(**vars(parser.parse_args()))
