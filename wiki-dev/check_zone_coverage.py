"""Audit reviewed zone articles against the current export without writing to the wiki."""

import argparse
import difflib
import json
import re
import sqlite3
from collections import defaultdict
from pathlib import Path

import mwparserfromhell
from landmark_maps import BOSS_STOPS, BOUNDS, POINTS, ROOT, location, render, rotation

from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.characters import CharacterRepository

HUBS = ROOT / "wiki-dev/hubs"
DATABASE = ROOT / "variants/main/erenshor-main.sqlite"
SNAPSHOT = HUBS / "reviewed-stops.json"


def coverage(scene: str, expected: set[str], actual: list[str]) -> list[str]:
    issues = []
    for key in sorted(expected - set(actual)):
        issues.append(f"{scene}: missing {key}")
    for key in sorted(set(actual) - expected):
        issues.append(f"{scene}: stale {key}")
    if len(actual) != len(set(actual)):
        issues.append(f"{scene}: repeated stop")
    return issues


def check_item_links(db: sqlite3.Connection, scene: str, article: str) -> list[str]:
    """Catch plain item links even inside encounter text and piped labels."""
    items = {r[0] for r in db.execute("SELECT DISTINCT wiki_page_name FROM items")}
    issues = []
    for link in mwparserfromhell.parse(article).filter_wikilinks():
        target = str(link.title).strip().replace("_", " ")
        if target in items:
            issues.append(f"{scene}: use ItemLink for {target}")
    return issues


def check_inhabitants(db: sqlite3.Connection, scene: str, article: str) -> list[str]:
    """Curated lists can be partial, but each portrait needs a matching spawn."""
    portraits: dict[str, set[str]] = defaultdict(set)
    for page, image in db.execute(
        """SELECT DISTINCT c.wiki_page_name,c.image_name
           FROM characters c JOIN wiki_character_spawns s ON s.character_stable_key=c.stable_key
           WHERE s.scene=? AND coalesce(s.spawn_chance,1)>0""",
        (scene,),
    ):
        portraits[page].add(f"{image} render.png")
    issues = []
    seen = set()
    for entry in re.findall(r"{{Zone inhabitant\|([^{}]+)}}", article):
        name, *params = entry.split("|")
        image = next((p.removeprefix("image=") for p in params if p.startswith("image=")), name + " render.png")
        if name in seen:
            issues.append(f"{scene}: repeated inhabitant {name}")
        seen.add(name)
        if name not in portraits:
            issues.append(f"{scene}: no eligible spawn for {name}")
        elif image not in portraits[name]:
            issues.append(f"{scene}: review {image} for {name}")
    return issues


def audit(db: sqlite3.Connection, bosses: dict[str, set[str]]) -> tuple[dict, list[str]]:
    issues = []
    report = {}
    lead_images = dict(re.findall(r"^\|(\w+)=([^\n]+)", (HUBS / "Zone photograph.wiki").read_text(), re.M))
    for scene, points in POINTS.items():
        page = db.execute("SELECT wiki_page_name FROM zones WHERE scene_name=?", (scene,)).fetchone()[0]
        article = (HUBS / (page + ".wiki")).read_text()
        if "{{Zone landmarks|" + scene + "}}" not in article:
            issues.append(f"{scene}: article does not use this map")
        issues.extend(check_item_links(db, scene, article))
        issues.extend(check_inhabitants(db, scene, article))
        render(db, scene)
        actors = [key.split("@")[0] for _, key, target, _ in points if target in BOSS_STOPS.get(scene, set())]
        issues.extend(coverage(scene, bosses[scene], actors))
        exits = [key for _, key, _, _ in points if key.startswith("zoneline:")]
        left, top, right, bottom = BOUNDS[scene]
        c, s = rotation(db, scene)
        inside = set()
        outside = []
        for key, x, z in db.execute(
            "SELECT stable_key,x,z FROM zone_line_connections WHERE scene=? AND is_usable=1 ORDER BY stable_key",
            (scene,),
        ):
            if left < c * x + s * z < right and top < s * x - c * z < bottom:
                inside.add(key)
            else:
                outside.append(key)
        # A second South Erenshor Road trigger is 380 units below zero.
        # Keep it in the audit until its accessibility has been established.
        unverified = inside & {"zoneline:brake:hidden:366.60:-380.00:782.40"}
        issues.extend(coverage(scene, inside - unverified, exits))
        if outside:
            print(f"{scene}: beyond map crop: {', '.join(outside)}")
        stops = {}
        for label, key, target, _ in points:
            x, z = location(db, scene, key)
            detail = {"position": [round(x, 2), round(z, 2)]}
            if key.startswith("character:"):
                actor = key.partition("@")[0]
                sql = """SELECT DISTINCT y,patrol_points,night_spawn,spawn_upon_quest_complete_stable_key,
                         trigger_item_stable_key,source_script FROM wiki_character_spawns
                         WHERE character_stable_key=? AND scene=? AND x=? AND z=? AND coalesce(spawn_chance,1)>0
                         ORDER BY 1,2,3,4,5,6"""
                detail["placements"] = [
                    {
                        k: v
                        for k, v in zip(("height", "patrol", "night", "quest", "item", "script"), row, strict=True)
                        if v
                    }
                    for row in db.execute(sql, (actor, scene, x, z))
                ]
                anchor = target[1:]
                matches = re.findall(
                    r'(?:<div id="'
                    + re.escape(anchor)
                    + r'"|\|id='
                    + re.escape(anchor)
                    + r'\|)([^\n]*(?:\n<div class="zg-name">[^\n]*)?)',
                    article,
                )
                if len(matches) != 1 or not re.search(re.escape(actor) + r"(?=[|}])", matches[0]):
                    issues.append(f"{scene}: verify caption and character for {label}")
            stops[key] = detail
        report[scene] = {
            "stops": stops,
            "outside": outside,
            **({"unverified": sorted(unverified)} if unverified else {}),
            "cover": lead_images[scene],
            "pictures": re.findall(r"(?:\[\[File:|\|image=)([^|}]+)", article),
        }
        print(f"{scene}: {len(actors)} bosses, {len(points) - len(exits) - len(actors)} places, {len(exits)} entrances")
    return report, issues


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, help="Write a new comparison file for manual review")
    parser.add_argument("--inventory", action="store_true", help="Include unreviewed scenes")
    args = parser.parse_args()
    bosses = defaultdict(set)
    with DatabaseConnection(DATABASE, read_only=True) as db:
        for row in CharacterRepository(db).get_zone_roster_spawns():
            if row["tier"] == "boss":
                bosses[str(row["zone"])].add(str(row["character"]))
    conn = sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True)
    try:
        roster = {}
        for scene, key, page in conn.execute(
            "SELECT scene_name,stable_key,wiki_page_name FROM zones "
            "WHERE wiki_page_name IS NOT NULL ORDER BY scene_name"
        ):
            roster[scene] = bosses[key]
            if args.inventory and scene not in POINTS:
                print(f"Pending {scene}: {page} ({len(roster[scene])} bosses)")
        report, issues = audit(conn, roster)
    finally:
        conn.close()
    if issues:
        raise SystemExit("\n".join(issues))
    candidate = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.candidate:
        with args.candidate.open("x") as f:
            f.write(candidate)
        return
    if candidate != SNAPSHOT.read_text():
        print(
            "".join(
                difflib.unified_diff(
                    SNAPSHOT.read_text().splitlines(True),
                    candidate.splitlines(True),
                    fromfile="reviewed",
                    tofile="export",
                )
            )
        )
        raise SystemExit("Review changed positions, patrols, conditions and photographs before updating the snapshot.")


if __name__ == "__main__":
    main()
