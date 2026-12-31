"""Graph-level validation and derived metadata calculations.

This module runs after nodes and edges are built. It owns quest zone/level
denormalization and source-level derivation without changing graph shape.
"""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from .node_builder import POSSIBLE_PLACEMENT, _zone_display
from .schema import AtomKind, Edge, EdgeType, Gate, GateAtom, Node, NodeType, SubjectKind

if TYPE_CHECKING:
    from .graph import EntityGraph


def _denormalize_quest_metadata(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """Backfill the zone and level of quests, and the zone and place level of characters.

    A quest's level is the level of the hardest thing that the player cannot avoid on the way from
    accepting the quest to finishing it, where of several alternatives the easiest one counts.

    A quest that another quest starts or finishes, or whose item another quest pays, is at least as hard as that
    quest. A follow-up quest never counts.
    """
    zone_displays = _zone_display(conn)
    zone_medians = _build_zone_medians(conn)
    char_levels = _build_char_levels(conn)
    char_zones = _build_char_zone_keys(conn, zone_medians)

    for character in graph.nodes_of_type(NodeType.CHARACTER):
        # A creature that spawn points create has no place of its own, only those of its spawns.
        if character.zone_key is None and (zone_key := char_zones.get(character.key)) is not None:
            character.zone_key = zone_key
            character.zone = zone_displays.get(zone_key, zone_key)

    quests = list(graph.nodes_of_type(NodeType.QUEST))
    for quest in quests:
        _fill_quest_zone(quest, graph, char_zones, zone_displays, zone_medians)

    # Quests need the levels of other quests in any order, so repeat until no level changes.
    quest_levels: dict[str, int] = {}
    for _ in range(len(quests) + 2):
        ctx = _LevelContext(graph, zone_medians, char_levels, char_zones, quest_levels, item_cache={})
        found = {quest.key: _estimate_quest_level(quest, ctx) for quest in quests}
        levels = {key: level for key, level in found.items() if level is not None}
        if levels == quest_levels:
            break
        quest_levels = levels
    else:
        raise ValueError("Quest levels do not settle")
    for quest in quests:
        quest.level = quest_levels.get(quest.key)

    # The level of reaching each character, for interactions whose target's
    # own level means nothing (see mod_writer).
    for node in graph.nodes_of_type(NodeType.CHARACTER):
        node.place_level = _place_level(node.key, ctx, set())

    for item in graph.nodes_of_type(NodeType.ITEM):
        item.obtainability_level = _item_obtainability_level(item.key, ctx, set())


def _place_level(char_key: str, ctx: _LevelContext, visiting: set[str]) -> int | None:
    """Level of reaching a character: its zone's level, raised by its unlocks."""
    zone_key = _target_zone_key(char_key, ctx.graph, ctx.char_zones)
    zone_level = ctx.zone_medians.get(zone_key) if zone_key else None
    if char_key in visiting:
        return zone_level
    visiting.add(char_key)
    unlock = _unlock_requirement_level(char_key, ctx, visiting)
    visiting.discard(char_key)
    if zone_level is not None and unlock is not None:
        return max(zone_level, unlock)
    return zone_level if zone_level is not None else unlock


def _target_zone_key(
    target_key: str,
    graph: EntityGraph,
    char_zones: dict[str, str],
) -> str | None:
    """Resolve the interaction zone for an edge target.

    Characters use the spawn-derived char_zones map. Other node types fall back
    to their graph node's own zone_key (useful for quest-chain assigned_by).
    """
    zone_key = char_zones.get(target_key)
    if zone_key is not None:
        return zone_key
    target = graph.get_node(target_key)
    if target is None:
        return None
    return target.key if target.type == NodeType.ZONE else target.zone_key


def _best_interaction_zone_key(
    target_keys: list[str],
    graph: EntityGraph,
    char_zones: dict[str, str],
    zone_medians: dict[str, int],
) -> str | None:
    """Pick the easiest interaction zone across alternative targets.

    Lower zone median wins. Missing medians sort last. Ties break
    lexicographically by zone key for deterministic output.
    """
    candidates: list[tuple[int, str]] = []
    fallback: list[str] = []
    for target_key in graph.prefer_ungated_targets(target_keys):
        zone_key = _target_zone_key(target_key, graph, char_zones)
        if zone_key is None:
            continue
        fallback.append(zone_key)
        median = zone_medians.get(zone_key)
        if median is not None:
            candidates.append((median, zone_key))

    if candidates:
        candidates.sort(key=lambda item: (item[0], item[1]))
        return candidates[0][1]
    if fallback:
        return sorted(fallback)[0]
    return None


def _fill_quest_zone(
    quest: Node,
    graph: EntityGraph,
    char_zones: dict[str, str],
    zone_displays: dict[str, str],
    zone_medians: dict[str, int],
) -> None:
    """Set quest.zone and quest.zone_key from the easiest assignment or turn-in alternative."""
    assign_targets = [edge.target for edge in graph.out_edges(quest.key, EdgeType.ASSIGNED_BY)]
    zone_key = _best_interaction_zone_key(assign_targets, graph, char_zones, zone_medians)
    if zone_key is None:
        complete_targets = [edge.target for edge in graph.out_edges(quest.key, EdgeType.COMPLETED_BY)]
        zone_key = _best_interaction_zone_key(complete_targets, graph, char_zones, zone_medians)

    if zone_key is not None:
        quest.zone_key = zone_key
        quest.zone = zone_displays.get(zone_key, zone_key)


# ---------------------------------------------------------------------------
# Level estimation helpers
# ---------------------------------------------------------------------------


def _estimate_quest_level(quest: Node, ctx: _LevelContext) -> int | None:
    """The level of the hardest part of a quest (see ``_denormalize_quest_metadata``), or None without data."""
    graph = ctx.graph
    factors: list[int] = []
    _add_step_level_factors(quest.key, ctx, factors)
    _add_required_item_factors(quest.key, graph, ctx, factors)

    for edge_type in (EdgeType.COMPLETED_BY, EdgeType.ASSIGNED_BY):
        edges = graph.out_edges(quest.key, edge_type)
        targets = set(graph.prefer_ungated_targets([edge.target for edge in edges]))
        levels = [_route_level(edge, ctx) for edge in edges if edge.target in targets]
        known = [level for level in levels if level is not None]
        if known:
            factors.append(min(known))

    if not factors:
        # Fallback: quest giver zone median (for quests with no edges at all)
        return ctx.zone_medians.get(quest.zone_key) if quest.zone_key else None
    return max(factors)


def _route_level(edge: Edge, ctx: _LevelContext) -> int | None:
    """Level of one way to start or finish a quest."""
    target = ctx.graph.get_node(edge.target)
    if target is None:
        return None
    if target.type == NodeType.QUEST:
        return ctx.quest_levels.get(target.key)
    if target.type == NodeType.ITEM:
        return _item_obtainability_level(target.key, ctx, set())
    if target.type == NodeType.CHARACTER:
        if edge.method == "death":
            return _character_accessibility_level(target.key, ctx, set())
        return _place_level(target.key, ctx, set())
    zone_key = _target_zone_key(target.key, ctx.graph, ctx.char_zones)
    return ctx.zone_medians.get(zone_key) if zone_key else None


def _add_step_level_factors(quest_key: str, ctx: _LevelContext, factors: list[int]) -> None:
    """Keep required steps AND-ed and explicit completion alternatives OR-ed."""
    alternative_levels: dict[str, int] = {}
    read_levels: list[int] = []
    for edge in ctx.graph.out_edges(quest_key):
        if edge.type == EdgeType.STEP_KILL:
            level = _character_accessibility_level(edge.target, ctx, set())
        elif edge.type in (EdgeType.STEP_TALK, EdgeType.STEP_SHOUT):
            level = _place_level(edge.target, ctx, set())
        elif edge.type == EdgeType.STEP_COMPLETE_QUEST:
            level = ctx.quest_levels.get(edge.target)
        elif edge.type in (EdgeType.STEP_TRAVEL, EdgeType.STEP_EVENT):
            target = ctx.graph.get_node(edge.target)
            if target is None:
                continue
            zone_key = target.key
            level = ctx.zone_medians.get(zone_key) if zone_key else None
        elif edge.type == EdgeType.STEP_READ:
            level = _item_obtainability_level(edge.target, ctx, set())
        else:
            continue
        if level is None:
            continue
        if edge.group:
            alternative_levels[edge.group] = min(alternative_levels.get(edge.group, level), level)
        elif edge.type == EdgeType.STEP_READ:
            read_levels.append(level)
        else:
            factors.append(level)
    factors.extend(alternative_levels.values())
    if read_levels:
        factors.append(min(read_levels))


def _add_required_item_factors(
    quest_key: str,
    graph: EntityGraph,
    ctx: _LevelContext,
    factors: list[int],
) -> None:
    """Add required-item level factors with variant group support.

    Same group = AND (all items needed, max). Different groups = OR
    (any group suffices, min of per-group maxes). Null/empty group is
    treated as a single default group.
    """
    edges = graph.out_edges(quest_key, EdgeType.REQUIRES_ITEM)
    if not edges:
        return

    # Partition edges by group
    groups: dict[str, list[Edge]] = {}
    for edge in edges:
        key = edge.group or ""
        groups.setdefault(key, []).append(edge)

    if len(groups) <= 1:
        # No variant groups — flat AND (each item is a factor)
        for edge in edges:
            lvl = _item_obtainability_level(edge.target, ctx, set())
            if lvl is not None:
                factors.append(lvl)
    else:
        # OR-of-AND: min across groups, max within each group
        group_levels: list[int] = []
        for group_edges in groups.values():
            mat_levels: list[int] = []
            for edge in group_edges:
                lvl = _item_obtainability_level(edge.target, ctx, set())
                if lvl is not None:
                    mat_levels.append(lvl)
            if mat_levels:
                group_levels.append(max(mat_levels))
        if group_levels:
            factors.append(min(group_levels))


class _LevelContext:
    """Shared state threaded through level estimation to avoid long arg lists."""

    __slots__ = ("char_levels", "char_zones", "graph", "item_cache", "quest_levels", "zone_medians")

    def __init__(
        self,
        graph: EntityGraph,
        zone_medians: dict[str, int],
        char_levels: dict[str, int],
        char_zones: dict[str, str],
        quest_levels: dict[str, int],
        *,
        item_cache: dict[str, int | None],
    ) -> None:
        self.graph = graph
        self.zone_medians = zone_medians
        self.char_levels = char_levels
        self.char_zones = char_zones
        self.quest_levels = quest_levels
        self.item_cache = item_cache


def _item_obtainability_level(
    item_key: str,
    ctx: _LevelContext,
    visiting: set[str],
) -> int | None:
    """Min level at which an item is obtainable across all sources.

    Sources: drops_item, sells_item, gives_item, yields_item (water/mining),
    rewards_item (quest reward), produces (crafting), creates_item (item use).

    Uses memoization (ctx.item_cache) and cycle detection (visiting set).
    Multiple sources are alternatives (OR) — returns min across all.
    Crafting requires ALL ingredients (AND) — uses max within a recipe.
    """
    if item_key in ctx.item_cache:
        return ctx.item_cache[item_key]
    if item_key in visiting:
        return None  # cycle — break without caching

    visiting.add(item_key)
    source_levels: list[int] = []

    for edge in ctx.graph.in_edges(item_key):
        if edge.type == EdgeType.DROPS_ITEM:
            # Kill the mob: character accessibility (combat + unlock reqs)
            lvl = _character_accessibility_level(edge.source, ctx, visiting)
            if lvl is not None:
                source_levels.append(lvl)

        elif edge.type in (EdgeType.SELLS_ITEM, EdgeType.GIVES_ITEM):
            # Reach the vendor or giver, and unlock the ware.
            gates = ctx.graph.gates_for(SubjectKind.VENDOR_ITEM, edge.source, item_key)
            known = [
                level
                for level in (_place_level(edge.source, ctx, visiting), _gates_level(gates, ctx, visiting))
                if level is not None
            ]
            if known:
                source_levels.append(max(known))

        elif edge.type == EdgeType.YIELDS_ITEM:
            # Gather from water/mining node: zone median
            source_node = ctx.graph.get_node(edge.source)
            if source_node and source_node.zone_key and source_node.zone_key in ctx.zone_medians:
                source_levels.append(ctx.zone_medians[source_node.zone_key])

        elif edge.type == EdgeType.REWARDS_ITEM:
            # Quest reward: rewarding quest's level
            ql = ctx.quest_levels.get(edge.source)
            if ql is not None:
                source_levels.append(ql)

        elif edge.type == EdgeType.PRODUCES:
            # Crafting: recipe produces this item.
            # Need ALL materials → max(ingredient obtainability levels).
            recipe_key = edge.source
            mat_levels: list[int] = []
            for mat_edge in ctx.graph.out_edges(recipe_key, EdgeType.REQUIRES_MATERIAL):
                mat_lvl = _item_obtainability_level(mat_edge.target, ctx, visiting)
                if mat_lvl is not None:
                    mat_levels.append(mat_lvl)
            if mat_levels:
                source_levels.append(max(mat_levels))

        elif edge.type == EdgeType.CREATES_ITEM:
            lvl = _item_obtainability_level(edge.source, ctx, visiting)
            if lvl is not None:
                source_levels.append(lvl)

    visiting.discard(item_key)
    result = min(source_levels) if source_levels else None
    # A level found while another item is open can lack the ways through that item.
    if result is not None and not visiting:
        ctx.item_cache[item_key] = result
    return result


def _character_accessibility_level(
    char_key: str,
    ctx: _LevelContext,
    visiting: set[str],
) -> int | None:
    """Combat and unlock cost, including offerings when every copy needs one."""
    base = _character_level_factor(
        char_key,
        ctx.char_levels,
        ctx.char_zones,
        ctx.zone_medians,
    )
    if char_key in visiting:
        return None
    visiting.add(char_key)
    unlock = _unlock_requirement_level(char_key, ctx, visiting)
    placements = [
        placement
        for edge in ctx.graph.out_edges(char_key, EdgeType.HAS_SPAWN)
        if (placement := ctx.graph.get_node(edge.target)) is not None
    ]
    offering_levels: list[int] = []
    if placements and all(placement.activations for placement in placements):
        item_keys: set[str] = set()
        for placement in placements:
            for ref in placement.activations:
                controller = ctx.graph.get_node(ref.key)
                assert controller is not None and controller.activation is not None
                item_keys.add(controller.activation.offerings[ref.offering].item_stable_key)
        offering_levels = [
            level for key in sorted(item_keys) if (level := _item_obtainability_level(key, ctx, visiting)) is not None
        ]
    visiting.discard(char_key)
    factors = [
        level for level in (base, unlock, min(offering_levels) if offering_levels else None) if level is not None
    ]
    return max(factors) if factors else None


def _unlock_requirement_level(
    target_key: str,
    ctx: _LevelContext,
    visiting: set[str],
) -> int | None:
    """Level to satisfy the gates on a character."""
    return _gates_level(ctx.graph.gates_for(SubjectKind.CHARACTER, target_key), ctx, visiting)


def _gates_level(gates: list[Gate], ctx: _LevelContext, visiting: set[str]) -> int | None:
    """Level to satisfy gates.

    A gate holds through its easiest group, whose level is that of its hardest
    atom. Every gate must hold, so the hardest gate sets the level.
    """
    gate_levels: list[int] = []
    for gate in gates:
        group_levels: list[int] = []
        for group in gate.groups:
            atom_levels = [level for atom in group if (level := _atom_level(atom, ctx, visiting)) is not None]
            if atom_levels:
                group_levels.append(max(atom_levels))
        if group_levels:
            gate_levels.append(min(group_levels))
    return max(gate_levels) if gate_levels else None


def _atom_level(atom: GateAtom, ctx: _LevelContext, visiting: set[str]) -> int | None:
    """Level of satisfying one atom: obtaining its item, winning its fight or completing its quest."""
    if atom.kind in (AtomKind.ITEM_HELD, AtomKind.KEY_HELD, AtomKind.ITEM_WORN):
        return _item_obtainability_level(atom.ref, ctx, visiting)
    if atom.kind == AtomKind.ENCOUNTER_WON and ctx.graph.has_node(atom.ref):
        return _character_accessibility_level(atom.ref, ctx, visiting)
    if atom.kind == AtomKind.QUEST_DONE:
        return ctx.quest_levels.get(atom.ref)
    return None


def _character_level_factor(
    char_key: str,
    char_levels: dict[str, int],
    char_zones: dict[str, str],
    zone_medians: dict[str, int],
) -> int | None:
    """Level to fight a character: max(char_level, zone_median)."""
    char_level = char_levels.get(char_key)
    zone_key = char_zones.get(char_key)
    zone_med = zone_medians.get(zone_key) if zone_key else None

    if char_level is not None and zone_med is not None:
        return max(char_level, zone_med)
    return char_level or zone_med


def _denormalize_zone_and_source_levels(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """Set level on zone nodes (median enemy level) and on non-combat source
    nodes (water, mining, item bag, chests) to their zone's median.

    This makes zone difficulty a first-class property in the graph, available
    to any consumer without recomputing from character spawns.
    """
    zone_medians = _build_zone_medians(conn)

    # Set level on zone nodes
    for zone_key, median_level in zone_medians.items():
        node = graph.get_node(zone_key)
        if node is not None:
            node.level = median_level

    # Set level on non-combat source nodes from their zone's median
    for node_type in (NodeType.WATER, NodeType.MINING_NODE, NodeType.ITEM_BAG):
        for node in graph.nodes_of_type(node_type):
            if node.level is None and node.zone_key is not None:
                median = zone_medians.get(node.zone_key)
                if median is not None:
                    node.level = median

    # A chest's level of 1 says nothing about reaching it; its zone does.
    # Encounter scripts spawn some chests, so take the zone of their spawns.
    char_zones = _build_char_zone_keys(conn, zone_medians)
    for node in graph.nodes_of_type(NodeType.CHARACTER):
        if node.encounter_tier != "chest":
            continue
        chest_zone = node.zone_key or char_zones.get(node.key)
        median = zone_medians.get(chest_zone) if chest_zone else None
        if median is not None:
            node.level = median


def _build_zone_medians(conn: sqlite3.Connection) -> dict[str, int]:
    """Compute zone median mob level: {zone_key → median_level}.

    Only visible, damageable, non-friendly characters with positive levels
    contribute. Chests are not combatants.

    A guardian raises its zone to at least its own level; see
    ``_zone_guardian_levels``.
    """
    from statistics import median

    rows = conn.execute("""
        SELECT cs.zone_stable_key, c.level
        FROM character_spawns cs
        JOIN characters c ON cs.character_stable_key = c.stable_key
        WHERE c.is_friendly = 0 AND c.level > 0 AND c.is_map_visible = 1
            AND c.can_be_damaged = 1
            AND c.encounter_tier IS NOT 'chest'
            AND cs.spawn_point_stable_key IS NOT NULL
    """).fetchall()
    zone_levels: dict[str, list[int]] = {}
    for r in rows:
        zk = r["zone_stable_key"]
        if zk:
            zone_levels.setdefault(zk, []).append(r["level"])
    medians = {zk: int(median(levels)) for zk, levels in zone_levels.items()}
    for zone_key, level in _zone_guardian_levels(conn).items():
        medians[zone_key] = max(medians.get(zone_key, level), level)
    return medians


def _zone_guardian_levels(conn: sqlite3.Connection) -> dict[str, int]:
    """Return {zone_key → level} of zone guardians.

    A guardian's death completes a quest that stops every hostile spawn in its
    zone, so those hostiles exist only while it guards the zone. Killing the
    Reliquary Fiend claims the Reliquary and ends all Reliquary spawns: the
    hall's level 5 wards say nothing about using it.
    """
    rows = conn.execute("""
        SELECT gs.zone_stable_key, MAX(g.level) AS level
        FROM characters g
        JOIN character_spawns gs ON gs.character_stable_key = g.stable_key
        WHERE g.quest_complete_on_death IS NOT NULL AND g.level > 0 AND g.is_map_visible = 1
            AND g.can_be_damaged = 1
            AND gs.zone_stable_key IS NOT NULL AND gs.spawn_point_stable_key IS NOT NULL
            AND NOT EXISTS (
                SELECT 1
                FROM character_spawns hs
                JOIN characters h ON h.stable_key = hs.character_stable_key
                WHERE hs.zone_stable_key = gs.zone_stable_key
                    AND h.is_friendly = 0 AND h.level > 0 AND h.is_map_visible = 1
                    AND h.can_be_damaged = 1
                    AND h.encounter_tier IS NOT 'chest'
                    AND hs.spawn_point_stable_key IS NOT NULL
                    AND NOT EXISTS (
                        SELECT 1 FROM spawn_point_stop_quests sq
                        WHERE sq.spawn_point_stable_key = hs.spawn_point_stable_key
                            AND sq.quest_stable_key = g.quest_complete_on_death
                    )
            )
        GROUP BY gs.zone_stable_key
    """).fetchall()
    return {r["zone_stable_key"]: int(r["level"]) for r in rows}


def _build_char_levels(conn: sqlite3.Connection) -> dict[str, int]:
    """Return combat levels from the shared damageability producer.

    They include friendly characters, because some quests want them dead.
    """
    rows = conn.execute(
        "SELECT stable_key, level FROM characters WHERE level > 0 AND is_map_visible = 1 AND can_be_damaged = 1"
    ).fetchall()
    return {r["stable_key"]: r["level"] for r in rows}


def _build_char_zone_keys(conn: sqlite3.Connection, zone_medians: dict[str, int]) -> dict[str, str]:
    """Return {character_key → zone_key} with the easiest zone that a character can appear in.

    Includes all characters (friendly and hostile), because quest givers are friendly.
    """
    zones: dict[str, set[str]] = {}
    for character, zone in conn.execute(f"""
        SELECT DISTINCT cs.character_stable_key, cs.zone_stable_key
        FROM character_spawns cs
        WHERE cs.zone_stable_key IS NOT NULL AND {POSSIBLE_PLACEMENT}
    """):
        zones.setdefault(character, set()).add(zone)
    return {
        character: min(keys, key=lambda key: (key not in zone_medians, zone_medians.get(key, 0), key))
        for character, keys in zones.items()
    }
