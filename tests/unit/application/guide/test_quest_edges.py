"""Quest edges follow the routes and prerequisites of the clean database."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from typing import TYPE_CHECKING, Any

import pytest

from erenshor.application.guide.quest_edges import QuestFacts, build_quest_edges, drop_circular_endings
from erenshor.application.guide.schema import AtomKind, Edge, EdgeType, GateAtom, Node, NodeType, SubjectKind
from erenshor.domain.value_objects.progression import ProgressionLink, ProgressionPrerequisite

from .fixtures import build_graph, character_node, item_node, quest_gate, quest_node

if TYPE_CHECKING:
    from erenshor.application.guide.graph import EntityGraph


class _Progression:
    """The two reads of the progression repository, from (node, alternative, prerequisite, relation, via) rows."""

    def __init__(self, *rows: tuple[str, int, str, str, str]) -> None:
        self._requires: dict[str, list[ProgressionPrerequisite]] = defaultdict(list)
        for node, alternative, other, relation, via in rows:
            self._requires[node].append(ProgressionPrerequisite(other, alternative, (ProgressionLink(relation, via),)))

    def requires(self, key: str) -> tuple[ProgressionPrerequisite, ...]:
        return tuple(self._requires.get(key, ()))

    def get_node(self, key: str) -> None:
        return None


def _route(quest: str, phase: str, method: str, source: str, **values: Any) -> dict[str, Any]:
    return {
        "route_key": values.pop("route_key", f"{quest}/{phase}/{method}/{source}"),
        "quest_stable_key": quest,
        "phase": phase,
        "method": method,
        "source_stable_key": source,
        "variant_resource_name": None,
        "keywords": None,
        "note": None,
        "grants_resource_rewards": 0,
        **values,
    }


def _build(
    graph: EntityGraph,
    *routes: dict[str, Any],
    conditions: dict[str, list[tuple[str, str]]] | None = None,
    progression: _Progression | None = None,
    variant_items: list[tuple[str, str, str]] | None = None,
) -> EntityGraph:
    atoms = {
        key: [{"atom_kind": kind, "atom_stable_key": ref} for kind, ref in values]
        for key, values in (conditions or {}).items()
    }
    facts = QuestFacts(list(routes), atoms, progression or _Progression(), variant_items or [])  # type: ignore[arg-type]
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript(
            """
            CREATE TABLE characters (stable_key, shout_trigger_quest_stable_key, shout_trigger_keyword);
            CREATE TABLE quest_variants (resource_name, quest_stable_key);
            CREATE TABLE quest_complete_other_quests (quest_variant_resource_name, completed_quest_stable_key);
            CREATE TABLE quest_faction_affects (quest_variant_resource_name, faction_stable_key, modifier_value);
            INSERT INTO characters VALUES ('char:hermit', 'quest:shout', 'Azynthi');
            """
        )
        build_quest_edges(connection, graph, facts)
    finally:
        connection.close()
    graph.build_indexes()
    return graph


def _edges(graph: EntityGraph, quest: str, edge_type: EdgeType) -> list[Edge]:
    return graph.out_edges(quest, edge_type)


def test_one_start_stands_alone_and_several_form_one_group() -> None:
    graph = _build(
        build_graph(quest_node("quest:single"), quest_node("quest:items"), *map(item_node, ("item:a", "item:b"))),
        _route("quest:single", "start", "item_read", "item:a"),
        _route("quest:items", "start", "item_read", "item:a"),
        _route("quest:items", "start", "item_read", "item:b"),
    )

    (single,) = _edges(graph, "quest:single", EdgeType.ASSIGNED_BY)
    assert (single.method, single.group) == ("item_read", None)
    alternatives = _edges(graph, "quest:items", EdgeType.ASSIGNED_BY)
    assert {edge.target for edge in alternatives} == {"item:a", "item:b"}
    assert {edge.group for edge in alternatives} == {"acquisition:quest:items"}


def test_a_start_closes_only_for_a_condition_other_than_its_own_completion() -> None:
    graph = _build(
        build_graph(quest_node("quest:papers"), character_node("char:giver"), item_node("item:papers")),
        _route("quest:papers", "start", "dialog", "char:giver", route_key="route:papers", keywords="problem, help"),
        conditions={"route:papers": [("quest_not_done", "quest:papers"), ("item_not_owned", "item:papers")]},
    )

    (start,) = _edges(graph, "quest:papers", EdgeType.ASSIGNED_BY)
    assert (start.keyword, start.route_key) == ("problem", "route:papers")
    (gate,) = graph.gates_for(SubjectKind.QUEST_ROUTE, "route:papers")
    assert gate.groups == ((GateAtom(AtomKind.ITEM_NOT_HELD, "item:papers"),),)


@pytest.mark.parametrize(
    ("closed_first", "keywords"),
    [(True, ["Elwio", "sadness"]), (False, ["sadness"])],
)
def test_a_giver_keeps_a_second_line_only_while_the_first_can_close(closed_first: bool, keywords: list[str]) -> None:
    lines = [
        _route("quest:wish", "start", "dialog", "char:wish", route_key="route:key", keywords="Elwio"),
        _route("quest:wish", "start", "dialog", "char:wish", route_key="route:open", keywords="sadness"),
    ]
    graph = _build(
        build_graph(quest_node("quest:wish"), character_node("char:wish"), item_node("item:key")),
        *(lines if closed_first else reversed(lines)),
        conditions={"route:key": [("item_not_owned", "item:key")]},
    )

    assert [edge.keyword for edge in _edges(graph, "quest:wish", EdgeType.ASSIGNED_BY)] == keywords


def test_completions_share_their_group_and_keyword_with_the_step_that_does_them() -> None:
    zone = Node(key="zone:here", type=NodeType.ZONE, display_name="Here")
    graph = _build(
        build_graph(
            *map(quest_node, ("quest:both", "quest:talk", "quest:shout")),
            *map(character_node, ("char:bassle", "char:hermit")),
            zone,
        ),
        _route("quest:both", "completion", "talk", "char:bassle", keywords="taking"),
        _route("quest:both", "completion", "zone", "zone:here"),
        _route("quest:talk", "completion", "talk", "char:bassle"),
        _route("quest:shout", "completion", "shout", "char:hermit"),
    )

    for edge_type in (EdgeType.COMPLETED_BY, EdgeType.STEP_TALK, EdgeType.STEP_TRAVEL):
        for edge in _edges(graph, "quest:both", edge_type):
            assert edge.group == "completion:quest:both"
            assert edge.keyword == ("taking" if edge.target == "char:bassle" else None)
    assert [edge.group for edge in _edges(graph, "quest:talk", EdgeType.STEP_TALK)] == [None]
    assert [edge.keyword for edge in _edges(graph, "quest:shout", EdgeType.STEP_SHOUT)] == ["Azynthi"]


def test_a_scripted_event_lists_what_it_waits_for_and_then_what_the_player_does() -> None:
    zone = Node(key="zone:island", type=NodeType.ZONE, display_name="Island")
    graph = _build(
        build_graph(quest_node("quest:isle"), item_node("item:flint"), zone),
        _route("quest:isle", "completion", "scripted", "zone:island", route_key="event", note="Light every torch"),
        conditions={"event": [("item_held", "item:flint")]},
    )

    assert [edge.target for edge in _edges(graph, "quest:isle", EdgeType.REQUIRES_ITEM)] == ["item:flint"]
    (event,) = _edges(graph, "quest:isle", EdgeType.STEP_EVENT)
    assert (event.target, event.note) == ("zone:island", "Light every torch")


def test_an_ending_by_an_item_that_only_the_finished_quest_yields_is_dropped() -> None:
    quest = quest_node("quest:claim", "CLAIM")
    gate = quest_gate(SubjectKind.ITEM_BAG, "bag:table", ("quest:claim",))
    graph = build_graph(
        quest,
        item_node("item:box"),
        item_node("item:letter"),
        character_node("char:fiend"),
        Node("bag:table", NodeType.ITEM_BAG, "Table"),
        Node("bag:chest", NodeType.ITEM_BAG, "Chest"),
        edges=[
            Edge("bag:table", "item:box", EdgeType.YIELDS_ITEM),
            Edge("bag:table", "item:letter", EdgeType.YIELDS_ITEM),
            Edge("bag:chest", "item:letter", EdgeType.YIELDS_ITEM),
        ],
        gates=[gate],
    )
    _build(
        graph,
        _route(quest.key, "completion", "read", "item:box"),
        _route(quest.key, "completion", "read", "item:letter"),
        _route(quest.key, "completion", "death", "char:fiend"),
    )

    drop_circular_endings(graph)

    assert {edge.target for edge in _edges(graph, quest.key, EdgeType.COMPLETED_BY)} == {"item:letter", "char:fiend"}
    assert {edge.target for edge in _edges(graph, quest.key, EdgeType.STEP_READ)} == {"item:letter"}


def _prerequisites(graph: EntityGraph, quest: str) -> set[tuple[str, str | None, str | None]]:
    return {(edge.target, edge.group, edge.note) for edge in _edges(graph, quest, EdgeType.REQUIRES_QUEST)}


def test_a_locked_area_stands_for_the_quests_that_open_it() -> None:
    graph = _build(
        build_graph(*map(quest_node, ("quest:arena", "quest:rune", "quest:hall", "quest:first"))),
        progression=_Progression(
            ("quest:arena", 0, "zone:plane", "turn in to", "char:master"),
            ("zone:plane", 0, "quest:rune", "barrier", "barrier:portal"),
            ("zone:plane", 0, "zone:hall", "zone line", "line:hall"),
            ("zone:hall", 0, "quest:hall", "barrier", "barrier:hall"),
            ("quest:rune", 0, "quest:first", "started", "quest_start:quest:rune"),
            # Named beside the rune, which already needs it.
            ("zone:plane", 0, "quest:first", "barrier", "barrier:portal"),
        ),
    )

    assert _prerequisites(graph, "quest:arena") == {("quest:rune", None, None), ("quest:hall", None, None)}


def test_alternatives_stay_apart_from_what_every_way_needs() -> None:
    names = ("quest:planes", "quest:hall", "quest:rune_a", "quest:rune_b", "quest:candle", "quest:ritual")
    graph = _build(
        build_graph(*map(quest_node, names)),
        progression=_Progression(
            ("quest:planes", 1, "zone:plane_a", "enter", "zone:plane_a"),
            ("quest:planes", 2, "zone:plane_b", "enter", "zone:plane_b"),
            ("zone:plane_a", 0, "quest:hall", "barrier", "barrier:hall"),
            ("zone:plane_a", 0, "quest:rune_a", "barrier", "barrier:a"),
            ("zone:plane_b", 0, "quest:hall", "barrier", "barrier:hall"),
            ("zone:plane_b", 0, "quest:rune_b", "barrier", "barrier:b"),
            # One of these ways needs no quest, so neither is needed first.
            ("quest:candle", 1, "quest:ritual", "talk to", "char:priest"),
            ("quest:candle", 2, "zone:open", "enter", "zone:open"),
        ),
    )

    assert _prerequisites(graph, "quest:planes") == {
        ("quest:hall", None, None),
        ("quest:rune_a", "1", None),
        ("quest:rune_b", "2", None),
    }
    assert _prerequisites(graph, "quest:candle") == set()


def test_a_prerequisite_names_its_items_only_when_nothing_else_needs_the_quest() -> None:
    progression = _Progression(
        ("quest:ring", 0, "quest:letter", "required item", "item:stone"),
        ("quest:next", 0, "quest:letter", "started", "quest_start:quest:next"),
    )
    letter = _route(
        "quest:letter", "completion", "turn_in", "char:a", variant_resource_name="LETTER", grants_resource_rewards=1
    )

    def build(*variant_items: tuple[str, str, str]) -> EntityGraph:
        return _build(
            build_graph(
                *map(quest_node, ("quest:ring", "quest:next", "quest:letter")),
                character_node("char:a"),
                item_node("item:stone", "Offering Stone"),
            ),
            letter,
            progression=progression,
            variant_items=list(variant_items),
        )

    # The letter only opens the way to the stone, so the player has to be told of the quest.
    assert _prerequisites(build(), "quest:ring") == {("quest:letter", None, None)}
    graph = build(("LETTER", "quest:letter", "item:stone"))
    assert _prerequisites(graph, "quest:ring") == {("quest:letter", None, "Offering Stone")}
    assert _prerequisites(graph, "quest:next") == {("quest:letter", None, None)}
