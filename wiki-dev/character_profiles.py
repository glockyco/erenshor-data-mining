"""Build the reviewed local article pilot from saved character fields and the matching export."""

import hashlib
import json
import re
import sqlite3
from pathlib import Path

import character_maps
import landmark_maps

from erenshor.application.wiki.generators.link_lists import format_chance, group_by_page_and_label
from erenshor.application.wiki_lua.zone_rosters import build_zone_roster_rows
from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.characters import CharacterRepository

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "wiki-dev/hubs/profiles"
DATABASE = ROOT / "variants/main/erenshor-main.sqlite"
REVIEW = json.loads((FOLDER / "review.json").read_text())
MODULE = "Module:Erenshor/Character profile"
FILES = {
    "Module:Erenshor/Data/VendorStock": ROOT / "variants/main/wiki/lua/Erenshor/Data/VendorStock.lua",
    "Module:Erenshor/VendorStock": ROOT / "wiki/modules/Erenshor/VendorStock.lua",
    "Module:Erenshor/Link": ROOT / "wiki/modules/Erenshor/Link.lua",
    "Template:Interactive map link": ROOT / "wiki/templates/Interactive map link.wiki",
    "Template:Article layout/styles.css": FOLDER.parent / "Article layout.css",
    MODULE: FOLDER / "Profile.lua",
    "Template:Character profile/styles.css": FOLDER / "Profile.css",
    "Template:Character profile": FOLDER / "Profile.wiki",
    "MediaWiki:Gadget-character-profile.js": FOLDER / "Profile.js",
}
DEFINITION = "MediaWiki:Gadgets-definition"
GADGET = "* character-profile[ResourceLoader|default|hidden|actions=view|namespaces=0]|character-profile.js"


def registration(old: str) -> str:
    lines = [line for line in old.splitlines() if not line.lstrip("* ").startswith("character-profile[")]
    return "\n".join([*lines, GADGET])


def terrain(key: str, selection: str) -> list[str]:
    db = sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True)
    try:
        # Two map markers can represent alternate copies in one physical place.
        if selection.startswith("marker:"):
            points = db.execute(
                "SELECT DISTINCT scene,x,z FROM map_character_spawns WHERE spawn_point_stable_key=?",
                (selection.removeprefix("marker:"),),
            ).fetchall()
        else:
            points = [(scene, x, z) for scene, sites in character_maps.sites(db, key).items() for x, z in sites]
        if len(points) != 1:
            raise ValueError(f"Ambiguous locator for {key}")
        scene, x, z = points[0]
        if scene not in landmark_maps.BOUNDS:
            bounds, coords = character_maps.project(db, scene, [(x, z)])
            u, v = coords[0].split(",")
            return [f"|terrain={character_maps.filename(scene, bounds)}", f"|x={u}", f"|y={v}"]
        left, top, right, bottom = landmark_maps.BOUNDS[scene]
        c, s = landmark_maps.rotation(db, scene)
        u, v = (c * x + s * z - left) / (right - left), (s * x - c * z - top) / (bottom - top)
        if not (0 < u < 1 and 0 < v < 1):
            raise ValueError(f"Marker outside terrain for {key}")
        fields = [f"|terrain={landmark_maps.filename(scene)}", f"|x={100 * u:.4f}", f"|y={100 * v:.4f}"]
        targets = [target for _, identity, target, _ in landmark_maps.POINTS[scene] if identity == key]
        if targets:
            (target,) = targets
            (page,) = db.execute("SELECT wiki_page_name FROM zones WHERE scene_name=?", (scene,)).fetchone()
            if not page or not target.startswith("#"):
                raise ValueError(f"Unresolved zone entry for {key}")
            fields.append(f"|zoneentry={page}{target}")
        return fields
    finally:
        db.close()


def rewards(repo: CharacterRepository, key: str, rates: str) -> str:
    if not rates:
        return ""
    drops = [d for d in repo.get_character_loot_drops(key) if d.item_link.page_title is not None]
    drops.sort(key=lambda d: (-d.drop_probability, d.item_link.display_name.lower(), str(d.item_link)))
    grouped = group_by_page_and_label(drops, lambda d: d.item_link)
    rows = []
    for group, entry in zip(grouped, rates.split("<br>"), strict=True):
        chances = [d.drop_probability for d in group]
        chance = format_chance(chances, decimals=1)
        link = str(group[0].item_link)
        prefix = f"{link} ({chance})"
        if not entry.startswith(prefix):
            raise ValueError(f"Review changed loot on {key}: {prefix} vs {entry}")
        note = entry.removeprefix(prefix)
        if bool(note) != any(d.item_unique for d in group):
            raise ValueError(f"Review inventory restriction on {key}: {entry}")
        quantities = {(d.quantity_min, d.quantity_max) for d in group}
        if len(quantities) != 1:
            raise ValueError(f"Review alternative quantities on {key}: {link}")
        low, high = quantities.pop()
        quantity = ""
        if low is not None and high is not None and high > 1:
            count = f"{low:g}" if low == high else f"{low:g}\u2013{high:g}"
            quantity = f" <small>({count})</small>"
        identity = ",".join(str(x) for x in sorted(set(chances)))
        rows.extend(
            [
                f'|- data-group="{identity}"',
                f'| <div class="cp-item">{link}{quantity}{note}</div>',
                f'| data-sort-value="{min(chances)}" | {chance}',
            ]
        )
    return "\n".join(
        [
            '<div class="cp-loot">',
            "== Drops ==",
            "Chance of at least one drop per kill. Numbers in parentheses show how many can drop."
            if any((d.quantity_max or 0) > 1 for d in drops)
            else "Chance per kill.",
            '{| class="wikitable sortable cp-rates"',
            "! Item !! Chance",
            *rows,
            "|}",
            "</div>",
        ]
    )


def encounter_levels(repo: CharacterRepository, key: str) -> str:
    """Preserve gaps and player scaling instead of extrapolating from one base level."""
    rows = build_zone_roster_rows([r for r in repo.get_zone_roster_spawns() if r["character"] == key])
    levels = set()
    scales = False
    for placements in rows.values():
        for placement in placements:
            if placement["scales"]:
                scales = True
            else:
                levels.update(range(int(str(placement["levelMin"])), int(str(placement["levelMax"])) + 1))
    runs: list[list[int]] = []
    for value in sorted(levels):
        if not runs or value > runs[-1][1] + 1:
            runs.append([value, value])
        else:
            runs[-1][1] = value
    labels = [str(lo) if lo == hi else f"{lo}\u2013{hi}" for lo, hi in runs]
    if scales:
        labels.append("Scales with player")
    return ", ".join(labels)


def has_single_position(key: str) -> bool:
    """Count eligible coordinates across copies before displaying a single position."""
    db = sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True)
    try:
        return (
            len(
                db.execute(
                    """SELECT DISTINCT s.scene, s.x, s.z
               FROM character_deduplications rep JOIN character_deduplications member USING (group_key)
               JOIN wiki_character_spawns s ON s.character_stable_key=member.member_stable_key
               WHERE rep.member_stable_key=? AND (s.spawn_chance IS NULL OR s.spawn_chance>0) LIMIT 2""",
                    (key,),
                ).fetchall()
            )
            == 1
        )
    finally:
        db.close()


def article(title: str, old: str) -> str:
    info = REVIEW[title]
    # Only replace an exact reviewed article. New contributor revisions require another read.
    if hashlib.sha256(old.encode()).hexdigest() != info["source"]:
        raise ValueError(f"Review current revision of {title} before replacing it")
    fields, prose = old.removeprefix("{{Character\n").split("\n}}", 1)
    args = dict(line.removeprefix("|").split("=", 1) for line in fields.splitlines())
    key = args["stablekey"]
    if info["article_key"] != key or info.get("map_key", key) != key:
        raise ValueError(f"Check article and map identity for {title}")
    content = (FOLDER / f"{title}.wiki").read_text().strip()
    if "{{Character spawn maps}}" in content:
        table = content.split('class="wikitable cp-sites', 1)[1].split("|}", 1)[0]
        rows = re.findall(r"^\| \[\[([^\]]+)\]\] \|\| (\d+) ", table, re.M)
        counts = {zone: int(count) for zone, count in rows}
        if len(rows) != len(counts):
            raise ValueError(f"Duplicate site rows for {key}")
        content = content.replace("{{Character spawn maps}}", character_maps.spawn_maps(key, counts))
    sections = re.findall(r"^== ([^=]+) ==$", content, re.M)
    lead, body = content.split("\n\n", 1)
    rates = args.pop("droprates")
    if rates:
        sections.append("Drops")
    args.update(role=info["role"], sections=";".join(sections))
    if '<div class="cp-scene">' in content:
        args["illustrated"] = "yes"
    if args["coordinates"] and has_single_position(key):
        x, _, z = args["coordinates"].split(" x ")
        args["position"] = f"X {float(x):.0f}, Z {float(z):.0f}"
    if "Locations" in sections:
        args["locations"] = "yes"
    if "Abilities" in sections:
        args["abilities"] = "yes"
    header = ["{{Character profile", *(f"|{k}={v}" for k, v in args.items() if v)]
    with DatabaseConnection(DATABASE, read_only=True) as db:
        repo = CharacterRepository(db)
        scenes = set(json.loads((ROOT / "src/maps/src/lib/data/zone-positions.json").read_text()))
        levels = encounter_levels(repo, key)
        if levels:
            header.append(f"|encounterlevels={levels}")
        selection = repo.get_map_selections(scenes).get(key)
        if selection and info.get("terrain"):
            header.extend(terrain(key, selection))
        loot = rewards(repo, key, rates)
    categories = re.findall(r"^\[\[Category:.*?\]\]", prose, re.M)
    directory = "NPCs" if args["type"] == "NPC" else "Enemies"
    return "\n".join(
        [
            "__NOTOC__",
            '<div class="cp-profile">',
            *header,
            "}}",
            '<div class="cp-lead">',
            lead,
            "</div>",
            '<div class="cp-body">',
            body,
            "</div>",
            loot,
            '<div class="cp-notes"><references /></div>' if "<ref>" in loot else "",
            f'<div class="cp-bottom">[[{directory}]] · [[Zones]] · [[Quests]]</div>',
            "</div>",
            *categories,
        ]
    ).strip()
