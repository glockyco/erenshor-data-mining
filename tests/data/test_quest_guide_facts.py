"""The guide states the quest facts of the clean database, for quests whose facts it once got wrong."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:
    from pathlib import Path

    from erenshor.application.guide.graph import EntityGraph

pytestmark = pytest.mark.production


@pytest.fixture(scope="module")
def guide(graph: EntityGraph) -> dict[str, Any]:
    from erenshor.application.guide.compiler import compile_graph
    from erenshor.application.guide.mod_writer import build_mod_guide

    return build_mod_guide(graph, compile_graph(graph))


@pytest.fixture(scope="module")
def quests(guide: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {quest["stable_key"]: quest for quest in guide["quests"]}


def test_only_a_trade_pays_experience(quests: dict[str, dict[str, Any]]) -> None:
    # A shout finishes Awakening Azynthi, whose resource is set up with 250 experience.
    assert quests["quest:awakeningazynthi"]["rewards"]["xp"] == 0
    assert quests["quest:a hermit's request"]["rewards"]["xp"] > 0
    for quest in quests.values():
        methods = {completion["method"] for completion in quest.get("completion", [])}
        if "item_turnin" not in methods:
            rewards = quest["rewards"]
            assert (rewards["xp"], rewards["gold"]) == (0, 0), quest["stable_key"]
            assert not {"item_name", "items", "also_completes"} & rewards.keys(), quest["stable_key"]


@pytest.mark.parametrize(
    ("quest", "zone", "steps"),
    [
        (
            "quest:jawsseen",
            "zone:jaws",
            [("complete_quest", "quest:jawsentry"), ("event", "zone:jaws")],
        ),
        (
            "quest:bellwain",
            "zone:summerevent",
            [("collect", "item:quest - rainbow flint"), ("event", "zone:summerevent")],
        ),
    ],
)
def test_scripted_events_say_how_to_finish(
    quests: dict[str, dict[str, Any]], quest: str, zone: str, steps: list[tuple[str, str]]
) -> None:
    entry = quests[quest]
    assert [(source["method"], source["source_stable_key"]) for source in entry["completion"]] == [("scripted", zone)]
    assert [(step["action"], step["target_key"]) for step in entry["steps"]] == steps
    assert entry["rewards"]["xp"] == 0


def test_a_dying_wish_part_three_names_part_two_and_the_line_that_stays_open(
    guide: dict[str, Any], quests: dict[str, dict[str, Any]]
) -> None:
    entry = quests["quest:sepulcher3"]
    assert [(p["quest_key"], "item" in p, "alternative" in p) for p in entry["prerequisites"]] == [
        ("quest:sepulcher2", False, False)
    ]
    # "Elwio" hands over the key and stops working while the player carries it. "sadness" always works.
    elwio, sadness = entry["acquisition"]
    assert (elwio["keyword"], sadness["keyword"]) == ("Elwio", "sadness")
    assert guide["_conditions"][elwio["condition"]] == [
        [{"kind": "item_not_held", "ref": "item:key - traitor's hall key"}]
    ]
    assert "condition" not in sadness


def test_kios_papers_closes_while_the_player_carries_the_papers(
    guide: dict[str, Any], quests: dict[str, dict[str, Any]]
) -> None:
    (start,) = quests["quest:kio's papers"]["acquisition"]
    ((atom,),) = guide["_conditions"][start["condition"]]
    assert atom == {"kind": "item_not_held", "ref": "item:gen - deportation papers"}
    assert guide["_gate_items"][atom["ref"]]["game_id"]


@pytest.mark.parametrize(
    ("quest", "method", "item"),
    [
        ("quest:shiver-torch", "talk", "item:gen - shivering belt lamp"),
        ("quest:shiver-hider", "talk", "item:gen - instructions for warmth"),
        ("quest:a way to erenshor", "talk", "item:gen - beta test note"),
    ],
)
def test_a_talk_that_hands_over_an_item_finishes_nothing_while_the_player_carries_it(
    guide: dict[str, Any], quests: dict[str, dict[str, Any]], quest: str, method: str, item: str
) -> None:
    (ending,) = [entry for entry in quests[quest]["completion"] if entry["method"] == method]
    (group,) = guide["_conditions"][ending["condition"]]
    assert {"kind": "item_not_held", "ref": item} in group


def test_a_prerequisite_names_an_item_only_if_its_quest_hands_it_out(
    guide: dict[str, Any], quests: dict[str, dict[str, Any]]
) -> None:
    named = [
        (quest["display_name"], entry["quest_name"], entry["item"], quests[entry["quest_key"]].get("rewards", {}))
        for quest in guide["quests"]
        for entry in quest.get("prerequisites") or []
        if "item" in entry
    ]

    assert named
    assert [entry[:3] for entry in named if entry[2] != entry[3].get("item_name")] == []


def test_quests_without_an_ending_say_so_and_promise_nothing(quests: dict[str, dict[str, Any]]) -> None:
    entry = quests["quest:inteltokilkay3"]
    assert entry["cannot_complete"] is True
    for quest in quests.values():
        assert quest.get("cannot_complete", False) == (not quest.get("completion")), quest["stable_key"]
        if quest.get("cannot_complete"):
            assert quest["rewards"] == {"xp": 0, "gold": 0}, quest["stable_key"]


def test_aragath_offers_a_second_way_instead_of_requiring_the_gems(quests: dict[str, dict[str, Any]]) -> None:
    alternatives: dict[int | None, set[str]] = {}
    for prerequisite in quests["quest:aragath"]["prerequisites"]:
        alternatives.setdefault(prerequisite.get("alternative"), set()).add(prerequisite["quest_key"])
    assert alternatives == {
        1: {"quest:aragath2"},
        2: {"quest:soulgemleah", "quest:soulgemposta", "quest:soulgemrevid", "quest:soulgemstalzo"},
    }


def test_backup_copies_of_characters_stay_out_of_the_quests(quests: dict[str, dict[str, Any]]) -> None:
    named = {
        source["source_stable_key"]
        for quest in quests.values()
        for source in (*quest.get("acquisition", []), *quest.get("completion", []))
    }
    assert "character:leyor m'chante" in named
    assert "character:leyor m'chante bkp" not in named


def _placements(guide: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    return [(character, spawn) for character, spawns in guide["_character_spawns"].items() for spawn in spawns]


def test_each_note_that_a_step_reads_says_where_to_get_it(quests: dict[str, dict[str, Any]]) -> None:
    reads = [
        (quest["stable_key"], step)
        for quest in quests.values()
        for step in quest.get("steps", [])
        if step["action"] == "read"
    ]
    assert len(reads) > 10
    assert [(quest, step["target_name"]) for quest, step in reads if not step.get("sources")] == []


def test_reading_an_item_never_needs_a_second_step_unless_it_is_handed_in(quests: dict[str, dict[str, Any]]) -> None:
    for quest in quests.values():
        read = {step["target_key"] for step in quest.get("steps", []) if step["action"] == "read"}
        handed_in = {item["item_stable_key"] for item in quest.get("required_items", []) if "use_keys" in item}
        collected = {step["target_key"] for step in quest.get("steps", []) if step["action"] == "collect"}
        assert read & collected <= handed_in, quest["stable_key"]


def test_only_a_dialog_start_is_a_talk_step(quests: dict[str, dict[str, Any]]) -> None:
    ritual = quests["quest:stowawayritualcomplete"]
    assert [start["method"] for start in ritual["acquisition"]] == ["partial_turnin"]
    assert "Lucian Revald" in next(step["hint"] for step in ritual["steps"] if step["action"] == "collect")
    for quest in quests.values():
        silent = {
            start["source_stable_key"] for start in quest.get("acquisition", []) if start["method"] == "partial_turnin"
        }
        talks = {step["target_key"] for step in quest.get("steps", []) if step["action"] == "talk"}
        assert not silent & talks, quest["stable_key"]


def test_claiming_the_reliquary_ends_only_with_the_fiend(
    guide: dict[str, Any], quests: dict[str, dict[str, Any]]
) -> None:
    # The quest names no item of the planning table any more, so the table has a field of its own.
    assert guide["_planning_table"]["scene"] == "Reliquary"
    (step,) = quests["quest:claimreliquary"]["steps"]
    assert (step["action"], step["target_key"]) == ("kill", "character:reliquary fiend")
    assert step["hint"].startswith("Attack it first.")


def test_no_source_is_the_auction_house(guide: dict[str, Any]) -> None:
    assert guide["_sources"]
    assert not [key for key, source in guide["_sources"].items() if source["kind"] == "auction_house"]


def test_creatures_that_need_a_worn_item_say_which(guide: dict[str, Any]) -> None:
    lens = "item:gen - watcher's lens"
    assert guide["_gate_items"][lens]["sources"]
    spectres = [
        source
        for source in guide["_sources"].values()
        if (source.get("source_key") or "").endswith("sivakayan spectre") and source["kind"] == "character_drop"
    ]
    assert len({source["source_key"] for source in spectres}) == 5
    for source in spectres:
        assert source["instruction"] == (
            "Wear the Watcher's Lens in a cosmetic slot and enter different zones."
            f" About 1 time in 10, a {source['name']} appears."
            " That never happens in Bellwain Island, Island Tomb, Port Azure, Shivering Step, Shivering Tomb"
            " and Stowaway's Step."
        )
        assert any(
            atom["predicate"] == "item_worn" and atom["reference_stable_key"] == lens for atom in source["conditions"]
        )


def test_the_arcane_headmaster_needs_the_worn_pin(guide: dict[str, Any]) -> None:
    pin = "item:charm - 5 - pupil's pin"
    (spawn,) = guide["_character_spawns"]["character:arcane headmaster"]
    assert guide["_conditions"][spawn["condition"]] == [[{"kind": "item_worn", "ref": pin}]]
    assert guide["_gate_items"][pin]["sources"]


def test_characters_that_only_a_death_brings_wait_for_it(
    guide: dict[str, Any], quests: dict[str, dict[str, Any]], main_clean_db: Path
) -> None:
    with sqlite3.connect(main_clean_db) as conn:
        only_deaths = {
            row[0]
            for row in conn.execute(
                "SELECT character_stable_key FROM character_summons GROUP BY 1"
                " HAVING MIN(summon) = 'defeated' AND MAX(summon) = 'defeated'"
            )
        }
    assert "character:fernalla's wish - 1" in only_deaths
    for character in only_deaths:
        for spawn in guide["_character_spawns"][character]:
            groups = guide["_conditions"][spawn["condition"]]
            assert all(any(atom["kind"] == "encounter_won" for atom in group) for group in groups), character
    for part in (1, 2, 3):
        steps = quests[f"quest:sepulcher{part}"]["steps"]
        assert {"First defeat A Protected Memory. A Dying Wish appears afterwards."} == {
            step["hint"] for step in steps if step["target_type"] == "character"
        }


def test_item_routes_reach_every_zone_that_a_step_visits(
    guide: dict[str, Any], quests: dict[str, dict[str, Any]]
) -> None:
    routes = {(route["scene"], route["destination_zone_key"]): route for route in guide["_item_routes"]}
    assert set(routes) == {("Azynthi", "zone:azynthiclear"), ("AzynthiClear", "zone:azynthi")}
    for route in routes.values():
        assert guide["_conditions"][route["condition"]] == [[{"kind": "item_held", "ref": route["item"]}]]
        assert guide["_gate_items"][route["item"]]["sources"]
    reached = {line.get("destination_zone_key") for line in guide["_zone_lines"]} | {key for _, key in routes}
    reached |= {line for line, context in guide["_zone_line_destination_contexts"].items() if context}
    visited = {
        step["target_key"] for quest in quests.values() for step in quest.get("steps", []) if step["action"] == "travel"
    }
    assert "zone:azynthi" in visited
    assert visited <= reached


def test_quests_are_as_hard_as_their_hardest_unavoidable_part(quests: dict[str, dict[str, Any]]) -> None:
    levels = {key: quest.get("level_estimate", {}).get("recommended", 0) for key, quest in quests.items()}
    by_name = {quest["display_name"]: levels[key] for key, quest in quests.items()}
    # A follow-up quest never counts, and a bounty on a friendly character is as hard as that character.
    assert by_name["The Mathers' Demise"] == 18
    assert by_name["A Bounty on Ripper DeMerth"] == 38
    checked = 0
    for key, quest in quests.items():
        several = len({item.get("variant_key") for item in quest.get("required_items", [])}) > 1
        for step in quest.get("steps", []):
            if "or_group" in step or (several and "requirement_variant" in step):
                continue
            if step["action"] in {"kill", "collect"} and (level := step.get("level_estimate", {}).get("recommended")):
                assert levels[key] >= level, (quest["display_name"], step["description"])
                checked += 1
        endings = quest.get("completion", [])
        if endings and all(ending["method"] == "chain" for ending in endings):
            assert levels[key] >= min(levels[ending["source_stable_key"]] for ending in endings), quest["display_name"]
    assert checked > 150


def test_each_character_step_names_a_zone_of_its_character(
    guide: dict[str, Any], quests: dict[str, dict[str, Any]]
) -> None:
    names = {zone["display_name"] for zone in guide["_zone_lookup"].values()}
    by_scene = {scene: zone["display_name"] for scene, zone in guide["_zone_lookup"].items()}
    checked = 0
    for quest in quests.values():
        for step in quest.get("steps", []):
            if step["target_type"] != "character":
                continue
            assert step["zone_name"] in names, (quest["display_name"], step["description"])
            scenes = {spawn["scene"] for spawn in guide["_character_spawns"].get(step["target_key"], [])}
            if scenes:
                assert step["zone_name"] in {by_scene[scene] for scene in scenes}, step["description"]
                checked += 1
    assert checked > 250


def test_rewards_use_names_once_and_promise_only_what_the_quest_opens(
    guide: dict[str, Any], quests: dict[str, dict[str, Any]]
) -> None:
    names = {quest["display_name"] for quest in quests.values()}
    db_names = {quest["db_name"] for quest in quests.values()} - names
    for quest in quests.values():
        rewards = quest["rewards"]
        assert set(rewards.get("also_completes", [])) <= names
        for field in ("unlocked_zone_lines", "unlocked_characters"):
            shown = [json.dumps(entry, sort_keys=True) for entry in rewards.get(field, [])]
            assert len(shown) == len(set(shown)), quest["display_name"]
            for entry in rewards.get(field, []):
                assert not set(entry.get("co_requirements", [])) & db_names, quest["display_name"]
    assert quests["quest:claimreliquary"]["rewards"]["unlocked_zone_lines"] == [
        {"from_zone": "Port Azure", "to_zone": "Reliquary Hall"}
    ]
    by_name = {quest["display_name"]: quest["rewards"] for quest in quests.values()}
    assert "Island Tomb" not in {line["to_zone"] for line in by_name["Stand, Angel!"]["unlocked_zone_lines"]}
    (abomination,) = by_name["The Dark Flame"]["unlocked_characters"]
    assert abomination["co_requirements"] == ["The Life Flame"]


def test_a_greeting_for_one_class_says_so(quests: dict[str, dict[str, Any]]) -> None:
    limited = {
        (quest["display_name"], tuple(step["classes"]))
        for quest in quests.values()
        for step in quest.get("steps", [])
        if "classes" in step
    }
    assert limited == {("Faerie Dust for Nylith Valorro", ("Arcanist",))}


def test_items_that_come_back_and_quests_that_repeat(quests: dict[str, dict[str, Any]]) -> None:
    returning = {
        quest["display_name"] for quest in quests.values() if any(s.get("gives_back") for s in quest.get("steps", []))
    }
    assert returning == {
        "Bellwain's Lost Letters (Captain Bellwain)",
        "Repairing Orion's Ring",
        "The Captive Artisan (Ripper)",
        "The Eldrich Crystal",
        "The Legend of Wishlan",
        "The Loss Stone",
        "The Secrets of Creation (To Lucian)",
    }
    # Only a trade finishes a quest again.
    for quest in quests.values():
        if quest["flags"]["repeatable"]:
            assert "item_turnin" in {ending["method"] for ending in quest["completion"]}, quest["display_name"]
    single = {quest["display_name"] for quest in quests.values() if not quest["flags"]["repeatable"]}
    assert {"The Riftstone", "The Tragedy at Goodsoil", "A Gift for Fernalla", "Passage off the Island"} <= single


def test_sources_say_what_the_player_pays(guide: dict[str, Any]) -> None:
    kinds: dict[str, list[dict[str, Any]]] = {}
    for source in guide["_sources"].values():
        kinds.setdefault(source["type"], []).append(source)
    assert kinds["crafting"]
    assert kinds["vendor"]
    assert all(source["fuel"] for source in kinds["crafting"])
    assert [source["item_stable_key"] for source in kinds["vendor"] if "price" not in source] == []


def test_characters_whose_death_costs_standing_say_with_whom(guide: dict[str, Any]) -> None:
    losses = {
        source["source_key"]: source.get("standing_loss")
        for source in guide["_sources"].values()
        if source["type"] == "drop"
    }
    assert losses["character:ripper demerth"] == ["Ripper DeMerth", "The Citizens of Erenshor"]
    assert losses["character:larviso poltir:loomingwood:323.78:29.25:429.23"]
    assert losses["character:shiverman"] is None
    # Three factions like these kills and one dislikes them as much.
    for name in ("elizah vernor", "thella steepleton", "cerynth duskveil", "myrre morrigane", "rose darkcrystal"):
        kills = [loss for key, loss in losses.items() if key.startswith(f"character:{name}")]
        assert kills, name
        assert not any(kills), name
    marked = sum(loss is not None for loss in losses.values())
    assert 20 < marked < len(losses) / 4


def test_enemies_name_the_faction_that_decides_whether_they_attack(guide: dict[str, Any]) -> None:
    drops = {source["source_key"]: source for source in guide["_sources"].values() if source["type"] == "drop"}

    def peaceful(key: str) -> bool:
        return "faction" in drops[key] and guide["_standings"][drops[key]["faction"]] > 0

    # A kill that costs no standing doesn't make a townsperson an enemy.
    for key in ("thella steepleton:azure:242.54:27.97:315.61", "arbant sparrow", "lexant crowsilk", "malthor sageleaf"):
        assert peaceful(f"character:{key}"), key
    # A good faction calms a character that is hostile by nature, and a bad one sets a human on the player.
    assert peaceful("character:crypt keeper")
    for name in ("spark beetle hatchling", "wolf grey", "warder of flame"):
        assert not peaceful(f"character:{name}"), name
    # Nobody who costs standing starts out as an enemy.
    assert all(peaceful(key) for key, source in drops.items() if source.get("standing_loss"))


def _dead_spawn_points(scene: Path) -> set[str]:
    """Read the spawn points that nothing ever switches on from the scene file itself."""
    text = scene.read_text(encoding="utf-8", errors="replace")
    if "canSpawn: 0" not in text:
        return set()
    bodies = dict(re.findall(r"^--- !u!\d+ &(-?\d+)[^\n]*\n(.*?)(?=^--- |\Z)", text, re.M | re.S))

    def reference(body: str, field: str) -> str:
        found = re.search(rf"^  {field}: \{{fileID: (-?\d+)", body, re.M)
        assert found, field
        return found[1]

    def vector(body: str, field: str) -> list[float]:
        found = re.search(rf"^  {field}: \{{(.*?)\}}", body, re.M)
        assert found, field
        return [float(part.split(":")[1]) for part in found[1].split(",")]

    transforms = {
        reference(body, "m_GameObject"): body
        for body in bodies.values()
        if body.startswith(("Transform:", "RectTransform:")) and "m_LocalPosition" in body
    }

    def position(transform: str) -> list[float]:
        place = vector(transform, "m_LocalPosition")
        while (parent := reference(transform, "m_Father")) != "0":
            transform = bodies[parent]
            place = [a * b for a, b in zip(place, vector(transform, "m_LocalScale"), strict=True)]
            *axis, w = vector(transform, "m_LocalRotation")
            twist = [2 * part for part in _cross(axis, place)]
            place = [
                p + w * t + c + o
                for p, t, c, o in zip(
                    place, twist, _cross(axis, twist), vector(transform, "m_LocalPosition"), strict=True
                )
            ]
        return place

    dead = set()
    for key, body in bodies.items():
        if "\n  canSpawn: 0\n" not in body or reference(body, "SpawnUponQuestComplete") != "0":
            continue
        own = reference(body, "m_GameObject")
        # An event script that switches the point on holds it in one of its fields.
        if any(
            f"{{fileID: {key}}}" in other
            for name, other in bodies.items()
            if name != own and other.startswith("MonoBehaviour:")
        ):
            continue
        dead.add(f"spawn:{scene.stem.lower()}:" + ":".join(f"{part:.2f}" for part in position(transforms[own])))
    return dead


def _cross(a: list[float], b: list[float]) -> list[float]:
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def test_only_placements_that_can_spawn_are_exported(
    guide: dict[str, Any], main_raw_db: Path, main_scenes: Path
) -> None:
    dead = set().union(*map(_dead_spawn_points, sorted(main_scenes.glob("*.unity"))))
    with sqlite3.connect(main_raw_db) as conn:
        known = {row[0] for row in conn.execute("SELECT StableKey FROM SpawnPoints")}
        never = set(
            conn.execute(
                "SELECT CharacterStableKey, SpawnPointStableKey FROM SpawnPointCharacters"
                " GROUP BY 1, 2 HAVING max(SpawnChance) = 0"
            )
        )
    exported = {(character, spawn["stable_key"]) for character, spawn in _placements(guide)}
    assert len(never) > 50
    assert not never & exported
    # The check reads the right places, and all of them are points the export knows.
    assert "spawn:rockshade:452.90:85.15:875.30" in dead
    assert len(dead & known) > 40
    # An empty condition never holds, so the mod treats the place as closed for good.
    open_places = {
        spawn["stable_key"]
        for _, spawn in _placements(guide)
        if "condition" not in spawn or guide["_conditions"][spawn["condition"]]
    }
    assert not dead & open_places
    assert all(0 < spawn.get("spawn_chance", 100) <= 100 for _, spawn in _placements(guide))


def test_placements_say_when_an_event_in_the_zone_brings_the_creature(guide: dict[str, Any]) -> None:
    appears: dict[str, set[str | None]] = {}
    for character, spawn in _placements(guide):
        appears.setdefault(character, set()).add(spawn.get("appears"))
    assert appears["character:shiverman"] == appears["character:golden spirit"] == {"trigger"}
    waiting = {
        key.split(":")[1].split(" (")[0]
        for key, kinds in appears.items()
        if kinds == {"script"} and ("ripperportal" in key or "malignant" in key)
    }
    assert waiting == {"shambler", "malignant dream"}
    assert appears["character:arcane headmaster"] == {None}


def test_the_guards_of_eldoth_molorai_need_his_key(guide: dict[str, Any]) -> None:
    behind = [
        spawn
        for _, spawn in _placements(guide)
        if spawn["scene"] == "AzynthiClear" and 589 < spawn["x"] < 613 and spawn["y"] > 109 and 464 < spawn["z"] < 476
    ]
    assert len({spawn["stable_key"] for spawn in behind}) >= 6
    for spawn in behind:
        groups = guide["_conditions"][spawn["condition"]]
        assert all({"kind": "key_held", "ref": "item:key - intricate"} in group for group in groups)
