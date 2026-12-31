"""The guide states the quest facts of the clean database, for quests whose facts it once got wrong."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:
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
