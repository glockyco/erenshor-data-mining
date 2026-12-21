"""Build the wiki-dev faction reference from placed opponents and quest variants."""

import sqlite3
from collections import defaultdict
from pathlib import Path

# Existing pages keep their contributor prose. New articles have a reviewed source.
NEW_ARTICLES = {"Aquilimar Guild": Path(__file__).parent / "hubs/Aquilimar Guild.wiki"}
ARTICLES = frozenset(
    {
        *NEW_ARTICLES,
        "The Citizens of Erenshor",
        "The Children of Sivakaya",
        "The Solunarian Brotherhood",
        "The Citizens of Port Azure",
        "The Azure Guard",
        "Fernalla's Children",
        "The Citizens of Stowaway's Step",
        "The Followers of Evil",
        "The Followers of Good",
        "Ripper DeMerth",
        "Eldoth Molorai (Faction)",
        "Savannah Priel",
        "The Agents of The Wisp",
        "The Blades of Vitheo",
        "The Brackish Coast Nagaloks",
        "The Huntsmen",
        "The Necromancers of the Island Tomb",
        "The Nightmare Collective",
        "The Skyfolk",
        "The Torchbearers of Brax",
    }
)

DATA = "Module:Erenshor/Data/Standing"


def article(old, title=None):
    if title in NEW_ARTICLES:
        source = NEW_ARTICLES[title].read_text()
        if old is not None and old.strip() != source.strip():
            raise ValueError(f"Review existing text on {title}")
        return source
    if not old or "{{Faction\n" not in old:
        raise ValueError("Missing faction infobox, review the article")
    include = "{{Faction standing}}"
    if include in old:
        return old
    if "== Standing ==" in old or not old.startswith("Back to [[Factions]]"):
        raise ValueError("Review existing standing section or navigation")
    body = old.replace("Back to [[Factions]]", "[[Factions|← All factions]] · [[#Standing|Standing]]", 1)
    return body.rstrip() + "\n\n== Standing ==\n" + include + "\n"


def changes(db):
    factions = {
        key: (page, int(value))
        for key, page, value in db.execute(
            "select stable_key,wiki_page_name,default_value from factions where is_wiki_generated=1"
        )
    }
    if ARTICLES - {name for name, _ in factions.values()}:
        raise ValueError("Faction titles changed")
    by_page = defaultdict(lambda: defaultdict(dict))
    npcs = {x[0] for x in db.execute("select stable_key from characters where encounter_tier='npc'")}
    for kind, sql in [
        (
            "Quests",
            """SELECT q.wiki_page_name,v.resource_name,a.faction_stable_key,a.modifier_value
          FROM quests q JOIN quest_variants v ON v.quest_stable_key=q.stable_key
          LEFT JOIN quest_faction_affects a ON a.quest_variant_resource_name=v.resource_name
          WHERE q.is_wiki_generated=1 AND q.wiki_page_name IS NOT NULL
          AND coalesce(v.quest_desc,'') NOT LIKE '%PLACEHOLDER%'""",
        ),
        (
            "Kills",
            """SELECT DISTINCT c.wiki_page_name,c.stable_key,m.faction_stable_key,m.modifier_value
          FROM wiki_character_spawns s JOIN characters c ON c.stable_key=s.character_stable_key
          LEFT JOIN character_faction_modifiers m ON m.character_stable_key=c.stable_key
          WHERE c.wiki_page_name IS NOT NULL AND c.encounter_tier IN ('enemy','elite','boss','npc')
          AND (s.spawn_chance>0 OR s.is_directly_placed=1 OR s.source_script IS NOT NULL)""",
        ),
    ]:
        for page, variant, key, value in db.execute(sql):
            effects = by_page["NPC deaths" if variant in npcs else kind, page][variant]
            if value and key in factions:
                effects[factions[key][0]] = int(value)
    groups = defaultdict(set)
    for (kind, page), variants in by_page.items():
        # Promise only outcomes shared by every eligible copy of a page.
        common = set.intersection(*(set(v.items()) for v in variants.values()))
        for name, value in common:
            if name in ARTICLES:
                groups[name, kind, value, tuple(sorted(common - {(name, value)}))].add(page)
    result = {name: {"start": value, "rows": []} for name, value in factions.values() if name in ARTICLES}
    for (name, kind, value, other), sources in sorted(
        groups.items(), key=lambda g: (g[0][0], ("Quests", "Kills", "NPC deaths").index(g[0][1]), -g[0][2], g[0][3])
    ):
        result[name]["rows"].append(
            {
                "kind": kind,
                "amount": value,
                "sources": sorted(sources),
                "other": [{"page": f, "linked": f in ARTICLES, "amount": n} for f, n in other],
            }
        )
    return result


def load(path: Path):
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
        return changes(db)
