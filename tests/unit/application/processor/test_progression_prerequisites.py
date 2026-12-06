from __future__ import annotations

import sqlite3

import pytest

from erenshor.application.processor.progression import EXPANSION_LIMIT, Need, ProgressionBuilder
from erenshor.application.processor.writer import _DDL


def _graph(nodes: dict[str, str], ways: list[tuple[str, list[Need]]]) -> ProgressionBuilder:
    connection = sqlite3.connect(":memory:")
    connection.executescript(_DDL)
    graph = ProgressionBuilder(connection, (), ())
    graph.node("start", "mechanism")
    graph.add("start", (), "start")
    for key, kind in nodes.items():
        graph.node(key, kind)
    for index, (key, needs) in enumerate(ways):
        graph.add(key, needs or [Need("from", "start")], f"fact-{index}")
    graph.mark_milestones()
    graph.order()
    graph.derive_prerequisites()
    graph.derive_quest_items()
    graph.derive_chains()
    connection.close()
    return graph


def test_a_quest_requires_the_quest_whose_reward_creates_its_item():
    graph = _graph(
        {"quest:first": "quest", "quest:second": "quest", "item:bag": "item", "item:stone": "item"},
        [
            ("quest:first", []),
            ("item:bag", [Need("reward", "quest:first")]),
            ("item:stone", [Need("contained in", "item:bag")]),
            ("quest:second", [Need("required item", "item:stone")]),
        ],
    )
    assert graph.prerequisites == {"quest:second": ("quest:first",)}
    assert graph.prerequisite_choices == {}
    assert graph.prerequisite_links == {("quest:second", "quest:first"): {("required item", "item:stone")}}


def test_a_game_assigned_quest_is_a_prerequisite_like_any_other():
    graph = _graph(
        {"quest:first": "quest", "quest:second": "quest"},
        [("quest:first", []), ("quest:second", [Need("after", "quest:first")])],
    )
    assert graph.prerequisites == {"quest:second": ("quest:first",)}
    assert graph.prerequisite_links == {("quest:second", "quest:first"): {("after", "quest:first")}}


def test_a_locked_zone_stops_the_walk():
    graph = _graph(
        {
            "zone:open": "zone",
            "zone:locked": "zone",
            "quest:unlock": "quest",
            "character:giver": "character",
            "quest:inside": "quest",
        },
        [
            ("zone:open", []),
            ("quest:unlock", [Need("enter", "zone:open")]),
            ("zone:locked", [Need("quest done", "quest:unlock"), Need("zone line", "zone:open")]),
            ("character:giver", [Need("in zone", "zone:locked")]),
            ("quest:inside", [Need("talk to", "character:giver")]),
        ],
    )
    assert graph.prerequisites == {"zone:locked": ("quest:unlock",), "quest:inside": ("zone:locked",)}
    assert graph.prerequisite_links["quest:inside", "zone:locked"] == {("talk to", "character:giver")}


def test_either_of_two_quests_is_one_group_and_neither_is_required():
    graph = _graph(
        {"quest:a": "quest", "quest:b": "quest", "quest:gate": "quest", "quest:next": "quest"},
        [
            ("quest:a", []),
            ("quest:b", []),
            ("quest:gate", []),
            ("quest:next", [Need("after", "quest:a"), Need("quest done", "quest:gate")]),
            ("quest:next", [Need("after", "quest:b"), Need("quest done", "quest:gate")]),
        ],
    )
    assert graph.prerequisites == {"quest:next": ("quest:gate",)}
    assert graph.prerequisite_choices == {"quest:next": (("quest:a",), ("quest:b",))}


def test_a_quest_that_only_one_of_several_sources_passes_is_no_prerequisite():
    graph = _graph(
        {"quest:reward": "quest", "character:wolf": "character", "item:pelt": "item", "quest:pelts": "quest"},
        [
            ("quest:reward", []),
            ("character:wolf", []),
            ("item:pelt", [Need("reward", "quest:reward")]),
            ("item:pelt", [Need("drops", "character:wolf")]),
            ("quest:pelts", [Need("required item", "item:pelt")]),
        ],
    )
    assert graph.prerequisites == {}
    assert graph.prerequisite_choices == {}
    assert graph.prerequisite_links == {}


def test_a_prerequisite_that_another_prerequisite_requires_is_left_out():
    graph = _graph(
        {"quest:a": "quest", "quest:b": "quest", "quest:c": "quest"},
        [
            ("quest:a", []),
            ("quest:b", [Need("after", "quest:a")]),
            ("quest:c", [Need("quest done", "quest:a"), Need("quest done", "quest:b")]),
        ],
    )
    assert graph.prerequisites == {"quest:b": ("quest:a",), "quest:c": ("quest:b",)}
    assert ("quest:c", "quest:a") not in graph.prerequisite_links


def test_a_quest_that_rewards_what_it_requires_is_not_its_own_prerequisite():
    graph = _graph(
        {"quest:other": "quest", "character:keeper": "character", "item:token": "item", "quest:loop": "quest"},
        [
            ("quest:other", []),
            ("character:keeper", [Need("quest done", "quest:other")]),
            ("item:token", [Need("drops", "character:keeper")]),
            ("item:token", [Need("reward", "quest:loop")]),
            ("quest:loop", [Need("required item", "item:token")]),
        ],
    )
    assert graph.prerequisites == {"quest:loop": ("quest:other",)}
    assert graph.prerequisite_choices == {}


def test_a_barrier_connects_a_zone_to_the_quest_that_opens_it():
    graph = _graph(
        {"zone:open": "zone", "quest:key": "quest", "door:gate": "barrier", "zone:locked": "zone"},
        [
            ("zone:open", []),
            ("quest:key", []),
            ("door:gate", [Need("quest done", "quest:key")]),
            ("zone:locked", [Need("barrier", "door:gate"), Need("zone line", "zone:open")]),
        ],
    )
    assert graph.prerequisites == {"zone:locked": ("quest:key",)}
    assert graph.prerequisite_links == {("zone:locked", "quest:key"): {("barrier", "door:gate")}}


def test_an_alternative_through_a_zone_that_requires_this_zone_leads_back():
    graph = _graph(
        {
            "zone:open": "zone",
            "quest:key": "quest",
            "zone:step": "zone",
            "object:statue": "barrier",
            "zone:tomb": "zone",
        },
        [
            ("zone:open", []),
            ("quest:key", []),
            ("zone:step", [Need("quest done", "quest:key"), Need("zone line", "zone:open")]),
            ("zone:step", [Need("zone line", "zone:tomb")]),
            ("object:statue", [Need("in zone", "zone:step")]),
            ("zone:tomb", [Need("barrier", "object:statue"), Need("zone line", "zone:step")]),
        ],
    )
    assert graph.prerequisites == {"zone:step": ("quest:key",), "zone:tomb": ("zone:step",)}
    assert graph.prerequisite_choices == {}


def test_needs_that_must_stay_undone_and_advisory_needs_add_nothing():
    graph = _graph(
        {"quest:later": "quest", "quest:boss": "quest", "quest:now": "quest"},
        [
            ("quest:later", []),
            ("quest:boss", []),
            (
                "quest:now",
                [Need("quest not done", "quest:later"), Need("defeated", "quest:boss", advisory=True)],
            ),
        ],
    )
    assert graph.prerequisites == {}


def test_an_anchor_without_a_usable_way_neither_has_prerequisites_nor_is_one():
    graph = _graph(
        {"item:lost": "item", "quest:stuck": "quest", "quest:after": "quest"},
        [
            ("quest:stuck", [Need("required item", "item:lost")]),
            ("quest:after", [Need("after", "quest:stuck")]),
        ],
    )
    assert graph.prerequisites == {}
    assert graph.prerequisite_choices == {}


def test_more_alternatives_than_the_limit_fail_and_name_the_anchor():
    count = EXPANSION_LIMIT + 1
    nodes = {f"quest:{index}": "quest" for index in range(count)} | {"quest:many": "quest"}
    ways: list[tuple[str, list[Need]]] = [(f"quest:{index}", []) for index in range(count)]
    ways += [("quest:many", [Need("after", f"quest:{index}")]) for index in range(count)]
    with pytest.raises(ValueError, match=r"quest:many.*prerequisite expansion exceeds"):
        _graph(nodes, ways)


def test_a_chain_holds_every_quest_before_a_quest_and_the_single_line_after_it():
    graph = _graph(
        {
            "quest:one": "quest",
            "quest:two": "quest",
            "quest:three": "quest",
            "quest:other": "quest",
            "quest:side": "quest",
            "item:stone": "item",
        },
        [
            ("quest:one", []),
            ("quest:other", []),
            ("item:stone", [Need("reward", "quest:one")]),
            ("quest:two", [Need("required item", "item:stone")]),
            ("quest:three", [Need("after", "quest:two"), Need("quest done", "quest:other")]),
            ("quest:side", [Need("quest done", "quest:other")]),
        ],
    )
    assert graph.chains["quest:two"] == ("quest:one", "quest:two", "quest:three")
    # The shorter way comes first, and the two quests that require one quest end its chain side by side.
    assert graph.chains["quest:three"] == ("quest:other", "quest:one", "quest:two", "quest:three")
    assert graph.chains["quest:other"] == ("quest:other",)
    assert graph.chain_forks["quest:other"] == ("quest:side", "quest:three")
    assert "quest:two" not in graph.chain_forks


def test_a_chain_goes_back_through_a_join_and_ends_in_a_branch():
    graph = _graph(
        {
            "quest:root": "quest",
            "quest:left": "quest",
            "quest:right": "quest",
            "quest:joined": "quest",
            "quest:last": "quest",
        },
        [
            ("quest:root", []),
            ("quest:left", [Need("after", "quest:root")]),
            ("quest:right", [Need("after", "quest:root")]),
            ("quest:joined", [Need("quest done", "quest:left"), Need("quest done", "quest:right")]),
            ("quest:last", [Need("after", "quest:joined")]),
        ],
    )
    assert graph.chains["quest:root"] == ("quest:root",)
    assert graph.chain_forks["quest:root"] == ("quest:left", "quest:right")
    assert graph.chains["quest:left"] == ("quest:root", "quest:left", "quest:joined", "quest:last")
    assert graph.chains["quest:last"] == ("quest:root", "quest:left", "quest:right", "quest:joined", "quest:last")


def test_a_quest_that_nothing_completes_requires_what_starts_it():
    graph = _graph(
        {"quest:first": "quest", "quest:next": "quest", "quest_start:quest:next": "quest_start"},
        [
            ("quest:first", []),
            ("quest_start:quest:next", [Need("after", "quest:first")]),
        ],
    )
    assert graph.prerequisites == {"quest:next": ("quest:first",)}
    assert graph.chains["quest:next"] == ("quest:first", "quest:next")


def test_a_quest_needs_the_ring_that_frees_the_boss_that_drops_its_item():
    graph = _graph(
        {
            "quest:ring": "quest",
            "quest:scent": "quest",
            "item:ring": "item",
            "spell:storm": "spell",
            "world_state:rain": "world_state",
            "character:evadne": "character",
            "item:brashell": "item",
        },
        [
            ("quest:ring", []),
            ("item:ring", [Need("reward", "quest:ring")]),
            ("spell:storm", [Need("casts", "item:ring")]),
            ("world_state:rain", [Need("cast", "spell:storm")]),
            ("character:evadne", [Need("release", "world_state:rain")]),
            ("item:brashell", [Need("drops", "character:evadne")]),
            ("quest:scent", [Need("required item", "item:brashell")]),
        ],
    )
    assert graph.quest_items["quest:scent"] == {
        "item:brashell": frozenset({("required item", "quest:scent")}),
        "item:ring": frozenset({("casts", "spell:storm")}),
    }
    # The ring's own quest is a prerequisite with its own items, so the walk stops there.
    assert "quest:ring" not in graph.quest_items


def test_an_item_that_only_one_way_needs_is_not_a_quest_item():
    graph = _graph(
        {
            "quest:fetch": "quest",
            "item:key": "item",
            "character:boss": "character",
            "character:vendor": "character",
            "item:gem": "item",
        },
        [
            ("item:key", []),
            ("character:boss", [Need("key", "item:key")]),
            ("character:vendor", []),
            ("item:gem", [Need("drops", "character:boss")]),
            ("item:gem", [Need("sells", "character:vendor")]),
            ("quest:fetch", [Need("required item", "item:gem")]),
        ],
    )
    assert graph.quest_items["quest:fetch"] == {"item:gem": frozenset({("required item", "quest:fetch")})}
