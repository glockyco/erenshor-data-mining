"""Adapt the public item view to guide acquisitions and operation requirements."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import replace
from typing import TYPE_CHECKING

from erenshor.application.processor.progression import GENERIC_GOOD_FACTIONS
from erenshor.domain.value_objects.item_public_view import PublicCondition, PublicSource, PublicUse

from .combat_guidance import combat_preparations
from .schema import SOURCED_ITEM_ATOMS, Edge, EdgeType, Node, NodeType

if TYPE_CHECKING:
    import sqlite3

    from erenshor.infrastructure.database.repositories.item_public_view import ItemPublicViewRepository

    from .graph import EntityGraph

_SOURCE_EDGES = {
    "character_drop": EdgeType.DROPS_ITEM,
    "vendor": EdgeType.SELLS_ITEM,
    "dialog": EdgeType.GIVES_ITEM,
    "quest_reward": EdgeType.REWARDS_ITEM,
    "crafting": EdgeType.PRODUCES,
    "mining": EdgeType.YIELDS_ITEM,
    "fishing": EdgeType.YIELDS_ITEM,
    "item_bag": EdgeType.YIELDS_ITEM,
    "item_drop": EdgeType.CREATES_ITEM,
    "spell_created": EdgeType.CREATES_ITEM,
    "item_conversion": EdgeType.CREATES_ITEM,
}
EXPLANATORY_KINDS = frozenset(
    {
        "common_world_item",
        "special_world_drop",
        "fishing_bonus",
        "starting_class",
        "ui_grant",
    }
)


def _quantity(fact: PublicSource | PublicUse) -> int | None:
    value = fact.quantity_min
    return int(value) if value is not None and value >= 0 and int(value) == value else None


def _recipe(graph: EntityGraph, item_key: str) -> str:
    item = graph.get_node(item_key)
    if item is None:
        raise ValueError(f"Canonical recipe item missing: {item_key}")
    key = f"recipe:{item_key}"
    if not graph.has_node(key):
        graph.add_node(Node(key, NodeType.RECIPE, f"Recipe: {item.display_name}"))
    return key


def dialog_keyword(conn: sqlite3.Connection, fact: PublicSource) -> str | None:
    """Enrich only the selected native dialog copy and numeric slot."""
    if fact.source_copy_stable_key is None or fact.variant_key is None:
        raise ValueError(f"Canonical dialog identity missing: {fact.source_key}")
    try:
        slot = int(fact.variant_key)
    except ValueError as exc:
        raise ValueError(f"Canonical dialog index is not numeric: {fact.source_key}") from exc
    rows = conn.execute(
        "SELECT keywords FROM character_dialogs WHERE character_stable_key=? AND dialog_index=?",
        (fact.source_copy_stable_key, slot),
    ).fetchall()
    if len(rows) != 1:
        raise ValueError(f"Canonical dialog metadata missing: {fact.source_key}")
    return rows[0][0].split(",")[0].strip() if rows[0][0] else None


def _require_item(conn: sqlite3.Connection, graph: EntityGraph, key: str) -> None:
    if graph.has_node(key):
        return
    row = conn.execute("SELECT id, display_name, item_level FROM items WHERE stable_key=?", (key,)).fetchone()
    if row is None:
        raise ValueError(f"Canonical required item missing: {key}")
    graph.add_node(Node(key, NodeType.ITEM, row["display_name"], game_id=row["id"], item_level=row["item_level"]))


def _with_zone_wide_needs(conn: sqlite3.Connection, sources: tuple[PublicSource, ...]) -> tuple[PublicSource, ...]:
    """Add the worn item that lets a creature appear in any zone, such as the Watcher's Lens."""
    worn = dict(
        conn.execute(
            "SELECT c.character_stable_key, r.required_cosmetic_item_stable_key"
            " FROM zone_wide_spawn_candidates c JOIN zone_wide_spawn_rules r USING (rule_id)"
        ).fetchall()
    )
    return tuple(
        replace(
            fact,
            conditions=(
                *fact.conditions,
                PublicCondition(
                    1 + max((atom.gate_index for atom in fact.conditions), default=-1),
                    0,
                    0,
                    gate_key="zone_wide_spawn",
                    predicate="item_worn",
                    reference_stable_key=worn[fact.source_stable_key],
                    phase="availability",
                ),
            ),
        )
        if fact.kind == "character_drop" and fact.source_stable_key in worn
        else fact
        for fact in sources
    )


def _describe_zone_wide_spawns(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """Say how to meet the creatures that a worn item brings into most zones, and where it never does."""
    without: dict[str, list[str]] = {}
    for rule, zone in conn.execute(
        "SELECT r.rule_id, z.display_name FROM zone_wide_spawn_rules r CROSS JOIN zones z"
        " WHERE z.stable_key NOT IN (SELECT zone_stable_key FROM zone_wide_spawn_zones WHERE rule_id = r.rule_id)"
        "  AND EXISTS (SELECT 1 FROM character_spawns s WHERE s.zone_stable_key = z.stable_key)"
        " ORDER BY z.display_name"
    ).fetchall():
        # The guide's other texts tell zones of one name apart by their number.
        name = re.sub(r" \(\d+\)$", "", zone)
        if name not in without.setdefault(rule, []):
            without[rule].append(name)
    for key, name, item, rule, probability in conn.execute(
        "SELECT c.stable_key, c.display_name, i.display_name, r.rule_id, r.attempt_probability"
        " FROM zone_wide_spawn_candidates z"
        " JOIN zone_wide_spawn_rules r USING (rule_id) JOIN characters c ON c.stable_key = z.character_stable_key"
        " JOIN items i ON i.stable_key = r.required_cosmetic_item_stable_key"
    ).fetchall():
        if (node := graph.get_node(key)) is None:
            continue
        node.arrival = (
            f"Wear the {item} in a cosmetic slot and enter different zones."
            f" About 1 time in {round(1 / probability)}, a {name} appears."
        )
        if zones := without.get(rule):
            *most, last = zones
            listed = f"{', '.join(most)} and {last}" if most else last
            node.arrival += f" That never happens in {listed}."


def _describe_characters(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """Record how each character is met or hurt, and who leaves the player alone."""
    for key, text in combat_preparations(conn).items():
        if (node := graph.get_node(key)) is not None:
            node.preparation = text
    _describe_zone_wide_spawns(conn, graph)
    graph.standings = dict(conn.execute("SELECT refname, default_value FROM factions ORDER BY refname").fetchall())
    # A character without a world faction of its own takes one of the generic ones.
    faction = (
        " FROM characters c"
        " JOIN factions f ON f.stable_key = c.my_world_faction_stable_key"
        "  OR (c.my_world_faction_stable_key IS NULL"
        f"   AND f.resource_name = CASE WHEN c.my_faction IN ({', '.join('?' * len(GENERIC_GOOD_FACTIONS))})"
        "    THEN 'Generic Good' ELSE 'Generic Evil' END)"
    )
    for key, name in conn.execute(
        # code-fact: faction.aggro_standing
        # code-fact: faction.aggression_lifted
        # The standing alone decides who attacks: a positive one also calms a
        # character that is hostile by nature. The player's own side has none.
        f"SELECT c.stable_key, f.refname{faction}"
        " WHERE c.encounter_tier <> 'chest' AND c.my_faction NOT IN ('PC', 'Player')",
        tuple(sorted(GENERIC_GOOD_FACTIONS)),
    ).fetchall():
        if (node := graph.get_node(key)) is not None:
            node.temper_faction = name
    for key, factions in conn.execute(
        "SELECT c.stable_key,"
        " (SELECT group_concat(name, char(10)) FROM"
        "  (SELECT l.display_name AS name FROM character_faction_modifiers m"
        "   JOIN factions l ON l.stable_key = m.faction_stable_key"
        "   WHERE m.character_stable_key = c.stable_key AND m.modifier_value < 0"
        f"   ORDER BY m.modifier_value, l.display_name)){faction}"
        " WHERE ', ' || COALESCE(c.aggressive_towards, '') || ',' NOT LIKE '%, Player,%'"
        "  AND (c.never_aggro = 1 OR f.default_value > 0)"
        # A kill that wins more standing than it costs is no reason to leave them alone.
        "  AND (SELECT min(m.modifier_value) < 0 AND sum(m.modifier_value) <= 0"
        "   FROM character_faction_modifiers m WHERE m.character_stable_key = c.stable_key)",
        tuple(sorted(GENERIC_GOOD_FACTIONS)),
    ).fetchall():
        if (node := graph.get_node(key)) is not None:
            node.standing_loss = tuple(factions.split("\n"))


def add_canonical_sources(repository: ItemPublicViewRepository, conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """Retain public identities, including operation inputs and repeated slots."""
    acquisitions = _with_zone_wide_needs(conn, repository.sources())
    uses = repository.uses()
    facts: tuple[PublicSource | PublicUse, ...] = (*acquisitions, *uses)
    graph.source_places = {
        fact.place_set_key: repository.places(fact.place_set_key) for fact in facts if fact.place_set_key is not None
    }
    _describe_characters(conn, graph)
    required_items = {
        use.item_stable_key
        for use in uses
        if use.kind
        in {
            "crafting_recipe",
            "crafting_material",
            "quest_requirement",
            "item_drop",
            "spell_created",
            "item_conversion",
        }
    }
    required_items.update(
        fact.source_stable_key
        for fact in acquisitions
        if fact.kind in {"crafting", "item_drop", "spell_created", "item_conversion"}
        and fact.source_stable_key is not None
    )
    required_items.update(
        atom.reference_stable_key
        for fact in facts
        for atom in (
            *fact.conditions,
            *(atom for place in repository.places(fact.place_set_key) for atom in place.conditions),
        )
        if atom.predicate in SOURCED_ITEM_ATOMS and atom.reference_stable_key is not None
    )
    for key in sorted(required_items):
        _require_item(conn, graph, key)
    for fact in facts:
        key = fact.source_key if isinstance(fact, PublicSource) else fact.use_key
        if key in graph.source_facts:
            raise ValueError(f"Duplicate canonical fact: {key}")
        graph.source_facts[key] = fact
    # An acquisition can produce several ways to its item, one per release or gate branch.
    for key, tier, depth in conn.execute(
        "SELECT f.fact, w.tier, w.depth FROM progression_way_facts f"
        " JOIN progression_ways w USING (node_stable_key, way_key)"
        " JOIN item_sources a ON a.source_key = f.fact AND a.item_stable_key = f.node_stable_key"
        " WHERE w.tier IS NOT NULL"
    ):
        rank = (tier, depth)
        if key not in graph.source_ranks or rank < graph.source_ranks[key]:
            graph.source_ranks[key] = rank
    for fact in acquisitions:
        if fact.kind == "auction_house":
            # Simulated players list random stock, so nobody can count on finding an item there.
            graph.source_exclusions[fact.source_key] = "auction_house_random_stock"
            continue
        if fact.kind not in _SOURCE_EDGES and fact.kind not in EXPLANATORY_KINDS:
            raise ValueError(f"unsupported canonical acquisition kind: {fact.kind}")
        if not graph.has_node(fact.item_stable_key):
            graph.source_exclusions[fact.source_key] = "item_not_in_guide"
            continue
        graph.source_uses[fact.source_key] = []
        if fact.kind == "quest_reward" and not graph.has_node(fact.source_stable_key or ""):
            continue
        if fact.kind in EXPLANATORY_KINDS:
            continue
        if fact.kind == "fishing" and fact.mechanic == "fishing_global_replacement":
            continue
        source = fact.source_copy_stable_key or fact.source_stable_key
        if (
            fact.kind in {"character_drop", "vendor", "dialog", "quest_reward"}
            and source is not None
            and not graph.has_node(source)
        ):
            row = conn.execute(
                "SELECT display_name, level, is_friendly, invulnerable FROM characters WHERE stable_key=?", (source,)
            ).fetchone()
            if row is None:
                raise ValueError(f"Canonical character source missing: {fact.source_key}: {source}")
            graph.add_node(
                Node(
                    source,
                    NodeType.CHARACTER,
                    row["display_name"],
                    level=row["level"],
                    is_friendly=bool(row["is_friendly"]),
                    invulnerable=bool(row["invulnerable"]),
                )
            )
        if fact.kind == "crafting" and fact.mechanic != "remove_blessing":
            if fact.source_stable_key is None:
                raise ValueError(f"Canonical crafting source missing: {fact.source_key}")
            source = _recipe(graph, fact.source_stable_key)
        if source is None or not graph.has_node(source):
            raise ValueError(f"Canonical required source missing: {fact.source_key}: {source}")
        edge_source = source
        if fact.kind == "quest_reward":
            assert fact.source_stable_key is not None
            edge_source = fact.source_stable_key
        period = next((atom.value for atom in fact.conditions if atom.predicate == "time_of_day"), None)
        graph.add_edge(
            Edge(
                edge_source,
                fact.item_stable_key,
                _SOURCE_EDGES[fact.kind],
                quantity=_quantity(fact),
                chance=fact.probability_min,
                time_restriction=period,
                keyword=dialog_keyword(conn, fact) if fact.kind == "dialog" else None,
                note=graph.preparation(source) if fact.kind == "character_drop" else None,
                provenance_key=fact.source_key,
            )
        )
        if fact.kind == "crafting" and fact.mechanic != "remove_blessing":
            graph.add_edge(Edge(fact.item_stable_key, source, EdgeType.CRAFTED_FROM, provenance_key=fact.source_key))
    variants: dict[str | None, set[str | None]] = defaultdict(set)
    crafts_by_recipe: dict[str | None, list[PublicSource]] = defaultdict(list)
    for acquisition in acquisitions:
        if acquisition.kind == "crafting" and acquisition.source_key in graph.source_uses:
            crafts_by_recipe[acquisition.source_stable_key].append(acquisition)
    for use in uses:
        if use.kind == "quest_requirement":
            variants[use.target_stable_key].add(use.variant_key)
    for use in uses:
        if use.outcome_key is not None:
            outcome = graph.source_facts.get(use.outcome_key)
            if not isinstance(outcome, PublicSource):
                raise ValueError(f"Canonical use outcome missing: {use.use_key}")
            if use.outcome_key not in graph.source_exclusions:
                graph.source_uses[use.outcome_key].append(use)
        if use.kind == "crafting_material":
            for acquisition in crafts_by_recipe.get(use.target_stable_key, ()):
                graph.source_uses[acquisition.source_key].append(use)
        if use.kind == "quest_requirement":
            source, target, kind = use.target_stable_key, use.item_stable_key, EdgeType.REQUIRES_ITEM
            if source is None or not graph.has_node(source):
                graph.source_exclusions[use.use_key] = "quest_not_in_guide"
                continue
            graph.quest_uses.setdefault((source, target), []).append(use)
        elif use.kind == "crafting_material" and use.target_stable_key in crafts_by_recipe:
            assert use.target_stable_key is not None
            source, target, kind = (
                _recipe(graph, use.target_stable_key),
                use.item_stable_key,
                EdgeType.REQUIRES_MATERIAL,
            )
        elif use.kind == "crafting_recipe" and use.outcome_key in graph.source_uses:
            source, target, kind = _recipe(graph, use.item_stable_key), use.item_stable_key, EdgeType.REQUIRES_MATERIAL
        else:
            continue
        if not graph.has_node(target):
            raise ValueError(f"Canonical required item missing: {use.use_key}: {target}")
        graph.add_edge(
            Edge(
                source,
                target,
                kind,
                quantity=_quantity(use),
                group=use.variant_key if len(variants.get(use.target_stable_key, ())) > 1 else None,
                slot=use.material_slot,
                provenance_key=use.use_key,
            )
        )
    linked = {use.use_key for members in graph.source_uses.values() for use in members}
    linked.update(use.use_key for members in graph.quest_uses.values() for use in members)
    for use in uses:
        if use.use_key not in linked and use.use_key not in graph.source_exclusions:
            graph.source_exclusions[use.use_key] = "operation_annotation_not_an_acquisition_requirement"


def source_coverage_report(graph: EntityGraph) -> dict[str, object]:
    """Return offline accounting for every canonical input, never runtime evidence."""
    result: dict[str, object] = {}
    for family, cls in (("acquisitions", PublicSource), ("uses", PublicUse)):
        records = []
        for key, fact in sorted(graph.source_facts.items()):
            if not isinstance(fact, cls):
                continue
            reason = graph.source_exclusions.get(key)
            records.append({"key": key, "status": "excluded" if reason else "represented", "reason": reason})
        result[family] = {
            "represented": sum(row["status"] == "represented" for row in records),
            "excluded": sum(row["status"] == "excluded" for row in records),
            "reasons": dict(sorted(Counter(row["reason"] for row in records if row["reason"]).items())),
            "records": records,
        }
    return result
