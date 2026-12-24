"""Plan, apply or roll back editor-owned page previews on the local wiki only."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import character_profiles as profiles
import httpx
import standing
from check_quest_areas import validate as validate_quest_areas
from import_pages import csrf_token, login
from landmark_maps import template as landmark_template

from erenshor.application.wiki_interface.gadgets import load_gadget_spec, render_definition_lines
from erenshor.application.wiki_lua.explorer import explorer_data
from erenshor.application.wiki_lua.lua_writer import module_text
from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.zones import ZoneRepository

ROOT = Path(__file__).resolve().parents[1]
HUBS = ROOT / "wiki-dev" / "hubs"
WIKI = ROOT / "wiki"
MATHERS = HUBS / "mathers"
MATHERS_ORIGINALS = json.loads((MATHERS / "review.json").read_text())
LANDMARKS = "Template:Zone landmarks"
EXPLORER = "Module:Erenshor/Data/ExplorerIndex"
# Only replace reviewed prose on articles with generated infoboxes and dialogue.
# A changed passage needs a fresh editorial review, even before snapshotting.
PASSAGES = json.loads((HUBS / "passages.json").read_text())
REDIRECTS = {
    title: title.split("/")[0]
    for title in (
        "NPCs/Directory",
        "Enemies/Directory",
        "Zones/Atlas",
        "Zones/Reference",
        "Zones/Explorer",
        "Quests/Journal",
    )
}
FILES = {
    "Module:Erenshor/Standing": HUBS / "Standing.lua",
    "Template:Faction standing": HUBS / "Faction standing.wiki",
    "Global drops": HUBS / "Global drops.wiki",
    "Factions": HUBS / "Factions.wiki",
    "NPCs": HUBS / "NPCs.wiki",
    "Enemies": HUBS / "Enemies.wiki",
    "Vendors": HUBS / "Vendors.wiki",
    "Consider": HUBS / "Consider.wiki",
    "Enemy mechanics": HUBS / "Enemy mechanics.wiki",
    **{
        f"Category:{name}": HUBS / f"{name} category.wiki"
        for name in ("Characters", "Enemies", "Vendors", "Bosses", "Elites")
    },
    "Module:Erenshor/People": HUBS / "People.lua",
    "Template:Directory link": WIKI / "templates/Directory link.wiki",
    "Lost Cellar": HUBS / "Lost Cellar.wiki",
    "Blacksalt Strand": HUBS / "Blacksalt Strand.wiki",
    "Faerie's Brake": HUBS / "Faerie's Brake.wiki",
    "Template:Field note": HUBS / "Field note.wiki",
    "Template:Community map": HUBS / "Community map.wiki",
    "Template:Zone overview": HUBS / "Zone overview.wiki",
    "Template:Zone photograph": WIKI / "templates/Zone photograph.wiki",
    "Island Tomb": HUBS / "Island Tomb.wiki",
    "Template:Zone inhabitant": HUBS / "Zone inhabitant.wiki",
    "Template:Zone encounter": HUBS / "Zone encounter.wiki",
    "Plane of the Willow": HUBS / "Plane of the Willow.wiki",
    "Vitheo's Rest": HUBS / "Vitheo's Rest.wiki",
    "Shivering Step": HUBS / "Shivering Step.wiki",
    "The Bonepits": HUBS / "The Bonepits.wiki",
    "Hidden Hills": HUBS / "Hidden Hills.wiki",
    "Glowmere Grotto": HUBS / "Glowmere Grotto.wiki",
    "Port Azure": HUBS / "Port Azure.wiki",
    "Stowaway's Step": HUBS / "Stowaway's Step.wiki",
    "Template:Zone world map": HUBS / "Zone world map.wiki",
    "Template:Quest areas": WIKI / "templates/Quest areas.wiki",
    "Template:Classes": HUBS / "Class template.wiki",
    "Template:Zone/doc": WIKI / "templates/Zone/doc.wiki",
    "Classes/Directory": HUBS / "Class directory.wiki",
    "MediaWiki:Gadget-reader-navigation.js": WIKI / "gadgets/reader-navigation.js",
    "Module:Erenshor/ZoneDirectory": HUBS / "ZoneDirectory.lua",
    "Template:Zone Navbox": WIKI / "templates/Zone Navbox.wiki",
    "Template:Zone directory": WIKI / "templates/Zone directory.wiki",
    "Template:Reader navigation/styles.css": HUBS / "Reader navigation.css",
    "Template:ItemTooltip": WIKI / "templates/ItemTooltip.wiki",
    "MediaWiki:Gadget-contributor-tools.js": WIKI / "gadgets/contributor-tools.js",
    "Template:Contributor guide/styles.css": WIKI / "templates/Contributor guide/styles.css",
    "Template:Editor request": WIKI / "templates/Editor request.wiki",
    "Template:Game data navigation": WIKI / "templates/Game data navigation.wiki",
    "Template:Contributor task": WIKI / "templates/Contributor task.wiki",
    "Erenshor Wiki:Game Data": WIKI / "content/Erenshor Wiki/Game Data.wiki",
    "Erenshor Wiki:Game Data/Maintenance": WIKI / "content/Erenshor Wiki/Game Data/Maintenance.wiki",
    "Erenshor Wiki:Game Data/Templates": WIKI / "content/Erenshor Wiki/Game Data/Templates.wiki",
    "Erenshor Wiki:Game Data/Technical reference": WIKI / "content/Erenshor Wiki/Game Data/Technical reference.wiki",
    "Erenshor Wiki:Game Data/Editing": WIKI / "content/Erenshor Wiki/Game Data/Editing.wiki",
    "Template:Quest data/Infobox": WIKI / "templates/Quest data/Infobox.wiki",
    "Template:Quest": WIKI / "templates/Quest.wiki",
    "Template:Zone": WIKI / "templates/Zone.wiki",
    "Template:Ability": WIKI / "templates/Ability.wiki",
    "Template:Item/styles.css": WIKI / "templates/Item/styles.css",
    "Template:Quest data/styles.css": WIKI / "templates/Quest data/styles.css",
    "Template:Character/styles.css": WIKI / "templates/Character/styles.css",
    "Template:Character": WIKI / "templates/Character.wiki",
    "Template:Interactive map link": WIKI / "templates/Interactive map link.wiki",
    "Template:MapLink": WIKI / "templates/MapLink.wiki",
    "Template:Item": WIKI / "templates/Item.wiki",
    "Module:Erenshor/Icon": WIKI / "modules/Erenshor/Icon.lua",
    "Module:Erenshor/Link": WIKI / "modules/Erenshor/Link.lua",
    "Module:Erenshor/QuestList": WIKI / "modules/Erenshor/QuestList.lua",
    "Quests": HUBS / "Quests.wiki",
    "Classes": HUBS / "Classes.wiki",
    "MediaWiki:Gadget-hub-filters.js": WIKI / "gadgets/hub-filters.js",
    "Module:Erenshor/Atlas": WIKI / "modules/Erenshor/Atlas.lua",
    "Template:Player hubs/styles.css": HUBS / "Player hubs.css",
    "Zones": HUBS / "Zones.wiki",
    "Module:Erenshor/Armory": WIKI / "modules/Erenshor/Armory.lua",
    "MediaWiki:Gadget-armory-search.js": WIKI / "gadgets/armory-search.js",
    "Template:Items index/styles.css": HUBS / "Items index.css",
    "Template:Main page/styles.css": HUBS / "Main page.css",
    "Template:Major update": HUBS / "Major update.wiki",
    "MediaWiki:Sidebar": HUBS / "Sidebar.wiki",
    "Category:Items": HUBS / "Items.wiki",
    "Erenshor Wiki": HUBS / "Erenshor Wiki.wiki",
    "Erenshor Wiki:Community Portal": HUBS / "Community Portal.wiki",
}
MATHERS_FILES = {
    "Template:Article layout/styles.css": HUBS / "Article layout.css",
    "Module:Erenshor/Item profile": HUBS / "Item profile.lua",
    "Template:Item profile": HUBS / "Item profile.wiki",
    "Module:Erenshor/Item sources": HUBS / "Item sources.lua",
    "Template:Item sources": HUBS / "Item sources.wiki",
    "Module:Erenshor/Quest profile": HUBS / "Quest profile.lua",
    "Template:Quest profile": HUBS / "Quest profile.wiki",
    "MediaWiki:Gadget-character-profile.js": HUBS / "profiles/Profile.js",
}
MATHERS_FILES.update({title: MATHERS / f"{title}.wiki" for title in MATHERS_ORIGINALS})
GADGETS = {"reader-drafts", "reader-navigation", "hub-filters", "armory-search", "contributor-tools"}
DEFINITION = "MediaWiki:Gadgets-definition"


def registration(existing: str) -> str:
    lines = render_definition_lines(load_gadget_spec(ROOT))

    def managed(line: str) -> bool:
        return line.lstrip("* ").split("[", 1)[0].strip() in GADGETS

    kept = [line for line in existing.splitlines() if not managed(line)]
    result = "\n".join(kept + [line for line in lines if managed(line)])
    # Keep an installed local pilot after the managed gadgets in either preview order.
    return profiles.registration(result) if profiles.GADGET in kept else result


def api_response(client: httpx.Client, action: str, **args: Any) -> dict[str, Any]:
    response = client.post("/api.php", data={"format": "json", "formatversion": 2, "action": action, **args})
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise RuntimeError(data["error"])
    return data


def call(client: httpx.Client, action: str, **args: Any) -> Any:
    return api_response(client, action, **args)[action]


def refresh_details(client: httpx.Client, changed: set[str], *, existence_changes: set[str] | None = None) -> None:
    """Invalidate cached article HTML without forcing thousands of link table rebuilds."""
    templates = {
        "Template:Character",
        "Template:Zone",
        "Template:Zone Navbox",
        "Template:Item",
        "Template:Quest",
        "Template:Quest data/Infobox",
        "Template:Zone overview",
    }
    if "Template:Directory link" not in changed:
        templates &= changed
    titles = set()
    for article in sorted(existence_changes or ()):
        cursor = {}
        while True:
            result = api_response(
                client, "query", list="backlinks", bltitle=article, blnamespace=0, bllimit=500, **cursor
            )
            titles.update(p["title"] for p in result["query"]["backlinks"])
            if "continue" not in result:
                break
            cursor = result["continue"]
    for template in sorted(templates):
        more: dict[str, str] = {}
        while True:
            result = api_response(
                client, "query", list="embeddedin", eititle=template, einamespace=0, eilimit=500, **more
            )
            titles.update(p["title"] for p in result["query"]["embeddedin"])
            if "continue" not in result:
                break
            more = result["continue"]
    pages = sorted(titles)
    for start in range(0, len(pages), 50):
        batch = pages[start : start + 50]
        cleared = call(client, "purge", titles="|".join(batch))
        if {p["title"] for p in cleared if p.get("purged")} != set(batch):
            raise RuntimeError(f"Unable to refresh detail pages: {cleared}")
    if pages:
        print(f"Refreshed {len(pages)} detail pages")


def save(path: Path, state: dict[str, Any]) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2))
    temp.replace(path)


def character_history(origin: str, paths: list[Path], revisions: dict[str, Any]) -> dict[str, Any]:
    """Recover the initial sources only across a continuous chain of applied local edits."""
    merged: dict[str, Any] = {}
    for path in paths:
        prior = json.loads(path.read_text())
        if prior["origin"] != origin:
            raise ValueError(f"{path} belongs to another instance")
        for title, change in prior["changes"].items():
            if title not in revisions or not change.get("written") or change.get("restored"):
                raise ValueError(f"Expected an applied character change for {title}")
            if title in merged:
                last = merged[title]
                if last["written"] != change["base"] or last["after"].strip() != change["before"].strip():
                    raise ValueError(f"Missing or out-of-order revisions for {title}")
                change.update(before=last["before"], base=last["base"])
            merged[title] = change
    for title, change in merged.items():
        current = revisions[title]
        if (
            current.get("revid") != change["written"]
            or current["slots"]["main"]["content"].strip() != change["after"].strip()
        ):
            raise ValueError(f"Review intervening edits to {title}")
    return merged


def run(
    client: httpx.Client,
    path: Path,
    mode: str,
    *,
    characters: bool = False,
    factions: bool = False,
    pilot: dict[str, Path] | None = None,
    previous: list[Path] | None = None,
) -> None:
    titles = [EXPLORER, LANDMARKS, standing.DATA, *FILES, *sorted(standing.ARTICLES), *PASSAGES, *REDIRECTS, DEFINITION]
    if factions:
        if characters or pilot is not None:
            raise ValueError("Choose one preview scope")
        titles = ["Template:Reader navigation/styles.css", standing.DATA, *sorted(standing.ARTICLES), "Factions"]
    if characters:
        titles = [*profiles.FILES, DEFINITION, *profiles.REVIEW]
    if pilot is not None:
        if characters or previous or mode == "consolidate":
            raise ValueError("Choose one preview scope")
        titles = list(pilot)
    pages = []
    for start in range(0, len(titles), 50):
        pages.extend(
            call(
                client,
                "query",
                titles="|".join(titles[start : start + 50]),
                prop="revisions",
                rvprop="ids|content",
                rvslots="main",
            )["pages"]
        )
    revisions = {p["title"]: p.get("revisions", [{}])[0] for p in pages}
    if mode in {"plan", "consolidate"}:
        if path.exists():
            raise FileExistsError(path)
        if previous and not characters:
            raise ValueError("Only character previews support --previous")
        baseline = character_history(str(client.base_url), previous or [], revisions)
        if mode == "consolidate":
            if not baseline:
                raise ValueError("Supply the applied character snapshots with --previous")
            # Dependencies first so rollback restores articles before removing the pilot.
            ordered = {name: baseline[name] for name in titles if name in baseline}
            save(path, {"origin": str(client.base_url), "changes": ordered})
            return
        changes = {}
        for title in titles:
            rev = revisions[title]
            old = rev.get("slots", {}).get("main", {}).get("content")
            if pilot is not None:
                new = pilot[title].read_text()
                if (
                    title in MATHERS_ORIGINALS
                    and (old or "").strip() != new.strip()
                    and hashlib.sha256((old or "").encode()).hexdigest()
                    not in {MATHERS_ORIGINALS[title]["local_sha256"], *MATHERS_ORIGINALS[title].get("previous", [])}
                ):
                    raise ValueError(f"Review changes to {title} before replacing the local article.")
            elif characters:
                if title == DEFINITION:
                    new = profiles.registration(old or "")
                elif title in profiles.FILES:
                    new = profiles.FILES[title].read_text()
                elif old and "{{Character profile\n" in old:
                    if not previous:
                        continue
                    if title not in baseline:
                        raise ValueError(f"Missing original character snapshot for {title}")
                    entry = baseline[title]
                    if old.strip() != entry["after"].strip():
                        raise ValueError(f"{title} changed since the previous pilot. Review its current text.")
                    new = profiles.article(title, entry["before"])
                else:
                    new = profiles.article(title, old or "")
            elif title == standing.DATA:
                new = module_text(standing.load(ROOT / "variants/main/erenshor-main.sqlite"))
            elif title in standing.ARTICLES:
                new = standing.article(old, title)
            elif title == LANDMARKS:
                new = landmark_template()
            elif title in PASSAGES:
                if title in profiles.REVIEW and old and "{{Character profile\n" in old:
                    continue
                passage = PASSAGES[title]
                after = passage["after"]
                if old and old.count(after) == 1:
                    continue
                candidates = [passage["before"], *passage.get("previous", [])]
                matches = [text for text in candidates if old and text in old]
                if not old or len(matches) != 1 or old.count(matches[0]) != 1 or after in old:
                    raise ValueError(f"Review the current passage on {title} before preparing a preview")
                new = old.replace(matches[0], after)
            elif title in REDIRECTS:
                new = f"#REDIRECT [[{REDIRECTS[title]}]]"
            elif title == EXPLORER:
                with DatabaseConnection(ROOT / "variants/main/erenshor-main.sqlite", read_only=True) as db:
                    new = explorer_data(ZoneRepository(db))
            else:
                new = registration(old or "") if title == DEFINITION else FILES[title].read_text()
            if old is None or old.strip() != new.strip():
                changes[title] = {"before": old, "after": new, "base": rev.get("revid")}
                print("Create" if old is None else "Update", title)
        path.parent.mkdir(parents=True, exist_ok=True)
        save(path, {"origin": str(client.base_url), "changes": changes})
        return
    execute_snapshot(client, path, mode, revisions, validate_areas=not (characters or factions) and pilot is None)


def execute_snapshot(
    client: httpx.Client, path: Path, mode: str, revisions: dict[str, Any], *, validate_areas: bool
) -> None:
    if mode not in {"apply", "rollback"}:
        raise ValueError("Expected apply or rollback")
    titles = list(revisions)
    state = json.loads(path.read_text())
    if state["origin"] != str(client.base_url):
        raise ValueError("This plan belongs to another wiki-dev instance")
    if not set(state["changes"]).issubset(titles):
        raise ValueError("Snapshot does not match the selected preview")
    undo = mode == "rollback"
    todo = {}
    for title, change in state["changes"].items():
        if change.get("restored") or undo != bool(change.get("written")):
            continue
        base = change["written"] if undo else change["base"]
        if revisions[title].get("revid") != base:
            raise RuntimeError(f"{title} changed since the snapshot. Review it before continuing.")
        todo[title] = change
    if not todo:
        return
    if not undo and validate_areas:

        def candidate(title: str) -> str:
            if title in todo:
                return str(todo[title]["after"])
            return str(revisions[title]["slots"]["main"]["content"])

        validate_quest_areas(client, candidate("Template:Quest areas"), candidate("Module:Erenshor/QuestList"))
    endpoint = str(client.base_url.join("/api.php"))
    login(client, endpoint, "WikiSysop", "DevWikiPassword-2026")
    token = csrf_token(client, endpoint)
    for title in reversed(todo) if undo else todo:
        change = todo[title]
        text = change["before" if undo else "after"]
        base = change["written"] if undo else change["base"]
        if text is None:
            call(client, "delete", token=token, title=title, reason="Roll back local preview creation")
        else:
            opts: dict[str, Any] = {"baserevid": base, "nocreate": 1} if base else {"createonly": 1}
            if title.endswith(".css"):
                opts.update(contentmodel="sanitized-css", contentformat="text/css")
            result = call(
                client, "edit", token=token, title=title, text=text, summary=f"Local hub preview ({mode})", **opts
            )
            change["written"] = result["newrevid"]
        if undo:
            change["restored"] = True
        save(path, state)
        print(mode, title)
    for start in range(0, len(titles), 50):
        call(client, "purge", titles="|".join(titles[start : start + 50]), forcelinkupdate=1)
    existence_changes = {
        name for name, entry in state["changes"].items() if ":" not in name and entry["before"] is None
    }
    refresh_details(client, set(state["changes"]), existence_changes=existence_changes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "apply", "rollback", "consolidate"))
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--port", type=int, default=8088)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument(
        "--mathers", action="store_true", help="Only the reviewed Mathers route and its shared templates"
    )
    scope.add_argument("--journal", action="store_true", help="Only the Journal landing page in wiki-dev")
    scope.add_argument("--factions", action="store_true", help="Only faction articles, standings and their directory")
    scope.add_argument("--characters", action="store_true", help="Only the reviewed character pilot and dependencies")
    parser.add_argument(
        "--previous",
        action="append",
        type=Path,
        help="Applied character snapshots in order, starting with the original pilot",
    )
    args = parser.parse_args()
    with httpx.Client(base_url=f"http://localhost:{args.port}", trust_env=False, timeout=60) as client:
        pilot = {"Quests": FILES["Quests"]} if args.journal else None
        if args.mathers:
            pilot = MATHERS_FILES
        run(
            client,
            args.snapshot,
            args.mode,
            characters=args.characters,
            factions=args.factions,
            previous=args.previous,
            pilot=pilot,
        )
