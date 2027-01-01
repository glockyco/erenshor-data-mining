"""Dense compiled form of the guide entity graph.

The compiler converts the dynamic :mod:`erenshor.application.guide.graph`
representation into integer-indexed structures. :mod:`.mod_writer` reads them
to assemble ``quest-guide.json``.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from enum import IntEnum
from typing import TYPE_CHECKING

from erenshor.domain.value_objects.item_public_view import PublicPlace, PublicSource, PublicUse

from .schema import (
    SOURCED_ITEM_ATOMS,
    Activation,
    ActivationRef,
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

if TYPE_CHECKING:
    from collections.abc import Iterable

    from .graph import EntityGraph


class NodeFlags(IntEnum):
    """Packed bitflags of compiled nodes."""

    IS_FRIENDLY = 1 << 0
    IS_VENDOR = 1 << 1
    NIGHT_SPAWN = 1 << 2
    IMPLICIT = 1 << 3
    REPEATABLE = 1 << 4
    DISABLED = 1 << 5
    IS_DIRECTLY_PLACED = 1 << 6
    IS_ENABLED = 1 << 7
    INVULNERABLE = 1 << 8
    IS_RARE = 1 << 9
    IS_TRIGGER_SPAWN = 1 << 10


class EdgeFlags(IntEnum):
    """Packed bitflags of compiled edges."""

    NEGATED = 1 << 0
    HAS_GROUP = 1 << 1
    HAS_QUANTITY = 1 << 2
    HAS_KEYWORD = 1 << 3
    HAS_CHANCE = 1 << 4


@dataclass(slots=True)
class CompiledNode:
    """Node record of the compiled guide."""

    node_id: int
    key: str
    node_type: int
    display_name: str
    scene: str | None
    x: float = math.nan
    y: float = math.nan
    z: float = math.nan
    flags: int = 0
    level: int = 0
    zone_key: str | None = None
    db_name: str | None = None
    description: str | None = None
    keyword: str | None = None
    zone_display: str | None = None
    xp_reward: int = 0
    gold_reward: int = 0
    reward_item_key: str | None = None
    disabled_text: str | None = None
    key_item_key: str | None = None
    destination_zone_key: str | None = None
    destination_display: str | None = None
    background_sources: list[BackgroundSource] = field(default_factory=list)
    obtainability_level: int | None = None


@dataclass(slots=True)
class CompiledEdge:
    """Edge record of the compiled guide."""

    source_id: int
    target_id: int
    edge_type: int
    flags: int = 0
    group: str | None = None
    ordinal: int = 0
    quantity: int = 0
    keyword: str | None = None
    chance: float | None = None
    note: str | None = None
    amount: int = 0
    day_chance: float | None = None
    night_chance: float | None = None
    time_restriction: str | None = None
    provenance_key: str | None = None


@dataclass(slots=True)
class SpawnPosition:
    spawn_id: int | None
    x: float
    y: float
    z: float


@dataclass(slots=True)
class SourceSite:
    source_id: int
    source_type: int
    edge_type: int
    direct_item_id: int = 0
    scene: str | None = None
    positions: list[SpawnPosition] = field(default_factory=list)
    keyword: str | None = None
    chance: float | None = None
    day_chance: float | None = None
    night_chance: float | None = None
    time_restriction: str | None = None
    note: str | None = None
    provenance_key: str | None = None


# A condition is a tuple of groups and holds when every atom of one group holds.
# The empty tuple never holds. A subject without gates has no condition.
Condition = tuple[tuple[GateAtom, ...], ...]

# Every combination in the data stays far below these sizes. A larger
# condition means a rule combines gates in an unexpected way.
MAX_CONDITION_GROUPS = 32
MAX_GROUP_ATOMS = 8


@dataclass(slots=True)
class SubjectCondition:
    """Where a condition applies: a zone line, a placement, an item bag, a vendor item, or a quest route."""

    kind: SubjectKind
    key: str
    condition: int
    # The placement's spawn point, or the item of a vendor item.
    detail: str | None = None


@dataclass(slots=True)
class CompiledData:
    """All precomputed guide data that :mod:`.mod_writer` reads."""

    nodes: list[CompiledNode] = field(default_factory=list)
    edges: list[CompiledEdge] = field(default_factory=list)

    node_keys: list[str] = field(default_factory=list)
    node_key_to_id: dict[str, int] = field(default_factory=dict)
    node_item_index: list[int] = field(default_factory=list)

    quest_node_ids: list[int] = field(default_factory=list)
    item_node_ids: list[int] = field(default_factory=list)

    forward_adjacency: list[list[int]] = field(default_factory=list)
    reverse_adjacency: list[list[int]] = field(default_factory=list)

    item_sources: list[list[SourceSite]] = field(default_factory=list)
    # Subjects refer to each distinct condition by index.
    conditions: list[Condition] = field(default_factory=list)
    subject_conditions: list[SubjectCondition] = field(default_factory=list)
    # Index by kind, subject key and spawn point or vendor item.
    condition_by_subject: dict[tuple[SubjectKind, str, str | None], int] = field(default_factory=dict)
    source_facts: dict[str, PublicSource | PublicUse] = field(default_factory=dict)
    source_places: dict[str, tuple[PublicPlace, ...]] = field(default_factory=dict)
    source_ranks: dict[str, tuple[int, int]] = field(default_factory=dict)
    source_uses: dict[str, list[PublicUse]] = field(default_factory=dict)
    standings: dict[str, float] = field(default_factory=dict)
    quest_uses: dict[tuple[str, str], list[PublicUse]] = field(default_factory=dict)
    # Quests that take one of several sets of items.
    choice_quests: frozenset[str] = frozenset()
    # The items that light a forge, any one of which is enough.
    fuel: tuple[Node, ...] = ()
    encounters: dict[str, list[dict[str, object]]] = field(default_factory=dict)
    zone_line_destination_contexts: dict[str, dict[str, object]] = field(default_factory=dict)
    acquisitions_by_item: dict[str, list[PublicSource]] = field(default_factory=dict)
    source_metadata: dict[str, Edge] = field(default_factory=dict)
    activations: dict[str, Activation] = field(default_factory=dict)
    placement_activations: dict[str, tuple[ActivationRef, ...]] = field(default_factory=dict)


_NODE_TYPE_ORDER = list(NodeType)
_EDGE_TYPE_ORDER = list(EdgeType)


def node_type_byte(node_type: NodeType) -> int:
    """Stable ordinal used in the binary format for :class:`NodeType`."""

    return _NODE_TYPE_ORDER.index(node_type)


def edge_type_byte(edge_type: EdgeType) -> int:
    """Stable ordinal used in the binary format for :class:`EdgeType`."""

    return _EDGE_TYPE_ORDER.index(edge_type)


def compile_graph(graph: EntityGraph) -> CompiledData:
    """Compile an :class:`EntityGraph` into :class:`CompiledData`."""

    compiled = CompiledData()
    compiled.source_facts = graph.source_facts
    compiled.source_places = graph.source_places
    compiled.source_ranks = graph.source_ranks
    compiled.standings = graph.standings
    compiled.source_uses = graph.source_uses
    compiled.quest_uses = graph.quest_uses
    variants: dict[str, set[str | None]] = defaultdict(set)
    for (quest, _), uses in graph.quest_uses.items():
        variants[quest].update(use.variant_key for use in uses)
    compiled.choice_quests = frozenset(quest for quest, keys in variants.items() if len(keys) > 1)
    compiled.fuel = tuple(
        sorted((node for node in graph.nodes_of_type(NodeType.ITEM) if node.is_fuel), key=lambda node: node.key)
    )
    compiled.encounters = graph.encounters
    compiled.zone_line_destination_contexts = graph.zone_line_destination_contexts
    for key, fact in graph.source_facts.items():
        if isinstance(fact, PublicSource) and key not in graph.source_exclusions:
            compiled.acquisitions_by_item.setdefault(fact.item_stable_key, []).append(fact)
    compiled.source_metadata = {
        edge.provenance_key: edge
        for edge in graph.all_edges()
        if edge.provenance_key is not None
        and isinstance(graph.source_facts.get(edge.provenance_key), PublicSource)
        and edge.type != EdgeType.CRAFTED_FROM
    }
    _compile_nodes(graph, compiled)
    _compile_edges(graph, compiled)
    _assign_dense_indices(compiled)
    _compile_item_sources(compiled)
    _compile_activations(graph, compiled)
    _compile_conditions(graph, compiled)
    _check_requirement_cycles(compiled)
    return compiled


def _compile_activations(graph: EntityGraph, compiled: CompiledData) -> None:
    compiled.activations = {node.key: node.activation for node in graph.all_nodes() if node.activation is not None}
    bound: set[tuple[str, int, str, str]] = set()
    placement_characters: dict[str, set[str]] = defaultdict(set)
    for edge in graph.all_edges():
        if edge.type == EdgeType.HAS_SPAWN:
            placement_characters[edge.target].add(edge.source)
    for placement in graph.nodes_of_type(NodeType.SPAWN_POINT):
        if not placement.activations:
            continue
        characters = placement_characters[placement.key]
        if not characters:
            raise ValueError(f"activation placement has no character binding: {placement.key!r}")
        for ref in placement.activations:
            activation = compiled.activations.get(ref.key)
            if activation is None or not 0 <= ref.offering < len(activation.offerings):
                raise ValueError(f"unknown activation or offering on {placement.key!r}")
            offer = activation.offerings[ref.offering]
            if ref.role == "spawn":
                expected = {spawn.character for spawn in offer.spawns}
            elif ref.role == "reward" and offer.reward is not None:
                expected = {offer.reward}
            else:
                raise ValueError(f"invalid activation role {ref.role!r} on {placement.key!r}")
            if placement.scene != activation.scene or not characters <= expected:
                raise ValueError(f"activation role or scene mismatch on {placement.key!r}")
            bound.update((ref.key, ref.offering, ref.role, character) for character in characters)
        compiled.placement_activations[placement.key] = placement.activations
    for key, activation in compiled.activations.items():
        for index, offer in enumerate(activation.offerings):
            expected_roles = [("spawn", spawn.character) for spawn in offer.spawns]
            if offer.reward is not None:
                expected_roles.append(("reward", offer.reward))
            for role, character in expected_roles:
                if (key, index, role, character) not in bound:
                    raise ValueError(f"activation character has no bound placement: {key!r} {character!r}")


def _compile_nodes(graph: EntityGraph, compiled: CompiledData) -> None:
    nodes = sorted(graph.all_nodes(), key=lambda node: node.key)
    compiled.node_keys = [node.key for node in nodes]
    compiled.node_key_to_id = {key: idx for idx, key in enumerate(compiled.node_keys)}
    compiled.nodes = [
        CompiledNode(
            node_id=compiled.node_key_to_id[node.key],
            key=node.key,
            node_type=node_type_byte(node.type),
            display_name=node.display_name,
            scene=node.scene,
            x=node.x if node.x is not None else math.nan,
            y=node.y if node.y is not None else math.nan,
            z=node.z if node.z is not None else math.nan,
            flags=_node_flags(node),
            level=max(node.level or 0, 0),
            zone_key=node.zone_key,
            db_name=node.db_name,
            description=node.description,
            keyword=node.keyword,
            zone_display=node.zone,
            xp_reward=node.xp_reward or 0,
            gold_reward=node.gold_reward or 0,
            reward_item_key=node.reward_item_key,
            disabled_text=node.disabled_text,
            key_item_key=node.key_item_key,
            destination_zone_key=node.destination_zone_key,
            destination_display=node.destination_display,
            background_sources=node.background_sources,
            obtainability_level=node.obtainability_level,
        )
        for node in nodes
    ]
    compiled.node_item_index = [-1] * len(compiled.nodes)
    compiled.forward_adjacency = [[] for _ in compiled.nodes]
    compiled.reverse_adjacency = [[] for _ in compiled.nodes]


def _node_flags(node: Node) -> int:
    flags = 0
    if node.is_friendly:
        flags |= NodeFlags.IS_FRIENDLY
    if node.is_vendor:
        flags |= NodeFlags.IS_VENDOR
    if node.night_spawn:
        flags |= NodeFlags.NIGHT_SPAWN
    if node.implicit:
        flags |= NodeFlags.IMPLICIT
    if node.repeatable:
        flags |= NodeFlags.REPEATABLE
    if node.disabled:
        flags |= NodeFlags.DISABLED
    if node.is_directly_placed:
        flags |= NodeFlags.IS_DIRECTLY_PLACED
    if node.is_enabled:
        flags |= NodeFlags.IS_ENABLED
    if node.invulnerable:
        flags |= NodeFlags.INVULNERABLE
    if node.is_rare:
        flags |= NodeFlags.IS_RARE
    if node.appears == "trigger":
        flags |= NodeFlags.IS_TRIGGER_SPAWN
    return flags


def _compile_edges(graph: EntityGraph, compiled: CompiledData) -> None:
    compiled.edges = []
    for edge in graph.all_edges():
        source_id = compiled.node_key_to_id.get(edge.source)
        target_id = compiled.node_key_to_id.get(edge.target)
        if source_id is None or target_id is None:
            continue
        compiled_edge = CompiledEdge(
            source_id=source_id,
            target_id=target_id,
            edge_type=edge_type_byte(edge.type),
            flags=_edge_flags(edge),
            group=edge.group,
            ordinal=edge.ordinal or 0,
            quantity=edge.quantity or 0,
            keyword=edge.keyword,
            chance=edge.chance,
            day_chance=edge.day_chance,
            night_chance=edge.night_chance,
            time_restriction=edge.time_restriction,
            note=edge.note,
            amount=edge.amount or 0,
            provenance_key=edge.provenance_key,
        )
        edge_id = len(compiled.edges)
        compiled.edges.append(compiled_edge)
        compiled.forward_adjacency[source_id].append(edge_id)
        compiled.reverse_adjacency[target_id].append(edge_id)


def _edge_flags(edge: Edge) -> int:
    flags = 0
    if edge.negated:
        flags |= EdgeFlags.NEGATED
    if edge.group:
        flags |= EdgeFlags.HAS_GROUP
    if edge.quantity is not None:
        flags |= EdgeFlags.HAS_QUANTITY
    if edge.keyword:
        flags |= EdgeFlags.HAS_KEYWORD
    if edge.chance is not None:
        flags |= EdgeFlags.HAS_CHANCE
    return flags


def _assign_dense_indices(compiled: CompiledData) -> None:
    compiled.quest_node_ids = [
        node.node_id for node in compiled.nodes if node.node_type == node_type_byte(NodeType.QUEST)
    ]
    compiled.item_node_ids = [
        node.node_id for node in compiled.nodes if node.node_type == node_type_byte(NodeType.ITEM)
    ]
    for ii, node_id in enumerate(compiled.item_node_ids):
        compiled.node_item_index[node_id] = ii


def _compile_item_sources(compiled: CompiledData) -> None:
    source_edge_types = {
        edge_type_byte(EdgeType.DROPS_ITEM),
        edge_type_byte(EdgeType.SELLS_ITEM),
        edge_type_byte(EdgeType.GIVES_ITEM),
        edge_type_byte(EdgeType.YIELDS_ITEM),
        edge_type_byte(EdgeType.CONTAINS),
        edge_type_byte(EdgeType.PRODUCES),
    }
    has_spawn = edge_type_byte(EdgeType.HAS_SPAWN)
    gives_item = edge_type_byte(EdgeType.GIVES_ITEM)
    compiled.item_sources = [[] for _ in compiled.item_node_ids]

    for item_index, item_node_id in enumerate(compiled.item_node_ids):
        sources: list[SourceSite] = []
        for edge_id in compiled.reverse_adjacency[item_node_id]:
            edge = compiled.edges[edge_id]
            if edge.edge_type not in source_edge_types:
                continue
            source_node = compiled.nodes[edge.source_id]
            if edge.provenance_key is not None:
                fact = compiled.source_facts.get(edge.provenance_key)
                if not isinstance(fact, PublicSource):
                    raise ValueError(f"Source edge has no canonical acquisition: {edge.provenance_key}")
                sources.append(
                    SourceSite(
                        source_id=edge.source_id,
                        source_type=source_node.node_type,
                        edge_type=edge.edge_type,
                        keyword=edge.keyword,
                        chance=edge.chance,
                        time_restriction=edge.time_restriction,
                        note=edge.note,
                        provenance_key=edge.provenance_key,
                    )
                )
                continue
            positions: list[SpawnPosition] = []
            for source_edge_id in compiled.forward_adjacency[edge.source_id]:
                source_edge = compiled.edges[source_edge_id]
                if source_edge.edge_type != has_spawn:
                    continue
                spawn_node = compiled.nodes[source_edge.target_id]
                positions.append(
                    SpawnPosition(
                        spawn_id=spawn_node.node_id,
                        x=spawn_node.x,
                        y=spawn_node.y,
                        z=spawn_node.z,
                    )
                )
            if not positions and not math.isnan(source_node.x):
                positions.append(
                    SpawnPosition(
                        spawn_id=source_node.node_id,
                        x=source_node.x,
                        y=source_node.y,
                        z=source_node.z,
                    )
                )
            sources.append(
                SourceSite(
                    source_id=edge.source_id,
                    source_type=source_node.node_type,
                    edge_type=edge.edge_type,
                    direct_item_id=0,
                    scene=source_node.scene,
                    positions=positions,
                    keyword=edge.keyword if edge.edge_type == gives_item else None,
                    chance=edge.chance,
                    day_chance=edge.day_chance,
                    night_chance=edge.night_chance,
                    time_restriction=edge.time_restriction,
                    note=edge.note,
                    provenance_key=edge.provenance_key,
                )
            )
        compiled.item_sources[item_index] = sources


def combine_gates(gates: list[Gate]) -> Condition | None:
    """The condition under which every gate holds, or None without gates.

    This is the only place where a subject's gates combine. A group that
    holds 'never' or needs a quest both done and not done drops out, and a
    group that contains another group adds nothing.
    """
    if not gates:
        return None
    groups: list[frozenset[GateAtom]] = [frozenset()]
    for gate in gates:
        groups = _reduce_groups(group | set(alternative) for group in groups for alternative in gate.groups)
        if len(groups) > MAX_CONDITION_GROUPS:
            raise ValueError(f"gates on {gate.subject_key!r} combine into {len(groups)} alternatives")
    for group in groups:
        if len(group) > MAX_GROUP_ATOMS:
            raise ValueError(f"gates on {gates[0].subject_key!r} need {len(group)} facts at once")
    ordered = [tuple(sorted(group, key=_atom_order)) for group in groups]
    return tuple(sorted(ordered, key=lambda group: [_atom_order(atom) for atom in group]))


def _reduce_groups(groups: Iterable[frozenset[GateAtom]]) -> list[frozenset[GateAtom]]:
    possible: set[frozenset[GateAtom]] = set()
    for group in groups:
        if any(atom.kind == AtomKind.NEVER for atom in group):
            continue
        done = {atom.ref for atom in group if atom.kind == AtomKind.QUEST_DONE}
        if any(atom.kind == AtomKind.QUEST_NOT_DONE and atom.ref in done for atom in group):
            continue
        possible.add(group)
    return [group for group in possible if not any(other < group for other in possible)]


def _atom_order(atom: GateAtom) -> tuple[str, ...]:
    return (
        atom.kind.value,
        atom.ref,
        atom.slot or "",
        atom.actor or "",
        atom.value or "",
        atom.phase or "",
        atom.scope or "",
        atom.instruction or "",
        str(atom.quantity),
    )


def _compile_conditions(graph: EntityGraph, compiled: CompiledData) -> None:
    """Combine the gates of every zone line, placement, item bag, vendor item, and quest route."""
    index: dict[Condition, int] = {}

    def add(kind: SubjectKind, key: str, condition: Condition | None, detail: str | None = None) -> None:
        if condition is None:
            return
        if condition not in index:
            index[condition] = len(compiled.conditions)
            compiled.conditions.append(condition)
        compiled.subject_conditions.append(SubjectCondition(kind, key, index[condition], detail))
        compiled.condition_by_subject[(kind, key, detail)] = index[condition]

    for line in sorted(graph.nodes_of_type(NodeType.ZONE_LINE), key=lambda node: node.key):
        gates = graph.gates_for(SubjectKind.ZONE_LINE, line.key)
        context = graph.zone_line_destination_contexts.get(line.key)
        stored_return = context is not None and context["kind"] == "stored_return"
        # A validated stored return is activated by its native initializer.
        # Unknown saved destinations remain absent from runtime routing.
        condition = combine_gates(gates) if gates or line.is_enabled or stored_return else ()
        add(SubjectKind.ZONE_LINE, line.key, condition)
    for character in sorted(graph.nodes_of_type(NodeType.CHARACTER), key=lambda node: node.key):
        character_gates = graph.gates_for(SubjectKind.CHARACTER, character.key)
        for edge in graph.out_edges(character.key, EdgeType.HAS_SPAWN):
            spawn_gates = graph.gates_for(SubjectKind.SPAWN_POINT, edge.target)
            add(SubjectKind.CHARACTER, character.key, combine_gates([*character_gates, *spawn_gates]), edge.target)
    for bag in sorted(graph.nodes_of_type(NodeType.ITEM_BAG), key=lambda node: node.key):
        add(SubjectKind.ITEM_BAG, bag.key, combine_gates(graph.gates_for(SubjectKind.ITEM_BAG, bag.key)))
    vendor_items = sorted(
        {
            (gate.subject_key, gate.item_key)
            for gate in graph.all_gates()
            if gate.subject_kind == SubjectKind.VENDOR_ITEM
        }
    )
    for vendor, item in vendor_items:
        add(
            SubjectKind.VENDOR_ITEM, vendor, combine_gates(graph.gates_for(SubjectKind.VENDOR_ITEM, vendor, item)), item
        )
    for route in sorted(
        {gate.subject_key for gate in graph.all_gates() if gate.subject_kind == SubjectKind.QUEST_ROUTE}
    ):
        add(SubjectKind.QUEST_ROUTE, route, combine_gates(graph.gates_for(SubjectKind.QUEST_ROUTE, route)))
    for item_route in graph.item_routes:
        holds_item: Condition = ((GateAtom(AtomKind.ITEM_HELD, item_route.item_key),),)
        add(SubjectKind.ITEM_ROUTE, item_route.key, holds_item)


# A requirement chain longer than this ends the search as satisfiable.
_MAX_REQUIREMENT_DEPTH = 6


def _check_requirement_cycles(compiled: CompiledData) -> None:
    """Fail when a condition can only be met through itself.

    Following an item or key atom leads to the item's sources, whose own
    conditions may need further items. A condition whose every group needs an
    item that is only available behind that same requirement can never hold,
    such as a key whose only source is behind the door it opens. Quest,
    furnishing, and encounter atoms count as satisfiable.
    """
    by_subject: dict[tuple[SubjectKind, str, str | None], list[Condition]] = defaultdict(list)
    for subject in compiled.subject_conditions:
        detail = subject.detail if subject.kind == SubjectKind.VENDOR_ITEM else None
        by_subject[(subject.kind, subject.key, detail)].append(compiled.conditions[subject.condition])
    sells = edge_type_byte(EdgeType.SELLS_ITEM)
    character_type = node_type_byte(NodeType.CHARACTER)
    bag_type = node_type_byte(NodeType.ITEM_BAG)

    def source_usable(site: SourceSite, item_key: str, banned: frozenset[GateAtom], depth: int) -> bool:
        node = compiled.nodes[site.source_id]
        if node.node_type == character_type:
            placements = by_subject.get((SubjectKind.CHARACTER, node.key, None), [])
            placed = not placements or any(condition_usable(c, banned, depth) for c in placements)
            stock = by_subject.get((SubjectKind.VENDOR_ITEM, node.key, item_key), []) if site.edge_type == sells else []
            return placed and all(condition_usable(c, banned, depth) for c in stock)
        if node.node_type == bag_type:
            return all(
                condition_usable(c, banned, depth) for c in by_subject.get((SubjectKind.ITEM_BAG, node.key, None), [])
            )
        return True

    def obtainable(atom: GateAtom, banned: frozenset[GateAtom], depth: int) -> bool:
        item_id = compiled.node_key_to_id.get(atom.ref)
        index = compiled.node_item_index[item_id] if item_id is not None else -1
        sites = compiled.item_sources[index] if index >= 0 else []
        if not sites or depth >= _MAX_REQUIREMENT_DEPTH:
            return True
        return any(source_usable(site, atom.ref, banned | {atom}, depth + 1) for site in sites)

    def condition_usable(condition: Condition, banned: frozenset[GateAtom], depth: int) -> bool:
        return any(
            all(
                atom not in banned
                and (atom.kind not in SOURCED_ITEM_ATOMS - {AtomKind.ROOM_FURNISHED} or obtainable(atom, banned, depth))
                for atom in group
            )
            for group in condition
        )

    for subject in compiled.subject_conditions:
        condition = compiled.conditions[subject.condition]
        if condition and not condition_usable(condition, frozenset(), 0):
            needs = sorted({atom.ref for group in condition for atom in group})
            raise ValueError(
                f"{subject.kind.value} {subject.key!r} can only be reached through itself: every way needs {needs}"
            )
