"""Quest edges of the guide graph, from the routes and prerequisites that the wiki reads.

``quest_routes`` holds how the game starts and finishes each quest, and
``progression_prerequisites`` which quests come first. The guide derives
neither of them itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from typing import TYPE_CHECKING, Any

from erenshor.infrastructure.database.repositories.progression import ProgressionRepository
from erenshor.infrastructure.database.repositories.quests import QuestRepository

from .schema import ITEM_SOURCE_EDGES, AtomKind, Edge, EdgeType, Gate, GateAtom, NodeType, SubjectKind

if TYPE_CHECKING:
    import sqlite3

    from erenshor.domain.value_objects.progression import ProgressionPrerequisite
    from erenshor.infrastructure.database.connection import DatabaseConnection

    from .graph import EntityGraph

_ROUTE_ATOMS = {
    "quest_done": AtomKind.QUEST_DONE,
    "quest_not_done": AtomKind.QUEST_NOT_DONE,
    "item_held": AtomKind.ITEM_HELD,
    "item_not_owned": AtomKind.ITEM_NOT_HELD,
}
_STEP_EDGES = {
    "talk": EdgeType.STEP_TALK,
    "zone": EdgeType.STEP_TRAVEL,
    "read": EdgeType.STEP_READ,
    "death": EdgeType.STEP_KILL,
    "shout": EdgeType.STEP_SHOUT,
}
# The needs that an earlier quest meets by handing out an item.
_ITEM_RELATIONS = frozenset({"required item", "read", "held"})


def _is_quest(key: str) -> bool:
    return key.startswith("quest:")


@dataclass(frozen=True)
class QuestFacts:
    """The routes, their conditions and the progression graph of one clean database."""

    routes: list[dict[str, Any]]
    conditions: dict[str, list[dict[str, Any]]]
    progression: ProgressionRepository
    # The resource, quest and item of each quest resource with a reward item.
    variant_items: list[tuple[str, str, str]] = field(default_factory=list)

    @classmethod
    def read(cls, database: DatabaseConnection) -> QuestFacts:
        repository = QuestRepository(database)
        return cls(
            repository.get_quest_routes(),
            repository.get_quest_route_conditions(),
            ProgressionRepository(database),
            repository.get_variant_items(),
        )

    @cached_property
    def started(self) -> frozenset[str]:
        """Quests that the game starts. Every other quest is finished without accepting it."""
        return frozenset(route["quest_stable_key"] for route in self.routes if route["phase"] == "start")

    @cached_property
    def rewarded_variants(self) -> frozenset[str]:
        """Resources whose experience, gold and item the game pays, which only a trade does."""
        return frozenset(route["variant_resource_name"] for route in self.routes if route["grants_resource_rewards"])

    @cached_property
    def rewarded_items(self) -> frozenset[tuple[str, str]]:
        """Each quest with an item that it really hands out."""
        return frozenset(
            (quest, item) for resource, quest, item in self.variant_items if resource in self.rewarded_variants
        )

    @cached_property
    def finished(self) -> frozenset[tuple[str, str | None]]:
        """Quest resources that a route finishes. A route without a resource finishes every one."""
        return frozenset(
            (route["quest_stable_key"], route["variant_resource_name"])
            for route in self.routes
            if route["phase"] == "completion"
        )

    @cached_property
    def repeatable(self) -> frozenset[str]:
        """Quests that a trade finishes again. The game starts no finished quest again and ends one only in a trade."""
        return frozenset(route["quest_stable_key"] for route in self.routes if route["grants_resource_rewards"])

    def stands_for(self, entry: ProgressionPrerequisite) -> frozenset[str]:
        """The quests of a prerequisite: itself, or for a locked area the quests that open it.

        The guide names no areas, so without this a quest in a locked area would name nothing.
        """
        if _is_quest(entry.stable_key):
            return frozenset({entry.stable_key})
        return self._required(entry.stable_key)

    def _required(self, node: str) -> frozenset[str]:
        entries = self.progression.requires(node)
        return frozenset(other for entry in entries if not entry.alternative for other in self.stands_for(entry))

    def _before(self, quest: str) -> frozenset[str]:
        """Every quest that this quest needs on every way, also through other quests."""
        required = self._required(quest)
        return required.union(*(self._before(other) for other in required))

    def _direct(self, quests: frozenset[str], known: frozenset[str] = frozenset()) -> frozenset[str]:
        """Leave out the known quests and those that another quest of the set already needs."""
        covered = known.union(*(self._before(other) for other in quests | known))
        return quests - covered

    def prerequisites(self, quest: str) -> tuple[frozenset[str], tuple[frozenset[str], ...]]:
        """The quests that every way needs, and the sets of quests of which one is enough."""
        options: dict[int, frozenset[str]] = {}
        for entry in self.progression.requires(quest):
            if entry.alternative:
                options[entry.alternative] = options.get(entry.alternative, frozenset()) | self.stands_for(entry)
        shared = frozenset.intersection(*options.values()) if options else frozenset()
        required = self._direct(self._required(quest) | shared)
        alternatives = tuple(self._direct(option, required) for _, option in sorted(options.items()))
        # An alternative without a quest of its own leaves nothing to do first.
        return required, alternatives if all(alternatives) else ()

    def cannot_complete(self, quest: str) -> bool:
        """Whether no usable way finishes the quest, as the wiki's notice decides it."""
        node = self.progression.get_node(quest)
        return node is not None and node.tier is None


def build_quest_edges(conn: sqlite3.Connection, graph: EntityGraph, facts: QuestFacts) -> None:
    """Add every edge whose source is a quest, except its items (see ``canonical_sources``)."""
    _add_start_edges(graph, facts)
    _add_completion_edges(conn, graph, facts)
    _add_also_completes_edges(conn, graph, facts)
    _add_faction_edges(conn, graph, facts)
    _add_prerequisite_edges(graph, facts)


def drop_circular_endings(graph: EntityGraph) -> None:
    """Remove each ending by an item that the player only gets once the quest is done."""
    circular = []
    for edge in graph.all_edges():
        if edge.type != EdgeType.COMPLETED_BY or not _only_after(graph, edge.target, edge.source):
            continue
        circular.append(edge)
        circular.extend(step for step in graph.out_edges(edge.source, EdgeType.STEP_READ) if step.target == edge.target)
    if not circular:
        return
    graph.remove_edges(circular)
    graph.build_indexes()
    for quest in {edge.source for edge in circular}:
        endings = graph.out_edges(quest, EdgeType.COMPLETED_BY)
        if len(endings) == 1:
            # The one ending that is left is no alternative any more.
            for edge in graph.out_edges(quest):
                if edge.group == endings[0].group:
                    edge.group = None


def _only_after(graph: EntityGraph, item: str, quest: str) -> bool:
    """Whether every source of an item needs the quest to be done."""
    done = GateAtom(AtomKind.QUEST_DONE, quest)

    def needs_quest(source: str) -> bool:
        return source == quest or any(
            all(done in group for group in gate.groups)
            for kind in (SubjectKind.ITEM_BAG, SubjectKind.CHARACTER)
            for gate in graph.gates_for(kind, source)
        )

    node = graph.get_node(item)
    sources = [edge.source for edge in graph.in_edges(item) if edge.type in ITEM_SOURCE_EDGES]
    return node is not None and node.type == NodeType.ITEM and bool(sources) and all(map(needs_quest, sources))


def _first_keyword(route: dict[str, Any]) -> str | None:
    keywords: str | None = route["keywords"]
    return keywords.split(",", maxsplit=1)[0].strip() if keywords else None


def _route_atoms(route: dict[str, Any], facts: QuestFacts) -> frozenset[GateAtom]:
    """What a route needs. The mod offers no finished quest, so that condition says nothing new."""
    return frozenset(
        GateAtom(_ROUTE_ATOMS[atom["atom_kind"]], atom["atom_stable_key"])
        for atom in facts.conditions.get(route["route_key"], ())
        if (atom["atom_kind"], atom["atom_stable_key"]) != ("quest_not_done", route["quest_stable_key"])
    )


def _add_route_gate(graph: EntityGraph, route: dict[str, Any], atoms: frozenset[GateAtom]) -> str | None:
    """Record the condition of a route and return its key, or None for a route that is always open."""
    if not atoms:
        return None
    key: str = route["route_key"]
    group = tuple(sorted(atoms, key=lambda atom: (atom.kind, atom.ref)))
    graph.add_gate(Gate(SubjectKind.QUEST_ROUTE, key, route["phase"], (group,)))
    return key


def _add_start_edges(graph: EntityGraph, facts: QuestFacts) -> None:
    """quest -> giver, item, zone or quest (ASSIGNED_BY), and the chain edge of a quest that starts it."""
    starts: dict[str, list[tuple[dict[str, Any], frozenset[GateAtom]]]] = {}
    for route in facts.routes:
        quest, source = route["quest_stable_key"], route["source_stable_key"]
        if route["phase"] != "start" or not graph.has_node(quest) or not source or not graph.has_node(source):
            continue
        atoms = _route_atoms(route, facts)
        kept = starts.setdefault(quest, [])
        # A second line of the same giver matters only while it works and the first does not.
        if any(other["source_stable_key"] == source and needs <= atoms for other, needs in kept):
            continue
        kept.append((route, atoms))
    for quest, kept in starts.items():
        for route, atoms in kept:
            graph.add_edge(
                Edge(
                    source=quest,
                    target=route["source_stable_key"],
                    type=EdgeType.ASSIGNED_BY,
                    method=route["method"],
                    keyword=_first_keyword(route),
                    group=f"acquisition:{quest}" if len(kept) > 1 else None,
                    note=route["note"],
                    route_key=_add_route_gate(graph, route, atoms),
                )
            )
            if route["method"] == "quest_chain":
                graph.add_edge(Edge(source=route["source_stable_key"], target=quest, type=EdgeType.CHAINS_TO))


def _add_completion_edges(conn: sqlite3.Connection, graph: EntityGraph, facts: QuestFacts) -> None:
    """quest -> what finishes it (COMPLETED_BY), and the step that does it."""
    routes: dict[str, dict[str, dict[str, Any]]] = {}
    for route in facts.routes:
        quest, source = route["quest_stable_key"], route["source_stable_key"]
        if route["phase"] == "completion" and graph.has_node(quest) and source and graph.has_node(source):
            routes.setdefault(quest, {}).setdefault(source, route)
    shouts = dict(
        conn.execute(
            "SELECT stable_key, shout_trigger_keyword FROM characters WHERE shout_trigger_quest_stable_key IS NOT NULL"
        ).fetchall()
    )
    for quest, by_source in routes.items():
        group = f"completion:{quest}" if len(by_source) > 1 else None
        for source, route in by_source.items():
            method = route["method"]
            keyword = shouts.get(source) if method == "shout" else _first_keyword(route)
            # The conditions of a scripted event are steps of the quest instead.
            atoms = frozenset() if method == "scripted" else _route_atoms(route, facts)
            graph.add_edge(
                Edge(
                    source=quest,
                    target=source,
                    type=EdgeType.COMPLETED_BY,
                    method=method,
                    group=group,
                    keyword=keyword,
                    note=route["note"],
                    route_key=_add_route_gate(graph, route, atoms),
                )
            )
            if method in _STEP_EDGES:
                graph.add_edge(
                    Edge(source=quest, target=source, type=_STEP_EDGES[method], group=group, keyword=keyword)
                )
            elif method == "scripted":
                _add_event_steps(graph, route, facts.conditions.get(route["route_key"], ()))


def _add_event_steps(graph: EntityGraph, route: dict[str, Any], conditions: Any) -> None:
    """The steps of a scripted event: what it waits for, then what the player does there."""
    quest = route["quest_stable_key"]
    for atom in conditions:
        target = atom["atom_stable_key"]
        edge_type = {"quest_done": EdgeType.STEP_COMPLETE_QUEST, "item_held": EdgeType.REQUIRES_ITEM}.get(
            atom["atom_kind"]
        )
        if edge_type is None or not graph.has_node(target):
            raise ValueError(f"Quest {quest}: no guide step for event condition {atom['atom_kind']} {target}")
        graph.add_edge(Edge(source=quest, target=target, type=edge_type))
    # Meeting the last of several quest givers is the whole event, so it needs no step of its own.
    if sum(atom["atom_kind"] == "quest_done" for atom in conditions) < 2:
        graph.add_edge(
            Edge(source=quest, target=route["source_stable_key"], type=EdgeType.STEP_EVENT, note=route["note"])
        )


def _add_also_completes_edges(conn: sqlite3.Connection, graph: EntityGraph, facts: QuestFacts) -> None:
    """quest -> quest (ALSO_COMPLETES), which the game does only in a trade."""
    for resource, source, target in conn.execute(
        "SELECT v.resource_name, v.quest_stable_key, o.completed_quest_stable_key FROM quest_complete_other_quests o"
        " JOIN quest_variants v ON v.resource_name = o.quest_variant_resource_name ORDER BY 1, 3"
    ):
        if resource in facts.rewarded_variants and graph.has_node(source) and graph.has_node(target):
            graph.add_edge(Edge(source=source, target=target, type=EdgeType.ALSO_COMPLETES))


def _add_faction_edges(conn: sqlite3.Connection, graph: EntityGraph, facts: QuestFacts) -> None:
    """quest -> faction (AFFECTS_FACTION), which the game changes on any completion."""
    seen: set[tuple[str, str]] = set()
    for resource, quest, faction, amount in conn.execute(
        "SELECT v.resource_name, v.quest_stable_key, f.faction_stable_key, f.modifier_value"
        " FROM quest_faction_affects f JOIN quest_variants v ON v.resource_name = f.quest_variant_resource_name"
        " ORDER BY 1, 3"
    ):
        if (quest, faction) in seen or not {(quest, resource), (quest, None)} & facts.finished:
            continue
        if graph.has_node(quest) and graph.has_node(faction):
            seen.add((quest, faction))
            graph.add_edge(Edge(source=quest, target=faction, type=EdgeType.AFFECTS_FACTION, amount=amount))


def _add_prerequisite_edges(graph: EntityGraph, facts: QuestFacts) -> None:
    """quest -> quest that comes first (REQUIRES_QUEST).

    Edges without a group are needed on every way. The edges of one group belong
    together, and one group is enough.
    """
    for quest in sorted(node.key for node in graph.nodes_of_type(NodeType.QUEST)):
        required, alternatives = facts.prerequisites(quest)
        items = _reward_items(graph, facts, quest)
        for other in sorted(filter(graph.has_node, required)):
            graph.add_edge(Edge(source=quest, target=other, type=EdgeType.REQUIRES_QUEST, note=items.get(other)))
        if all(graph.has_node(other) for option in alternatives for other in option):
            for number, option in enumerate(alternatives, start=1):
                for other in sorted(option):
                    graph.add_edge(
                        Edge(
                            source=quest,
                            target=other,
                            type=EdgeType.REQUIRES_QUEST,
                            group=str(number),
                            note=items.get(other),
                        )
                    )


def _reward_items(graph: EntityGraph, facts: QuestFacts, quest: str) -> dict[str, str]:
    """The items of each earlier quest that is needed for nothing but the items it hands out."""
    entries = facts.progression.requires(quest)
    through_areas = {other for entry in entries if not _is_quest(entry.stable_key) for other in facts.stands_for(entry)}
    return {
        entry.stable_key: _item_names(graph, [link.via_stable_key for link in entry.links])
        for entry in entries
        if _is_quest(entry.stable_key)
        and entry.stable_key not in through_areas
        and all(
            link.relation in _ITEM_RELATIONS and (entry.stable_key, link.via_stable_key) in facts.rewarded_items
            for link in entry.links
        )
    }


def _item_names(graph: EntityGraph, keys: list[str]) -> str:
    """One item by name, and how many more there are, because the panel gives a quest one line."""
    first = graph.get_node(keys[0])
    if first is None:
        raise ValueError(f"Prerequisite names an item outside the guide: {keys[0]}")
    return first.display_name if len(keys) == 1 else f"{first.display_name} and {len(keys) - 1} more"
