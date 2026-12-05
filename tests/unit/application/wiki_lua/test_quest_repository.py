from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from erenshor.application.processor.item_provenance import ProvenanceBuilder
from erenshor.application.processor.item_public_view import derive_public_view, write_public_view
from erenshor.application.processor.quest_dialog_paths import DialogHint, process_quest_dialog_paths
from erenshor.application.processor.quest_routes import process_quest_routes
from erenshor.application.processor.writer import Writer
from erenshor.domain.value_objects.item_provenance import PROVENANCE_SCHEMA_VERSION, ItemDisposition
from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.item_public_view import ItemPublicViewRepository
from erenshor.infrastructure.database.repositories.quests import QuestRepository


@pytest.fixture
def panel_db(tmp_path: Path) -> Iterator[tuple[Writer, QuestRepository]]:
    path = tmp_path / "quests.sqlite"
    writer = Writer(path)
    writer.create_schema()
    writer.conn.execute(
        "INSERT INTO item_provenance_meta VALUES (?, 'fixture-build', '{}')", (PROVENANCE_SCHEMA_VERSION,)
    )
    writer.insert_quests(
        [
            {
                "stable_key": key,
                "display_name": "Same display name (1)",
                "wiki_page_name": "Shared page",
                "image_name": "Quest",
            }
            for key in ("quest:one", "quest:two", "quest:gate")
        ]
    )
    writer.insert_characters(
        [
            {
                "stable_key": key,
                "display_name": "Giver",
                "wiki_page_name": "Giver",
                "image_name": "Giver",
                "encounter_tier": "npc",
                "level_scales_with_player": 0,
            }
            for key in ("character:a", "character:b", "character:backup")
        ]
    )
    assert writer.conn.execute("SELECT COUNT(*) FROM characters").fetchone()[0] == 3
    writer.insert_character_deduplications(
        [
            {"group_key": "character:a", "member_stable_key": key, "is_wiki_generated": generated}
            for key, generated in (("character:a", 1), ("character:b", 1), ("character:backup", 0))
        ]
    )
    connection = DatabaseConnection(path, read_only=True)
    try:
        yield writer, QuestRepository(connection)
    finally:
        connection.close()
        writer.conn.close()


def _variant(resource: str, quest: str = "quest:one", **changes: object) -> dict[str, object]:
    return {
        "resource_name": resource,
        "quest_stable_key": quest,
        "quest_name": "Same presentation name",
        "xp_on_complete": 0,
        "gold_on_complete": 0,
        "item_on_complete_stable_key": None,
        "assign_new_quest_on_complete_stable_key": None,
        "dialog_on_partial_success": None,
        "repeatable": 1,
        "once_per_spawn_instance": 0,
        "assign_this_quest_on_partial_complete": 0,
        "kill_turn_in_holder": 0,
        "drop_invuln_on_holder": 0,
    } | changes


def _turnin(writer: Writer, quest: str = "quest:one") -> None:
    writer.insert_quest_completion_sources(
        [
            {
                "quest_stable_key": quest,
                "method": "item_turnin",
                "source_type": "character",
                "source_stable_key": "character:a",
            }
        ]
    )
    writer.conn.execute(
        "INSERT INTO character_quest_manager_quests "
        "SELECT 'character:a', quest_stable_key, row_number() OVER (ORDER BY resource_name), resource_name "
        "FROM quest_variants WHERE quest_stable_key = ?",
        (quest,),
    )


def _panel_rows(
    writer: Writer, repo: QuestRepository, hints: tuple[DialogHint, ...] = ()
) -> dict[str, list[dict[str, object]]]:
    writer.conn.execute(
        "INSERT OR IGNORE INTO items (stable_key, display_name, image_name) "
        "SELECT item, item, item FROM ("
        "SELECT item_on_complete_stable_key AS item FROM quest_variants "
        "UNION SELECT item_stable_key FROM quest_required_items "
        "UNION SELECT give_item_stable_key FROM character_dialogs) WHERE item IS NOT NULL"
    )
    builder = ProvenanceBuilder(writer.conn)
    builder.quests()
    builder.vendors_and_dialog()
    statuses = [ItemDisposition(str(row[0]), "current") for row in writer.conn.execute("SELECT stable_key FROM items")]
    write_public_view(
        writer.conn,
        derive_public_view(builder.acquisitions, builder.uses, statuses, {}, builder.mechanic_conditions()),
    )
    writer.conn.execute(
        "INSERT OR IGNORE INTO character_quest_manager_quests "
        "SELECT s.source_stable_key, s.quest_stable_key, "
        "row_number() OVER (PARTITION BY s.source_stable_key ORDER BY v.resource_name) + 100, v.resource_name "
        "FROM quest_completion_sources s JOIN quest_variants v ON v.quest_stable_key=s.quest_stable_key "
        "WHERE s.method='item_turnin' AND NOT EXISTS ("
        "SELECT 1 FROM character_quest_manager_quests m WHERE m.character_stable_key=s.source_stable_key "
        "AND m.quest_variant_resource_name=v.resource_name)"
    )
    process_quest_routes(writer.conn, builder.acquisitions)
    process_quest_dialog_paths(writer.conn, hints)
    writer.conn.commit()
    return repo.get_quest_panel_rows()


def test_requirements_rewards_and_flags_stay_with_each_resource(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants(
        [
            _variant("Resource A", xp_on_complete=155, item_on_complete_stable_key="item:belt"),
            _variant("Resource B", gold_on_complete=8, repeatable=0, once_per_spawn_instance=1, kill_turn_in_holder=1),
            _variant("Other identity", "quest:two", xp_on_complete=90),
        ]
    )
    writer.insert_quest_required_items(
        [
            {"quest_variant_resource_name": resource, "required_slot": 0, "item_stable_key": item, "quantity": quantity}
            for resource, item, quantity in (("Resource A", "item:eye", 3), ("Resource B", "item:bone", 2))
        ]
    )
    writer.insert_quest_faction_affects(
        [{"quest_variant_resource_name": "Resource A", "faction_stable_key": "faction:one", "modifier_value": -4}]
    )
    _turnin(writer)
    rows = _panel_rows(writer, repo)
    variants = {row["variant"]: row for row in rows["quest:one"] if row["type"] == "variant"}
    assert variants["Resource A"]["experience"] == 155
    assert variants["Resource A"]["item"] == "item:belt"
    assert variants["Resource A"]["quantity"] == 1
    assert variants["Resource B"]["gold"] == 8
    assert variants["Resource B"]["repeatable"] is False
    assert variants["Resource B"]["oncePerSpawn"] is True
    assert variants["Resource B"]["killsHolder"] is True
    assert [row for row in rows["quest:one"] if row["type"] == "required"] == [
        {"type": "required", "variant": "Resource A", "requiredSlot": 0, "item": "item:eye", "quantity": 3},
        {"type": "required", "variant": "Resource B", "requiredSlot": 0, "item": "item:bone", "quantity": 2},
    ]
    assert {row["variant"] for row in rows["quest:two"]} == {"Other identity"}
    assert {"type": "faction", "variant": "Resource A", "faction": "faction:one", "amount": -4} in rows["quest:one"]


def test_a_turnin_that_rewards_an_item_it_takes_gives_it_back(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants(
        [
            _variant("Returns", xp_on_complete=250, item_on_complete_stable_key="item:bag"),
            _variant("Keeps", item_on_complete_stable_key="item:belt"),
        ]
    )
    writer.insert_quest_required_items(
        [
            {"quest_variant_resource_name": resource, "required_slot": slot, "item_stable_key": item, "quantity": 1}
            for resource, slot, item in (
                ("Returns", 0, "item:eye"),
                ("Returns", 1, "item:bag"),
                ("Keeps", 0, "item:eye"),
            )
        ]
    )
    _turnin(writer)
    variants = {row["variant"]: row for row in _panel_rows(writer, repo)["quest:one"] if row["type"] == "variant"}
    # The player ends with the bag they brought, so it is no item reward.
    assert variants["Returns"]["returnsItem"] == "item:bag"
    assert "item" not in variants["Returns"]
    assert "returnsItem" not in variants["Keeps"]
    assert variants["Keeps"]["item"] == "item:belt"


def test_dialog_gates_remain_on_their_routes_not_on_named_variants(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants([_variant("Resource A"), _variant("Resource B")])
    writer.insert_quest_acquisition_sources(
        [
            {"quest_stable_key": "quest:one", "method": "dialog", "source_type": "character", "source_stable_key": key}
            for key in ("character:b", "character:backup")
        ]
    )
    writer.insert_character_dialogs(
        [{"character_stable_key": "character:b", "dialog_index": 0, "dialog_text": "I need help with a favor."}]
    )
    writer.insert_character_dialogs(
        [
            {
                "character_stable_key": "character:b",
                "dialog_index": index,
                "keywords": keyword,
                "assign_quest_stable_key": "quest:one",
                "required_quest_stable_key": gate,
            }
            for index, keyword, gate in ((1, "favor", "quest:gate"), (2, "help", None))
        ]
    )
    routes = [row for row in _panel_rows(writer, repo)["quest:one"] if row["type"] == "acquisition"]
    assert len(routes) == 2
    assert all(row["source"] == "character:a" and row["sourceCopy"] == "character:b" for row in routes)
    assert all("variant" not in row for row in routes)
    assert routes[0]["prerequisites"] == ["quest:gate"]
    assert routes[0]["keywords"] == "favor"
    assert "prerequisites" not in routes[1]


def test_a_scripted_event_needs_every_quest_of_its_conditions(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants([_variant("Resource A")])
    writer.conn.execute(
        "INSERT INTO zones (stable_key, scene_name, zone_name, display_name, image_name, zone_type)"
        " VALUES ('zone:hall', 'Hall', 'Hall', 'Hall', 'Hall', 'Outdoor')"
    )
    writer.conn.execute(
        "INSERT INTO scripted_events VALUES ('event:keepers', 'quest:one', 'keepers', 'zone:hall', 'Meet both')"
    )
    # Like Meet Shivering Step, which needs all four keepers.
    writer.conn.executemany(
        "INSERT INTO scripted_event_conditions VALUES ('event:keepers', 0, ?, 'quest_done', ?)",
        [(0, "quest:two"), (1, "quest:gate")],
    )
    event = next(row for row in _panel_rows(writer, repo)["quest:one"] if row.get("method") == "scripted")
    assert event["prerequisites"] == ["quest:two", "quest:gate"]


def test_chain_predecessor_resources_and_completion_consequences_are_distinct(
    panel_db: tuple[Writer, QuestRepository],
) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants(
        [
            _variant("Target"),
            _variant("Predecessor", "quest:two", assign_new_quest_on_complete_stable_key="quest:one"),
            _variant("Not a predecessor", "quest:two"),
        ]
    )
    writer.insert_quest_acquisition_sources(
        [
            {
                "quest_stable_key": "quest:one",
                "method": "quest_chain",
                "source_type": "quest",
                "source_stable_key": "quest:two",
            }
        ]
    )
    writer.insert_quest_complete_other_quests(
        [{"quest_variant_resource_name": "Target", "completed_quest_stable_key": "quest:gate"}]
    )
    _turnin(writer)
    rows = _panel_rows(writer, repo)["quest:one"]
    assert {
        "type": "acquisition",
        "method": "quest_chain",
        "source": "quest:two",
        "sourceKind": "quest",
        "sourceVariant": "Predecessor",
    } in rows
    assert {"type": "completes", "variant": "Target", "quest": "quest:gate"} in rows
    assert not any("prerequisites" in row for row in rows)


def test_partial_turnin_route_only_belongs_to_flagged_resources(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants(
        [
            _variant("Partial", assign_this_quest_on_partial_complete=1, dialog_on_partial_success="Bring more"),
            _variant("Other", assign_this_quest_on_partial_complete=1, dialog_on_partial_success=""),
            _variant("Single", assign_this_quest_on_partial_complete=1, dialog_on_partial_success="Bring more"),
            _variant("Empty", assign_this_quest_on_partial_complete=1, dialog_on_partial_success="Bring more"),
        ]
    )
    writer.insert_quest_required_items(
        [
            {
                "quest_variant_resource_name": resource,
                "required_slot": 0,
                "item_stable_key": "item:required",
                "quantity": quantity,
            }
            for resource, quantity in (("Partial", 2), ("Other", 2), ("Single", 1))
        ]
    )
    writer.insert_quest_acquisition_sources(
        [
            {
                "quest_stable_key": "quest:one",
                "method": "partial_turnin",
                "source_type": "character",
                "source_stable_key": "character:a",
            }
        ]
    )
    _turnin(writer)
    rows = _panel_rows(writer, repo)["quest:one"]
    assert [row["variant"] for row in rows if row["type"] == "acquisition"] == ["Partial"]
    assert (
        next(row for row in rows if row["type"] == "variant" and row["variant"] == "Partial")["partialAssigns"] is True
    )
    assert (
        next(row for row in rows if row["type"] == "variant" and row["variant"] == "Other")["partialAssigns"] is False
    )
    assert all(
        row["partialAssigns"] is False
        for row in rows
        if row["type"] == "variant" and row["variant"] in {"Single", "Empty"}
    )


def test_completion_dialog_gate_and_scripted_events_are_preserved(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants([_variant("Target")])
    writer.insert_quest_completion_sources(
        [
            {
                "quest_stable_key": "quest:one",
                "method": "talk",
                "source_type": "character",
                "source_stable_key": "character:b",
                "note": None,
            },
        ]
    )
    writer.conn.execute(
        "INSERT INTO zones (stable_key, scene_name, zone_name, display_name, image_name, zone_type)"
        " VALUES ('zone:island', 'Island', 'Island', 'Island', 'Island', 'Outdoor')"
    )
    writer.insert_scripted_events(
        [
            {
                "event_key": "event:torches",
                "quest_stable_key": "quest:one",
                "rule": "bellwain_reveal",
                "zone_stable_key": "zone:island",
                "note": "Event puzzle",
            }
        ]
    )
    writer.insert_scripted_event_conditions(
        [
            {
                "event_key": "event:torches",
                "group_index": 0,
                "atom_index": 0,
                "atom_kind": "item_held",
                "atom_stable_key": "item:flint",
            }
        ]
    )
    writer.insert_character_dialogs(
        [
            {
                "character_stable_key": "character:b",
                "dialog_index": 2,
                "keywords": "light",
                "complete_quest_stable_key": "quest:one",
                "required_quest_stable_key": "quest:gate",
            }
        ]
    )
    rows = _panel_rows(writer, repo)["quest:one"]
    completion = [row for row in rows if row["type"] == "completion" and row["method"] == "talk"]
    assert completion[0]["prerequisites"] == ["quest:gate"]
    assert completion[0]["keywords"] == "light"
    assert {
        "type": "completion",
        "method": "scripted",
        "source": "zone:island",
        "sourceKind": "zone",
        "note": "Event puzzle",
        "requiredItem": "item:flint",
    } in rows


def test_requirement_provenance_resolves_to_a_real_quest_identity(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants([_variant("Resource A")])
    writer.insert_quest_required_items(
        [
            {
                "quest_variant_resource_name": "Resource A",
                "required_slot": 0,
                "item_stable_key": "item:eye",
                "quantity": 3,
            }
        ]
    )
    _turnin(writer)

    _panel_rows(writer, repo)
    sources = ItemPublicViewRepository(repo.db).uses_for_item("item:eye")
    known_quests = {quest.stable_key for quest in repo.get_quests_for_wiki_generation()}

    assert [source.target_stable_key for source in sources] == ["quest:one"]
    assert all(source.target_stable_key in known_quests for source in sources)


def test_excluded_inactive_groups_do_not_become_completion_sources(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants([_variant("Target")])
    writer.conn.execute(
        "UPDATE character_deduplications SET group_key = 'character:backup' "
        "WHERE member_stable_key = 'character:backup'"
    )
    writer.conn.commit()
    writer.insert_character_spawns(
        [
            {
                "character_stable_key": "character:backup",
                "spawn_point_stable_key": "placed-backup",
                "is_directly_placed": 1,
            }
        ]
    )
    writer.insert_quest_completion_sources(
        [
            {
                "quest_stable_key": "quest:one",
                "method": "item_turnin",
                "source_type": "character",
                "source_stable_key": key,
            }
            for key in ("character:a", "character:backup")
        ]
    )

    routes = [row for row in _panel_rows(writer, repo)["quest:one"] if row["type"] == "completion"]

    assert [row["source"] for row in routes] == ["character:a"]


@pytest.mark.parametrize("unconditional", [False, True])
def test_furniture_completion_requires_the_furnished_room_unless_also_unconditional(
    panel_db: tuple[Writer, QuestRepository], unconditional: bool
) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants([_variant("Target")])
    writer.insert_items([{"stable_key": "item:set", "display_name": "Test set", "image_name": "Test set"}])
    placements = [
        {
            "character_stable_key": "character:b",
            "spawn_point_stable_key": room,
            "is_directly_placed": 1,
            "furniture_item_stable_key": "item:set",
            "furniture_slot": room,
        }
        for room in ("L1", "R4")
    ]
    if unconditional:
        placements.append(
            {
                "character_stable_key": "character:b",
                "spawn_point_stable_key": "unconditional",
                "is_directly_placed": 1,
                "furniture_item_stable_key": None,
                "furniture_slot": None,
            }
        )
    writer.insert_character_spawns(placements)
    writer.insert_quest_completion_sources(
        [
            {
                "quest_stable_key": "quest:one",
                "method": "item_turnin",
                "source_type": "character",
                "source_stable_key": "character:b",
            }
        ]
    )

    routes = [row for row in _panel_rows(writer, repo)["quest:one"] if row["type"] == "completion"]

    assert routes
    assert all(row["source"] == "character:a" and row["sourceCopy"] == "character:b" for row in routes)
    if unconditional:
        assert len(routes) == 1
        assert "furniture" not in routes[0] and "room" not in routes[0]
    else:
        assert len(routes) == 2
        assert {row["furniture"] for row in routes} == {"item:set"}
        assert {row["room"] for row in routes} == {"L1", "R4"}


@pytest.mark.parametrize("method", ["talk", "read", "zone", "death", "shout", "chain"])
def test_finishquest_without_turnin_does_not_grant_configured_rewards(
    panel_db: tuple[Writer, QuestRepository], method: str
) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants(
        [
            _variant(
                "Configured",
                xp_on_complete=25,
                gold_on_complete=7,
                item_on_complete_stable_key="item:unused",
                kill_turn_in_holder=1,
                drop_invuln_on_holder=1,
            )
        ]
    )
    writer.insert_quest_completion_sources(
        [
            {
                "quest_stable_key": "quest:one",
                "method": method,
                "source_type": {"read": "item", "zone": "zone", "chain": "quest"}.get(method, "character"),
                "source_stable_key": {"read": "item:unused", "zone": "zone:here", "chain": "quest:two"}.get(
                    method, "character:a"
                ),
            }
        ]
    )

    writer.insert_quest_faction_affects(
        [{"quest_variant_resource_name": "Configured", "faction_stable_key": "faction:one", "modifier_value": 5}]
    )

    rows = _panel_rows(writer, repo)["quest:one"]
    variant = next(row for row in rows if row["type"] == "variant")

    assert variant["experience"] == 0 and variant["gold"] == 0
    assert "item" not in variant and "quantity" not in variant
    assert variant["killsHolder"] is False and variant["dropsInvulnerability"] is False
    assert writer.conn.execute("SELECT xp_on_complete FROM quest_variants").fetchone()[0] == 25
    # Finishing the quest by any route changes its factions. Only a turn-in of the other quest
    # completes a chain, and quest:two has none, so the chain finishes nothing here.
    faction = {"type": "faction", "variant": "Configured", "faction": "faction:one", "amount": 5}
    assert (faction in rows) == (method != "chain")


def test_a_quest_that_nothing_finishes_changes_no_faction(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants([_variant("Placeholder")])
    writer.insert_quest_faction_affects(
        [{"quest_variant_resource_name": "Placeholder", "faction_stable_key": "faction:one", "modifier_value": 300}]
    )

    assert not [row for row in _panel_rows(writer, repo)["quest:one"] if row["type"] == "faction"]


@pytest.mark.parametrize("with_talk", [False, True])
def test_zero_required_items_and_mixed_modes_keep_reachable_turnin_rewards(
    panel_db: tuple[Writer, QuestRepository], with_talk: bool
) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants(
        [
            _variant(
                "Empty requirements", xp_on_complete=25, gold_on_complete=7, item_on_complete_stable_key="item:reward"
            )
        ]
    )
    _turnin(writer)
    if with_talk:
        writer.insert_quest_completion_sources(
            [
                {
                    "quest_stable_key": "quest:one",
                    "method": "talk",
                    "source_type": "character",
                    "source_stable_key": "character:b",
                }
            ]
        )

    rows = _panel_rows(writer, repo)["quest:one"]
    variant = next(row for row in rows if row["type"] == "variant")

    assert not any(row["type"] == "required" for row in rows)
    assert variant["experience"] == 25 and variant["gold"] == 7
    assert variant["item"] == "item:reward" and variant["quantity"] == 1
    assert variant["rewardMethod"] == "item_turnin"
    assert {row["method"] for row in rows if row["type"] == "completion"} == (
        {"item_turnin", "talk"} if with_talk else {"item_turnin"}
    )


def test_dialog_giveitem_is_a_distinct_reward_with_executed_gates(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants(
        [
            _variant("Dialog quest", xp_on_complete=25, item_on_complete_stable_key="item:configured"),
            _variant("Dialog assignment", "quest:two", repeatable=0),
        ]
    )
    writer.insert_quest_completion_sources(
        [
            {
                "quest_stable_key": "quest:one",
                "method": "talk",
                "source_type": "character",
                "source_stable_key": "character:a",
            }
        ]
    )
    writer.insert_character_dialogs(
        [
            {
                "character_stable_key": "character:a",
                "dialog_index": 1,
                "complete_quest_stable_key": "quest:one",
                "assign_quest_stable_key": "quest:two",
                "give_item_stable_key": "item:actual",
                "required_quest_stable_key": "quest:gate",
                "keywords": "help",
            }
        ]
    )

    rows = _panel_rows(writer, repo)["quest:one"]
    variant = next(row for row in rows if row["type"] == "variant")
    reward = next(row for row in rows if row["type"] == "completion")

    assert variant["experience"] == 0 and "item" not in variant
    assert reward["item"] == "item:actual" and reward["quantity"] == 1
    assert reward["notOwnedItem"] == "item:actual"
    assert reward["blockedByQuest"] == "quest:two"
    assert reward["prerequisites"] == ["quest:gate"]


def test_panel_routes_survive_removing_their_derivation_inputs(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants([_variant("Dialog", repeatable=0)])
    writer.insert_quest_acquisition_sources(
        [
            {
                "quest_stable_key": "quest:one",
                "method": "dialog",
                "source_type": "character",
                "source_stable_key": "character:b",
            }
        ]
    )
    writer.insert_character_dialogs(
        [{"character_stable_key": "character:b", "dialog_index": 0, "dialog_text": "So they said."}]
    )
    writer.insert_character_dialogs(
        [
            {
                "character_stable_key": "character:b",
                "dialog_index": 7,
                "keywords": "they",
                "assign_quest_stable_key": "quest:one",
                "required_quest_stable_key": "quest:gate",
                "give_item_stable_key": "item:gift",
            }
        ]
    )
    expected = _panel_rows(writer, repo)
    for table in (
        "quest_acquisition_sources",
        "quest_completion_sources",
        "quest_required_items",
        "character_quest_manager_quests",
    ):
        writer.conn.execute(f"DROP TABLE {table}")
    writer.conn.commit()

    assert repo.get_quest_panel_rows() == expected


def test_panel_conditions_follow_route_atoms_not_native_dialog_fields(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants([_variant("Dialog")])
    writer.insert_quest_completion_sources(
        [
            {
                "quest_stable_key": "quest:one",
                "method": "talk",
                "source_type": "character",
                "source_stable_key": "character:b",
            }
        ]
    )
    writer.insert_character_dialogs(
        [
            {
                "character_stable_key": "character:b",
                "dialog_index": 3,
                "keywords": "old",
                "complete_quest_stable_key": "quest:one",
                "required_quest_stable_key": "quest:gate",
            }
        ]
    )
    _panel_rows(writer, repo)
    writer.conn.execute("UPDATE quest_routes SET keywords='canonical'")
    writer.conn.execute("UPDATE quest_route_conditions SET atom_stable_key='quest:two'")
    writer.conn.commit()

    route = next(row for row in repo.get_quest_panel_rows()["quest:one"] if row["type"] == "completion")

    assert route["keywords"] == "canonical"
    assert route["prerequisites"] == ["quest:two"]
    assert route["sourceCopy"] == "character:b" and route["source"] == "character:a"


def test_panel_collapses_turnin_variants_without_item_rewards(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants([_variant(resource) for resource in ("First", "Second", "Third")])
    _turnin(writer)

    rows = _panel_rows(writer, repo)["quest:one"]
    routes = [row for row in rows if row["type"] == "completion"]

    assert len(routes) == 1
    assert "variant" not in routes[0]
    assert writer.conn.execute("SELECT COUNT(*) FROM quest_routes WHERE phase='completion'").fetchone()[0] == 3


def test_panel_item_grants_keep_canonical_item_order_before_resource_order(
    panel_db: tuple[Writer, QuestRepository],
) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants(
        [
            _variant("First", item_on_complete_stable_key="item:z"),
            _variant("Second", item_on_complete_stable_key="item:a"),
        ]
    )
    _turnin(writer)

    rows = _panel_rows(writer, repo)["quest:one"]

    assert [row["variant"] for row in rows if row["type"] == "completion"] == ["Second", "First"]


def test_walkthrough_dialog_uses_exact_copy_and_follows_keywords_to_the_assignment(
    panel_db: tuple[Writer, QuestRepository],
) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants([_variant("Assigning resource")])
    writer.insert_quest_acquisition_sources(
        [
            {
                "quest_stable_key": "quest:one",
                "method": "dialog",
                "source_type": "character",
                "source_stable_key": "character:b",
            }
        ]
    )
    writer.insert_character_dialogs(
        [
            {
                "character_stable_key": copy,
                "dialog_index": index,
                "keywords": keyword,
                "dialog_text": reply,
                "assign_quest_stable_key": "quest:one" if index == 2 else None,
                "assign_quest_variant_resource_name": "Assigning resource" if index == 2 else None,
            }
            for copy, index, keyword, reply in (
                ("character:a", 0, None, "A different copy."),
                ("character:b", 0, None, "Ask about the PILGRIM. Don't mention the whole warehouse."),
                ("character:b", 1, "house", "Ask about the artifact."),
                ("character:b", 2, "artifact", "Fetch it for me."),
                ("character:b", 3, "pilgrim, traveler", "She lost an ARTIFACT."),
            )
        ]
    )
    start = next(row for row in _panel_rows(writer, repo)["quest:one"] if row["type"] == "acquisition")

    assert start["source"] == "character:a"
    assert start["dialogVariant"] == "Assigning resource"
    assert start["startKeywords"] == ["", "pilgrim", "artifact"]
    assert start["startReplies"] == [
        "Ask about the PILGRIM. Don't mention the whole warehouse.",
        "She lost an ARTIFACT.",
        "Fetch it for me.",
    ]


def test_walkthrough_dialog_joins_the_reviewed_hint_to_its_path(panel_db: tuple[Writer, QuestRepository]) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants([_variant("Assigning resource")])
    writer.insert_quest_acquisition_sources(
        [
            {
                "quest_stable_key": "quest:one",
                "method": "dialog",
                "source_type": "character",
                "source_stable_key": "character:b",
            }
        ]
    )
    writer.insert_character_dialogs(
        [
            {
                "character_stable_key": "character:b",
                "dialog_index": index,
                "keywords": keyword,
                "dialog_text": reply,
                "assign_quest_stable_key": "quest:one" if index == 2 else None,
            }
            for index, keyword, reply in (
                (0, None, "What do you want?"),
                (1, "registered", "I have a problem."),
                (2, "problem", "Take these papers."),
            )
        ]
    )
    hint = DialogHint("character:b", "registered", "{source} tells you what to say.", "quest:gate")
    start = next(row for row in _panel_rows(writer, repo, (hint,))["quest:one"] if row["type"] == "acquisition")

    assert start["startKeywords"] == ["", "registered", "problem"]
    assert start["startReplies"] == ["What do you want?", "I have a problem.", "Take these papers."]
    assert start["startHint"] == "{source} tells you what to say."
    assert start["startHintSource"] == "quest:gate"


def test_turnin_text_is_per_resource_and_note_text_is_per_item(
    panel_db: tuple[Writer, QuestRepository],
) -> None:
    writer, repo = panel_db
    writer.insert_quest_variants(
        [
            _variant("First", dialog_on_success=" The first reward.\r\n\r\n Keep it safe. "),
            _variant("Second", dialog_on_success="The other reward."),
        ]
    )
    _turnin(writer)
    writer.insert_items(
        [{"stable_key": "item:note", "display_name": "Note", "image_name": "Note", "lore": "First line.\n\nLast line."}]
    )
    writer.insert_quest_acquisition_sources(
        [
            {
                "quest_stable_key": "quest:one",
                "method": "item_read",
                "source_type": "item",
                "source_stable_key": "item:note",
            }
        ]
    )
    rows = _panel_rows(writer, repo)["quest:one"]
    variants = [row for row in rows if row["type"] == "variant"]
    read = next(row for row in rows if row["type"] == "acquisition")

    assert [(row["variant"], row["turninDialogue"], row["turninSpeakers"]) for row in variants] == [
        ("First", ["The first reward.", "Keep it safe."], ["character:a"]),
        ("Second", ["The other reward."], ["character:a"]),
    ]
    assert read["source"] == "item:note"
    assert read["noteText"] == ["First line.", "Last line."]
