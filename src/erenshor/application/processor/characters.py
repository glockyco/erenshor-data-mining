"""Character processor for the Layer 2 pipeline.

This is the most complex processor because characters have the most
relationships and require deduplication and encounter-tier computation.

Processing steps (in order):
1. Load all Characters rows from the raw DB, excluding SimPlayers, the
   Player object, and blank ObjectName rows.
2. Apply mapping overrides (display_name, wiki_page_name, image_name).
3. Attach is_wiki_generated / is_map_visible flags (no exclusion).
4. Load all junction data (spawns, spells, loot, dialogs, etc.) into memory.
5. Deduplicate all characters: group by identity key (all scalar fields +
   relationship sets). Compute stable dedup groups and write
   character_deduplications membership rows.
6. Compute the encounter tier per group using all merged spawns.
7. Write characters, spawns, and all junction tables.

Deduplication identity includes:
- display_name (post-mapping)
- wiki-displayed stats only (level, effective HP/AC/resists, mana,
  primary stats, xp multiplier)
- frozenset of (item_stable_key, drop_probability) loot pairs
- frozenset of attack skill stable keys
- boolean type flags (excluding IsVendor)

Non-displayed stats (attack damage, run speed, XP ranges, etc.),
quest assignments, dialog, spells, vendor status, and vendor items are
NOT part of identity. Spawn locations are merged across the dedup group
at query time; the other facts are merged over the clean view
character_fact_sources, so a copy that players never meet adds none.
"""

from __future__ import annotations

import math
import sqlite3
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, cast

from loguru import logger

from erenshor.domain.constants.levels import PLAYER_LEVEL_CAP

from .encounters import load_raid_event_spawns
from .model_images import PageCharacter, model_image_names
from .npc_rewards import reward_columns
from .npc_spawn import (
    StartLevels,
    armor_class,
    attack_ability,
    balanced_hp,
    class_mitigation,
    load_class_mitigations,
    load_spawn_constants,
    resist_range,
    spawn_attack,
    start_levels,
    start_order,
    starts_before,
    training_dummy_level,
)
from .planning import furniture_items_by_character
from .treasure import TREASURE_EVENT_SCRIPT

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .encounters import RaidEventSpawns
    from .mapping import MappingOverride, SpawnMappingOverride
    from .npc_spawn import SpawnConstants
    from .writer import Writer


def _optional_float(value: object, *, field: str, row_key: object) -> float | None:
    """Validate optional numeric metadata without coercing malformed values."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{field} for {row_key!r} must be a finite number or NULL, got {value!r}")
    return float(value)


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class _CharRow:
    """Holds a raw character row with mapping applied."""

    # Raw row dict (PascalCase keys)
    raw: dict[str, object]

    # Resolved display fields
    stable_key: str
    display_name: str
    wiki_page_name: str | None
    image_name: str
    is_wiki_generated: int
    is_map_visible: int
    encounter_tier_override: str | None = None


@dataclass
class _SpawnRow:
    """A single spawn slot for one character."""

    # spawn point or directly-placed info
    spawn_point_stable_key: str | None
    zone_stable_key: str | None
    scene: str | None
    x: float | None
    y: float | None
    z: float | None
    is_enabled: int | None
    is_directly_placed: int
    is_trigger_spawn: int
    rare_npc_chance: int | None
    level_mod: int | None
    spawn_delay_1: float | None
    spawn_delay_2: float | None
    spawn_delay_3: float | None
    spawn_delay_4: float | None
    staggerable: int | None
    stagger_mod: float | None
    night_spawn: int | None
    patrol_points: str | None
    loop_patrol: int | None
    random_wander_range: float | None
    spawn_upon_quest_complete_stable_key: str | None
    protector_stable_key: str | None
    spawn_chance: float | None
    is_common: int | None
    is_rare: int | None
    is_wiki_generated: int | None
    is_map_visible: int | None
    source_script: str | None = None
    event_x: float | None = None
    event_y: float | None = None
    event_z: float | None = None
    trigger_item_stable_key: str | None = None
    trigger_mode: str | None = None
    event_display_name: str | None = None
    trigger_bounds_center_x: float | None = None
    trigger_bounds_center_y: float | None = None
    trigger_bounds_center_z: float | None = None
    trigger_bounds_extents_x: float | None = None
    trigger_bounds_extents_y: float | None = None
    trigger_bounds_extents_z: float | None = None
    # The furniture set whose placement in a room of the planning table turns
    # on this directly placed character.
    furniture_item_stable_key: str | None = None
    furniture_slot: str | None = None
    # The spawn ignores its saved respawn timer, so it starts over each time
    # you enter the zone, after zone_entry_delay_seconds.
    resets_on_zone_entry: int = 0
    zone_entry_delay_seconds: float | None = None


# code-fact: progression.stowaway.spawn_reset
# StowawayPortal.Start sets each listed spawn's delay to 300, which
# SpawnPoint.Update counts down at 60 a second.
_STOWAWAY_RESET_SECONDS = 300 / 60


def _zone_entry_delay(row: dict[str, object]) -> float | None:
    """Seconds after zone entry before a spawn that ignores its saved timer appears."""
    if not row.get("IgnoresPastData"):
        return None
    # Without a controller the delay keeps its initial value of one frame.
    return _STOWAWAY_RESET_SECONDS if row.get("HasZoneEntryReset") else 0.0


@dataclass
class _CharData:
    """Aggregated data for one character during processing."""

    char: _CharRow
    spawns: list[_SpawnRow] = field(default_factory=list)
    # Relationship sets (used for dedup key)
    attack_spell_keys: frozenset[str] = frozenset()
    buff_spell_keys: frozenset[str] = frozenset()
    heal_spell_keys: frozenset[str] = frozenset()
    group_heal_spell_keys: frozenset[str] = frozenset()
    cc_spell_keys: frozenset[str] = frozenset()
    taunt_spell_keys: frozenset[str] = frozenset()
    attack_skill_keys: frozenset[str] = frozenset()
    loot: frozenset[tuple[str, float]] = frozenset()  # (item_key, probability)
    vendor_item_keys: frozenset[str] = frozenset()
    quest_manager_quest_keys: frozenset[str] = frozenset()
    dialog_quest_keys: frozenset[tuple[str | None, str | None]] = frozenset()
    # Stats after spawning, by clean column (_effective_stats)
    effective: dict[str, object] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Dedup key
# ---------------------------------------------------------------------------

_STAT_FIELDS = [
    # Only fields that appear in wiki output. Non-displayed fields
    # (attack damage, XP ranges, run speed, etc.) are excluded so
    # prefabs that differ only in hidden stats get merged.
    "Level",
    "BossXpMultiplier",
    "BaseMana",
    "BaseStr",
    "BaseEnd",
    "BaseDex",
    "BaseAgi",
    "BaseInt",
    "BaseWis",
    "BaseCha",
]
_EFFECTIVE_STAT_FIELDS = [
    "effective_hp",
    "effective_ac",
    "effective_min_mr",
    "effective_max_mr",
    "effective_min_er",
    "effective_max_er",
    "effective_min_pr",
    "effective_max_pr",
    "effective_min_vr",
    "effective_max_vr",
]

_FLAG_FIELDS = [
    # IsFriendly separates NPCs from enemies. Vendor status is not part of the
    # key: consumers read it over the whole group, like the vendor items.
    "IsFriendly",
]


def _dedup_key(d: _CharData) -> tuple[object, ...]:
    raw = d.char.raw
    stats = tuple(raw.get(f) for f in _STAT_FIELDS) + tuple(d.effective.get(f) for f in _EFFECTIVE_STAT_FIELDS)
    flags = tuple(raw.get(f) for f in _FLAG_FIELDS)
    return (
        d.char.display_name,
        stats,
        flags,
        d.attack_skill_keys,
        d.loot,
    )


# code-fact: character.boss_consider_threshold
_BOSS_XP_THRESHOLD = 1.0
# Character.Faction.TreasureChest: the faction of every chest that the game
# spawns as a character, from Lost Treasure to the arena award chests.
_CHEST_FACTION = "TreasureChest"
# code-fact: arena.boss_music_round_2
# code-fact: arena.boss_music_round_5
# code-fact: arena.boss_music_round_7
# code-fact: arena.boss_music_vitheo
# VithArena starts the mid-boss music for rounds 2, 5, and 7, and VitheoFight
# starts the boss music for Vitheo in round 8. The other rounds have none.
_ARENA_BOSS_ROUNDS = frozenset({2, 5, 7, 8})
# Event scripts whose every spawned character is a boss. The Chessboard event
# in the Braxonian Desert spawns one boss piece per class and a few named
# pieces. dynamic-spawn-catalog.toml must classify each piece field, so a piece
# that a game update adds gets a Chessboard spawn row and this tier.
_BOSS_EVENT_SCRIPTS = frozenset({"Chessboard"})

# The four resists by clean column suffix, with the raw column of their base value.
_RESIST_COLUMNS = (("mr", "BaseMR"), ("er", "BaseER"), ("pr", "BasePR"), ("vr", "BaseVR"))
_EFFECTIVE_COLUMNS = (
    "effective_hp",
    "effective_ac",
    "effective_base_atk_dmg",
    "effective_attack_ability",
    *(f"effective_{bound}_{name}" for name, _ in _RESIST_COLUMNS for bound in ("min", "max")),
)

# code-fact: test_dummy.name
_TRAINING_DUMMY_NAME = "Training Dummy"


def _training_dummy_display_name(hand_set_ac: int) -> str:
    """The wiki and the map name each kind of training dummy by its hand-set AC."""
    return f"{_TRAINING_DUMMY_NAME} ({hand_set_ac} AC)" if hand_set_ac else _TRAINING_DUMMY_NAME


def _resist_columns(resists: dict[str, tuple[int, int]]) -> dict[str, object]:
    """The effective resist columns from each resist's lowest and highest value."""
    columns: dict[str, object] = {}
    for name, (low, high) in resists.items():
        columns[f"effective_min_{name}"] = low
        columns[f"effective_max_{name}"] = high
    return columns


def _start_order(r: dict[str, object]) -> tuple[str, ...]:
    """The order in which Unity starts this character's components."""
    return start_order(
        cast("str | None", r.get("StartComponentsListed")),
        cast("str | None", r.get("StartComponentsByFileId")),
        cast("bool | None", r.get("IsActiveAtLoad")),
    )


def _spawned_stats(
    r: dict[str, object],
    order: tuple[str, ...],
    levels: StartLevels,
    constants: SpawnConstants,
    mitigations: Mapping[str, float],
) -> dict[str, object]:
    """The effective stats of an NPC that starts in this order and whose Start methods see these levels."""
    base_resists = {name: int(cast("int", r.get(column) or 0)) for name, column in _RESIST_COLUMNS}
    if r.get("HandSetResistances"):
        resists = {name: (value, value) for name, value in base_resists.items()}
    else:
        resists = dict.fromkeys(base_resists, resist_range(levels.stats))
    return {
        "effective_hp": balanced_hp(int(cast("int", r.get("BaseHP") or 0)), levels.npc, constants),
        # Stats.Start and TestDummy.Start recalculate the unbuffed baseline.
        # A later NPC level roll does not itself perform that calculation.
        # code-fact: test_dummy.start_recalc
        # code-fact: npc.start_recalc
        "effective_ac": armor_class(
            levels.calculated,
            int(cast("int", r.get("HardSetAC") or 0)),
            class_mitigation(mitigations, cast("str | None", r.get("ClassResourceName"))),
        ),
        "effective_base_atk_dmg": spawn_attack(
            int(cast("int", r.get("BaseAtkDmg") or 0)),
            levels.stats,
            levels.stats,
            stats_starts_first=starts_before(order, "Stats", "NPC"),
            floors_at_level=not r.get("HandSetResistances"),
            damage_balance_factor=constants.damage_balance_factor,
        ),
        "effective_attack_ability": attack_ability(
            levels.calculated, float(cast("float", r.get("ArmorPenMult") or 0.0))
        ),
        **_resist_columns(resists),
    }


def _fixed(values: list[object]) -> object:
    """The value when every player level gives the same one, else None."""
    return values[0] if all(value == values[0] for value in values) else None


def _effective_stats(
    r: dict[str, object],
    constants: SpawnConstants,
    mitigations: Mapping[str, float],
    *,
    is_treasure_guardian: bool,
) -> dict[str, object]:
    """Stats after NPC.Start, Stats.Start, and CalcStats, at the level that each of them sees.

    A stat that depends on the player's level has no fixed value and is None:
    every stat of a treasure guardian, and each stat of a training dummy that
    a Start computes after ``TestDummy.Start`` gave it the player's level.
    ``ac_per_player_level`` is set when the AC is exactly that many times the
    player's level.
    """
    if not r.get("HasStats"):
        no_stats: dict[str, object] = dict.fromkeys(_EFFECTIVE_COLUMNS)
        return no_stats | {"level_scales_with_player": 0, "ac_per_player_level": None}
    if not r.get("IsNPC"):
        return {
            # Non-NPC CalcStats also reads inventory and attribute scaling.
            "effective_hp": None,
            "effective_ac": None,
            "effective_base_atk_dmg": r.get("BaseAtkDmg"),
            "effective_attack_ability": None,
            **{
                f"effective_{bound}_{name}": r.get(column)
                for name, column in _RESIST_COLUMNS
                for bound in ("min", "max")
            },
            "level_scales_with_player": 0,
            "ac_per_player_level": None,
        }
    if is_treasure_guardian:
        # SetGuardianStats sets the level and the stats from the player's
        # level before any Start runs (treasure_guardian_scaling).
        # code-fact: treasure.guardian_stats
        unfixed: dict[str, object] = dict.fromkeys(_EFFECTIVE_COLUMNS)
        return unfixed | {"level_scales_with_player": 1, "ac_per_player_level": None}
    order = _start_order(r)
    level = int(cast("int", r["Level"]))
    if r.get("TestDummyHandSetAC") and not starts_before(order, "TestDummy", "Stats"):
        # TestDummy.Start gives the hand-set AC and Stats.Start recalculates
        # it away when it runs later, as for every dummy so far. A dummy that
        # keeps its hand-set AC from spawn needs its own infobox text.
        # code-fact: npc.test_dummy_ac
        raise ValueError(
            f"{r['StableKey']}: training dummy starts TestDummy after Stats, so it spawns with its hand-set AC"
        )
    if "TestDummy" not in order or training_dummy_level(level) is not None:
        stats = _spawned_stats(r, order, start_levels(order, level, None), constants, mitigations)
        return stats | {"level_scales_with_player": 0, "ac_per_player_level": None}
    by_player_level = [
        _spawned_stats(r, order, start_levels(order, level, player_level), constants, mitigations)
        for player_level in range(1, PLAYER_LEVEL_CAP + 1)
    ]
    stats = {column: _fixed([row[column] for row in by_player_level]) for column in _EFFECTIVE_COLUMNS}
    acs = [cast("int", row["effective_ac"]) for row in by_player_level]
    linear = all(ac == acs[0] * player_level for player_level, ac in enumerate(acs, start=1))
    return stats | {"level_scales_with_player": 1, "ac_per_player_level": acs[0] if linear else None}


@dataclass(frozen=True)
class _RaidBosses:
    """The raid scenes and the characters that the game names as their bosses.

    BossXp, health and fight scripts can't replace these names: bosses and their
    adds share scripts, and some adds have more health than a boss.
    """

    scenes: frozenset[str]
    characters: frozenset[str]


def _load_raid_bosses(
    raw: sqlite3.Connection, events: list[RaidEventSpawns], spawns: list[dict[str, object]]
) -> _RaidBosses:
    """Read raid designations from music lists, arena rounds and event controllers."""
    planar = _load_rows(raw, "SELECT Scene, CharacterStableKey FROM PlanarBosses")
    arena = _load_rows(
        raw,
        "SELECT r.Scene, r.RoundIndex, e.EnemyCharacterStableKey FROM ArenaRounds r "
        "JOIN ArenaRoundEnemies e ON e.ArenaRoundStableKey = r.StableKey",
    )
    if not planar:
        raise ValueError("The raw export has no PlanarBosses rows; run extract export")
    event_boss_points = {event.boss for event in events}
    event_bosses = [str(row["CharacterStableKey"]) for row in spawns if row["SpawnPointStableKey"] in event_boss_points]
    return _RaidBosses(
        scenes=frozenset([str(row["Scene"]) for row in [*planar, *arena]] + [event.scene for event in events]),
        characters=frozenset(
            [str(row["CharacterStableKey"]) for row in planar]
            + [str(row["EnemyCharacterStableKey"]) for row in arena if row["RoundIndex"] in _ARENA_BOSS_ROUNDS]
            + event_bosses
        ),
    )


def _spawn_scenes(raw: sqlite3.Connection, char_data: list[_CharData]) -> dict[str, frozenset[str]]:
    """Return the scenes each character spawns in, including chained spawns.

    A chained child (for example a constellation that a fight summons) has no
    spawn rows until the clean build expands the chain, so it takes the scenes
    of its parents, transitively.
    """
    scenes: dict[str, set[str]] = {
        d.char.stable_key: {spawn.scene for spawn in d.spawns if spawn.scene} for d in char_data
    }
    if not _table_exists(raw, "CharacterChainedSpawns"):
        return {key: frozenset(value) for key, value in scenes.items()}
    parents_of: dict[str, set[str]] = defaultdict(set)
    for row in _load_rows(raw, "SELECT ParentStableKey, ChildStableKey FROM CharacterChainedSpawns"):
        parents_of[str(row["ChildStableKey"])].add(str(row["ParentStableKey"]))
    changed = True
    while changed:
        changed = False
        for child, parents in parents_of.items():
            inherited = set().union(*(scenes.get(parent, set()) for parent in parents))
            target = scenes.setdefault(child, set())
            if not inherited <= target:
                target |= inherited
                changed = True
    return {key: frozenset(value) for key, value in scenes.items()}


def _derive_encounter_tier(members: list[_CharData], raid: _RaidBosses, scenes: frozenset[str]) -> str:
    """Classify a deduplication group as npc, chest, boss, elite, or enemy.

    Characters of the TreasureChest faction are chests. Characters that a boss
    event script spawns (``_BOSS_EVENT_SCRIPTS``) are bosses. In a raid scene, the
    game names its bosses (``_RaidBosses``), and every other character is an
    enemy. Elsewhere, characters whose prefab BossXp is above the game's
    threshold are bosses at a single placement or when only events spawn them,
    and elites when the game can place them at several spawn points. A
    character with exactly one ordinary placement is a boss even without
    BossXp. The game raises the BossXp of every NPC of level 40 or more, so
    the rule reads the prefab value. A tier override in mapping.json replaces
    the derived tier and must agree across the group.

    Raises:
        ValueError: If members of the group carry different tier overrides, or
            if the group mixes chests and other characters.
    """
    overrides = {member.char.encounter_tier_override for member in members} - {None}
    if len(overrides) > 1 or (overrides and any(m.char.encounter_tier_override is None for m in members)):
        keys = ", ".join(sorted(member.char.stable_key for member in members))
        raise ValueError(f"mapping.json encounter_tier overrides disagree within one character group: {keys}")
    if overrides:
        return str(overrides.pop())
    chests = {member.char.raw.get("MyFaction") == _CHEST_FACTION for member in members}
    if chests == {True}:
        return "chest"
    if True in chests:
        keys = ", ".join(sorted(member.char.stable_key for member in members))
        raise ValueError(f"Character group mixes {_CHEST_FACTION} characters with other characters: {keys}")
    if any(bool(member.char.raw.get("IsFriendly")) for member in members):
        return "npc"
    event_boss = any(spawn.source_script in _BOSS_EVENT_SCRIPTS for member in members for spawn in member.spawns)
    # The scenes include those of chained-spawn parents (_spawn_scenes).
    if event_boss or (scenes and scenes <= raid.scenes):
        raid_boss = any(member.char.stable_key in raid.characters for member in members)
        return "boss" if event_boss or raid_boss else "enemy"
    placements = {
        spawn.spawn_point_stable_key
        for member in members
        for spawn in member.spawns
        if spawn.spawn_point_stable_key is not None and spawn.source_script is None
    }
    boss_xp = max(float(cast("float | None", member.char.raw.get("BossXpMultiplier")) or 0.0) for member in members)
    if boss_xp > _BOSS_XP_THRESHOLD:
        return "boss" if len(placements) <= 1 else "elite"
    return "boss" if len(placements) == 1 else "enemy"


def _load_rows(conn: sqlite3.Connection, sql: str, params: tuple[object, ...] = ()) -> list[dict[str, object]]:
    cur = conn.execute(sql, params)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row, strict=False)) for row in cur.fetchall()]


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def _load_junction_set(
    conn: sqlite3.Connection,
    table: str,
    char_col: str,
    value_col: str,
) -> dict[str, frozenset[str]]:
    """Load a simple junction table into a {char_key → frozenset(value)} dict."""
    rows = _load_rows(conn, f"SELECT {char_col}, {value_col} FROM {table}")
    result: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        ck = str(r[char_col])
        val = r[value_col]
        if val is not None:
            result[ck].add(str(val))
    return {k: frozenset(v) for k, v in result.items()}


def _load_zone_by_scene(conn: sqlite3.Connection) -> dict[str, str]:
    """Map SceneName → StableKey for the Zones table."""
    rows = _load_rows(conn, "SELECT StableKey, SceneName FROM Zones")
    return {str(r["SceneName"]): str(r["StableKey"]) for r in rows if r["SceneName"]}


def _same_spot(a: _SpawnRow, b: _SpawnRow) -> bool:
    """Whether two rows stand at one spot, at the centimetre precision of spawn point keys."""
    if a.scene != b.scene:
        return False
    pairs = zip((a.x, a.y, a.z), (b.x, b.y, b.z), strict=True)
    return all(p is not None and q is not None and round(p, 2) == round(q, 2) for p, q in pairs)


def process_arena_rounds(
    raw: sqlite3.Connection,
    writer: Writer,
    *,
    valid_character_keys: set[str],
    valid_item_keys: set[str],
) -> None:
    """Copy scripted arena rounds whose item/character references survived cleaning."""
    if not _table_exists(raw, "ArenaRounds"):
        writer.insert_arena_rounds([])
        writer.insert_arena_round_enemies([])
        return

    round_rows = _load_rows(raw, "SELECT * FROM ArenaRounds")
    kept_round_keys: set[str] = set()
    arena_rounds: list[dict[str, object]] = []
    for row in round_rows:
        stable_key = str(row["StableKey"])
        coin_item_stable_key = str(row["CoinItemStableKey"])
        award_chest_character_stable_key = str(row["AwardChestCharacterStableKey"])
        if coin_item_stable_key not in valid_item_keys:
            continue
        if award_chest_character_stable_key not in valid_character_keys:
            continue

        kept_round_keys.add(stable_key)
        arena_rounds.append(
            {
                "stable_key": stable_key,
                "scene": row["Scene"],
                "arena_object_name": row["ArenaObjectName"],
                "round_index": row["RoundIndex"],
                "coin_item_stable_key": coin_item_stable_key,
                "award_chest_character_stable_key": award_chest_character_stable_key,
                "trigger_mode": row.get("TriggerMode"),
                "event_display_name": row.get("EventDisplayName"),
                "event_x": _optional_float(row.get("EventX"), field="EventX", row_key=stable_key),
                "event_y": _optional_float(row.get("EventY"), field="EventY", row_key=stable_key),
                "event_z": _optional_float(row.get("EventZ"), field="EventZ", row_key=stable_key),
                "trigger_bounds_center_x": _optional_float(
                    row.get("TriggerBoundsCenterX"), field="TriggerBoundsCenterX", row_key=stable_key
                ),
                "trigger_bounds_center_y": _optional_float(
                    row.get("TriggerBoundsCenterY"), field="TriggerBoundsCenterY", row_key=stable_key
                ),
                "trigger_bounds_center_z": _optional_float(
                    row.get("TriggerBoundsCenterZ"), field="TriggerBoundsCenterZ", row_key=stable_key
                ),
                "trigger_bounds_extents_x": _optional_float(
                    row.get("TriggerBoundsExtentsX"), field="TriggerBoundsExtentsX", row_key=stable_key
                ),
                "trigger_bounds_extents_y": _optional_float(
                    row.get("TriggerBoundsExtentsY"), field="TriggerBoundsExtentsY", row_key=stable_key
                ),
                "trigger_bounds_extents_z": _optional_float(
                    row.get("TriggerBoundsExtentsZ"), field="TriggerBoundsExtentsZ", row_key=stable_key
                ),
            }
        )

    writer.insert_arena_rounds(arena_rounds)

    enemy_rows = _load_rows(raw, "SELECT * FROM ArenaRoundEnemies") if _table_exists(raw, "ArenaRoundEnemies") else []
    writer.insert_arena_round_enemies(
        [
            {
                "arena_round_stable_key": str(row["ArenaRoundStableKey"]),
                "sequence_index": row["SequenceIndex"],
                "enemy_character_stable_key": str(row["EnemyCharacterStableKey"]),
            }
            for row in enemy_rows
            if str(row["ArenaRoundStableKey"]) in kept_round_keys
            and str(row["EnemyCharacterStableKey"]) in valid_character_keys
        ]
    )


# ---------------------------------------------------------------------------
# Main processor
# ---------------------------------------------------------------------------


def process_characters(
    raw: sqlite3.Connection,
    writer: Writer,
    mapping: dict[str, MappingOverride],
    item_keys: set[str],
    spawn_mapping: dict[str, SpawnMappingOverride] | None = None,
) -> None:
    """Full character processing pipeline. Writes to writer."""

    # ------------------------------------------------------------------
    # Step 1: Load characters, apply mapping, attach flags
    # ------------------------------------------------------------------
    char_rows = _load_rows(
        raw,
        """
        SELECT c.*, lt.NumberOfGuaranteedDrops
        FROM Characters c
        LEFT JOIN LootTableSources lt ON lt.CharacterStableKey = c.StableKey
        WHERE COALESCE(c.ObjectName, '') != ''
          AND COALESCE(c.IsSimPlayer, 0) = 0
          AND c.ObjectName != 'Player'
    """,
    )
    logger.info(f"Characters: {len(char_rows)} after initial filter (SimPlayer/Player/blank)")

    chars: list[_CharRow] = []
    for row in char_rows:
        sk = str(row["StableKey"])
        npc_name = str(row["NPCName"]) if row["NPCName"] is not None else ""
        override = mapping.get(sk)
        if override is not None:
            display_name = override["display_name"].strip()
            wiki_page_name = override["wiki_page_name"].strip() if override["wiki_page_name"] is not None else None
            override_image = override["image_name"]
            if override_image is None:
                raise ValueError(f"{sk}: character rule has no image_name")
            image_name = override_image.strip()
            is_wiki_generated = int(override["is_wiki_generated"])
            is_map_visible = int(override["is_map_visible"])
            encounter_tier_override = override["encounter_tier"]
        else:
            hand_set_ac = row.get("TestDummyHandSetAC")
            if hand_set_ac is not None:
                display_name = _training_dummy_display_name(int(cast("int", hand_set_ac)))
                wiki_page_name = image_name = _TRAINING_DUMMY_NAME
            else:
                display_name = wiki_page_name = image_name = npc_name.strip()
            is_wiki_generated = 1
            is_map_visible = 1
            encounter_tier_override = None
        chars.append(
            _CharRow(
                raw=row,
                stable_key=sk,
                display_name=display_name,
                wiki_page_name=wiki_page_name,
                image_name=image_name,
                is_wiki_generated=is_wiki_generated,
                is_map_visible=is_map_visible,
                encounter_tier_override=encounter_tier_override,
            )
        )

    # Kinds on one wiki page that show another model than the page's get their
    # own image title.
    model_images = model_image_names(
        PageCharacter(
            stable_key=c.stable_key,
            wiki_page_name=c.wiki_page_name,
            display_name=c.display_name,
            model_key=str(c.raw["ModelKey"]),
        )
        for c in chars
        if c.wiki_page_name is not None and c.is_wiki_generated
    )
    for c in chars:
        if c.stable_key in model_images:
            c.image_name = model_images[c.stable_key]

    logger.info(f"Characters: {len(chars)} after mapping, {len(model_images)} with an image of their own model")
    all_keys: set[str] = {c.stable_key for c in chars}

    # code-fact: loot.host_eligibility
    # InitLootTable returns before every drop roll for either host flag.
    loot_eligible_keys = {
        c.stable_key for c in chars if not c.raw.get("DestroyOnDeath") and not c.raw.get("DoNotLeaveCorpse")
    }
    # Script-destroyed phases also never reach their serialized loot tables.
    loot_eligible_keys -= {key for key, rule in mapping.items() if rule["loot_unreachable"]}

    # ------------------------------------------------------------------
    # Step 2: Load spawn data
    # ------------------------------------------------------------------
    zone_by_scene = _load_zone_by_scene(raw)

    # Directly placed characters stand at their own scene/X/Y/Z. ExportBatch also
    # gives each of them a virtual spawn point there, which then is the placement.
    direct_spawn_by_char: dict[str, _SpawnRow] = {}
    furniture_by_char = furniture_items_by_character(raw) if _table_exists(raw, "PlanningTableCharacters") else {}
    for row in char_rows:
        sk = str(row["StableKey"])
        if sk not in all_keys:
            continue
        scene = row.get("Scene")
        if scene is not None:
            direct_spawn_by_char[sk] = _SpawnRow(
                spawn_point_stable_key=None,
                zone_stable_key=zone_by_scene.get(str(scene)),
                scene=str(scene) if scene else None,
                x=cast("float | None", row.get("X")),
                y=cast("float | None", row.get("Y")),
                z=cast("float | None", row.get("Z")),
                is_enabled=cast("int | None", row.get("IsEnabled")),
                is_directly_placed=1,
                is_trigger_spawn=0,
                rare_npc_chance=None,
                level_mod=None,
                spawn_delay_1=None,
                spawn_delay_2=None,
                spawn_delay_3=None,
                spawn_delay_4=None,
                staggerable=None,
                stagger_mod=None,
                night_spawn=None,
                patrol_points=None,
                loop_patrol=None,
                random_wander_range=None,
                spawn_upon_quest_complete_stable_key=None,
                protector_stable_key=None,
                spawn_chance=100.0,
                is_common=None,
                is_rare=None,
                is_wiki_generated=None,
                is_map_visible=None,
                furniture_item_stable_key=furniture_by_char.get(sk, (None, None))[0],
                furniture_slot=furniture_by_char.get(sk, (None, None))[1],
            )

    # Load spawn-point based spawns
    sp_rows = _load_rows(
        raw,
        """
        SELECT
            sp.StableKey        AS SpawnPointStableKey,
            sp.Scene            AS SpScene,
            sp.X, sp.Y, sp.Z,
            sp.IsEnabled,
            sp.IsDirectlyPlaced,
            sp.RareNPCChance,
            sp.LevelMod,
            sp.SpawnDelay1, sp.SpawnDelay2, sp.SpawnDelay3, sp.SpawnDelay4,
            sp.IgnoresPastData,
            EXISTS (
                SELECT 1 FROM SpawnPointZoneEntryResets reset
                WHERE reset.SpawnPointStableKey = sp.StableKey
            ) AS HasZoneEntryReset,
            sp.Staggerable, sp.StaggerMod,
            sp.NightSpawn,
            sp.PatrolPoints, sp.LoopPatrol, sp.RandomWanderRange,
            sp.SpawnUponQuestCompleteStableKey,
            sp.ProtectorStableKey,
            spc.CharacterStableKey,
            spc.SpawnChance,
            spc.IsCommon,
            spc.IsRare
        FROM SpawnPoints sp
        JOIN SpawnPointCharacters spc ON sp.StableKey = spc.SpawnPointStableKey
        WHERE spc.CharacterStableKey IN ({})
    """.format(",".join("?" * len(all_keys))),
        tuple(all_keys),
    )

    # Group spawn rows by character
    spawn_rows_by_char: dict[str, list[_SpawnRow]] = defaultdict(list)
    _spawn_mapping = spawn_mapping or {}
    for r in sp_rows:
        sk = str(r["CharacterStableKey"])
        scene = r.get("SpScene")
        spk = str(r["SpawnPointStableKey"])
        spawn_override = _spawn_mapping.get(spk)
        spawn_rows_by_char[sk].append(
            _SpawnRow(
                spawn_point_stable_key=spk,
                zone_stable_key=zone_by_scene.get(str(scene)) if scene else None,
                scene=str(scene) if scene else None,
                x=cast("float | None", r.get("X")),
                y=cast("float | None", r.get("Y")),
                z=cast("float | None", r.get("Z")),
                is_enabled=cast("int | None", r.get("IsEnabled")),
                is_directly_placed=int(cast("int", r.get("IsDirectlyPlaced") or 0)),
                is_trigger_spawn=0,
                rare_npc_chance=cast("int | None", r.get("RareNPCChance")),
                level_mod=cast("int | None", r.get("LevelMod")),
                spawn_delay_1=cast("float | None", r.get("SpawnDelay1")),
                spawn_delay_2=cast("float | None", r.get("SpawnDelay2")),
                spawn_delay_3=cast("float | None", r.get("SpawnDelay3")),
                spawn_delay_4=cast("float | None", r.get("SpawnDelay4")),
                resets_on_zone_entry=int(bool(r.get("IgnoresPastData"))),
                zone_entry_delay_seconds=_zone_entry_delay(r),
                staggerable=cast("int | None", r.get("Staggerable")),
                stagger_mod=cast("float | None", r.get("StaggerMod")),
                night_spawn=cast("int | None", r.get("NightSpawn")),
                patrol_points=cast("str | None", r.get("PatrolPoints")),
                loop_patrol=cast("int | None", r.get("LoopPatrol")),
                random_wander_range=cast("float | None", r.get("RandomWanderRange")),
                spawn_upon_quest_complete_stable_key=cast("str | None", r.get("SpawnUponQuestCompleteStableKey")),
                protector_stable_key=cast("str | None", r.get("ProtectorStableKey")),
                spawn_chance=float(cast("float", r.get("SpawnChance") or 0.0)),
                is_common=cast("int | None", r.get("IsCommon")),
                is_rare=cast("int | None", r.get("IsRare")),
                is_wiki_generated=spawn_override["is_wiki_generated"] if spawn_override else None,
                is_map_visible=spawn_override["is_map_visible"] if spawn_override else None,
                furniture_item_stable_key=furniture_by_char.get(sk, (None, None))[0]
                if r.get("IsDirectlyPlaced")
                else None,
                furniture_slot=furniture_by_char.get(sk, (None, None))[1] if r.get("IsDirectlyPlaced") else None,
            )
        )

    # Load trigger-based encounter spawns
    trigger_rows = _load_rows(
        raw,
        """
        SELECT
            spt.StableKey           AS SpawnPointStableKey,
            spt.Scene               AS SpScene,
            spt.X, spt.Y, spt.Z,
            spt.IsEnabledByDefault  AS IsEnabled,
            sptc.CharacterStableKey,
            sptc.SpawnChance
        FROM SpawnPointTriggers spt
        JOIN SpawnPointTriggerCharacters sptc ON spt.StableKey = sptc.SpawnPointTriggerStableKey
        WHERE sptc.CharacterStableKey IN ({})
    """.format(",".join("?" * len(all_keys))),
        tuple(all_keys),
    )

    for r in trigger_rows:
        sk = str(r["CharacterStableKey"])
        scene = r.get("SpScene")
        spk = str(r["SpawnPointStableKey"])
        spawn_override = _spawn_mapping.get(spk)
        spawn_rows_by_char[sk].append(
            _SpawnRow(
                spawn_point_stable_key=spk,
                zone_stable_key=zone_by_scene.get(str(scene)) if scene else None,
                scene=str(scene) if scene else None,
                x=cast("float | None", r.get("X")),
                y=cast("float | None", r.get("Y")),
                z=cast("float | None", r.get("Z")),
                is_enabled=cast("int | None", r.get("IsEnabled")),
                is_directly_placed=0,
                is_trigger_spawn=1,
                rare_npc_chance=None,
                level_mod=None,
                spawn_delay_1=None,
                spawn_delay_2=None,
                spawn_delay_3=None,
                spawn_delay_4=None,
                staggerable=None,
                stagger_mod=None,
                night_spawn=None,
                patrol_points=None,
                loop_patrol=None,
                random_wander_range=None,
                spawn_upon_quest_complete_stable_key=None,
                protector_stable_key=None,
                spawn_chance=float(cast("float", r.get("SpawnChance") or 0.0)),
                is_common=None,
                is_rare=None,
                is_wiki_generated=spawn_override["is_wiki_generated"] if spawn_override else None,
                is_map_visible=spawn_override["is_map_visible"] if spawn_override else None,
            )
        )

    # Load event-script dynamic spawns (Category A — emitted by
    # DynamicSpawnSourceListener for non-Character host MonoBehaviours).
    # These have no SpawnPoint component; positions come from the host
    # transform or a named position field on the event script.
    if _table_exists(raw, "DynamicCharacterSpawns"):
        dyn_rows = _load_rows(
            raw,
            """
            SELECT Key, CharacterStableKey, Scene, X, Y, Z, SourceScript,
                   EventX, EventY, EventZ, TriggerItemStableKey, TriggerMode,
                   EventDisplayName, TriggerBoundsCenterX, TriggerBoundsCenterY,
                   TriggerBoundsCenterZ, TriggerBoundsExtentsX, TriggerBoundsExtentsY,
                   TriggerBoundsExtentsZ
            FROM DynamicCharacterSpawns
            WHERE CharacterStableKey IN ({})
            """.format(",".join("?" * len(all_keys))),
            tuple(all_keys),
        )
        for r in dyn_rows:
            sk = str(r["CharacterStableKey"])
            scene = r.get("Scene")
            source_script = cast("str | None", r.get("SourceScript"))
            event_x = _optional_float(r.get("EventX"), field="EventX", row_key=r["Key"])
            event_y = _optional_float(r.get("EventY"), field="EventY", row_key=r["Key"])
            event_z = _optional_float(r.get("EventZ"), field="EventZ", row_key=r["Key"])
            trigger_bounds_center_x = _optional_float(
                r.get("TriggerBoundsCenterX"), field="TriggerBoundsCenterX", row_key=r["Key"]
            )
            trigger_bounds_center_y = _optional_float(
                r.get("TriggerBoundsCenterY"), field="TriggerBoundsCenterY", row_key=r["Key"]
            )
            trigger_bounds_center_z = _optional_float(
                r.get("TriggerBoundsCenterZ"), field="TriggerBoundsCenterZ", row_key=r["Key"]
            )
            trigger_bounds_extents_x = _optional_float(
                r.get("TriggerBoundsExtentsX"), field="TriggerBoundsExtentsX", row_key=r["Key"]
            )
            trigger_bounds_extents_y = _optional_float(
                r.get("TriggerBoundsExtentsY"), field="TriggerBoundsExtentsY", row_key=r["Key"]
            )
            trigger_bounds_extents_z = _optional_float(
                r.get("TriggerBoundsExtentsZ"), field="TriggerBoundsExtentsZ", row_key=r["Key"]
            )
            x = cast("float | None", r.get("X"))
            y = cast("float | None", r.get("Y"))
            z = cast("float | None", r.get("Z"))
            spawn_rows_by_char[sk].append(
                _SpawnRow(
                    spawn_point_stable_key=cast("str", r["Key"]),
                    zone_stable_key=zone_by_scene.get(str(scene)) if scene else None,
                    scene=str(scene) if scene else None,
                    x=x,
                    y=y,
                    z=z,
                    is_enabled=1,
                    is_directly_placed=0,
                    is_trigger_spawn=0,
                    rare_npc_chance=None,
                    level_mod=None,
                    spawn_delay_1=None,
                    spawn_delay_2=None,
                    spawn_delay_3=None,
                    spawn_delay_4=None,
                    trigger_item_stable_key=cast("str | None", r.get("TriggerItemStableKey")),
                    trigger_mode=cast("str | None", r.get("TriggerMode")),
                    event_display_name=cast("str | None", r.get("EventDisplayName")),
                    trigger_bounds_center_x=trigger_bounds_center_x,
                    trigger_bounds_center_y=trigger_bounds_center_y,
                    trigger_bounds_center_z=trigger_bounds_center_z,
                    trigger_bounds_extents_x=trigger_bounds_extents_x,
                    trigger_bounds_extents_y=trigger_bounds_extents_y,
                    trigger_bounds_extents_z=trigger_bounds_extents_z,
                    staggerable=None,
                    stagger_mod=None,
                    night_spawn=None,
                    patrol_points=None,
                    loop_patrol=None,
                    random_wander_range=None,
                    spawn_upon_quest_complete_stable_key=None,
                    protector_stable_key=None,
                    spawn_chance=None,
                    is_common=None,
                    is_rare=None,
                    is_wiki_generated=None,
                    is_map_visible=None,
                    source_script=source_script,
                    event_x=event_x,
                    event_y=event_y,
                    event_z=event_z,
                )
            )

    # ------------------------------------------------------------------
    # Step 3: Load junction data for dedup key
    # ------------------------------------------------------------------
    attack_spells = _load_junction_set(raw, "CharacterAttackSpells", "CharacterStableKey", "SpellStableKey")
    buff_spells = _load_junction_set(raw, "CharacterBuffSpells", "CharacterStableKey", "SpellStableKey")
    heal_spells = _load_junction_set(raw, "CharacterHealSpells", "CharacterStableKey", "SpellStableKey")
    gh_spells = _load_junction_set(raw, "CharacterGroupHealSpells", "CharacterStableKey", "SpellStableKey")
    cc_spells = _load_junction_set(raw, "CharacterCCSpells", "CharacterStableKey", "SpellStableKey")
    taunt_spells = _load_junction_set(raw, "CharacterTauntSpells", "CharacterStableKey", "SpellStableKey")
    attack_skills = _load_junction_set(raw, "CharacterAttackSkills", "CharacterStableKey", "SkillStableKey")
    vendor_items = _load_junction_set(raw, "CharacterVendorItems", "CharacterStableKey", "ItemStableKey")
    qm_quests = _load_junction_set(raw, "CharacterQuestManagerQuests", "CharacterStableKey", "QuestStableKey")

    # Loot: (item_key, probability) pairs
    loot_rows = _load_rows(
        raw,
        """
        SELECT CharacterStableKey, ItemStableKey, DropProbability
        FROM LootDrops
        WHERE CharacterStableKey IN ({})
    """.format(",".join("?" * len(all_keys))),
        tuple(all_keys),
    )
    loot_by_char: dict[str, frozenset[tuple[str, float]]] = defaultdict(frozenset)
    tmp_loot: dict[str, set[tuple[str, float]]] = defaultdict(set)
    for r in loot_rows:
        ck = str(r["CharacterStableKey"])
        if ck not in loot_eligible_keys:
            continue
        prob = float(cast("float", r["DropProbability"])) if r["DropProbability"] is not None else 0.0
        tmp_loot[ck].add((str(r["ItemStableKey"]), prob))
    loot_by_char = {k: frozenset(v) for k, v in tmp_loot.items()}

    # Dialog quest keys: (assign_quest, complete_quest) pairs
    dialog_rows = _load_rows(
        raw,
        """
        SELECT CharacterStableKey, AssignQuestStableKey, CompleteQuestStableKey
        FROM CharacterDialogs
        WHERE CharacterStableKey IN ({})
    """.format(",".join("?" * len(all_keys))),
        tuple(all_keys),
    )
    tmp_dialog: dict[str, set[tuple[str | None, str | None]]] = defaultdict(set)
    for r in dialog_rows:
        ck = str(r["CharacterStableKey"])
        tmp_dialog[ck].add(
            (
                str(r["AssignQuestStableKey"]) if r["AssignQuestStableKey"] else None,
                str(r["CompleteQuestStableKey"]) if r["CompleteQuestStableKey"] else None,
            )
        )
    dialog_quest_by_char: dict[str, frozenset[tuple[str | None, str | None]]] = {
        k: frozenset(v) for k, v in tmp_dialog.items()
    }

    # ------------------------------------------------------------------
    # Step 4: Build _CharData objects
    # ------------------------------------------------------------------
    constants = load_spawn_constants(writer.conn)
    mitigations = load_class_mitigations(writer.conn)
    guardian_keys = (
        frozenset(
            str(row["ChildStableKey"])
            for row in _load_rows(
                raw,
                "SELECT ChildStableKey FROM CharacterChainedSpawns WHERE SourceScript = ?",
                (TREASURE_EVENT_SCRIPT,),
            )
        )
        if _table_exists(raw, "CharacterChainedSpawns")
        else frozenset()
    )
    char_data: list[_CharData] = []
    for c in chars:
        sk = c.stable_key
        spawns: list[_SpawnRow] = []
        rows = spawn_rows_by_char.get(sk, [])
        direct = direct_spawn_by_char.get(sk)
        # A spawn point at the character's own spot, virtual or real, already is this
        # placement, and a second row would skip that spawn point's gates. Spawn point
        # keys round positions to centimetres, so the comparison does too.
        if direct is not None and not any(_same_spot(direct, row) for row in rows):
            spawns.append(direct)
        spawns.extend(rows)
        char_data.append(
            _CharData(
                char=c,
                spawns=spawns,
                attack_spell_keys=attack_spells.get(sk, frozenset()),
                buff_spell_keys=buff_spells.get(sk, frozenset()),
                heal_spell_keys=heal_spells.get(sk, frozenset()),
                group_heal_spell_keys=gh_spells.get(sk, frozenset()),
                cc_spell_keys=cc_spells.get(sk, frozenset()),
                taunt_spell_keys=taunt_spells.get(sk, frozenset()),
                attack_skill_keys=attack_skills.get(sk, frozenset()),
                loot=loot_by_char.get(sk, frozenset()),
                vendor_item_keys=vendor_items.get(sk, frozenset()),
                quest_manager_quest_keys=qm_quests.get(sk, frozenset()),
                dialog_quest_keys=dialog_quest_by_char.get(sk, frozenset()),
                effective=_effective_stats(c.raw, constants, mitigations, is_treasure_guardian=sk in guardian_keys),
            )
        )

    # ------------------------------------------------------------------
    # Step 5: Deduplicate (group membership only)
    # ------------------------------------------------------------------
    groups: dict[tuple[object, ...], list[_CharData]] = defaultdict(list)
    for d in char_data:
        groups[_dedup_key(d)].append(d)

    logger.info(f"Characters: {len(groups)} dedup groups from {len(char_data)} characters")

    dedup_rows: list[dict[str, object]] = []
    raid_events = load_raid_event_spawns(raw)
    raid_bosses = _load_raid_bosses(raw, raid_events, sp_rows)
    scenes_by_char = _spawn_scenes(raw, char_data)
    tier_counts: dict[str, int] = defaultdict(int)
    for members in groups.values():
        # An update that adds a member with a smaller key changes the key of the
        # whole group. The live infobox then keeps the old key and has to be replaced.
        group_key = min(m.char.stable_key for m in members)
        for m in members:
            dedup_rows.append(
                {
                    "group_key": group_key,
                    "member_stable_key": m.char.stable_key,
                    "is_wiki_generated": m.char.is_wiki_generated,
                    "is_map_visible": m.char.is_map_visible,
                }
            )

        scenes = frozenset(scene for m in members for scene in scenes_by_char.get(m.char.stable_key, ()))
        tier = _derive_encounter_tier(members, raid_bosses, scenes)
        tier_counts[tier] += 1
        for m in members:
            m.char.raw["EncounterTier"] = tier

    logger.info(f"Characters: encounter tiers per group {dict(sorted(tier_counts.items()))}")

    # ------------------------------------------------------------------
    # Step 6: Write characters
    # ------------------------------------------------------------------

    def _char_row(d: _CharData) -> dict[str, object]:
        r = d.char.raw
        return {
            "stable_key": d.char.stable_key,
            "object_name": r.get("ObjectName"),
            "npc_name": r.get("NPCName"),
            "display_name": d.char.display_name,
            "wiki_page_name": d.char.wiki_page_name,
            "image_name": d.char.image_name,
            "is_wiki_generated": d.char.is_wiki_generated,
            "is_map_visible": d.char.is_map_visible,
            "scene": r.get("Scene"),
            "x": r.get("X"),
            "y": r.get("Y"),
            "z": r.get("Z"),
            "guid": r.get("Guid"),
            "resources_path": r.get("ResourcesPath"),
            "my_world_faction_stable_key": r.get("MyWorldFactionStableKey"),
            "my_faction": r.get("MyFaction"),
            "aggro_range": r.get("AggroRange"),
            "attack_range": r.get("AttackRange"),
            "aggressive_towards": r.get("AggressiveTowards"),
            "allies": r.get("Allies"),
            "is_prefab": r.get("IsPrefab"),
            "encounter_tier": r["EncounterTier"],
            "is_friendly": r.get("IsFriendly"),
            "is_npc": r.get("IsNPC"),
            "is_vendor": r.get("IsVendor"),
            "is_mining_node": r.get("IsMiningNode"),
            "has_stats": r.get("HasStats"),
            "has_dialog": r.get("HasDialog"),
            "greeting_classes": r.get("GreetingClasses"),
            "greeting_rejection": r.get("GreetingRejection"),
            "has_modify_faction": r.get("HasModifyFaction"),
            "is_enabled": r.get("IsEnabled"),
            "invulnerable": r.get("Invulnerable"),
            "can_never_see_invis": r.get("CanNeverSeeInvis"),
            "dps_dummy": r.get("DPSDummy"),
            "is_wyrm": r.get("IsWyrm"),
            "no_run": r.get("NoRun"),
            "never_aggro": r.get("NeverAggro"),
            "no_dmg_cap": r.get("NoDmgCap"),
            "can_phantom_strike": r.get("CanPhantomStrike"),
            "no_self_heal": r.get("NoSelfHeal"),
            "aggro_regardless_of_los": r.get("AggroRegardlessofLOS"),
            "ignore_los_for_aggro": r.get("IgnoreLOSForAggro"),
            "sim_players_ignore_until_ordered": r.get("SimPlayersIgnoreUntilOrdered"),
            "enrage": r.get("Enrage"),
            "shout_on_death": r.get("ShoutOnDeath"),
            "quest_complete_on_death": r.get("QuestCompleteOnDeath"),
            "shout_trigger_quest_stable_key": r.get("ShoutTriggerQuestStableKey"),
            "shout_trigger_keyword": r.get("ShoutTriggerKeyword"),
            "destroy_on_death": r.get("DestroyOnDeath"),
            "level": r.get("Level"),
            # code-fact: character.base_xp_per_level
            "base_xp_min": r.get("BaseXpMin"),
            "base_xp_max": r.get("BaseXpMax"),
            "boss_xp_multiplier": r.get("BossXpMultiplier"),
            **reward_columns(
                _start_order(r),
                cast("int | None", r.get("Level")) if r.get("HasStats") else None,
                cast("float | None", r.get("BossXpMultiplier")),
            ),
            "start_components_listed": r.get("StartComponentsListed"),
            "start_components_by_file_id": r.get("StartComponentsByFileId"),
            "is_active_at_load": r.get("IsActiveAtLoad"),
            "base_hp": r.get("BaseHP"),
            "base_ac": r.get("BaseAC"),
            "base_mana": r.get("BaseMana"),
            "base_str": r.get("BaseStr"),
            "base_end": r.get("BaseEnd"),
            "base_dex": r.get("BaseDex"),
            "base_agi": r.get("BaseAgi"),
            "base_int": r.get("BaseInt"),
            "base_wis": r.get("BaseWis"),
            "base_cha": r.get("BaseCha"),
            "base_res": r.get("BaseRes"),
            "base_mr": r.get("BaseMR"),
            "base_er": r.get("BaseER"),
            "base_pr": r.get("BasePR"),
            "base_vr": r.get("BaseVR"),
            "run_speed": r.get("RunSpeed"),
            "base_life_steal": r.get("BaseLifeSteal"),
            "base_mh_atk_delay": r.get("BaseMHAtkDelay"),
            "base_oh_atk_delay": r.get("BaseOHAtkDelay"),
            "base_armor_pen_percentage": r.get("BaseArmorPenPercentage"),
            "base_attack_roll_modifier": r.get("BaseAttackRollModifier"),
            "cannot_be_snared": r.get("CannotBeSnared"),
            "class_resource_name": r.get("ClassResourceName"),
            **d.effective,
            "pet_spell_stable_key": r.get("PetSpellStableKey"),
            "spawn_with_status_stable_key": r.get("SpawnWithStatusStableKey"),
            "group_hot_spell_stable_key": r.get("GroupHotSpellStableKey"),
            "emit_vitae_spell_stable_key": r.get("EmitVitaeSpellStableKey"),
            "hot_spell_stable_key": r.get("HotSpellStableKey"),
            "ae_taunt_spell_stable_key": r.get("AeTauntSpellStableKey"),
            "proc_on_hit_stable_key": r.get("ProcOnHitStableKey"),
            "proc_on_hit_chance": r.get("ProcOnHitChance"),
            "hand_set_resistances": r.get("HandSetResistances"),
            "stats_starts_before_npc": starts_before(_start_order(r), "Stats", "NPC"),
            "test_dummy_hand_set_ac": r.get("TestDummyHandSetAC"),
            "hard_set_ac": r.get("HardSetAC"),
            "base_atk_dmg": r.get("BaseAtkDmg"),
            "oh_atk_dmg": r.get("OHAtkDmg"),
            "min_atk_dmg": r.get("MinAtkDmg"),
            "damage_range_min": r.get("DamageRangeMin"),
            "damage_range_max": r.get("DamageRangeMax"),
            "damage_mult": r.get("DamageMult"),
            "armor_pen_mult": r.get("ArmorPenMult"),
            "power_attack_base_dmg": r.get("PowerAttackBaseDmg"),
            "power_attack_freq": r.get("PowerAttackFreq"),
            "heal_tolerance": r.get("HealTolerance"),
            "leash_range": r.get("LeashRange"),
            "aggro_regardless_of_level": r.get("AggroRegardlessOfLevel"),
            "mobile": r.get("Mobile"),
            "group_encounter": r.get("GroupEncounter"),
            "treasure_chest": r.get("TreasureChest"),
            "guaranteed_drop_rolls": r.get("NumberOfGuaranteedDrops"),
            "do_not_leave_corpse": r.get("DoNotLeaveCorpse"),
            "set_achievement_on_defeat": r.get("SetAchievementOnDefeat"),
            "set_achievement_on_spawn": r.get("SetAchievementOnSpawn"),
            "aggro_msg": r.get("AggroMsg"),
            "aggro_emote": r.get("AggroEmote"),
            "spawn_emote": r.get("SpawnEmote"),
            "guild_name": r.get("GuildName"),
            "modify_factions": r.get("ModifyFactions"),
            "vendor_desc": r.get("VendorDesc"),
            "items_for_sale": r.get("ItemsForSale"),
            "quest_manager_sim_usable": r.get("QuestManagerSimUsable"),
        }

    writer.insert_characters([_char_row(d) for d in char_data])
    writer.insert_character_deduplications(dedup_rows)

    # character_spawns
    required_alive: dict[str, str] = {}
    for event in raid_events:
        for spawn in event.dependents:
            if required_alive.setdefault(spawn, event.boss) != event.boss:
                raise ValueError(f"Conflicting raid event boss spawn points for {spawn}")
    spawn_out: list[dict[str, object]] = []
    for d in char_data:
        for s in d.spawns:
            spawn_out.append(
                {
                    "character_stable_key": d.char.stable_key,
                    "spawn_point_stable_key": s.spawn_point_stable_key,
                    "zone_stable_key": s.zone_stable_key,
                    "scene": s.scene,
                    "x": s.x,
                    "y": s.y,
                    "z": s.z,
                    "is_enabled": s.is_enabled,
                    "is_directly_placed": s.is_directly_placed,
                    "is_trigger_spawn": s.is_trigger_spawn,
                    "rare_npc_chance": s.rare_npc_chance,
                    "level_mod": s.level_mod,
                    "spawn_delay_1": s.spawn_delay_1,
                    "spawn_delay_2": s.spawn_delay_2,
                    "spawn_delay_3": s.spawn_delay_3,
                    "spawn_delay_4": s.spawn_delay_4,
                    "staggerable": s.staggerable,
                    "stagger_mod": s.stagger_mod,
                    "night_spawn": s.night_spawn,
                    "patrol_points": s.patrol_points,
                    "loop_patrol": s.loop_patrol,
                    "random_wander_range": s.random_wander_range,
                    "spawn_upon_quest_complete_stable_key": s.spawn_upon_quest_complete_stable_key,
                    "protector_stable_key": s.protector_stable_key,
                    "requires_alive_spawn_point_stable_key": required_alive.get(s.spawn_point_stable_key)
                    if s.spawn_point_stable_key is not None
                    else None,
                    "spawn_chance": s.spawn_chance,
                    "is_common": s.is_common,
                    "is_rare": s.is_rare,
                    "is_wiki_generated": s.is_wiki_generated
                    if s.is_wiki_generated is not None
                    else d.char.is_wiki_generated,
                    "is_map_visible": s.is_map_visible if s.is_map_visible is not None else d.char.is_map_visible,
                    "source_script": s.source_script,
                    "event_x": s.event_x,
                    "event_y": s.event_y,
                    "event_z": s.event_z,
                    "trigger_item_stable_key": s.trigger_item_stable_key,
                    "trigger_mode": s.trigger_mode,
                    "event_display_name": s.event_display_name,
                    "trigger_bounds_center_x": s.trigger_bounds_center_x,
                    "trigger_bounds_center_y": s.trigger_bounds_center_y,
                    "trigger_bounds_center_z": s.trigger_bounds_center_z,
                    "trigger_bounds_extents_x": s.trigger_bounds_extents_x,
                    "trigger_bounds_extents_y": s.trigger_bounds_extents_y,
                    "trigger_bounds_extents_z": s.trigger_bounds_extents_z,
                    "furniture_item_stable_key": s.furniture_item_stable_key,
                    "furniture_slot": s.furniture_slot,
                    "resets_on_zone_entry": s.resets_on_zone_entry,
                    "zone_entry_delay_seconds": s.zone_entry_delay_seconds,
                }
            )
    writer.insert_character_spawns(spawn_out)
    logger.info(f"Characters: wrote {len(spawn_out)} spawn rows")

    # character_chained_spawns (Category B — populated by DynamicSpawnSourceListener;
    # expanded into character_spawns in Task C2)
    if _table_exists(raw, "CharacterChainedSpawns"):
        chained_rows = _load_rows(
            raw, "SELECT ParentStableKey, ChildStableKey, SourceScript, SourceField FROM CharacterChainedSpawns"
        )
        writer.insert_character_chained_spawns(
            [
                {
                    "parent_stable_key": r["ParentStableKey"],
                    "child_stable_key": r["ChildStableKey"],
                    "source_script": r["SourceScript"],
                    "source_field": r["SourceField"],
                }
                for r in chained_rows
            ]
        )
        logger.info(f"Characters: wrote {len(chained_rows)} chained spawn rows")
    else:
        writer.insert_character_chained_spawns([])

    # Expand Category B chained spawns into character_spawns.
    # Each child inherits every spawn position of its parent; if the
    # parent is itself a chained child, the recursion resolves through
    # the ancestor that has a real spawn row. Cycles are guarded.
    expand_chained_spawns(writer.conn)

    # ------------------------------------------------------------------
    # Step 7: Write junction tables (filtered to all keys)
    # ------------------------------------------------------------------

    def _write_spell_junction(table: str, raw_table: str, insert_fn: Callable[[list[dict[str, object]]], int]) -> None:
        rows = _load_rows(raw, f"SELECT CharacterStableKey, SpellStableKey FROM {raw_table}")
        rows = [r for r in rows if r["CharacterStableKey"] in all_keys]
        insert_fn(
            [
                {
                    "character_stable_key": r["CharacterStableKey"],
                    "spell_stable_key": r["SpellStableKey"],
                }
                for r in rows
            ]
        )

    _write_spell_junction("character_attack_spells", "CharacterAttackSpells", writer.insert_character_attack_spells)
    _write_spell_junction("character_buff_spells", "CharacterBuffSpells", writer.insert_character_buff_spells)
    _write_spell_junction("character_heal_spells", "CharacterHealSpells", writer.insert_character_heal_spells)
    _write_spell_junction(
        "character_group_heal_spells", "CharacterGroupHealSpells", writer.insert_character_group_heal_spells
    )
    _write_spell_junction("character_cc_spells", "CharacterCCSpells", writer.insert_character_cc_spells)
    _write_spell_junction("character_taunt_spells", "CharacterTauntSpells", writer.insert_character_taunt_spells)

    # Attack skills
    skill_rows = _load_rows(raw, "SELECT CharacterStableKey, SkillStableKey FROM CharacterAttackSkills")
    skill_rows = [r for r in skill_rows if r["CharacterStableKey"] in all_keys]
    writer.insert_character_attack_skills(
        [
            {
                "character_stable_key": r["CharacterStableKey"],
                "skill_stable_key": r["SkillStableKey"],
            }
            for r in skill_rows
        ]
    )

    # Vendor items
    vi_rows = _load_rows(raw, "SELECT CharacterStableKey, ItemSlot, ItemStableKey FROM CharacterVendorItems")
    vi_rows = [r for r in vi_rows if r["CharacterStableKey"] in all_keys]
    writer.insert_character_vendor_items(
        [
            {
                "character_stable_key": r["CharacterStableKey"],
                "item_slot": r["ItemSlot"],
                "item_stable_key": r["ItemStableKey"],
            }
            for r in vi_rows
        ]
    )

    # Aggressive factions
    af_rows = _load_rows(raw, "SELECT CharacterStableKey, FactionName FROM CharacterAggressiveFactions")
    af_rows = [r for r in af_rows if r["CharacterStableKey"] in all_keys]
    writer.insert_character_aggressive_factions(
        [
            {
                "character_stable_key": r["CharacterStableKey"],
                "faction_name": r["FactionName"],
            }
            for r in af_rows
        ]
    )

    # Allied factions
    all_rows = _load_rows(raw, "SELECT CharacterStableKey, FactionName FROM CharacterAlliedFactions")
    all_rows = [r for r in all_rows if r["CharacterStableKey"] in all_keys]
    writer.insert_character_allied_factions(
        [
            {
                "character_stable_key": r["CharacterStableKey"],
                "faction_name": r["FactionName"],
            }
            for r in all_rows
        ]
    )

    # Faction modifiers
    fm_rows = _load_rows(
        raw, "SELECT CharacterStableKey, FactionStableKey, ModifierValue FROM CharacterFactionModifiers"
    )
    fm_rows = [r for r in fm_rows if r["CharacterStableKey"] in all_keys]
    writer.insert_character_faction_modifiers(
        [
            {
                "character_stable_key": r["CharacterStableKey"],
                "faction_stable_key": r["FactionStableKey"],
                "modifier_value": r["ModifierValue"],
            }
            for r in fm_rows
        ]
    )

    # Death shouts
    ds_rows = _load_rows(raw, "SELECT CharacterStableKey, SequenceIndex, ShoutText FROM CharacterDeathShouts")
    ds_rows = [r for r in ds_rows if r["CharacterStableKey"] in all_keys]
    writer.insert_character_death_shouts(
        [
            {
                "character_stable_key": r["CharacterStableKey"],
                "sequence_index": r["SequenceIndex"],
                "shout_text": r["ShoutText"],
            }
            for r in ds_rows
        ]
    )

    # Vendor quest unlocks
    vqu_rows = _load_rows(
        raw,
        "SELECT CharacterStableKey, QuestStableKey, QuestSlot, QuestVariantResourceName "
        "FROM CharacterVendorQuestUnlocks",
    )
    vqu_rows = [r for r in vqu_rows if r["CharacterStableKey"] in all_keys]
    writer.insert_character_vendor_quest_unlocks(
        [
            {
                "character_stable_key": r["CharacterStableKey"],
                "quest_stable_key": r["QuestStableKey"],
                "quest_slot": r["QuestSlot"],
                "quest_variant_resource_name": r["QuestVariantResourceName"],
            }
            for r in vqu_rows
        ]
    )

    # Quest manager quests
    qm_rows = _load_rows(
        raw,
        "SELECT CharacterStableKey, QuestStableKey, QuestSlot, QuestVariantResourceName "
        "FROM CharacterQuestManagerQuests",
    )
    qm_rows = [r for r in qm_rows if r["CharacterStableKey"] in all_keys]
    writer.insert_character_quest_manager_quests(
        [
            {
                "character_stable_key": r["CharacterStableKey"],
                "quest_stable_key": r["QuestStableKey"],
                "quest_slot": r["QuestSlot"],
                "quest_variant_resource_name": r["QuestVariantResourceName"],
            }
            for r in qm_rows
        ]
    )

    # Loot drops
    ld_rows = _load_rows(raw, "SELECT * FROM LootDrops")
    ld_rows = [r for r in ld_rows if r["CharacterStableKey"] in loot_eligible_keys]
    loot_source_enabled = {
        row["StableKey"]: row["ComponentIsEnabled"]
        for row in _load_rows(raw, "SELECT StableKey,ComponentIsEnabled FROM LootTableSources")
    }
    writer.insert_loot_drops(
        [
            {
                "character_stable_key": r["CharacterStableKey"],
                "item_stable_key": r["ItemStableKey"],
                "loot_table_stable_key": r["LootTableStableKey"],
                "source_component_is_enabled": loot_source_enabled[r["LootTableStableKey"]],
                "drop_probability": r["DropProbability"],
                "expected_per_kill": r["ExpectedPerKill"],
                "drop_count_distribution": r["DropCountDistribution"],
                "is_actual": r["IsActual"],
                "is_guaranteed": r["IsGuaranteed"],
                "is_common": r["IsCommon"],
                "is_common_world_item": r["IsCommonWorldItem"],
                "is_uncommon": r["IsUncommon"],
                "is_rare": r["IsRare"],
                "is_legendary": r["IsLegendary"],
                "is_ultra_rare": r["IsUltraRare"],
                "is_unique": r["IsUnique"],
                "is_visible": r["IsVisible"],
                "zone": r["Zone"],
            }
            for r in ld_rows
        ]
    )

    # Scripted arena reward rounds
    process_arena_rounds(
        raw,
        writer,
        valid_character_keys=all_keys,
        valid_item_keys=item_keys,
    )

    # Dialogs (full dialog rows, not just quest keys)
    all_dialog_rows = _load_rows(raw, "SELECT * FROM CharacterDialogs")
    all_dialog_rows = [r for r in all_dialog_rows if r["CharacterStableKey"] in all_keys]
    writer.insert_character_dialogs(
        [
            {
                "character_stable_key": r["CharacterStableKey"],
                "dialog_index": r["DialogIndex"],
                "dialog_text": r["DialogText"],
                "keywords": r["Keywords"],
                "give_item_stable_key": r["GiveItemStableKey"],
                "assign_quest_stable_key": r["AssignQuestStableKey"],
                "assign_quest_variant_resource_name": r["AssignQuestVariantResourceName"],
                "complete_quest_stable_key": r["CompleteQuestStableKey"],
                "repeating_quest_dialog": r["RepeatingQuestDialog"],
                "kill_self_on_say": r["KillSelfOnSay"],
                "required_quest_stable_key": r["RequiredQuestStableKey"],
                "spawn_character_stable_key": r["SpawnCharacterStableKey"],
            }
            for r in all_dialog_rows
        ]
    )

    # AEEvent / AEEvent2 components — area-effect mechanics
    ae_rows = _load_rows(raw, "SELECT * FROM CharacterAEEvents")
    ae_rows = [r for r in ae_rows if r["CharacterStableKey"] in all_keys]
    writer.insert_character_ae_events(
        [
            {
                "character_stable_key": r["CharacterStableKey"],
                "component_type": r["ComponentType"],
                "tick_damage": r["TickDamage"],
                "tick_time": r["TickTime"],
                "tick_range": r["TickRange"],
                "resist_modifier": r["ResistModifier"],
                "resist_type": r["ResistType"],
                "event_happens": r["EventHappens"],
                "damage_reason": r["DamageReason"],
                "add_effect_spell_stable_key": r["AddEffectSpellStableKey"],
                "is_lifetap": r["IsLifetap"],
                "lifetap_heal_mod": r["LifetapHealMod"],
                "trigger_only": r["TriggerOnly"],
            }
            for r in ae_rows
        ]
    )

    # SpawnPointPatrolPoints — filtered to spawn points used by surviving characters
    surviving_sp_keys: set[str] = set()
    for spawn_row in spawn_out:
        sp = cast("str | None", spawn_row.get("spawn_point_stable_key"))
        if sp is not None:
            surviving_sp_keys.add(sp)

    pp_rows = _load_rows(raw, "SELECT * FROM SpawnPointPatrolPoints")
    pp_rows = [r for r in pp_rows if r["SpawnPointStableKey"] in surviving_sp_keys]
    writer.insert_spawn_point_patrol_points(
        [
            {
                "spawn_point_stable_key": r["SpawnPointStableKey"],
                "sequence_index": r["SequenceIndex"],
                "x": r["X"],
                "y": r["Y"],
                "z": r["Z"],
            }
            for r in pp_rows
        ]
    )

    # SpawnPointStopQuests
    sq_rows = _load_rows(raw, "SELECT * FROM SpawnPointStopQuests")
    sq_rows = [r for r in sq_rows if r["SpawnPointStableKey"] in surviving_sp_keys]
    writer.insert_spawn_point_stop_quests(
        [
            {
                "spawn_point_stable_key": r["SpawnPointStableKey"],
                "quest_stable_key": r["QuestStableKey"],
            }
            for r in sq_rows
        ]
    )

    logger.info(f"Characters: processing complete ({len(char_data)} characters written)")


def expand_chained_spawns(conn: sqlite3.Connection) -> None:
    """Expand Category B chained spawns into character_spawns.

    For each (parent, child) in character_chained_spawns, emit one
    character_spawns row per existing parent spawn, using the parent's
    (scene, x, y, z) and is_trigger_spawn=1. If the parent itself has no
    spawn row but is a chained child of a grandparent, resolve recursively.
    Cycles are guarded by a visited set per resolution path.

    The synthetic spawn_point_stable_key includes the source script and
    parent's coordinates so distinct chains don't collapse under the
    (character_stable_key, spawn_point_stable_key, is_directly_placed) PK.
    """
    chained_rows = conn.execute(
        "SELECT parent_stable_key, child_stable_key, source_script FROM character_chained_spawns"
    ).fetchall()
    if not chained_rows:
        return

    # Build parent → [(child, source)] adjacency list
    children_by_parent: dict[str, list[tuple[str, str]]] = {}
    for parent, child, source in chained_rows:
        children_by_parent.setdefault(parent, []).append((child, source))

    def resolve_spawns(
        char_key: str,
        visited: frozenset[str],
    ) -> list[sqlite3.Row]:
        """Return spawn rows for a character, recursing through chains.

        If the character has direct spawn rows, return them. Otherwise,
        look up whether it's a chained child and recurse to the parent.
        ``visited`` prevents infinite loops on cyclic chains.
        """
        if char_key in visited:
            return []
        visited = visited | {char_key}

        direct = conn.execute(
            """SELECT scene, x, y, z, zone_stable_key FROM character_spawns
               WHERE character_stable_key = ?""",
            (char_key,),
        ).fetchall()
        if direct:
            return direct

        # No direct spawns — check if this character is a chained child
        # and recurse to its parent(s)
        parent_links = conn.execute(
            "SELECT parent_stable_key, source_script FROM character_chained_spawns WHERE child_stable_key = ?",
            (char_key,),
        ).fetchall()
        results: list[sqlite3.Row] = []
        for pl in parent_links:
            results.extend(resolve_spawns(pl["parent_stable_key"], visited))
        return results

    inserted: set[tuple[str, str | None, float | None, float | None, float | None, str]] = set()
    rows_to_insert: list[dict[str, object]] = []

    for parent, child_list in children_by_parent.items():
        parent_spawns = resolve_spawns(parent, frozenset())
        for child, source in child_list:
            for ps in parent_spawns:
                scene = ps["scene"]
                x = ps["x"]
                y = ps["y"]
                z = ps["z"]
                dedup_key = (child, scene, x, y, z, source)
                if dedup_key in inserted:
                    continue
                inserted.add(dedup_key)
                spk = f"spawn:chained:{source}:{x}:{y}:{z}" if x is not None else None
                rows_to_insert.append(
                    {
                        "character_stable_key": child,
                        "spawn_point_stable_key": spk,
                        "zone_stable_key": ps["zone_stable_key"],
                        "scene": scene,
                        "x": x,
                        "y": y,
                        "z": z,
                        "is_enabled": 1,
                        "is_directly_placed": 0,
                        "is_trigger_spawn": 1,
                        "rare_npc_chance": None,
                        "level_mod": None,
                        "spawn_delay_1": None,
                        "spawn_delay_2": None,
                        "spawn_delay_3": None,
                        "spawn_delay_4": None,
                        "staggerable": None,
                        "stagger_mod": None,
                        "night_spawn": None,
                        "patrol_points": None,
                        "loop_patrol": None,
                        "random_wander_range": None,
                        "spawn_upon_quest_complete_stable_key": None,
                        "protector_stable_key": None,
                        "spawn_chance": None,
                        "is_common": None,
                        "is_rare": None,
                        "is_wiki_generated": None,
                        "is_map_visible": None,
                        "source_script": source,
                    }
                )

    if rows_to_insert:
        conn.executemany(
            """INSERT INTO character_spawns
               (character_stable_key, spawn_point_stable_key, zone_stable_key, scene,
                x, y, z, is_enabled, is_directly_placed, is_trigger_spawn,
                rare_npc_chance, level_mod, spawn_delay_1, spawn_delay_2,
                spawn_delay_3, spawn_delay_4, staggerable, stagger_mod,
                night_spawn, patrol_points, loop_patrol, random_wander_range,
                spawn_upon_quest_complete_stable_key, protector_stable_key,
                spawn_chance, is_common, is_rare, is_wiki_generated,
                is_map_visible, source_script)
               VALUES (:character_stable_key, :spawn_point_stable_key, :zone_stable_key, :scene,
                :x, :y, :z, :is_enabled, :is_directly_placed, :is_trigger_spawn,
                :rare_npc_chance, :level_mod, :spawn_delay_1, :spawn_delay_2,
                :spawn_delay_3, :spawn_delay_4, :staggerable, :stagger_mod,
                :night_spawn, :patrol_points, :loop_patrol, :random_wander_range,
                :spawn_upon_quest_complete_stable_key, :protector_stable_key,
                :spawn_chance, :is_common, :is_rare, :is_wiki_generated,
                :is_map_visible, :source_script)
               ON CONFLICT DO NOTHING""",
            rows_to_insert,
        )
        conn.commit()
        logger.info(f"Chained spawns: expanded {len(rows_to_insert)} rows")


def chained_placements(
    conn: sqlite3.Connection, parent: str, child: str, script: str
) -> list[tuple[str | None, str | None]]:
    """Each placement that expand_chained_spawns gave the child at a placement of the parent.

    Returns pairs of the child's and the parent's spawn point keys. A placement
    without a position has no key, and a directly placed parent has none.
    """
    return list(
        conn.execute(
            "SELECT child.spawn_point_stable_key, parent.spawn_point_stable_key"
            " FROM character_spawns child JOIN character_spawns parent"
            " ON parent.character_stable_key = ? AND parent.scene = child.scene"
            " AND parent.x IS child.x AND parent.y IS child.y AND parent.z IS child.z"
            " WHERE child.character_stable_key = ? AND child.source_script = ? AND child.is_trigger_spawn = 1"
            " ORDER BY 1, 2",
            (parent, child, script),
        )
    )
