"""Report export evidence separately from reviewed wiki-dev character media."""

import argparse
import csv
import json
import re
import sqlite3
from pathlib import Path

from character_maps import sites
from character_profiles import DATABASE, FOLDER, REVIEW, ROOT

from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.characters import CharacterRepository


def records(db: sqlite3.Connection, selections: dict[str, str], articles: dict[str, str]):
    # Keep identities separate even when several wiki groups have the same title.
    groups = dict(
        db.execute("""SELECT group_key,min(member_stable_key) FROM character_deduplications
        WHERE is_wiki_generated=1 GROUP BY group_key""")
    )
    article_keys = {}
    for page, text in articles.items():
        key = re.search(r"^\|stablekey=(.+)$", text, re.M)
        if not key or key[1] in article_keys:
            raise ValueError(f"Check pilot identity for {page}")
        article_keys[key[1]] = page
    if missing := article_keys.keys() - set(groups.values()):
        raise ValueError(f"Unmatched profiles {missing}")
    evidence = {}
    for table, column in (
        ("character_dialogs", "character_stable_key"),
        ("quest_character_roles", "character_stable_key"),
        ("vendor_offers", "copy_stable_key"),
        ("character_attack_spells", "character_stable_key"),
        ("character_ae_events", "character_stable_key"),
        ("character_summons", "character_stable_key"),
        ("loot_drops", "character_stable_key"),
        ("character_faction_modifiers", "character_stable_key"),
    ):
        evidence[table] = dict(
            db.execute(
                f"SELECT d.group_key,count(*) FROM {table} t "
                f"JOIN character_deduplications d ON d.member_stable_key=t.{column} GROUP BY d.group_key"
            )
        )
    names = dict(db.execute("SELECT stable_key,wiki_page_name FROM characters"))
    conditions: dict[str, set[str]] = {}
    factions: dict[str, set[str]] = {}
    for group_id, scene, quest, faction in db.execute(
        """SELECT DISTINCT m.group_key,s.scene,q.wiki_page_name,c.my_world_faction_stable_key
           FROM character_deduplications m JOIN characters c ON c.stable_key=m.member_stable_key
           JOIN wiki_character_spawns s ON s.character_stable_key=c.stable_key
           LEFT JOIN quests q ON q.stable_key=s.spawn_upon_quest_complete_stable_key
           WHERE s.spawn_chance>0 OR s.spawn_chance IS NULL"""
    ):
        if quest:
            conditions.setdefault(group_id, set()).add(f"{scene} after {quest}")
        if faction:
            factions.setdefault(group_id, set()).add(f"{scene} {faction}")
    for group, key in sorted(groups.items(), key=lambda pair: pair[1]):
        page = article_keys.get(key)
        coords = sites(db, key)
        photo = locator = "unreviewed"
        if page:
            text = articles[page]
            photo = "environment" if 'class="cp-scene"' in text else "pending"
            locator = "site maps" if "|spawns|" in text else "locator" if "|terrain=" in text else "pending"
            if exception := REVIEW[page].get("map_exception"):
                locator = exception
            if (FOLDER / f"{page}.wiki").read_text().count('class="cp-scene"') != text.count('class="cp-scene"'):
                raise ValueError(f"Stale photo review for {page}")
        yield dict(
            key=key,
            title=page or names[key],
            pilot=bool(page),
            map_selection=selections.get(key, ""),
            positive_xz_sites=sum(map(len, coords.values())),
            scenes=" | ".join(coords),
            quest_gates=" | ".join(sorted(conditions.get(group, ()))),
            factions_by_scene=" | ".join(sorted(factions.get(group, ()))),
            embedded_map=locator,
            photo=photo,
            **{name: counts.get(group, 0) for name, counts in evidence.items()},
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="Consolidated wiki-dev character snapshot")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    state = json.loads(args.snapshot.read_text())
    if state["origin"] != "http://localhost:8088":
        raise ValueError("Expected local preview")
    articles = {}
    for title in REVIEW:
        change = state["changes"][title]
        if not change.get("written") or change.get("restored"):
            raise ValueError(f"Review applied revision of {title}")
        articles[title] = change["after"]
    scenes = set(json.loads((ROOT / "src/maps/src/lib/data/zone-positions.json").read_text()))
    with DatabaseConnection(DATABASE, read_only=True) as db:
        selections = CharacterRepository(db).get_map_selections(scenes)
    with sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True) as conn:
        rows = list(records(conn, selections, articles))
    with args.output.open("x", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "identities,", len(articles), "pilots")
    for row in rows:
        if row["pilot"]:
            print(row["title"], row["embedded_map"], row["photo"])


if __name__ == "__main__":
    main()
