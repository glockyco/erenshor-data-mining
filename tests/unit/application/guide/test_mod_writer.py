"""Behavioral tests for the AdventureGuide compatibility wrapper."""

from __future__ import annotations

import json
import math
from dataclasses import replace

import pytest

from erenshor.application.guide.compiler import compile_graph
from erenshor.application.guide.graph import EntityGraph
from erenshor.application.guide.mod_writer import build_mod_guide, serialize_mod_guide
from erenshor.application.guide.schema import (
    AtomKind,
    BackgroundSource,
    Edge,
    EdgeType,
    Gate,
    GateAtom,
    Node,
    NodeType,
    SubjectKind,
)

from .fixtures import build_graph, character_node, item_node, quest_gate, quest_node, spawn_node
from .wire import PLACE_FIELDS, SPAWN_FIELDS, assert_wire_roundtrip, character_spawns, decode_mod_guide


def _fixture() -> tuple[EntityGraph, dict[str, object]]:
    """Build one small graph exercising every legacy wrapper section."""
    main = quest_node(
        "quest:main",
        "MAIN",
        display_name="Main Quest",
        description="Recover the relic.",
        xp_reward=321,
        gold_reward=45,
        reward_item_key="item:reward",
        repeatable=True,
        disabled=True,
        disabled_text="Unavailable",
        implicit=False,
        kill_turn_in_holder=True,
        destroy_turn_in_holder=True,
        drop_invuln_on_holder=True,
        once_per_spawn_instance=True,
        zone="Ashen Vale",
        zone_key="zone:ashen",
    )
    previous = quest_node("quest:previous", "PREVIOUS", display_name="Previous Quest")
    alternate = quest_node("quest:alternate", "ALTERNATE", display_name="Alternate Quest")
    second = quest_node("quest:second", "SECOND", display_name="Second Quest")
    also = quest_node("quest:also", "ALSO", display_name="Also Quest")

    giver = character_node(
        "char:giver",
        "Quest Giver",
        scene="AshenScene",
        zone="Ashen Vale",
        zone_key="zone:ashen",
        x=1,
        y=2,
        z=3,
    )
    completer = character_node(
        "char:completer",
        "Quest Completer",
        scene="AshenScene",
        zone="Ashen Vale",
        zone_key="zone:ashen",
        x=4,
        y=5,
        z=6,
    )
    mob = character_node(
        "char:mob",
        "Relic Guardian",
        scene="AshenScene",
        zone="Ashen Vale",
        zone_key="zone:ashen",
        level=12,
        x=7,
        y=8,
        z=9,
    )
    unlockable = character_node(
        "char:unlockable",
        "Unlocked Guide",
        scene="AshenScene",
        zone="Ashen Vale",
        zone_key="zone:ashen",
    )
    spawn = Node(
        key="spawn:mob:one",
        type=NodeType.SPAWN_POINT,
        display_name="Relic Guardian Spawn",
        scene="AshenScene",
        zone_key="zone:ashen",
        x=10,
        y=11,
        z=12,
        night_spawn=True,
    )
    unlock_spawn = Node(
        key="spawn:unlockable",
        type=NodeType.SPAWN_POINT,
        display_name="Unlocked Guide Spawn",
        scene="AshenScene",
        zone_key="zone:ashen",
        x=13,
        y=14,
        z=15,
        is_directly_placed=True,
        source_script="VithArenaFight",
    )

    item_a = item_node("item:alpha", "Alpha Relic")
    item_b = item_node("item:beta", "Beta Relic")
    reward = item_node("item:reward", "Reward Relic")
    read_item = item_node("item:read", "Ancient Tablet")
    travel_zone = Node(
        key="zone:travel",
        type=NodeType.ZONE,
        display_name="Hidden Vale",
        scene="HiddenScene",
        zone_key="zone:travel",
        level_min=8,
        level_max=16,
    )
    ashen_zone = Node(
        key="zone:ashen",
        type=NodeType.ZONE,
        display_name="Ashen Vale",
        scene="AshenScene",
        zone_key="zone:ashen",
        level_min=5,
        level_max=20,
    )
    zone_line = Node(
        key="zone-line:ashen-hidden",
        type=NodeType.ZONE_LINE,
        display_name="Ashen Gate",
        scene="AshenScene",
        zone="Ashen Vale",
        zone_key="zone:ashen",
        x=20,
        y=21,
        z=22,
        destination_zone_key="zone:travel",
        destination_display="Hidden Vale",
        landing_x=30,
        landing_y=31,
        landing_z=32,
    )

    edges = [
        Edge(source="quest:main", target="quest:previous", type=EdgeType.REQUIRES_QUEST),
        Edge(source="quest:main", target="item:alpha", type=EdgeType.REQUIRES_ITEM, quantity=2, group="path-a"),
        Edge(source="quest:main", target="item:beta", type=EdgeType.REQUIRES_ITEM, quantity=1, group="path-b"),
        Edge(source="quest:main", target="char:giver", type=EdgeType.ASSIGNED_BY, keyword="BEGIN"),
        Edge(
            source="quest:main",
            target="char:completer",
            type=EdgeType.COMPLETED_BY,
            keyword="DONE",
            method="item_turnin",
        ),
        Edge(source="quest:main", target="item:reward", type=EdgeType.REWARDS_ITEM),
        Edge(source="quest:main", target="quest:also", type=EdgeType.ALSO_COMPLETES),
        Edge(source="quest:main", target="quest:second", type=EdgeType.CHAINS_TO),
        Edge(source="quest:main", target="char:mob", type=EdgeType.STEP_KILL, ordinal=20, group="combat-path"),
        Edge(source="quest:main", target="item:read", type=EdgeType.STEP_READ, ordinal=30, group="read-path"),
        Edge(source="quest:main", target="zone:travel", type=EdgeType.STEP_TRAVEL, ordinal=40),
        Edge(source="quest:main", target="char:completer", type=EdgeType.STEP_TALK, ordinal=10, keyword="SPEAK"),
        Edge(source="quest:main", target="char:mob", type=EdgeType.STEP_SHOUT, ordinal=50, keyword="ROAR"),
        Edge(source="char:mob", target="item:alpha", type=EdgeType.DROPS_ITEM, chance=0.25),
        Edge(source="char:mob", target="spawn:mob:one", type=EdgeType.HAS_SPAWN),
        Edge(source="char:unlockable", target="spawn:unlockable", type=EdgeType.HAS_SPAWN),
    ]
    # Two quests in one AND group, and two independent OR groups.
    routes = (("quest:previous", "quest:second"), ("quest:main",), ("quest:alternate",))
    gates = [
        quest_gate(SubjectKind.CHARACTER, "char:unlockable", *routes),
        quest_gate(SubjectKind.ZONE_LINE, "zone-line:ashen-hidden", *routes),
        Gate(
            SubjectKind.SPAWN_POINT,
            "spawn:unlockable",
            "spawn_start",
            ((GateAtom(AtomKind.QUEST_DONE, "quest:main"),),),
        ),
    ]
    edges += [
        Edge(source="quest:previous", target="quest:main", type=EdgeType.CHAINS_TO),
    ]
    graph = build_graph(
        main,
        previous,
        alternate,
        second,
        also,
        giver,
        completer,
        mob,
        unlockable,
        spawn,
        unlock_spawn,
        item_a,
        item_b,
        reward,
        read_item,
        travel_zone,
        ashen_zone,
        zone_line,
        edges=edges,
        gates=gates,
    )
    return graph, {"main": main, "unlockable": unlockable}


def _main_entry(data: dict[str, object], stable_key: str = "quest:main") -> dict[str, object]:
    entries = data["quests"]
    assert isinstance(entries, list)
    return next(entry for entry in entries if entry["stable_key"] == stable_key)


def test_build_mod_guide_preserves_quest_identity() -> None:
    graph, _ = _fixture()
    data = build_mod_guide(graph, compile_graph(graph))

    main = _main_entry(data)
    assert main["db_name"] == "MAIN"
    assert main["stable_key"] == "quest:main"
    assert main["display_name"] == "Main Quest"
    assert main["description"] == "Recover the relic."
    assert main["acceptance"] == "explicit"
    assert data["_chain_groups"] == [{"name": "Previous Quest", "quests": ["PREVIOUS", "MAIN", "SECOND"]}]


def test_build_mod_guide_lists_excluded_quests_and_rejects_guide_quests() -> None:
    graph, _ = _fixture()
    compiled = compile_graph(graph)

    # The mod stubs every game quest the guide lacks, except these.
    assert build_mod_guide(graph, compiled, ["RELIQ-B", "RELIQ-A", "RELIQ-A"])["_excluded_quests"] == [
        "RELIQ-A",
        "RELIQ-B",
    ]
    with pytest.raises(ValueError, match="MAIN"):
        build_mod_guide(graph, compiled, ["MAIN"])


def test_build_mod_guide_maps_only_bosses_elites_and_chests_to_their_tier() -> None:
    tiers = {"boss": "character:boss", "elite": "character:elite", "enemy": "character:grunt"}
    graph = build_graph(
        quest_node("quest:main", "MAIN"),
        *(character_node(key, encounter_tier=tier) for tier, key in tiers.items()),
        character_node("character:chest", encounter_tier="chest"),
        character_node("character:villager", encounter_tier="npc"),
    )
    assert build_mod_guide(graph, compile_graph(graph))["_encounter_tiers"] == {
        "character:boss": "boss",
        "character:chest": "chest",
        "character:elite": "elite",
    }


def test_build_mod_guide_emits_acquisition_completion_and_ordered_steps() -> None:
    graph, _ = _fixture()
    main = _main_entry(build_mod_guide(graph, compile_graph(graph)))

    assert main["acquisition"] == [
        {
            "method": "dialog",
            "source_name": "Quest Giver",
            "source_type": "character",
            "source_stable_key": "char:giver",
            "zone_name": "Ashen Vale",
            "keyword": "BEGIN",
        }
    ]
    assert main["completion"] == [
        {
            "method": "item_turnin",
            "source_name": "Quest Completer",
            "source_type": "character",
            "source_stable_key": "char:completer",
            "zone_name": "Ashen Vale",
            "keyword": "SPEAK",
        }
    ]
    steps = main["steps"]
    assert [(step["order"], step["action"], step["target_key"]) for step in steps] == [
        (1, "talk", "char:giver"),
        (2, "collect", "item:alpha"),
        (3, "collect", "item:beta"),
        (4, "talk", "char:completer"),
        (5, "kill", "char:mob"),
        (6, "read", "item:read"),
        (7, "travel", "zone:travel"),
        (8, "shout", "char:mob"),
        (9, "turn_in", "char:completer"),
    ]
    assert (
        next(step for step in steps if step["target_key"] == "char:mob" and step["action"] == "kill")["or_group"]
        == "combat-path"
    )
    assert next(step for step in steps if step["target_key"] == "item:alpha")["or_group"] == "path-a"


def test_step_guidance_is_shown_once_on_first_objective_not_acquisition() -> None:
    graph, nodes = _fixture()
    quest = nodes["main"]
    assert isinstance(quest, Node)
    quest.step_note = "Wait for the signal before proceeding."
    main = _main_entry(build_mod_guide(graph, compile_graph(graph)))
    steps = main["steps"]
    assert steps[0]["target_key"] == "char:giver"
    assert quest.step_note not in steps[0]["description"]
    assert steps[1]["description"].endswith(quest.step_note)
    assert sum(quest.step_note in step["description"] for step in steps) == 1


def test_build_mod_guide_groups_required_items_and_inlines_sources() -> None:
    graph, _ = _fixture()
    main = _main_entry(build_mod_guide(graph, compile_graph(graph)))
    required = main["required_items"]

    assert [(item["item_stable_key"], item["quantity"], item["or_group"]) for item in required] == [
        ("item:alpha", 2, "path-a"),
        ("item:beta", 1, "path-b"),
        ("item:read", 1, "read-path"),
    ]
    source = next(item for item in required if item["item_stable_key"] == "item:alpha")["sources"][0]
    assert source["type"] == "drop"
    assert source["name"] == "Relic Guardian"
    assert source["source_key"] == "char:mob"
    assert source["scene"] == "AshenScene"
    assert source["spawn_count"] == 1


def test_build_mod_guide_emits_rewards_chain_and_flags() -> None:
    graph, _ = _fixture()
    main = _main_entry(build_mod_guide(graph, compile_graph(graph)))

    assert main["rewards"]["xp"] == 321
    assert main["rewards"]["gold"] == 45
    assert main["rewards"]["item_name"] == "Reward Relic"
    assert main["rewards"]["item_stable_key"] == "item:reward"
    assert "Also Quest" in main["rewards"]["also_completes"]
    assert main["chain"] == [
        {"quest_name": "Second Quest", "quest_stable_key": "quest:second", "relationship": "next"},
        {"quest_name": "Previous Quest", "quest_stable_key": "quest:previous", "relationship": "previous"},
    ]
    assert main["rewards"]["unlocked_zone_lines"] == [
        {
            "from_zone": "Ashen Vale",
            "to_zone": "Hidden Vale",
        }
    ]
    assert main["rewards"]["unlocked_characters"] == [{"name": "Unlocked Guide", "zone": "Ashen Vale"}]
    assert main["flags"] == {
        "repeatable": True,
        "disabled": True,
        "disabled_text": "Unavailable",
        "kill_turn_in_holder": True,
        "destroy_turn_in_holder": True,
        "drop_invuln_on_holder": True,
        "once_per_spawn_instance": True,
    }


def test_build_mod_guide_emits_zone_character_and_gate_conditions() -> None:
    graph, _ = _fixture()
    data = build_mod_guide(graph, compile_graph(graph))

    assert data["_zone_lookup"]["AshenScene"] == {
        "display_name": "Ashen Vale",
        "stable_key": "zone:ashen",
        "level_min": 5,
        "level_max": 20,
    }
    assert character_spawns(data, "char:mob") == [
        {
            "stable_key": "spawn:mob:one",
            "scene": "AshenScene",
            "x": 10,
            "y": 11,
            "z": 12,
            "night_spawn": True,
        }
    ]
    [unlockable] = character_spawns(data, "char:unlockable")
    assert unlockable["source_script"] == "VithArenaFight"
    # The spawn starts after MAIN, and MAIN alone also activates the character,
    # so the placement needs nothing else.
    assert data["_conditions"][unlockable["condition"]] == [[{"kind": "quest_done", "ref": "MAIN"}]]
    [line] = data["_zone_lines"]
    assert "is_enabled" not in line
    assert data["_conditions"][line["condition"]] == [
        [{"kind": "quest_done", "ref": "ALTERNATE"}],
        [{"kind": "quest_done", "ref": "MAIN"}],
        [{"kind": "quest_done", "ref": "PREVIOUS"}, {"kind": "quest_done", "ref": "SECOND"}],
    ]


@pytest.mark.parametrize("quantity", [1, 9])
def test_defeat_quantity_reaches_the_serialized_compatibility_condition(quantity: int) -> None:
    graph, _ = _fixture()
    graph.add_gate(
        Gate(
            SubjectKind.CHARACTER,
            "char:mob",
            "activation:death",
            ((GateAtom(AtomKind.ENCOUNTER_WON, "character:stardust", quantity=quantity),),),
        )
    )
    data = build_mod_guide(graph, compile_graph(graph))
    [placement] = character_spawns(data, "char:mob")
    expected: dict[str, object] = {"kind": "encounter_won", "ref": "character:stardust"}
    if quantity > 1:
        expected["quantity"] = quantity
    assert data["_conditions"][placement["condition"]] == [[expected]]


def _resource_graph(source_type: NodeType) -> EntityGraph:
    quest = quest_node("quest:resource", "RESOURCE", display_name="RESOURCE")
    item = item_node("item:resource", "Resource Item")
    source = Node(
        key=f"{source_type.value}:source",
        type=source_type,
        display_name=f"{source_type.value.title()} Source",
        scene="ResourceScene",
        zone="Resource Zone",
        zone_key="zone:resource",
        level=9,
    )
    return build_graph(
        quest,
        item,
        source,
        Node(
            key="zone:resource",
            type=NodeType.ZONE,
            display_name="Resource Zone",
            scene="ResourceScene",
            level_min=9,
            level_max=9,
        ),
        edges=[
            Edge(source=quest.key, target=item.key, type=EdgeType.REQUIRES_ITEM),
            Edge(
                source=source.key,
                target=item.key,
                type=EdgeType.YIELDS_ITEM,
                chance=100.0 if source_type == NodeType.WATER else None,
                day_chance=100.0 if source_type == NodeType.WATER else None,
                night_chance=100.0 if source_type == NodeType.WATER else None,
            ),
        ],
    )


@pytest.mark.parametrize(
    ("source_type", "expected_type"),
    [
        (NodeType.WATER, "fishing"),
        (NodeType.MINING_NODE, "mining"),
        (NodeType.ITEM_BAG, "pickup"),
    ],
)
def test_build_mod_guide_maps_resource_yields_by_source_node_type(source_type: NodeType, expected_type: str) -> None:
    graph = _resource_graph(source_type)
    required = _main_entry(build_mod_guide(graph, compile_graph(graph)), "quest:resource")["required_items"]

    assert required[0]["sources"][0]["type"] == expected_type


def test_build_mod_guide_rejects_unsupported_resource_yield_source() -> None:
    graph = _resource_graph(NodeType.FORGE)

    with pytest.raises(ValueError):
        build_mod_guide(graph, compile_graph(graph))


def _coordinate_graph(node_type: NodeType, field: str, value: float | None) -> EntityGraph:
    if node_type == NodeType.SPAWN_POINT:
        character = character_node("char:coordinate", "Coordinate Character")
        spawn = Node(
            key="spawn:coordinate",
            type=node_type,
            display_name="Coordinate Spawn",
            scene="CoordinateScene",
            x=1,
            y=2,
            z=3,
        )
        spawn = replace(spawn, **{field: value})
        return build_graph(
            character, spawn, edges=[Edge(source=character.key, target=spawn.key, type=EdgeType.HAS_SPAWN)]
        )
    line = Node(
        key="zone-line:coordinate",
        type=node_type,
        display_name="Coordinate Zone Line",
        scene="CoordinateScene",
        x=1,
        y=2,
        z=3,
        destination_zone_key="zone:destination",
        destination_display="Destination Zone",
    )
    return build_graph(replace(line, **{field: value}))


@pytest.mark.parametrize(
    ("node_type", "field", "value"),
    [
        (node_type, field, value)
        for node_type in (NodeType.SPAWN_POINT, NodeType.ZONE_LINE)
        for field in ("x", "y", "z")
        for value in (None, math.nan, math.inf)
    ],
)
def test_build_mod_guide_rejects_invalid_required_coordinates(
    node_type: NodeType, field: str, value: float | None
) -> None:
    graph = _coordinate_graph(node_type, field, value)
    key = "spawn:coordinate" if node_type == NodeType.SPAWN_POINT else "zone-line:coordinate"

    with pytest.raises(ValueError) as error:
        build_mod_guide(graph, compile_graph(graph))

    assert key in str(error.value)


def _vendor_unlock_graph(multiple: bool = False) -> EntityGraph:
    quest = quest_node("quest:vendor", "VENDOR", display_name="VENDOR")
    item = item_node("item:vendor", "Vendor Unlock Item")
    vendor = character_node("char:vendor", "Unlock Vendor", is_vendor=True)
    gates = [quest_gate(SubjectKind.VENDOR_ITEM, vendor.key, (quest.key,), item=item.key)]
    nodes = [quest, item, vendor]
    if multiple:
        second_item = item_node("item:vendor-second", "Second Vendor Item")
        nodes.append(second_item)
        gates.append(quest_gate(SubjectKind.VENDOR_ITEM, vendor.key, (quest.key,), item=second_item.key))
    return build_graph(*nodes, gates=gates)


def test_build_mod_guide_emits_single_vendor_unlock_names() -> None:
    graph = _vendor_unlock_graph()
    rewards = _main_entry(build_mod_guide(graph, compile_graph(graph)), "quest:vendor")["rewards"]

    assert rewards["vendor_unlock"] == {
        "item_name": "Vendor Unlock Item",
        "vendor_name": "Unlock Vendor",
    }


def test_build_mod_guide_rejects_multiple_vendor_unlocks() -> None:
    graph = _vendor_unlock_graph(multiple=True)

    with pytest.raises(ValueError):
        build_mod_guide(graph, compile_graph(graph))


def _item_step_graph() -> EntityGraph:
    quest = quest_node("quest:item-step", "ITEM_STEP", display_name="ITEM_STEP")
    item = item_node("item:item-step", "Read Me")
    source = character_node("char:item-source", "Item Source", level=11)
    return build_graph(
        quest,
        item,
        source,
        edges=[
            Edge(source=quest.key, target=item.key, type=EdgeType.STEP_READ, group="read-path", ordinal=1),
            Edge(source=quest.key, target=item.key, type=EdgeType.COMPLETED_BY, group="read-path"),
            Edge(source=source.key, target=item.key, type=EdgeType.DROPS_ITEM),
        ],
    )


def test_build_mod_guide_synthesizes_deduped_item_requirements_from_item_steps() -> None:
    graph = _item_step_graph()
    main = _main_entry(build_mod_guide(graph, compile_graph(graph)), "quest:item-step")

    assert main["required_items"] == [
        {
            "item_name": "Read Me",
            "item_stable_key": "item:item-step",
            "quantity": 1,
            "or_group": "read-path",
            "sources": [
                {
                    "type": "drop",
                    "name": "Item Source",
                    "level": 11,
                    "source_key": "char:item-source",
                    "spawn_count": 0,
                }
            ],
        }
    ]
    # Reading is all the player does with it, so one step names the item and where to get it.
    (step,) = main["steps"]
    assert (step["action"], step["target_key"]) == ("read", "item:item-step")
    assert step["sources"] == main["required_items"][0]["sources"]


def test_a_quest_that_starts_with_a_hand_in_has_no_talk_step() -> None:
    quest, giver, item = (
        quest_node("quest:ritual", "RITUAL"),
        character_node("char:giver", "Lucian"),
        item_node("item:a"),
    )
    graph = build_graph(
        quest,
        giver,
        item,
        edges=[
            Edge(quest.key, giver.key, EdgeType.ASSIGNED_BY, method="partial_turnin"),
            Edge(quest.key, item.key, EdgeType.REQUIRES_ITEM),
            Edge(quest.key, giver.key, EdgeType.COMPLETED_BY, method="item_turnin"),
        ],
    )

    steps = _main_entry(build_mod_guide(graph, compile_graph(graph)), quest.key)["steps"]

    assert [step["action"] for step in steps] == ["collect", "turn_in"]
    assert "Lucian" in steps[0]["hint"]


def _level_step_graph() -> EntityGraph:
    quest = quest_node("quest:levels", "LEVELS", display_name="LEVELS")
    zone = Node(
        key="zone:levels",
        type=NodeType.ZONE,
        display_name="Level Zone",
        zone="Level Zone",
        level=16,
        level_min=16,
        level_max=16,
    )
    # Talking to or buying from a character only reaches it, so those use its
    # place level; killing it or looting its drops fights it at its own level.
    character = character_node("char:levels", "Level Character", zone="Level Zone", level=12, place_level=7)
    statue = character_node("char:statue", "Statue", zone="Level Zone", level=99, place_level=16, invulnerable=True)
    keeper = character_node("char:keeper", "Keeper", zone="Level Zone", level=50, place_level=9, invulnerable=True)
    warden = character_node("char:warden", "Warden", zone="Level Zone", level=26, place_level=4, invulnerable=True)
    source = character_node("char:dropper", "Level Dropper", zone="Level Zone", level=18)
    second_source = character_node("char:dropper2", "Another Dropper", zone="Level Zone", level=14)
    # A town without hostiles has no level; a scripted NPC may have no zone.
    townsfolk = character_node("char:townsfolk", "Townsfolk", zone="Quiet Town")
    drifter = character_node("char:drifter", "Drifter")
    item = item_node("item:levels", "Level Item")
    return build_graph(
        quest,
        zone,
        character,
        statue,
        keeper,
        warden,
        source,
        second_source,
        townsfolk,
        drifter,
        item,
        edges=[
            Edge(source=quest.key, target=character.key, type=EdgeType.STEP_TALK, ordinal=1),
            Edge(source=quest.key, target=zone.key, type=EdgeType.STEP_TRAVEL, ordinal=2),
            Edge(source=quest.key, target=townsfolk.key, type=EdgeType.STEP_TALK, ordinal=3),
            Edge(source=quest.key, target=drifter.key, type=EdgeType.STEP_TALK, ordinal=4),
            Edge(source=quest.key, target=statue.key, type=EdgeType.STEP_TALK, ordinal=5),
            Edge(source=quest.key, target=warden.key, type=EdgeType.STEP_KILL, ordinal=6),
            Edge(source=quest.key, target=item.key, type=EdgeType.REQUIRES_ITEM),
            Edge(source=source.key, target=item.key, type=EdgeType.DROPS_ITEM),
            Edge(source=second_source.key, target=item.key, type=EdgeType.DROPS_ITEM),
            Edge(source=warden.key, target=item.key, type=EdgeType.DROPS_ITEM),
            Edge(source=keeper.key, target=item.key, type=EdgeType.SELLS_ITEM),
        ],
    )


def test_build_mod_guide_emits_per_step_level_estimates_and_factors() -> None:
    graph = _level_step_graph()
    steps = _main_entry(build_mod_guide(graph, compile_graph(graph)), "quest:levels")["steps"]
    by_target = {step["target_key"]: step for step in steps}

    assert by_target["char:levels"]["level_estimate"] == {
        "recommended": 7,
        "factors": [{"source": "zone", "name": "Level Zone", "level": 7}],
    }
    assert by_target["char:statue"]["level_estimate"]["recommended"] == 16
    assert by_target["char:warden"]["level_estimate"]["recommended"] == 26
    assert by_target["char:townsfolk"]["level_estimate"] == {"factors": [{"source": "zone", "name": "Quiet Town"}]}
    assert "level_estimate" not in by_target["char:drifter"]
    assert by_target["zone:levels"]["level_estimate"] == {
        "recommended": 16,
        "factors": [{"source": "zone", "name": "Level Zone", "level": 16}],
    }
    assert by_target["item:levels"]["level_estimate"] == {
        "recommended": 9,
        "factors": [
            {"source": "drop", "name": "Another Dropper", "level": 14},
            {"source": "drop", "name": "Level Dropper", "level": 18},
            {"source": "drop", "name": "Warden", "level": 26},
            {"source": "vendor", "name": "Keeper", "level": 9},
        ],
    }


def test_sources_put_vendors_givers_and_pickups_first_within_five_levels() -> None:
    from erenshor.application.guide.mod_writer import _sort_sources

    def ordered(*sources: tuple[str, str, int | None]) -> list[str]:
        values = [{"type": kind, "name": name, "level": level} for kind, name, level in sources]
        _sort_sources(values)
        return [value["name"] for value in values]

    # The easiest other source is level 10, so a level 15 vendor still leads.
    assert ordered(("drop", "Boss", 10), ("vendor", "Shop", 15), ("drop", "Mob", 12)) == ["Shop", "Boss", "Mob"]
    # Six levels more than the easiest drop: the drop leads.
    assert ordered(("drop", "Boss", 10), ("vendor", "Shop", 16)) == ["Boss", "Shop"]
    # Random pools and chests stay last, whatever their level.
    assert ordered(("world_drop", "Any enemy", 1), ("pickup", "Bag", 30), ("drop", "Mob", 40)) == [
        "Bag",
        "Mob",
        "Any enemy",
    ]


def test_sources_within_reach_come_by_chance_and_the_rest_by_level() -> None:
    from erenshor.application.guide.mod_writer import _sort_sources

    values = [
        {"type": "drop", "name": "Night Terror", "level": 13, "chance": 4.5},
        {"type": "drop", "name": "Elder", "level": 40, "chance": 100},
        {"type": "drop", "name": "Restless Thoughts", "level": 15, "chance": 79},
        {"type": "fishing", "name": "Fishing", "level": 14, "day_chance": 60, "night_chance": 0},
        {"type": "drop", "name": "Champion", "level": 30, "chance": 1},
    ]
    _sort_sources(values)

    assert [value["name"] for value in values] == ["Restless Thoughts", "Fishing", "Night Terror", "Champion", "Elder"]


def test_build_mod_guide_separates_required_prerequisites_from_alternatives() -> None:
    names = ("current", "needed", "letter", "gem_a", "gem_b")
    current, needed, letter, gem_a, gem_b = (
        quest_node(f"quest:{name}", name.upper(), display_name=name.title()) for name in names
    )
    graph = build_graph(
        current,
        needed,
        letter,
        gem_a,
        gem_b,
        edges=[
            Edge(source=current.key, target=gem_b.key, type=EdgeType.REQUIRES_QUEST, group="2", note="Gem B"),
            Edge(source=current.key, target=gem_a.key, type=EdgeType.REQUIRES_QUEST, group="2", note="Gem A"),
            Edge(source=current.key, target=letter.key, type=EdgeType.REQUIRES_QUEST, group="1"),
            Edge(source=current.key, target=needed.key, type=EdgeType.REQUIRES_QUEST),
        ],
    )

    entry = _main_entry(build_mod_guide(graph, compile_graph(graph)), "quest:current")

    assert entry["prerequisites"] == [
        {"type": "quest", "quest_key": "quest:needed", "quest_name": "Needed"},
        {"type": "quest", "quest_key": "quest:letter", "quest_name": "Letter", "alternative": 1},
        {"type": "quest", "quest_key": "quest:gem_a", "quest_name": "Gem_A", "item": "Gem A", "alternative": 2},
        {"type": "quest", "quest_key": "quest:gem_b", "quest_name": "Gem_B", "item": "Gem B", "alternative": 2},
    ]


def test_serialize_mod_guide_is_compact_deterministic_and_json() -> None:
    graph, _ = _fixture()
    compiled = compile_graph(graph)
    first = serialize_mod_guide(graph, compiled)
    second = serialize_mod_guide(graph, compiled)

    reversed_graph = EntityGraph()
    for node in reversed(list(graph.all_nodes())):
        reversed_graph.add_node(node)
    for edge in reversed(list(graph.all_edges())):
        reversed_graph.add_edge(edge)
    for gate in reversed(list(graph.all_gates())):
        reversed_graph.add_gate(gate)
    reversed_graph.build_indexes()

    assert first == second
    assert first == serialize_mod_guide(reversed_graph, compile_graph(reversed_graph))
    assert "\n" not in first
    assert " : " not in first
    parsed = json.loads(first)
    assert all(math.isfinite(value) for value in _finite_floats(parsed))
    assert_wire_roundtrip(first, build_mod_guide(graph, compiled))
    assert next(iter(parsed)) == "_strings"
    assert parsed["_strings"]


def _finite_floats(value: object) -> list[float]:
    if isinstance(value, float):
        return [value]
    if isinstance(value, dict):
        return [number for child in value.values() for number in _finite_floats(child)]
    if isinstance(value, list):
        return [number for child in value for number in _finite_floats(child)]
    return []


def _arena_step_graph() -> EntityGraph:
    quest = quest_node("quest:arena", "ARENA", display_name="ARENA")
    token = item_node("item:vith-token", "Vith Token")
    fee = item_node("item:vith-coin", "Vith Coin")
    completer = character_node("char:arena-master", "Arena Master")
    enemy = character_node("char:arena-enemy", "Arena Wave Enemy")
    return build_graph(
        quest,
        token,
        fee,
        completer,
        enemy,
        edges=[
            Edge(source=quest.key, target=token.key, type=EdgeType.REQUIRES_ITEM, quantity=1),
            Edge(source=quest.key, target=completer.key, type=EdgeType.COMPLETED_BY, method="item_turnin"),
            Edge(source=quest.key, target=completer.key, type=EdgeType.STEP_TURN_IN, ordinal=20),
            Edge(source=quest.key, target=fee.key, type=EdgeType.STEP_BUY, ordinal=25, quantity=1),
            Edge(source=quest.key, target=enemy.key, type=EdgeType.STEP_KILL, ordinal=30, quantity=3),
        ],
    )


def test_build_mod_guide_emits_arena_steps_in_ordinal_order_and_dedupes_turn_in() -> None:
    graph = _arena_step_graph()
    main = _main_entry(build_mod_guide(graph, compile_graph(graph)), "quest:arena")

    assert main["completion"] == [
        {
            "method": "item_turnin",
            "source_name": "Arena Master",
            "source_type": "character",
            "source_stable_key": "char:arena-master",
        }
    ]
    steps = main["steps"]
    assert [(step["action"], step["target_key"]) for step in steps] == [
        ("collect", "item:vith-token"),
        ("turn_in", "char:arena-master"),
        ("buy", "item:vith-coin"),
        ("kill", "char:arena-enemy"),
    ]
    turn_in = steps[1]
    assert "quantity" not in turn_in
    buy = steps[2]
    assert buy["quantity"] == 1
    assert buy["description"] == "Buy Vith Coin."
    kill = steps[3]
    assert kill["quantity"] == 3
    assert kill["description"] == "Defeat 3x Arena Wave Enemy."
    assert sum(step["action"] == "turn_in" for step in steps) == 1


def test_build_mod_guide_rejects_duplicate_db_names() -> None:
    first = quest_node("quest:first", "FIRST")
    second = quest_node("quest:second", "SECOND")
    graph = build_graph(first, second)
    compiled = compile_graph(graph)
    second.db_name = "FIRST"

    with pytest.raises(ValueError, match="duplicate quest db_name"):
        build_mod_guide(graph, compiled)


@pytest.mark.parametrize(
    ("background", "expected"),
    [
        (
            BackgroundSource("world_drop", "Any enemy above level 15", 0.1, level=16),
            {"type": "world_drop", "name": "Any enemy above level 15", "chance": 0.1, "level": 16},
        ),
        (
            BackgroundSource("world_drop", "Any enemy", 0.625, level=1),
            {"type": "world_drop", "name": "Any enemy", "chance": 0.625, "level": 1},
        ),
        (
            BackgroundSource("fishing_bonus", "Any fishing catch", 1.25),
            {"type": "fishing_bonus", "name": "Any fishing catch", "chance": 1.25},
        ),
        (
            BackgroundSource(
                "treasure_chest",
                "Treasure map chest",
                56.57,
                level=30,
                level_max=35,
                source_key="character:treasurechest 30-35",
                instruction="Read a Treasure Map and dig at the marked spot.",
            ),
            {
                "type": "treasure_chest",
                "name": "Treasure map chest",
                "chance": 56.57,
                "level": 30,
                "level_max": 35,
                "source_key": "character:treasurechest 30-35",
                "instruction": "Read a Treasure Map and dig at the marked spot.",
            },
        ),
    ],
)
def test_background_sources_sort_last_without_changing_levels(background: BackgroundSource, expected: dict) -> None:
    quest = quest_node("quest:main", "MAIN", level=40)
    item = item_node("item:required", background_sources=[background])
    vendor = character_node("character:vendor", "Vendor", level=99, place_level=99)
    graph = build_graph(
        quest,
        item,
        vendor,
        edges=[
            Edge(quest.key, item.key, EdgeType.REQUIRES_ITEM),
            Edge(vendor.key, item.key, EdgeType.SELLS_ITEM),
        ],
    )
    entry = _main_entry(build_mod_guide(graph, compile_graph(graph)))
    sources = entry["required_items"][0]["sources"]
    assert sources == [
        {
            "type": "vendor",
            "name": "Vendor",
            "level": 99,
            "source_key": vendor.key,
            "instruction": "Buy item:required.",
        },
        expected,
    ]
    assert entry["level_estimate"] == {"recommended": 40}
    assert entry["steps"][0]["level_estimate"] == {
        "recommended": 99,
        "factors": [{"source": "vendor", "name": "Vendor", "level": 99}],
    }
    assert not build_mod_guide(graph, compile_graph(graph))["_character_spawns"]

    graph = build_graph(quest, item, edges=[Edge(quest.key, item.key, EdgeType.REQUIRES_ITEM)])
    entry = _main_entry(build_mod_guide(graph, compile_graph(graph)))
    assert entry["required_items"][0]["sources"] == [expected]
    assert "level_estimate" not in entry["steps"][0]


@pytest.mark.parametrize("level", [None, 1, 30])
def test_item_use_includes_used_item_sources_and_obtainability_level(level: int | None) -> None:
    quest = quest_node("quest:main", "MAIN")
    used = item_node("item:bag", "Bag of Offering Stones", obtainability_level=level)
    created = item_node("item:stone", "Offering Stone")
    vendor = character_node("character:vendor", "Vendor", level=25, place_level=25)
    graph = build_graph(
        quest,
        used,
        created,
        vendor,
        edges=[
            Edge(quest.key, created.key, EdgeType.REQUIRES_ITEM),
            Edge(used.key, created.key, EdgeType.CREATES_ITEM),
            Edge(vendor.key, used.key, EdgeType.SELLS_ITEM),
        ],
    )
    entry = _main_entry(build_mod_guide(graph, compile_graph(graph)))
    expected = {
        "type": "item_use",
        "name": "Bag of Offering Stones",
        "source_key": used.key,
        "instruction": "Use Bag of Offering Stones.",
        "children": [
            {
                "type": "vendor",
                "name": "Vendor",
                "level": 25,
                "source_key": vendor.key,
                "instruction": "Buy Bag of Offering Stones.",
            }
        ],
    }
    if level is not None:
        expected["level"] = level
    assert entry["required_items"][0]["sources"] == [expected]
    if level is None:
        assert "level_estimate" not in entry["steps"][0]
    else:
        assert entry["steps"][0]["level_estimate"]["recommended"] == level


def test_item_use_cycles_terminate_and_preserve_other_sources() -> None:
    quest = quest_node("quest:main", "MAIN")
    a, b = item_node("item:a", "A"), item_node("item:b", "B")
    source = Node("itembag:source", NodeType.ITEM_BAG, "Source", scene="Forest", level=5)
    graph = build_graph(
        quest,
        a,
        b,
        source,
        edges=[
            Edge(quest.key, a.key, EdgeType.REQUIRES_ITEM),
            Edge(a.key, b.key, EdgeType.CREATES_ITEM),
            Edge(b.key, a.key, EdgeType.CREATES_ITEM),
            Edge(source.key, b.key, EdgeType.YIELDS_ITEM),
        ],
    )
    entry = _main_entry(build_mod_guide(graph, compile_graph(graph)))
    assert entry["required_items"][0]["sources"][0]["children"] == [
        {
            "type": "pickup",
            "name": "Source",
            "scene": "Forest",
            "level": 5,
            "source_key": source.key,
        }
    ]


def test_manual_pickup_preserves_instruction_and_requires_the_quest_that_enables_it() -> None:
    quest = quest_node("quest:main", "MAIN")
    claim = quest_node("quest:claim", "CLAIM")
    item = item_node("item:box", "Box of Portals")
    table = Node(
        "itembag:planning-table",
        NodeType.ITEM_BAG,
        "Planning Table",
        scene="Reliquary",
        level=16,
        description="Take it from the planning table's portal slot.",
        x=267.39566,
        y=0.09062946,
        z=321.30356,
    )
    graph = build_graph(
        quest,
        claim,
        item,
        table,
        edges=[
            Edge(quest.key, item.key, EdgeType.REQUIRES_ITEM),
            Edge(table.key, item.key, EdgeType.YIELDS_ITEM),
        ],
        # The table exists only once the claim quest is complete.
        gates=[quest_gate(SubjectKind.ITEM_BAG, table.key, (claim.key,))],
    )
    data = build_mod_guide(graph, compile_graph(graph))
    [source] = _main_entry(data)["required_items"][0]["sources"]
    assert source == {
        "type": "pickup",
        "name": "Planning Table",
        "scene": "Reliquary",
        "level": 16,
        "source_key": table.key,
        "instruction": "Take it from the planning table's portal slot.",
        "condition": source["condition"],
    }
    assert data["_conditions"][source["condition"]] == [[{"kind": "quest_done", "ref": "CLAIM"}]]


def test_placements_index_their_entry_lines_and_keys_name_their_door_zones() -> None:
    def line(key: str, x: float) -> Node:
        return Node(
            key=key,
            type=NodeType.ZONE_LINE,
            display_name=key,
            scene="Island",
            x=x,
            y=0,
            z=0,
            destination_zone_key="zone:tomb",
            destination_display="Island Tomb",
        )

    key = GateAtom(AtomKind.KEY_HELD, "item:key")
    graph = build_graph(
        Node(key="zone:tomb", type=NodeType.ZONE, display_name="Island Tomb", scene="Tomb"),
        line("zoneline:beach", 1),
        line("zoneline:lighthouse", 2),
        character_node("char:demon"),
        spawn_node("spawn:ledge", scene="Tomb", zone_key="zone:tomb"),
        item_node("item:key", "Lighthouse Key", game_id="7"),
        edges=[Edge(source="char:demon", target="spawn:ledge", type=EdgeType.HAS_SPAWN)],
        gates=[Gate(SubjectKind.CHARACTER, "char:demon", "door:tomb:1.00:2.00:3.00", ((key,),))],
    )
    graph.add_entry("char:demon", "zoneline:lighthouse")

    data = build_mod_guide(graph, compile_graph(graph))

    [placement] = character_spawns(data, "char:demon")
    assert [data["_zone_lines"][index]["x"] for index in placement["entries"]] == [2]
    assert data["_gate_items"]["item:key"]["door_zones"] == ["Island Tomb"]


def test_wire_decoder_expands_pooled_names_values_native_references_and_masked_rows() -> None:
    spawn = {"scene": "Town", "stable_key": "spawn:shared", "x": 1, "y": 2, "z": 3}
    place = {
        "marker_stable_key": "spawn:shared",
        "place_key": "0",
        "scene": "Town",
        "source_copy_stable_key": "character:copy",
        "x": 1,
        "y": 2,
        "z": 3,
    }

    def masked(value: dict[str, object], fields: tuple[str, ...]) -> list[object]:
        return [
            sum(1 << index for index, field in enumerate(fields) if field in value),
            *(value[field] for field in fields if field in value),
        ]

    encoded = {
        "_strings": ["~literal", "pooled-property", "pooled-value"],
        "_version": 13,
        "~1": "~2",
        "literal": "~0",
        "object": {"$id": "1", "name": "~2"},
        "same_object": {"$ref": "1"},
        "list": {"$id": "2", "$values": [{"$ref": "1"}]},
        "same_list": {"$ref": "2"},
        "_spawn_points": [masked(spawn, SPAWN_FIELDS)],
        "_character_spawns": {"character:copy": [0]},
        "_place_sets": {"places:one": [masked(place, PLACE_FIELDS)]},
    }
    decoded = decode_mod_guide(json.dumps(encoded))
    assert decoded["pooled-property"] == "pooled-value"
    assert decoded["literal"] == "~literal"
    assert decoded["object"] is decoded["same_object"]
    assert decoded["list"] is decoded["same_list"]
    assert decoded["list"][0] is decoded["object"]
    assert character_spawns(decoded, "character:copy") == [spawn]
    assert decoded["_place_sets"]["places:one"] == [place]
    assert "_strings" not in decoded


def test_wire_decoder_accepts_unpooled_object_rows() -> None:
    guide = {
        "_version": 13,
        "_spawn_points": [{"stable_key": "spawn:one", "scene": "Town", "x": 1, "y": 2, "z": 3}],
        "_character_spawns": {"character:one": [0]},
        "_place_sets": {"places:one": [{"place_key": "0", "relation": "fixed", "scene": "Town"}]},
    }
    assert decode_mod_guide(json.dumps(guide)) == guide


def test_shared_spawn_indexes_deduplicate_payloads_not_marker_identity() -> None:
    graph = build_graph(
        quest_node("quest:gate", "GATE"),
        *(character_node(f"character:{index}") for index in range(3)),
        spawn_node("spawn:shared", x=1.23456789123, y=-5.67891234567, z=9.12345678912),
        edges=[Edge(f"character:{index}", "spawn:shared", EdgeType.HAS_SPAWN) for index in range(3)],
        gates=[quest_gate(SubjectKind.CHARACTER, "character:2", ("quest:gate",))],
    )
    compiled = compile_graph(graph)
    semantic = build_mod_guide(graph, compiled)
    wire = decode_mod_guide(serialize_mod_guide(graph, compiled))
    assert len(wire["_spawn_points"]) == 2
    assert wire["_character_spawns"]["character:0"] == wire["_character_spawns"]["character:1"]
    assert wire["_character_spawns"]["character:0"] != wire["_character_spawns"]["character:2"]
    assert {spawn["stable_key"] for spawn in wire["_spawn_points"]} == {"spawn:shared"}
    assert "condition" not in character_spawns(wire, "character:0")[0]
    assert "condition" in character_spawns(wire, "character:2")[0]
    assert all("night_spawn" not in spawn and "is_directly_placed" not in spawn for spawn in wire["_spawn_points"])
    assert_wire_roundtrip(serialize_mod_guide(graph, compiled), semantic)


def test_wire_pools_literal_tilde_strings_and_omits_nulls_and_empty_condition_lists() -> None:
    graph, nodes = _fixture()
    main = nodes["main"]
    assert isinstance(main, Node)
    main.description = "~literal description"
    graph.add_node(character_node("~literal-key", encounter_tier="boss"))
    graph.add_node(quest_node("quest:duplicate", "DUPLICATE"))
    graph.add_edge(Edge("quest:duplicate", "item:alpha", EdgeType.REQUIRES_ITEM, quantity=2))
    graph.build_indexes()
    compiled = compile_graph(graph)
    serialized = serialize_mod_guide(graph, compiled)
    wire = json.loads(serialized)
    assert "~literal description" in wire["_strings"]
    assert _main_entry(decode_mod_guide(serialized))["description"] == "~literal description"
    assert decode_mod_guide(serialized)["_encounter_tiers"]["~literal-key"] == "boss"
    assert all(f'"{name}":' in serialized for name in ("$id", "$ref", "$values"))

    def assert_compact(value: object) -> None:
        assert value is not None
        if isinstance(value, dict):
            for key, child in value.items():
                if key in {"$id", "$ref"}:
                    assert isinstance(child, str) and not child.startswith("~")
                if key in {"conditions", "entry_zone_line_keys"}:
                    assert child
                assert_compact(child)
        elif isinstance(value, list):
            for child in value:
                assert_compact(child)

    assert_compact(wire)
    assert_compact(decode_mod_guide(serialized))
    assert_wire_roundtrip(serialized, build_mod_guide(graph, compiled))


def test_wire_does_not_share_equal_shaped_unrelated_dtos_or_empty_lists() -> None:
    from erenshor.application.guide.wire import encode_guide

    guide = {
        "_version": 13,
        "_character_spawns": {},
        "_place_sets": {},
        "_zone_lookup": {"Town": {"display_name": "Shared name"}},
        "_furniture_sets": {"item:furniture": {"display_name": "Shared name"}},
        "_zone_lines": [],
        "_conditions": [],
        "quests": [{"flags": {}, "rewards": {}}],
    }
    encoded = encode_guide(guide)
    serialized = json.dumps(encoded)
    decoded = decode_mod_guide(serialized)
    zone = decoded["_zone_lookup"]["Town"]
    furniture = decoded["_furniture_sets"]["item:furniture"]
    assert zone == furniture
    assert zone is not furniture
    assert decoded["_zone_lines"] == decoded["_conditions"]
    assert decoded["_zone_lines"] is not decoded["_conditions"]
    assert decoded["quests"][0]["flags"] == decoded["quests"][0]["rewards"]
    assert decoded["quests"][0]["flags"] is not decoded["quests"][0]["rewards"]
    assert '"$ref"' not in serialized
