"""Plan and apply an existing generated module export to localhost only."""

import argparse
import json
from pathlib import Path

import httpx
from import_pages import csrf_token, login
from preview_hubs import ROOT, call, save

PREFIX = "Module:Erenshor/Data/"
BUILD = PREFIX + "Build"


def modules(folder=ROOT / "variants/main/wiki/lua/Erenshor/Data"):
    paths = {
        PREFIX + p.relative_to(folder).with_suffix("").as_posix().replace("_", " "): p for p in folder.rglob("*.lua")
    }
    if not {BUILD, PREFIX + "Quests", PREFIX + "ExplorerIndex", PREFIX + "Zones"} <= paths.keys():
        raise ValueError("Incomplete export. Generate Lua first.")
    return paths


def revisions(client, titles):
    pages = {}
    for i in range(0, len(titles), 15):
        for p in call(
            client, "query", titles="|".join(titles[i : i + 15]), prop="revisions", rvprop="content|ids", rvslots="main"
        )["pages"]:
            if "missing" in p:
                raise ValueError(f"Missing {p['title']}. Use preview_real_data for initial loading.")
            rev = p["revisions"][0]
            pages[p["title"]] = (rev["revid"], rev["slots"]["main"]["content"])
    return pages


def compare_export(files, current, previous):
    """Treat generated Lua as indivisible. A local edit needs review, never a text merge."""
    if previous.keys() != files.keys():
        raise ValueError(f"Review added or retired modules: {sorted(previous.keys() ^ files.keys())}")
    changes = {}
    conflicts = []
    for title in sorted(files, key=lambda t: (t == BUILD, t)):
        base, old = current[title]
        new = files[title].read_text()
        if old.strip() == new.strip():
            continue
        if old.strip() != previous[title].read_text().strip():
            conflicts.append(title)
        changes[title] = {"base": base, "before": old, "after": new}
    if conflicts:
        raise ValueError(f"Review independent edits before refreshing: {conflicts}")
    return changes


def run(client, action, snapshot, previous=None):
    files = modules()
    if action == "plan":
        current = revisions(client, sorted(files))
        if previous is None:
            raise ValueError("Planning requires --previous-data from the installed export")
        changes = compare_export(files, current, modules(previous))
        for title in changes:
            print(title)
        with snapshot.open("x") as f:
            json.dump(changes, f)
        print(f"{len(changes)} differences across {len(files)} modules")
        return
    changes = json.loads(snapshot.read_text())
    if not changes.keys() <= files.keys():
        raise ValueError("Snapshot names a page outside the export")
    undo = action == "rollback"
    current = revisions(client, list(changes))
    todo = {}
    for title, entry in changes.items():
        if entry.get("restored"):
            if not undo:
                raise ValueError("Plan again after rollback")
            if current[title][0] != entry["restored"]:
                raise ValueError(f"Restored revision changed for {title}")
            continue
        if undo != bool(entry.get("written")):
            if not undo and current[title][0] != entry["written"]:
                raise ValueError(f"Applied revision changed for {title}")
            continue
        if not undo and entry["after"] != files[title].read_text():
            raise ValueError(f"Export changed for {title}")
        if current[title][0] != entry["written" if undo else "base"]:
            raise ValueError(f"Local revision changed for {title}")
        todo[title] = entry
    if not todo:
        return
    endpoint = str(client.base_url.join("/api.php"))
    login(client, endpoint, "WikiSysop", "DevWikiPassword-2026")
    token = csrf_token(client, endpoint)
    for title in sorted(todo, key=lambda t: (t == BUILD, t)):
        entry = todo[title]
        result = call(
            client,
            "edit",
            title=title,
            text=entry["before" if undo else "after"],
            baserevid=current[title][0],
            nocreate=1,
            token=token,
            summary=f"Local generated data {action}",
        )
        entry["restored" if undo else "written"] = result["newrevid"]
        save(snapshot, changes)
        print(title, flush=True)
    for title, (revision, content) in revisions(client, list(todo)).items():
        entry = todo[title]
        if (
            revision != entry["restored" if undo else "written"]
            or content.strip() != entry["before" if undo else "after"].strip()
        ):
            raise ValueError(f"Readback differs for {title}")
    call(client, "purge", titles="Quests|Zones|Category:Items|Erenshor Wiki:Game Data|Classes", forcelinkupdate=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "apply", "rollback"))
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--previous-data", type=Path, help="Saved Erenshor/Data directory before regeneration")
    args = parser.parse_args()
    with httpx.Client(base_url="http://localhost:8088", trust_env=False, timeout=120) as client:
        run(client, args.action, args.snapshot, args.previous_data)
