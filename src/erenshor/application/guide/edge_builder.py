"""Edge construction for the Adventure Guide entity graph.

Each builder maps one relationship family from the clean database into graph
edges. The orchestration function below preserves the historical build order.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from itertools import product
from typing import TYPE_CHECKING

from .node_builder import POSSIBLE_PLACEMENT
from .quest_edges import build_quest_edges
from .schema import AtomKind, Edge, EdgeType, Gate, GateAtom, ItemRoute, NodeType, SubjectKind

if TYPE_CHECKING:
    from .graph import EntityGraph
    from .quest_edges import QuestFacts


def build_edges(
    conn: sqlite3.Connection,
    graph: EntityGraph,
    scene_to_zone: dict[str, str],
    facts: QuestFacts,
) -> None:
    """Add every relationship edge in the established deterministic order."""
    build_quest_edges(conn, graph, facts)
    _add_gates(conn, graph)
    _add_summon_gates(conn, graph)
    _add_worn_item_gates(conn, graph)
    _add_item_routes(conn, graph)
    _add_target_entries(conn, graph)
    _add_character_spawn_edges(conn, graph)
    _add_character_faction_edges(conn, graph)
    _add_spawn_point_protector_edges(conn, graph)
    _add_zone_line_connect_edges(conn, graph)
    _add_zone_connect_edges(conn, graph, scene_to_zone)
    _add_zone_contain_edges(conn, graph, scene_to_zone)
    _add_item_quest_edges(conn, graph)
    _add_item_spell_edges(conn, graph)


def _add_target_entries(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """Zone lines that alone reach a target, from target_entries."""
    rows = conn.execute("SELECT target_stable_key, zone_line_stable_key FROM target_entries ORDER BY 1, 2")
    for target, line in rows:
        graph.add_entry(target, line)


def _add_gates(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """Gates from gate_conditions, with the DB names of the quests they name."""
    rows = conn.execute("""
        SELECT subject_kind, subject_stable_key, item_stable_key, gate, group_index,
               atom_kind, atom_stable_key, atom_slot, atom_quantity
        FROM gate_conditions
        ORDER BY subject_kind, subject_stable_key, item_stable_key, gate, group_index,
                 atom_kind, atom_stable_key, atom_slot
    """)
    groups: dict[tuple[str, str, str | None, str], dict[int, list[GateAtom]]] = defaultdict(lambda: defaultdict(list))
    quest_keys: set[str] = set()
    for r in rows:
        atom_kind = AtomKind(r["atom_kind"])
        instruction = (
            _planning_slot_instruction(conn, r["subject_stable_key"], r["atom_slot"], r["atom_stable_key"])
            if atom_kind == AtomKind.PLANNING_SLOT_ITEM
            else None
        )
        atom = GateAtom(
            atom_kind,
            r["atom_stable_key"],
            r["atom_slot"],
            instruction,
            quantity=r["atom_quantity"] if r["atom_quantity"] is not None else 1,
        )
        if atom.kind in (AtomKind.QUEST_DONE, AtomKind.QUEST_NOT_DONE):
            quest_keys.add(atom.ref)
        subject = (r["subject_kind"], r["subject_stable_key"], r["item_stable_key"], r["gate"])
        groups[subject][r["group_index"]].append(atom)
    for (kind, subject_key, item_key, gate), by_index in groups.items():
        if kind == SubjectKind.SPAWN_POINT and gate.startswith("damage_release:"):
            # The Reliquary Fiend stands there before its wards appear, so they only prepare its defeat.
            continue
        graph.add_gate(
            Gate(
                subject_kind=SubjectKind(kind),
                subject_key=subject_key,
                gate=gate,
                groups=tuple(tuple(by_index[index]) for index in sorted(by_index)),
                item_key=item_key,
            )
        )
    db_names = dict(conn.execute("SELECT stable_key, db_name FROM quests WHERE db_name IS NOT NULL"))
    for key in sorted(quest_keys):
        if key not in db_names:
            raise ValueError(f"gate names quest {key!r}, which has no DB name")
        graph.add_quest_db_name(key, db_names[key])


def _add_summon_gates(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """What the player does before a character appears that only a death or a talk brings.

    Characters that join a running fight have no gate, because the fight is the way to meet them.
    """
    placements = dict(
        conn.execute(
            "SELECT character_stable_key, COUNT(DISTINCT spawn_point_stable_key) FROM character_spawns GROUP BY 1"
        )
    )
    summons: dict[str, dict[tuple[str, str], dict[int, set[str]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(set))
    )
    kinds: dict[str, set[str]] = defaultdict(set)
    for r in conn.execute("""
        SELECT character_stable_key, spawn_point_stable_key, source_field, summon, summoner_index, summoner_stable_key
        FROM character_summons ORDER BY 1, 2, 3, 5, 6
    """):
        kinds[r["character_stable_key"]].add(r["summon"])
        summons[r["character_stable_key"]][r["spawn_point_stable_key"], r["source_field"]][r["summoner_index"]].add(
            r["summoner_stable_key"]
        )
    for key, ways in summons.items():
        node = graph.get_node(key)
        if node is None or placements.get(key) != len({spawn for spawn, _ in ways}):
            continue
        if kinds[key] == {"defeated"}:
            # One death of each summoner of a field brings the character.
            deaths = [[sorted(way[index]) for index in sorted(way)] for way in ways.values()]
            groups = dict.fromkeys(
                tuple(GateAtom(AtomKind.ENCOUNTER_WON, summoner) for summoner in chosen)
                for death in deaths
                for chosen in product(*death)
            )
            graph.add_gate(Gate(SubjectKind.CHARACTER, key, "summon:defeated", tuple(groups)))
            names = dict.fromkeys(
                " and ".join(dict.fromkeys(_display_name(conn, atom.ref) for atom in group)) for group in groups
            )
            node.arrival = f"First defeat {' or '.join(names)}. {node.display_name} appears afterwards."
        elif kinds[key] == {"dialog"}:
            rows = conn.execute(
                """
                SELECT DISTINCT d.character_stable_key AS host, d.keywords, d.required_quest_stable_key AS quest
                FROM character_dialogs d
                JOIN character_summons s ON s.summoner_stable_key = d.character_stable_key
                    AND s.character_stable_key = d.spawn_character_stable_key
                WHERE d.spawn_character_stable_key = ?
                """,
                (key,),
            ).fetchall()
            if len(rows) != 1 or not rows[0]["keywords"]:
                raise ValueError(f"Expected one keyword that brings {key}")
            ((host, keywords, quest),) = rows
            keyword = keywords.split(",", maxsplit=1)[0].strip()
            node.arrival = f'Say "{keyword}" to {_display_name(conn, host)}. {node.display_name} appears afterwards.'
            if quest:
                atom = GateAtom(AtomKind.QUEST_DONE, quest)
                graph.add_gate(Gate(SubjectKind.CHARACTER, key, "summon:dialog", ((atom,),)))


def _display_name(conn: sqlite3.Connection, character: str) -> str:
    row = conn.execute("SELECT display_name FROM characters WHERE stable_key = ?", (character,)).fetchone()
    if row is None:
        raise ValueError(f"Missing character {character}")
    return str(row[0])


def _add_worn_item_gates(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """Characters who deal with the player only while an item is worn, from their needed standing."""
    rows = conn.execute("""
        SELECT DISTINCT dealing.need_stable_key AS character, worn.need_stable_key AS item
        FROM progression_needs standing
        JOIN progression_needs dealing USING (node_stable_key, way_key)
        JOIN progression_needs worn ON worn.node_stable_key = standing.need_stable_key
        WHERE standing.relation = 'standing'
            AND dealing.relation IN ('talk to', 'gives', 'sells', 'turn in to')
            AND worn.relation = 'equipped'
            AND NOT EXISTS (
                SELECT 1 FROM progression_needs other
                WHERE other.node_stable_key = standing.need_stable_key AND other.relation <> 'equipped'
            )
        ORDER BY 1, 2
    """).fetchall()
    items: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        items[r["character"]].append(r["item"])
    for character, worn in items.items():
        if graph.has_node(character):
            groups = tuple((GateAtom(AtomKind.ITEM_WORN, item),) for item in worn)
            graph.add_gate(Gate(SubjectKind.CHARACTER, character, "standing:worn", groups))


def _add_item_routes(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """Ways between zones that a click on an item opens, such as the Azynthian Riftstone.

    Only spells with a zone of their own count. A portal spell works anywhere, so it is no way
    from one zone to the next.
    """
    for r in conn.execute("""
        SELECT t.route_key, t.from_zone_stable_key, t.to_zone_stable_key, i.stable_key AS item
        FROM travel_routes t
        JOIN items i ON i.item_effect_on_click_stable_key = t.source_stable_key
        WHERE t.mechanism = 'spell' AND t.from_zone_stable_key IS NOT NULL AND t.to_zone_stable_key IS NOT NULL
        ORDER BY t.route_key, i.stable_key
    """):
        if graph.has_node(r["from_zone_stable_key"]) and graph.has_node(r["to_zone_stable_key"]):
            graph.item_routes.append(
                ItemRoute(r["route_key"], r["from_zone_stable_key"], r["to_zone_stable_key"], r["item"])
            )


def _planning_slot_instruction(conn: sqlite3.Connection, line: str, slot: str, item: str) -> str:
    rows = conn.execute(
        """
        SELECT p.slot_kind, i.display_name AS item_name, z.display_name AS destination_name
        FROM planning_portal_slots p
        JOIN zone_lines l ON l.stable_key = p.zone_line_stable_key
        JOIN zones z ON z.stable_key = l.destination_zone_stable_key
        JOIN items i ON i.stable_key = ?
        WHERE p.zone_line_stable_key = ? AND p.slot = ?
        """,
        (item, line, slot),
    ).fetchall()
    if len(rows) != 1 or not rows[0]["item_name"] or not rows[0]["destination_name"]:
        raise ValueError(f"Missing or ambiguous planning-slot instruction: {line}.{slot}")
    row = rows[0]
    if row["slot_kind"] == "dedicated":
        return f"Place {row['item_name']} in the planning-table slot for {row['destination_name']}."
    if row["slot_kind"] == "rune":
        return f"Place {row['item_name']} in a rune slot on your planning table."
    raise ValueError(f"Unknown planning-slot role {row['slot_kind']!r} for {line}.{slot}")


def _add_character_spawn_edges(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """character ↔ spawn_point edges.

    character → spawn_point (HAS_SPAWN)
    spawn_point → character (SPAWNS_CHARACTER)
    character → zone (SPAWNS_IN) — one edge per distinct zone
    """
    rows = conn.execute(f"""
        SELECT cs.character_stable_key, cs.spawn_point_stable_key,
               cs.zone_stable_key, cs.spawn_chance, cs.is_rare
        FROM character_spawns cs
        WHERE {POSSIBLE_PLACEMENT}
    """)
    char_zones: dict[str, set[str]] = {}
    for r in rows:
        char_key = r["character_stable_key"]
        sp_key = r["spawn_point_stable_key"]
        zone_key = r["zone_stable_key"]

        if graph.has_node(char_key) and graph.has_node(sp_key):
            graph.add_edge(
                Edge(
                    source=char_key,
                    target=sp_key,
                    type=EdgeType.HAS_SPAWN,
                    chance=r["spawn_chance"],
                )
            )
            graph.add_edge(
                Edge(
                    source=sp_key,
                    target=char_key,
                    type=EdgeType.SPAWNS_CHARACTER,
                    chance=r["spawn_chance"],
                )
            )

        # Track zones for SPAWNS_IN dedup
        if zone_key and graph.has_node(char_key) and graph.has_node(zone_key):
            char_zones.setdefault(char_key, set()).add(zone_key)

    for char_key, zones in char_zones.items():
        for zone_key in sorted(zones):
            graph.add_edge(
                Edge(
                    source=char_key,
                    target=zone_key,
                    type=EdgeType.SPAWNS_IN,
                )
            )


def _add_character_faction_edges(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """character → faction (BELONGS_TO_FACTION) from characters.my_world_faction_stable_key."""
    rows = conn.execute("""
        SELECT stable_key, my_world_faction_stable_key
        FROM characters
        WHERE my_world_faction_stable_key IS NOT NULL AND is_map_visible = 1
    """)
    for r in rows:
        if not graph.has_node(r["stable_key"]) or not graph.has_node(r["my_world_faction_stable_key"]):
            continue
        graph.add_edge(
            Edge(
                source=r["stable_key"],
                target=r["my_world_faction_stable_key"],
                type=EdgeType.BELONGS_TO_FACTION,
            )
        )


def _add_spawn_point_protector_edges(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """character → character (PROTECTS) from character_spawns.protector_stable_key."""
    rows = conn.execute("""
        SELECT DISTINCT character_stable_key, protector_stable_key
        FROM character_spawns
        WHERE protector_stable_key IS NOT NULL
    """)
    for r in rows:
        protector = r["protector_stable_key"]
        protected = r["character_stable_key"]
        if graph.has_node(protector) and graph.has_node(protected):
            graph.add_edge(
                Edge(
                    source=protector,
                    target=protected,
                    type=EdgeType.PROTECTS,
                )
            )


def _add_zone_line_connect_edges(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """zone_line → zone (CONNECTS_ZONES) for the destination zone."""
    rows = conn.execute("""
        SELECT stable_key, destination_zone_stable_key
        FROM zone_lines
        WHERE destination_zone_stable_key IS NOT NULL
    """)
    for r in rows:
        zl_key = r["stable_key"]
        zone_key = r["destination_zone_stable_key"]
        if graph.has_node(zl_key) and graph.has_node(zone_key):
            graph.add_edge(
                Edge(
                    source=zl_key,
                    target=zone_key,
                    type=EdgeType.CONNECTS_ZONES,
                )
            )


def _add_zone_connect_edges(
    conn: sqlite3.Connection,
    graph: EntityGraph,
    scene_to_zone: dict[str, str],
) -> None:
    """zone → zone (CONNECTS_TO) derived from zone lines.

    If zone A has a zone line whose destination is zone B, then A connects_to B.
    Deduplicated: only one edge per (source_zone, dest_zone) pair.
    """
    rows = conn.execute("""
        SELECT zl.scene, zl.destination_zone_stable_key
        FROM zone_lines zl
        WHERE zl.destination_zone_stable_key IS NOT NULL AND zl.is_usable = 1
    """)
    seen: set[tuple[str, str]] = set()
    for r in rows:
        dest_zone = r["destination_zone_stable_key"]
        src_zone = scene_to_zone.get(r["scene"] or "")
        if not src_zone or src_zone == dest_zone:
            continue
        pair = (src_zone, dest_zone)
        if pair in seen:
            continue
        seen.add(pair)
        if graph.has_node(src_zone) and graph.has_node(dest_zone):
            graph.add_edge(
                Edge(
                    source=src_zone,
                    target=dest_zone,
                    type=EdgeType.CONNECTS_TO,
                )
            )


def _add_zone_contain_edges(
    conn: sqlite3.Connection,
    graph: EntityGraph,
    scene_to_zone: dict[str, str],
) -> None:
    """zone → resource nodes (CONTAINS) inferred from scene→zone mapping.

    Connects zones to their mining nodes, waters, forges, and item bags.
    """
    for node in graph.all_nodes():
        if (
            node.type in (NodeType.MINING_NODE, NodeType.WATER, NodeType.FORGE, NodeType.ITEM_BAG)
            and node.zone_key
            and graph.has_node(node.zone_key)
        ):
            graph.add_edge(
                Edge(
                    source=node.zone_key,
                    target=node.key,
                    type=EdgeType.CONTAINS,
                )
            )


def _add_item_quest_edges(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """item → quest (ASSIGNS_QUEST / COMPLETES_QUEST) from items table."""
    rows = conn.execute("""
        SELECT stable_key, assign_quest_on_read_stable_key, complete_on_read_stable_key
        FROM items
        WHERE assign_quest_on_read_stable_key IS NOT NULL
           OR complete_on_read_stable_key IS NOT NULL
    """)
    for r in rows:
        item_key = r["stable_key"]
        if r["assign_quest_on_read_stable_key"]:
            quest_key = r["assign_quest_on_read_stable_key"]
            if graph.has_node(item_key) and graph.has_node(quest_key):
                graph.add_edge(
                    Edge(
                        source=item_key,
                        target=quest_key,
                        type=EdgeType.ASSIGNS_QUEST,
                    )
                )
        if r["complete_on_read_stable_key"]:
            quest_key = r["complete_on_read_stable_key"]
            if graph.has_node(item_key) and graph.has_node(quest_key):
                graph.add_edge(
                    Edge(
                        source=item_key,
                        target=quest_key,
                        type=EdgeType.COMPLETES_QUEST,
                    )
                )


def _add_item_spell_edges(conn: sqlite3.Connection, graph: EntityGraph) -> None:
    """item → spell (TEACHES_SPELL) from items.teach_spell_stable_key."""
    rows = conn.execute("""
        SELECT stable_key, teach_spell_stable_key
        FROM items
        WHERE teach_spell_stable_key IS NOT NULL
    """)
    for r in rows:
        item_key = r["stable_key"]
        spell_key = r["teach_spell_stable_key"]
        if graph.has_node(item_key) and graph.has_node(spell_key):
            graph.add_edge(
                Edge(
                    source=item_key,
                    target=spell_key,
                    type=EdgeType.TEACHES_SPELL,
                )
            )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
