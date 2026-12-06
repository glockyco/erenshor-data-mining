"""Generic entity processor for non-character entity types.

Handles zones, factions, items, spells, skills, stances, quests, and all
their supporting tables.  Each processor function follows the same pattern:

1. Read all rows from the raw DB (PascalCase columns).
2. Apply mapping overrides (display_name, wiki_page_name, image_name).
3. Attach is_wiki_generated / is_map_visible flags (no row exclusion).
4. Rename columns to snake_case.
5. Write to the clean DB via the Writer.

Junction tables that reference entity stable keys are filtered to keep only
rows whose foreign key is in the set of non-excluded entities.

Processing order (enforced by build.py):
    zones → factions → items → spells → skills → stances → quests

Characters are handled separately in characters.py.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, cast

from loguru import logger

from erenshor.domain.value_objects.spell_type import catalog_spell_type

from .auction import derive_is_auctionable, validate_auction_gates
from .characters import _load_raid_bosses
from .cosmetics import load_cosmetic_effects
from .encounters import load_raid_event_spawns
from .item_mechanics import process_water_fishables

if TYPE_CHECKING:
    from .mapping import MappingOverride
    from .writer import Writer

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _snake(name: str) -> str:
    """Convert PascalCase or camelCase column name to snake_case.

    Handles common patterns in the raw DB:
    - Require2H  → require_2h  (digit before uppercase)
    - BaseMHAtkDelay → base_mh_atk_delay
    - BaseOHAtkDelay → base_oh_atk_delay
    """
    # Insert underscore before a digit that follows a lowercase letter
    s = re.sub(r"([a-z])([0-9])", r"\1_\2", name)
    # Insert underscore before uppercase runs followed by lowercase
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", s)
    # Insert underscore before uppercase that follows lowercase or digit
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    return s.lower()


def _rows(conn: sqlite3.Connection, sql: str, params: tuple[object, ...] = ()) -> list[dict[str, object]]:
    cur = conn.execute(sql, params)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row, strict=False)) for row in cur.fetchall()]


_ICON_TEXTURES = PurePosixPath("Assets/Texture2D")


def _name_icons_by_texture(rows: list[dict[str, object]], texture_column: str, name_column: str) -> None:
    """Name each icon by the file of the texture that its sprite draws.

    The export records the project path of that texture, because sprite and
    texture names differ in some sprite families. Consumers open the icon as
    ``Assets/Texture2D/<name>.png``, so a texture elsewhere fails the build.
    A row without the texture column has no icon.
    """
    for row in rows:
        texture = row.pop(texture_column, None)
        if texture is None:
            row[name_column] = None
            continue
        path = PurePosixPath(str(texture))
        if path.parent != _ICON_TEXTURES or path.suffix != ".png":
            raise ValueError(f"{row['stable_key']}: icon texture {texture} is not a PNG file in {_ICON_TEXTURES}")
        row[name_column] = path.stem


def _apply_mapping(
    rows: list[dict[str, object]],
    stable_key_col: str,
    name_col: str,
    mapping: dict[str, MappingOverride],
) -> list[dict[str, object]]:
    """Apply mapping overrides.

    Adds display_name, wiki_page_name, image_name, is_wiki_generated, and
    is_map_visible to each row. wiki_page_name may be None (no wiki page).
    An override without image_name (a stance rule) keeps the default name,
    which the stance processor replaces.
    """
    result = []
    for row in rows:
        sk = str(row[stable_key_col])
        default_name = str(row[name_col]) if row[name_col] is not None else ""
        override = mapping.get(sk)
        if override is not None:
            row["display_name"] = override["display_name"].strip()
            row["wiki_page_name"] = (
                override["wiki_page_name"].strip() if override["wiki_page_name"] is not None else None
            )
            override_image = override["image_name"]
            row["image_name"] = override_image.strip() if override_image is not None else default_name.strip()
            row["is_wiki_generated"] = int(override["is_wiki_generated"])
            row["is_map_visible"] = int(override["is_map_visible"])
        else:
            normalized_default_name = default_name.strip()
            row["display_name"] = normalized_default_name
            row["wiki_page_name"] = normalized_default_name if normalized_default_name else None
            row["image_name"] = normalized_default_name
            row["is_wiki_generated"] = int(bool(normalized_default_name))
            row["is_map_visible"] = 1
        result.append(row)
    return result


def _rename_cols(rows: list[dict[str, object]], renames: dict[str, str] | None = None) -> list[dict[str, object]]:
    """Rename all keys from PascalCase to snake_case.

    Optionally applies additional specific renames (e.g. 'Unique' → 'is_unique'
    to avoid SQL reserved word collision and follow boolean naming convention).
    """
    renames = renames or {}
    result = []
    for row in rows:
        new = {}
        for k, v in row.items():
            dest = renames.get(k, _snake(k))
            new[dest] = v
        result.append(new)
    return result


def _filter_junction(
    rows: list[dict[str, object]],
    fk_col: str,  # PascalCase FK column name
    valid_keys: set[str],
) -> list[dict[str, object]]:
    """Keep only junction rows whose FK is in valid_keys."""
    return [r for r in rows if r.get(fk_col) in valid_keys]


# ---------------------------------------------------------------------------
# World / placement tables and local fishing outcome derivation
# ---------------------------------------------------------------------------


# The physical inputs of zoning, each with the reason its absence gives, in
# the order that picks one reason.
_ZONING_INPUTS = (
    ("component_is_enabled", "component_disabled"),
    ("collider_is_trigger", "no_trigger_collider"),
    ("has_enabled_trigger", "trigger_collider_disabled"),
)


def process_zone_lines(raw: sqlite3.Connection, writer: Writer, exclusions: dict[str, str]) -> None:
    """Copy the zone lines with whether players can use each one.

    A reviewed exclusion from mapping.json makes a line unusable with its
    reason. Otherwise a line needs an enabled component and an enabled trigger
    collider. An inactive object does not make a line unusable, because an
    activation gate states when it appears, and activating it does not enable
    a disabled component.
    """
    rows = _rows(
        raw,
        "SELECT StableKey, Scene, X, Y, Z, IsEnabled, ObjectIsActive, ComponentIsEnabled,"
        " ColliderIsTrigger, HasEnabledTrigger, DisplayText, DestinationZoneStableKey,"
        " LandingPositionX, LandingPositionY, LandingPositionZ, RemoveParty, UseSunInNewZone FROM ZoneLines",
    )
    rows = _rename_cols(rows, {"DestinationZoneStableKey": "destination_zone_stable_key"})
    stale = sorted(exclusions.keys() - {row["stable_key"] for row in rows})
    if stale:
        raise ValueError(f"mapping.json excludes zone lines that the export lacks: {stale}")
    for row in rows:
        key = str(row["stable_key"])
        for column, _ in _ZONING_INPUTS:
            if type(row[column]) is not int or row[column] not in (0, 1):
                raise ValueError(f"Zone line {key}: {column} must be exported as 0 or 1")
        reason = exclusions.get(key) or next((reason for column, reason in _ZONING_INPUTS if not row[column]), None)
        row["is_usable"] = int(reason is None)
        row["unusable_reason"] = reason
    writer.insert_zone_lines(rows)


def process_world_tables(raw: sqlite3.Connection, writer: Writer, zone_line_exclusions: dict[str, str]) -> None:
    """Copy world placements and derive fishing outcomes from native pool slots."""

    simple_tables = [
        ("SELECT * FROM WishingWells", writer.insert_wishing_wells, {}),
        (
            "SELECT * FROM AchievementTriggers",
            writer.insert_achievement_triggers,
            {"AchievementName": "achievement_name"},
        ),
        (
            "SELECT StableKey, Scene, X, Y, Z, KeyItemStableKey FROM Doors",
            writer.insert_doors,
            {"KeyItemStableKey": "key_item_stable_key"},
        ),
        ("SELECT * FROM Forges", writer.insert_forges, {}),
        ("SELECT * FROM TreasureLocations", writer.insert_treasure_locations, {}),
        ("SELECT * FROM Waters", writer.insert_waters, {}),
        ("SELECT * FROM GameConstants", writer.insert_game_constants, {}),
        ("SELECT * FROM SecretPassages", writer.insert_secret_passages, {}),
        ("SELECT * FROM Ascensions", writer.insert_ascensions, {}),
        ("SELECT * FROM Books", writer.insert_books, {}),
        ("SELECT * FROM GuildTopics", writer.insert_guild_topics, {}),
        (
            "SELECT * FROM SpawnPointEssentialLinks",
            writer.insert_spawnpoint_essential_links,
            {
                "SourceSpawnPointStableKey": "source_spawn_point_stable_key",
                "EssentialSpawnPointStableKey": "essential_spawn_point_stable_key",
                "SourceScene": "source_scene",
            },
        ),
    ]

    for sql, insert_fn, extra_renames in simple_tables:
        table_name = sql.split("FROM ")[1].strip()
        rows = _rows(raw, sql)
        rows = _rename_cols(rows, extra_renames)
        n = insert_fn(rows)
        logger.debug(f"  {table_name}: {n} rows")

    # Object activity is projected into common gates, not copied as a second rule.
    rows = _rows(raw, "SELECT StableKey, Scene, X, Y, Z, ItemStableKey, Respawns, RespawnTimer FROM ItemBags")
    rows = _rename_cols(rows, {"ItemStableKey": "item_stable_key"})
    writer.insert_item_bags(rows)

    # MiningNodes + MiningNodeItems
    rows = _rows(raw, "SELECT * FROM MiningNodes")
    rows = _rename_cols(rows)
    writer.insert_mining_nodes(rows)

    rows = _rows(raw, "SELECT * FROM MiningNodeItems")
    rows = _rename_cols(
        rows,
        {
            "MiningNodeStableKey": "mining_node_stable_key",
            "ItemStableKey": "item_stable_key",
            "DropChance": "drop_chance",
        },
    )
    writer.insert_mining_node_items(rows)

    # Final per-catch chances, not additive to the global fishing bonus source.
    process_water_fishables(raw, writer)

    # SpellCreatedItems: items created by using another item (spell trigger).
    # The spell-to-item mapping is hardcoded in SpellVessel.cs and cannot be
    # discovered from asset data. We encode the known cases here.
    _process_spell_created_items(raw, writer)

    process_zone_lines(raw, writer, zone_line_exclusions)

    # ZoneAtlasEntries + ZoneAtlasNeighbors
    rows = _rows(raw, "SELECT * FROM ZoneAtlasEntries")
    rows = _rename_cols(rows)
    writer.insert_zone_atlas_entries(rows)

    rows = _rows(raw, "SELECT * FROM ZoneAtlasNeighbors")
    rows = _rename_cols(
        rows,
        {
            "ZoneAtlasId": "zone_atlas_id",
            "NeighborZoneStableKey": "neighbor_zone_stable_key",
        },
    )
    writer.insert_zone_atlas_neighbors(rows)

    # Classes
    rows = _rows(raw, "SELECT * FROM Classes")
    rows = _rename_cols(rows)
    writer.insert_classes(rows)


# ---------------------------------------------------------------------------
# Zones
# ---------------------------------------------------------------------------


def process_zones(
    raw: sqlite3.Connection,
    writer: Writer,
    mapping: dict[str, MappingOverride],
) -> set[str]:
    """Process Zones table. Returns set of included stable keys."""
    rows = _rows(raw, "SELECT * FROM Zones")
    logger.info(f"Zones: {len(rows)} raw")

    rows = _apply_mapping(rows, "StableKey", "ZoneName", mapping)
    logger.info(f"Zones: {len(rows)} after mapping")
    # Zone types need only the raid scenes, not which spawn is a boss.
    raid_scenes = _load_raid_bosses(raw, load_raid_event_spawns(raw), []).scenes
    for row in rows:
        if row["SceneName"] in raid_scenes:
            row["ZoneType"] = "Raid"
            continue
        override = mapping.get(str(row["StableKey"]))
        zone_type = override.get("zone_type") if override else None
        if zone_type is None:
            raise ValueError(
                f"{row['StableKey']}: public zone_type needs a reviewed mapping with a reason. "
                "The native scene flag controls SimPlayer tasks, not public area classification."
            )
        row["ZoneType"] = zone_type

    rows = _rename_cols(rows)
    writer.insert_zones(rows)
    return {str(r["stable_key"]) for r in rows}


# ---------------------------------------------------------------------------
# Factions
# ---------------------------------------------------------------------------


def process_factions(
    raw: sqlite3.Connection,
    writer: Writer,
    mapping: dict[str, MappingOverride],
) -> set[str]:
    """Process Factions table. Returns set of included stable keys.

    Default display name is FactionDesc (matching registry/operations.py
    behaviour), not FactionName.
    """
    rows = _rows(raw, "SELECT * FROM Factions")
    logger.info(f"Factions: {len(rows)} raw")

    rows = _apply_mapping(rows, "StableKey", "FactionDesc", mapping)
    logger.info(f"Factions: {len(rows)} after mapping")

    rows = _rename_cols(rows)
    writer.insert_factions(rows)
    return {str(r["stable_key"]) for r in rows}


# ---------------------------------------------------------------------------
# Items
# ---------------------------------------------------------------------------


def process_items(
    raw: sqlite3.Connection,
    writer: Writer,
    mapping: dict[str, MappingOverride],
) -> set[str]:
    """Process Items and related tables. Returns set of included stable keys."""
    # code-fact: auction.player_listing_gates
    # code-fact: auction.player_listing_gate
    auction_fact_rows = _rows(raw, "SELECT fact_id, key, value FROM code_facts WHERE fact_id LIKE 'auction.%'")
    auction_gates = {(str(row["fact_id"]), str(row["key"])): str(row["value"]) for row in auction_fact_rows}
    validate_auction_gates(auction_gates)

    logger.info("Validated auction code-fact gates")
    rows = _rows(raw, "SELECT * FROM Items WHERE COALESCE(ResourceName, '') != ''")
    logger.info(f"Items: {len(rows)} raw")

    rows = _apply_mapping(rows, "StableKey", "ItemName", mapping)
    logger.info(f"Items: {len(rows)} after mapping")

    # 'Unique' is a SQL reserved word — rename to is_unique (boolean 0/1)
    rows = _rename_cols(rows, {"Unique": "is_unique"})
    _name_icons_by_texture(rows, "item_icon_texture", "item_icon_name")
    cosmetic = load_cosmetic_effects(
        raw, [(str(row["stable_key"]), cast("str | None", row.get("equipment_to_activate"))) for row in rows]
    )
    for row in rows:
        row["cosmetic_effect"] = cosmetic.get(str(row["stable_key"]))
        row["is_auctionable"] = int(
            derive_is_auctionable(
                cast("int | None", row.get("item_level")),
                cast("int | None", row.get("item_value")),
                cast("bool | int | None", row.get("no_trade_no_destroy")),
                cast("str | None", row.get("required_slot")),
            )
        )
    writer.insert_items(rows)
    valid = {str(r["stable_key"]) for r in rows}

    # ItemStats — no exclusion (stats aren't entities)
    stat_rows = _rows(raw, "SELECT * FROM ItemStats")
    stat_rows = _filter_junction(stat_rows, "ItemStableKey", valid)
    stat_rows = _rename_cols(stat_rows, {"ItemStableKey": "item_stable_key"})
    writer.insert_item_stats(stat_rows)

    # ItemClasses
    cls_rows = _rows(raw, "SELECT * FROM ItemClasses")
    cls_rows = _filter_junction(cls_rows, "ItemStableKey", valid)
    cls_rows = _rename_cols(
        cls_rows,
        {
            "ItemStableKey": "item_stable_key",
            "ClassName": "class_name",
        },
    )
    writer.insert_item_classes(cls_rows)

    # CraftingRecipes
    recipe_rows = _rows(raw, "SELECT * FROM CraftingRecipes")
    recipe_rows = _filter_junction(recipe_rows, "RecipeItemStableKey", valid)
    recipe_rows = _rename_cols(
        recipe_rows,
        {
            "RecipeItemStableKey": "recipe_item_stable_key",
            "MaterialSlot": "material_slot",
            "MaterialItemStableKey": "material_item_stable_key",
            "MaterialQuantity": "material_quantity",
        },
    )
    writer.insert_crafting_recipes(recipe_rows)

    # Retain every native reward slot as evidence. Canonical provenance marks
    # later slots non-acquirable because Smithing.DoSuccess uses only slot 1.
    # code-fact: smithing.awards_first_template_reward
    # code-fact: smithing.empty_slot_resets_quantity
    reward_rows = _rows(raw, "SELECT * FROM CraftingRewards")
    reward_rows = _filter_junction(reward_rows, "RecipeItemStableKey", valid)
    reward_rows = _rename_cols(
        reward_rows,
        {
            "RecipeItemStableKey": "recipe_item_stable_key",
            "RewardSlot": "reward_slot",
            "RewardItemStableKey": "reward_item_stable_key",
            "RewardQuantity": "reward_quantity",
        },
    )
    writer.insert_crafting_rewards(reward_rows)

    # ItemDrops (item → item drops, e.g. container → loot)
    drop_rows = _rows(raw, "SELECT * FROM ItemDrops")
    drop_rows = _filter_junction(drop_rows, "SourceItemStableKey", valid)
    drop_rows = _rename_cols(
        drop_rows,
        {
            "SourceItemStableKey": "source_item_stable_key",
            "DroppedItemStableKey": "dropped_item_stable_key",
            "DropProbability": "drop_probability",
            "IsGuaranteed": "is_guaranteed",
        },
    )
    writer.insert_item_drops(drop_rows)

    logger.info(f"Items: wrote {len(valid)} items + junction tables")
    return valid


def process_class_starting_items(
    raw: sqlite3.Connection,
    writer: Writer,
    valid_item_keys: set[str],
) -> None:
    """Process each class's ordered starting inventory."""
    rows = _rows(raw, "SELECT * FROM ClassStartingItems")
    rows = _filter_junction(rows, "ItemStableKey", valid_item_keys)
    rows = _rename_cols(rows)
    writer.insert_class_starting_items(rows)


# ---------------------------------------------------------------------------
# Spells
# ---------------------------------------------------------------------------


def process_spells(
    raw: sqlite3.Connection,
    writer: Writer,
    mapping: dict[str, MappingOverride],
) -> set[str]:
    """Process Spells and SpellClasses. Returns set of included stable keys."""
    rows = _rows(raw, "SELECT * FROM Spells")
    logger.info(f"Spells: {len(rows)} raw")

    rows = _apply_mapping(rows, "StableKey", "SpellName", mapping)
    logger.info(f"Spells: {len(rows)} after mapping")

    rows = _rename_cols(rows)
    for row in rows:
        spell_type = row.get("type")
        if isinstance(spell_type, str):
            row["type"] = catalog_spell_type(spell_type)
    _name_icons_by_texture(rows, "spell_icon_texture", "spell_icon_name")
    writer.insert_spells(rows)
    valid = {str(r["stable_key"]) for r in rows}

    cls_rows = _rows(raw, "SELECT * FROM SpellClasses")
    cls_rows = _filter_junction(cls_rows, "SpellStableKey", valid)
    cls_rows = _rename_cols(
        cls_rows,
        {
            "SpellStableKey": "spell_stable_key",
            "ClassName": "class_name",
        },
    )
    writer.insert_spell_classes(cls_rows)

    return valid


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------


def process_skills(
    raw: sqlite3.Connection,
    writer: Writer,
    mapping: dict[str, MappingOverride],
) -> dict[str, str]:
    """Process skills and normalize the exported per-class level fields.

    Returns the image name of the skill that switches to each stance, keyed by
    the stance's stable key.

    Raises:
        ValueError: If class level columns do not match the playable class assets,
            or two skills switch to the same stance with different images.
    """
    classes = {
        str(row["ClassName"]) for row in _rows(raw, "SELECT ClassName FROM Classes WHERE ClassName != 'Default'")
    }
    level_columns = {
        str(row["name"]).removesuffix("RequiredLevel"): str(row["name"])
        for row in _rows(raw, "PRAGMA table_info(Skills)")
        if str(row["name"]).endswith("RequiredLevel")
    }
    missing = sorted(classes - level_columns.keys())
    if missing:
        raise ValueError(f"Skills: missing required-level column for class {', '.join(missing)}")
    unmatched = sorted(level_columns.keys() - classes)
    if unmatched:
        raise ValueError(f"Skills: required-level column has no playable class: {', '.join(unmatched)}")

    rows = _rows(raw, "SELECT * FROM Skills")
    logger.info(f"Skills: {len(rows)} raw")

    rows = _apply_mapping(rows, "StableKey", "SkillName", mapping)
    logger.info(f"Skills: {len(rows)} after mapping")

    class_rows = []
    for row in rows:
        for class_name, column in level_columns.items():
            level = row.pop(column)
            if level is not None and int(str(level)) > 0:
                class_rows.append(
                    {
                        "skill_stable_key": row["StableKey"],
                        "class_name": class_name,
                        "required_level": level,
                    }
                )

    # Require2H has a digit that breaks generic snake_case conversion.
    rows = _rename_cols(rows, {"Require2H": "require_2h"})
    _name_icons_by_texture(rows, "skill_icon_texture", "skill_icon_name")
    writer.insert_skills(rows)
    writer.insert_skill_classes(class_rows)

    stance_images: dict[str, str] = {}
    for row in rows:
        stance_key = row["stance_to_use_stable_key"]
        if stance_key is None:
            continue
        image_name = str(row["image_name"])
        previous = stance_images.setdefault(str(stance_key), image_name)
        if previous != image_name:
            raise ValueError(
                f"{stance_key}: two skills switch to this stance with images {previous!r} and {image_name!r}"
            )
    return stance_images


# ---------------------------------------------------------------------------
# Stances
# ---------------------------------------------------------------------------


def process_stances(
    raw: sqlite3.Connection,
    writer: Writer,
    mapping: dict[str, MappingOverride],
    stance_images: dict[str, str],
) -> set[str]:
    """Process Stances table. Returns set of included stable keys.

    A stance has no icon in the game. The skill book shows the icon of the
    skill that switches to the stance, so each stance takes that image from
    ``stance_images``. A stance that no skill switches to cannot be entered:
    it gets no image and no wiki page, which the clean DB records as a NULL
    ``wiki_page_name`` and ``is_wiki_generated = 0``, as mapping rules do.
    """
    rows = _rows(raw, "SELECT * FROM Stances")
    logger.info(f"Stances: {len(rows)} raw")

    # DisplayName is the natural name for stances
    rows = _apply_mapping(rows, "StableKey", "DisplayName", mapping)
    logger.info(f"Stances: {len(rows)} after mapping")

    unreachable: list[str] = []
    for row in rows:
        image_name = stance_images.get(str(row["StableKey"]))
        if image_name is None:
            row["image_name"] = ""
            row["wiki_page_name"] = None
            row["is_wiki_generated"] = 0
            unreachable.append(str(row["StableKey"]))
        else:
            row["image_name"] = image_name
    if unreachable:
        logger.info(f"Stances without a skill that switches to them (no wiki page): {', '.join(unreachable)}")

    rows = _rename_cols(rows)
    writer.insert_stances(rows)
    return {str(r["stable_key"]) for r in rows}


# ---------------------------------------------------------------------------
# Quests
# ---------------------------------------------------------------------------


def process_quests(
    raw: sqlite3.Connection,
    writer: Writer,
    mapping: dict[str, MappingOverride],
) -> set[str]:
    """Process Quests, QuestVariants and related tables.

    The display name for a quest is taken from its first QuestVariant's
    QuestName (matching registry/operations.py behaviour).
    """
    # Get quests with their first variant's name. Correlated subquery on
    # MIN(QuestDBIndex) ensures every quest is included regardless of what
    # index its first variant starts at.
    quest_rows = _rows(
        raw,
        """
        SELECT q.StableKey, q.DBName, qv.QuestName
        FROM Quests q
        JOIN QuestVariants qv
          ON q.StableKey = qv.QuestStableKey
         AND qv.QuestDBIndex = (
             SELECT MIN(qv2.QuestDBIndex)
             FROM QuestVariants qv2
             WHERE qv2.QuestStableKey = q.StableKey
         )
    """,
    )
    logger.info(f"Quests: {len(quest_rows)} raw")

    quest_rows = _apply_mapping(quest_rows, "StableKey", "QuestName", mapping)
    logger.info(f"Quests: {len(quest_rows)} after mapping")

    valid = {str(r["StableKey"]) for r in quest_rows}

    # Write quests (drop QuestName — it came from the join, not the Quests table)
    quest_out = []
    for r in quest_rows:
        quest_out.append(
            {
                "stable_key": r["StableKey"],
                "db_name": r["DBName"],
                "display_name": r["display_name"],
                "wiki_page_name": r["wiki_page_name"],
                "image_name": r["image_name"],
                "is_wiki_generated": r["is_wiki_generated"],
                "is_map_visible": r["is_map_visible"],
            }
        )
    writer.insert_quests(quest_out)

    # QuestVariants — filter to valid quests only
    variant_rows = _rows(raw, "SELECT * FROM QuestVariants")
    variant_rows = _filter_junction(variant_rows, "QuestStableKey", valid)
    variant_rows = _rename_cols(
        variant_rows,
        {
            "QuestStableKey": "quest_stable_key",
            "QuestDBIndex": "quest_db_index",
            "QuestName": "quest_name",
            "QuestDesc": "quest_desc",
            "XPonComplete": "xp_on_complete",
            "ItemOnCompleteStableKey": "item_on_complete_stable_key",
            "GoldOnComplete": "gold_on_complete",
            "AssignNewQuestOnCompleteStableKey": "assign_new_quest_on_complete_stable_key",
            "DialogOnSuccess": "dialog_on_success",
            "DialogOnPartialSuccess": "dialog_on_partial_success",
            "DisableText": "disable_text",
            "AssignThisQuestOnPartialComplete": "assign_this_quest_on_partial_complete",
            "Repeatable": "repeatable",
            "DisableQuest": "disable_quest",
            "KillTurnInHolder": "kill_turn_in_holder",
            "DestroyTurnInHolder": "destroy_turn_in_holder",
            "DropInvulnOnHolder": "drop_invuln_on_holder",
            "OncePerSpawnInstance": "once_per_spawn_instance",
            "SetAchievementOnGet": "set_achievement_on_get",
            "SetAchievementOnFinish": "set_achievement_on_finish",
            "UnlockItemForVendorStableKey": "unlock_item_for_vendor_stable_key",
            "ResourceName": "resource_name",
        },
    )
    # Some titles end in a stray space that no player sees, such as "Bellwain's Lost Letters ".
    for row in variant_rows:
        if isinstance(row.get("quest_name"), str):
            row["quest_name"] = row["quest_name"].strip()
    writer.insert_quest_variants(variant_rows)
    valid_variant_names = {str(r["resource_name"]) for r in variant_rows}

    # QuestRequiredItems
    req_rows = _rows(raw, "SELECT * FROM QuestRequiredItems")
    req_rows = _filter_junction(req_rows, "QuestVariantResourceName", valid_variant_names)
    req_rows = _rename_cols(
        req_rows,
        {
            "QuestVariantResourceName": "quest_variant_resource_name",
            "RequiredSlot": "required_slot",
            "ItemStableKey": "item_stable_key",
            "Quantity": "quantity",
        },
    )
    writer.insert_quest_required_items(req_rows)

    # QuestFactionAffects
    fa_rows = _rows(raw, "SELECT * FROM QuestFactionAffects")
    fa_rows = _filter_junction(fa_rows, "QuestVariantResourceName", valid_variant_names)
    fa_rows = _rename_cols(
        fa_rows,
        {
            "QuestVariantResourceName": "quest_variant_resource_name",
            "FactionStableKey": "faction_stable_key",
            "ModifierValue": "modifier_value",
        },
    )
    writer.insert_quest_faction_affects(fa_rows)

    # QuestCompleteOtherQuests
    co_rows = _rows(raw, "SELECT * FROM QuestCompleteOtherQuests")
    co_rows = _filter_junction(co_rows, "QuestVariantResourceName", valid_variant_names)
    co_rows = _rename_cols(
        co_rows,
        {
            "QuestVariantResourceName": "quest_variant_resource_name",
            "CompletedQuestStableKey": "completed_quest_stable_key",
        },
    )
    writer.insert_quest_complete_other_quests(co_rows)

    # QuestCharacterRoles — filtered by quest stable key
    role_rows = _rows(raw, "SELECT * FROM QuestCharacterRoles")
    role_rows = _filter_junction(role_rows, "QuestStableKey", valid)
    role_rows = _rename_cols(
        role_rows,
        {
            "QuestStableKey": "quest_stable_key",
            "CharacterStableKey": "character_stable_key",
            "Role": "role",
        },
    )
    writer.insert_quest_character_roles(role_rows)

    # QuestCompletionSources — filtered by quest stable key
    src_rows = _rows(raw, "SELECT * FROM QuestCompletionSources")
    src_rows = _filter_junction(src_rows, "QuestStableKey", valid)
    src_rows = _rename_cols(
        src_rows,
        {
            "QuestStableKey": "quest_stable_key",
            "Method": "method",
            "SourceType": "source_type",
            "SourceStableKey": "source_stable_key",
            "Note": "note",
        },
    )
    writer.insert_quest_completion_sources(src_rows)

    # QuestAcquisitionSources -- filtered by quest stable key
    acq_rows = _rows(raw, "SELECT * FROM QuestAcquisitionSources")
    acq_rows = _filter_junction(acq_rows, "QuestStableKey", valid)
    acq_rows = _rename_cols(
        acq_rows,
        {
            "QuestStableKey": "quest_stable_key",
            "Method": "method",
            "SourceType": "source_type",
            "SourceStableKey": "source_stable_key",
            "Note": "note",
        },
    )
    writer.insert_quest_acquisition_sources(acq_rows)

    logger.info(f"Quests: wrote {len(valid)} quests + variant/junction tables")
    return valid


# ---------------------------------------------------------------------------
# Spell-created items
# ---------------------------------------------------------------------------


def _process_spell_created_items(raw: sqlite3.Connection, writer: Writer) -> None:
    """Resolve executed single-item spell grants from extracted shipped operands."""
    # code-fact: item.offering_stone_grant
    grant_fact_id = "item.offering_stone_grant"
    values = {
        str(row[0]): str(row[1])
        for row in writer.conn.execute("SELECT key,value FROM code_facts WHERE fact_id=?", (grant_fact_id,))
    }
    required = {"spell_name", "created_item_id", "quantity"}
    if set(values) != required:
        raise ValueError(f"Missing or unsupported spell item grant operands: {grant_fact_id}")
    quantity = int(values["quantity"])
    if quantity <= 0:
        raise ValueError(f"Nonpositive spell item grant quantity: {grant_fact_id}")
    created = raw.execute("SELECT StableKey FROM Items WHERE Id=?", (values["created_item_id"],)).fetchall()
    if len(created) != 1:
        raise ValueError(f"Spell item grant must resolve one native item: {values['created_item_id']}")
    rows: list[dict[str, object]] = [
        {
            "source_item_stable_key": row["StableKey"],
            "spell_stable_key": row["ItemEffectOnClickStableKey"],
            "created_item_stable_key": created[0]["StableKey"],
            "grant_fact_id": grant_fact_id,
            "quantity": quantity,
        }
        for row in raw.execute(
            "SELECT i.StableKey,i.ItemEffectOnClickStableKey FROM Items i"
            " JOIN Spells s ON s.StableKey=i.ItemEffectOnClickStableKey"
            " WHERE s.SpellName=?",
            (values["spell_name"],),
        )
    ]
    n = writer.insert_spell_created_items(rows)
    logger.debug(f"  spell_created_items: {n} rows")
