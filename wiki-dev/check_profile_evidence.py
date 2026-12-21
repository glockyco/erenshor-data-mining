"""Flag game changes that invalidate reviewed character prose and quest tables."""

import re
import sqlite3
from collections import Counter

from character_profiles import DATABASE, FOLDER

from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.item_public_view import ItemPublicViewRepository


def handins(db: sqlite3.Connection) -> None:
    items = Counter()
    for quest, item, quantity in db.execute(
        """SELECT q.wiki_page_name,i.wiki_page_name,r.quantity
           FROM quests q JOIN quest_variants v ON v.quest_stable_key=q.stable_key
           JOIN quest_required_items r ON r.quest_variant_resource_name=v.resource_name
           JOIN items i ON i.stable_key=r.item_stable_key
           WHERE q.stable_key IN ('quest:thelifeflame','quest:thedarkflame')
           OR EXISTS (SELECT 1 FROM quest_completion_sources s WHERE s.quest_stable_key=q.stable_key
           AND s.method='item_turnin' AND s.source_stable_key='character:guard captain azure')"""
    ):
        items[quest, item] += quantity
    listed = Counter()
    for row in (FOLDER / "Captain Kilkay.wiki").read_text().splitlines():
        if row.startswith("| ") and " || " in row:
            materials, quest = row.split(" || ")
            name = quest.split("[[")[1].split("]]")[0].split("|")[0]
            for item in re.findall(r"\{\{ItemLink\|([^|}]+)", materials):
                listed[name, item] += 1
    summoning = (FOLDER / "The Abomination.wiki").read_text().split('class="wikitable cp-braziers"')[1].split("|}")[0]
    names = re.findall(r"\[\[([^]]+)\]\]", summoning)
    columns = [line for line in summoning.split("|-")[-1].splitlines() if line.startswith("| ")]
    for name, column in zip(names, columns, strict=True):
        for link in column[2:].split("<br>"):
            item = link[2:-2].split("|")[1]
            count = re.search(r"×(\d+)", link)
            listed[name, item] += int(count[1]) if count else 1
    if listed != items:
        raise ValueError(f"Review hand-ins. Missing {items - listed}, unexpected {listed - items}")


def profile_details(db: sqlite3.Connection) -> None:
    gates = db.execute(
        """SELECT DISTINCT c.wiki_page_name,q.wiki_page_name
           FROM wiki_character_spawns s JOIN characters c ON c.stable_key=s.character_stable_key
           LEFT JOIN quests q ON q.stable_key=s.spawn_upon_quest_complete_stable_key
           WHERE s.scene='ShiveringStep' AND c.wiki_page_name IN ('Kio the Darkbringer','Ghost of Plaxitheris')
           AND s.spawn_chance>0 ORDER BY 1"""
    ).fetchall()
    if gates != [("Ghost of Plaxitheris", "Find The Hider"), ("Kio the Darkbringer", "Changing the Lighthouse")]:
        raise ValueError(f"Review Shivering Step quest gates: {gates}")
    factions = db.execute(
        """SELECT DISTINCT s.scene,c.my_world_faction_stable_key
           FROM wiki_character_spawns s JOIN characters c ON c.stable_key=s.character_stable_key
           WHERE c.wiki_page_name='Azure Guard' AND s.spawn_chance>0 ORDER BY 1"""
    ).fetchall()
    if factions != [
        ("Azure", "faction:azureguard"),
        ("Brake", "faction:azurecitizens"),
        ("FernallaField", "faction:azureguard"),
        ("SaltedStrand", "faction:azurecitizens"),
    ]:
        raise ValueError(f"Check Azure Guard membership by scene: {factions}")
    timers = db.execute(
        """SELECT scene,round(spawn_delay_1),round(spawn_delay_4),count(*),sum(spawn_chance=100)
           FROM wiki_character_spawns WHERE character_stable_key='character:forest minotaur  lego'
           AND spawn_chance>0 GROUP BY 1,2,3 ORDER BY 1"""
    ).fetchall()
    if timers != [("Loomingwood", 550, 306, 21, 4), ("Malaroth", 550, 306, 2, 0)]:
        raise ValueError(f"Review legionnaire timing and guaranteed spawns: {timers}")
    greetings = db.execute(
        """SELECT DISTINCT c.dialog_text FROM character_dialogs c JOIN wiki_character_spawns s
           ON s.character_stable_key=c.character_stable_key
           WHERE s.furniture_item_stable_key IN ('item:furniture - wood vendor','item:furniture - stone vendor')"""
    ).fetchall()
    if greetings != [("... *it does not speak*",)]:
        raise ValueError(f"Review pocket vendor dialogue: {greetings}")
    for source in FOLDER.glob("*.wiki"):
        text = source.read_text()
        if "{{Character spawn maps}}" in text and "full party" not in text:
            raise ValueError(f"Missing party size on {source}")


def encounters(db: sqlite3.Connection) -> None:
    spawns = db.execute(
        """SELECT z.scene_name, count(distinct s.spawn_point_stable_key), min(s.spawn_chance),
                  max(s.spawn_chance), round(min(s.spawn_delay_4)/60), round(max(s.spawn_delay_4)/60)
           FROM wiki_character_spawns s JOIN zones z ON z.stable_key=s.zone_stable_key
           WHERE s.character_stable_key='character:sylvan giant' AND s.spawn_chance>0 GROUP BY 1 ORDER BY 1"""
    ).fetchall()
    if spawns != [("FernallaField", 13, 1, 1, 5, 5), ("Silkengrass", 1, 25, 25, 4, 4)]:
        raise ValueError(f"Review giant maps and respawn table: {spawns}")
    effects = db.execute(
        """SELECT s.wiki_page_name,s.target_damage>0,s.movement_speed<0,s.root_target,s.spell_duration_in_ticks>0
           FROM character_attack_spells a JOIN spells s ON s.stable_key=a.spell_stable_key
           WHERE a.character_stable_key='character:sylvan giant' ORDER BY 1"""
    ).fetchall()
    if effects != [("Biting Vines", 1, 1, 0, 1), ("Tangle", 0, 0, 1, 1)]:
        raise ValueError(f"Review giant combat advice: {effects}")
    placements = db.execute(
        """SELECT DISTINCT s.scene,s.character_stable_key FROM wiki_character_spawns s
           JOIN characters c ON c.stable_key=s.character_stable_key
           WHERE c.wiki_page_name='A Skeleton Soldier' AND s.spawn_chance>0"""
    ).fetchall()
    if set(placements) != {(scene, "character:skeleton soldier") for scene in ("Bonepits", "Brake", "Vitheo")}:
        raise ValueError(f"Review Skeleton Eye locations: {placements}")


def drops() -> None:
    with DatabaseConnection(DATABASE, read_only=True) as db:
        sources = ItemPublicViewRepository(db).sources_from_copies(("character:skeleton soldier",))
        (eye,) = [s for s in sources if s.kind == "character_drop" and s.item_stable_key == "item:gen - skeleton eye"]
        if eye.conditions or eye.probability_basis != "per_kill" or eye.quantity_max != 1:
            raise ValueError(f"Review Skeleton Eye eligibility: {eye}")


def mathers(db: sqlite3.Connection) -> None:
    camp = db.execute(
        """SELECT DISTINCT scene,night_spawn,round(x),round(z) FROM wiki_character_spawns
        WHERE character_stable_key='character:yarren mathers' AND spawn_chance>0"""
    ).fetchall()
    if camp != [("Vitheo", 1, 415, 129)]:
        raise ValueError(f"Review Yarren's camp and locator: {camp}")
    page = (FOLDER / "Yarren Mathers.wiki").read_text()
    for part in ("", "2", "3"):
        [(reply, repeat)] = db.execute(
            "SELECT dialog_on_success,disable_text FROM quest_variants WHERE quest_stable_key=?",
            ("quest:mathersdemise" + part,),
        )
        for text in [reply] if part else [reply, repeat]:
            if not text.strip() or text.strip() not in page:
                raise ValueError(f"Review Yarren's dialogue for Mathers {part or '1'}")
    required = db.execute(
        """SELECT v.quest_stable_key,r.item_stable_key,r.quantity FROM quest_variants v
        JOIN quest_required_items r ON v.resource_name=r.quest_variant_resource_name
        WHERE v.quest_stable_key IN ('quest:mathersdemise2','quest:mathersdemise3')
        ORDER BY 1,2"""
    ).fetchall()
    expected = [("quest:mathersdemise" + ("2" if i <= 4 else "3"), f"item:gen - cod - pg {i}", 1) for i in range(1, 9)]
    if required != expected:
        raise ValueError(f"Review the two sets of passages: {required}")
    jaws = {"aeiros", "astorim", "balthom", "karsith", "orinthar", "vextral"}
    regular = {"acolyte", "prioress"}
    for i, sources in enumerate(
        [regular, regular, {"acceptor"}, {"ecclesiarch", "soldier of sivakaya"}, jaws, jaws, jaws, jaws], 1
    ):
        rows = db.execute(
            """SELECT DISTINCT character_stable_key,zone FROM loot_drops
            WHERE item_stable_key=? AND drop_probability>0 AND source_component_is_enabled""",
            (f"item:gen - cod - pg {i}",),
        ).fetchall()
        if set(rows) != {("character:" + name, "Jaws" if i > 4 else "Blacksalt Strand") for name in sources}:
            raise ValueError(f"Review passage {i} sources: {rows}")


if __name__ == "__main__":
    with sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True) as connection:
        mathers(connection)
        handins(connection)
        encounters(connection)
        profile_details(connection)
    drops()
    print("PASS Mathers, hand-ins, flame ingredients, Sylvan Giant, Skeleton Eye, respawns and vendor dialogue")
