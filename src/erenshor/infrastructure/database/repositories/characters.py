"""Character repository for specialized character queries."""

import json
from collections.abc import Collection

from loguru import logger

from erenshor.domain.entities.character import Character
from erenshor.domain.value_objects.faction import FactionModifier
from erenshor.domain.value_objects.loot import LootDropDisplayInfo
from erenshor.domain.value_objects.vendor_stock import VendorStockEntry
from erenshor.domain.value_objects.wiki_link import CharacterLink, ItemLink
from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.item_public_view import ItemPublicViewRepository
from erenshor.infrastructure.database.repository import BaseRepository, RepositoryError


class CharacterRepository(BaseRepository[Character]):
    """Repository for character-specific database queries.

    All queries target the clean snake_case database written by ``extract build``.
    """

    def __init__(self, db: DatabaseConnection, *, public_view: ItemPublicViewRepository | None = None) -> None:
        super().__init__(db)
        self._public_view = public_view

    def _public(self) -> ItemPublicViewRepository:
        if self._public_view is None:
            self._public_view = ItemPublicViewRepository(self.db)
        return self._public_view

    def get_character_data_catalog(self) -> dict[str, dict[str, object]]:
        """Read canonical labels, including identities without a public article."""
        tables = ("characters", "items", "spells", "skills", "quests", "factions", "zones")
        query = (
            " UNION ALL ".join(
                f"SELECT stable_key, display_name AS name, wiki_page_name AS page FROM {table}" for table in tables
            )
            + " ORDER BY stable_key"
        )
        return {
            str(row["stable_key"]): {"name": row["name"], "page": row["page"]} for row in self._execute_raw(query, ())
        }

    def get_character_dialogs(self) -> list[dict[str, object]]:
        """Read each dialogue line before the wiki selects its characters."""
        return [
            dict(row)
            for row in self._execute_raw(
                """
                SELECT d.character_stable_key, d.dialog_index, d.dialog_text, d.keywords,
                       d.give_item_stable_key, d.assign_quest_stable_key, d.complete_quest_stable_key,
                       d.required_quest_stable_key, c.greeting_classes, c.greeting_rejection
                FROM character_dialogs d
                LEFT JOIN characters c ON c.stable_key = d.character_stable_key
                ORDER BY d.character_stable_key, d.dialog_index
                """,
                (),
            )
        ]

    def get_wiki_character_copies(self) -> dict[str, str]:
        """Map each copy of a character whose page the wiki generates to the copy that represents the page."""
        return {
            str(row["member_stable_key"]): str(row["representative"])
            for row in self._execute_raw(
                """
                WITH reps AS (
                    SELECT group_key, MIN(member_stable_key) AS representative
                    FROM character_deduplications
                    WHERE is_wiki_generated = 1 GROUP BY group_key
                )
                SELECT d.member_stable_key, r.representative
                FROM character_deduplications d
                JOIN reps r ON r.group_key = d.group_key
                """,
                (),
            )
        }

    def get_map_selections(self, map_scenes: Collection[str]) -> dict[str, str]:
        """The interactive-map selection of each character whose page the wiki generates.

        The query mirrors the map's spawn markers (``getSpawnPointMarkers`` in ``src/maps``): the
        map-visible copies of a group, at spawn points of scenes on the map that can spawn them. A
        group at one spawn point selects that marker. A group at several selects the map's search by
        name, which lists NPCs and enemies apart. A group the map does not show has no selection.
        """
        rows = self._execute_raw(
            """
            WITH map_reps AS (
                SELECT group_key, MIN(member_stable_key) AS stable_key
                FROM character_deduplications WHERE is_map_visible = 1 GROUP BY group_key
            ), wiki_reps AS (
                SELECT group_key, MIN(member_stable_key) AS stable_key
                FROM character_deduplications WHERE is_wiki_generated = 1 GROUP BY group_key
            )
            SELECT w.stable_key AS character, rep.display_name AS name, rep.encounter_tier AS tier,
                   cs.scene, cs.spawn_point_stable_key AS spawn
            FROM map_reps mr
            JOIN wiki_reps w ON w.group_key = mr.group_key
            JOIN characters rep ON rep.stable_key = mr.stable_key
            JOIN character_deduplications d ON d.group_key = mr.group_key AND d.is_map_visible = 1
            JOIN characters copy ON copy.stable_key = d.member_stable_key
            JOIN map_character_spawns cs ON cs.character_stable_key = d.member_stable_key
            WHERE (cs.spawn_chance > 0 OR cs.source_script IS NOT NULL)
              AND cs.spawn_point_stable_key IS NOT NULL
              AND (rep.encounter_tier = 'npc' OR (copy.can_be_damaged = 1 AND copy.encounter_tier != 'npc'))
            """,
            (),
        )
        spawns: dict[str, set[str]] = {}
        searches: dict[str, str] = {}
        for row in rows:
            if row["scene"] not in map_scenes:
                continue
            character = str(row["character"])
            spawns.setdefault(character, set()).add(str(row["spawn"]))
            searches[character] = ("npc:" if row["tier"] == "npc" else "enemy:") + str(row["name"])
        return {
            character: f"marker:{next(iter(points))}" if len(points) == 1 else searches[character]
            for character, points in spawns.items()
        }

    def get_game_board_spawns(self) -> list[dict[str, object]]:
        """Read board bindings with exact copy ownership and a separate public link identity."""
        rows = self._execute_raw(
            """
            WITH reps AS (
                SELECT group_key, MIN(member_stable_key) AS stable_key
                FROM character_deduplications
                WHERE is_wiki_generated = 1 GROUP BY group_key
            )
            SELECT cs.character_stable_key AS copy, r.stable_key AS character,
                   cs.trigger_item_stable_key AS piece, c.level,
                   COALESCE(cs.level_mod, 0) AS levelMod,
                   COALESCE(c.group_encounter, 0) AS "group",
                   COALESCE(c.level_scales_with_player, 0) AS scales
            FROM character_spawns cs
            JOIN characters c ON c.stable_key = cs.character_stable_key
            LEFT JOIN character_deduplications d ON d.member_stable_key = c.stable_key
            LEFT JOIN reps r ON r.group_key = d.group_key
            WHERE cs.source_script = 'Chessboard'
            ORDER BY c.stable_key, cs.trigger_item_stable_key, cs.spawn_point_stable_key
            """,
            (),
        )
        return [dict(row) for row in rows]

    def get_zone_roster_spawns(self) -> list[dict[str, object]]:
        """Return wiki-visible spawn copies with their conditions and canonical character keys."""
        query = """
            WITH reps AS (
                SELECT group_key, MIN(member_stable_key) AS stable_key
                FROM character_deduplications WHERE is_wiki_generated = 1 GROUP BY group_key
            ), page_reps AS (
                SELECT c.wiki_page_name, c.encounter_tier, MIN(r.stable_key) AS stable_key
                FROM reps r JOIN characters c ON c.stable_key = r.stable_key
                GROUP BY c.wiki_page_name, c.encounter_tier
            )
            SELECT cs.zone_stable_key AS zone, page_rep.stable_key AS character, c.encounter_tier AS tier,
                   CASE WHEN c.is_vendor = 1 THEN NULLIF(TRIM(c.vendor_desc), '') END AS specialty,
                   c.level, COALESCE(cs.level_mod, 0) AS levelMod,
                   COALESCE(c.group_encounter, 0) AS "group",
                   COALESCE(c.level_scales_with_player, 0) AS scales,
                   COALESCE(cs.night_spawn, 0) AS night, COALESCE(cs.is_rare, 0) AS rare,
                   cs.spawn_chance AS chance, cs.source_script AS script,
                   cs.furniture_item_stable_key AS furniture,
                   cs.spawn_upon_quest_complete_stable_key AS quest,
                   cs.trigger_item_stable_key AS triggerItem, pr.stable_key AS protector,
                   (SELECT json_group_array(sq.quest_stable_key) FROM spawn_point_stop_quests sq
                    WHERE sq.spawn_point_stable_key = cs.spawn_point_stable_key) AS stopQuests
            FROM wiki_character_spawns cs
            JOIN character_deduplications d ON d.member_stable_key = cs.character_stable_key
                                         AND d.is_wiki_generated = 1
            JOIN reps r ON r.group_key = d.group_key
            JOIN characters c ON c.stable_key = cs.character_stable_key
            JOIN page_reps page_rep ON page_rep.wiki_page_name = c.wiki_page_name
                                  AND page_rep.encounter_tier = c.encounter_tier
            JOIN zones z ON z.stable_key = cs.zone_stable_key AND z.wiki_page_name IS NOT NULL
            LEFT JOIN character_deduplications pd ON pd.member_stable_key = cs.protector_stable_key
            LEFT JOIN reps pr ON pr.group_key = pd.group_key
            WHERE (cs.spawn_chance > 0 OR cs.source_script IS NOT NULL OR cs.is_directly_placed = 1)
              AND c.wiki_page_name IS NOT NULL
            ORDER BY zone, character, cs.spawn_point_stable_key
        """
        try:
            rows = [dict(row) for row in self._execute_raw(query, ())]
            for row in rows:
                row["stopQuests"] = json.loads(str(row["stopQuests"]))
            return rows
        except Exception as e:
            raise RepositoryError(f"Failed to retrieve zone roster spawns: {e}") from e

    def get_character_spawn_placements(self) -> list[dict[str, object]]:
        """Return each wiki-visible placement of each character key with its chance, respawn and position.

        `respawn` is the full-group respawn time in seconds, the time the character pages show.
        """
        query = """
            SELECT character_stable_key AS character, spawn_chance AS chance,
                   spawn_delay_4 AS respawn, COALESCE(resets_on_zone_entry, 0) AS resetsOnEntry,
                   x, z, event_x AS eventX, event_z AS eventZ
            FROM wiki_character_spawns
            WHERE spawn_chance > 0 OR source_script IS NOT NULL OR is_directly_placed = 1
            ORDER BY character_stable_key, spawn_point_stable_key
        """
        try:
            return [dict(row) for row in self._execute_raw(query, ())]
        except Exception as e:
            raise RepositoryError(f"Failed to retrieve character spawn placements: {e}") from e

    def get_characters_for_wiki_generation(self) -> list[Character]:
        """Get all characters for wiki page generation.

        The clean DB already excludes SimPlayers and blank-named entries.
        Faction display/wiki fields and faction modifiers are populated via JOINs
        so section generators never need a resolver.

        Returns:
            List of Character entities ordered by display_name.

        Raises:
            RepositoryError: If query execution fails.
        """
        query = """
            WITH vendor_status AS (
                -- Vendor status is not part of the dedup identity, so a group
                -- is a vendor when one of its encountered copies is.
                SELECT s.group_key, MAX(m.is_vendor) AS group_is_vendor
                FROM character_fact_sources s
                JOIN characters m ON m.stable_key = s.member_stable_key
                GROUP BY s.group_key
            ),
            reps AS (
                -- A page shows one representative per deduplication group.
                SELECT d.group_key, MIN(d.member_stable_key) AS rep_stable_key, v.group_is_vendor
                FROM character_deduplications d
                JOIN vendor_status v ON v.group_key = d.group_key
                WHERE d.is_wiki_generated = 1
                GROUP BY d.group_key
            )
            SELECT
                c.stable_key,
                c.object_name,
                c.guid,
                c.resources_path,
                c.class_resource_name,
                c.start_components_listed,
                c.start_components_by_file_id,
                c.is_active_at_load,
                c.npc_name,
                c.display_name,
                c.wiki_page_name,
                c.image_name,
                c.scene,
                c.x,
                c.y,
                c.z,
                c.my_world_faction_stable_key,
                f.display_name  AS my_world_faction_display_name,
                f.wiki_page_name AS my_world_faction_wiki_page_name,
                c.my_faction,
                c.aggro_range,
                c.attack_range,
                c.aggressive_towards,
                c.allies,
                c.is_prefab,
                c.encounter_tier,
                c.is_friendly,
                c.is_npc,
                r.group_is_vendor AS is_vendor,
                c.is_mining_node,
                c.has_stats,
                c.has_dialog,
                c.has_modify_faction,
                c.is_enabled,
                c.invulnerable,
                c.can_be_damaged,
                c.can_never_see_invis,
                c.dps_dummy,
                c.is_wyrm,
                c.no_run,
                c.never_aggro,
                c.no_dmg_cap,
                c.can_phantom_strike,
                c.no_self_heal,
                c.aggro_regardless_of_los,
                c.ignore_los_for_aggro,
                c.sim_players_ignore_until_ordered,
                c.enrage,
                c.shout_on_death,
                c.quest_complete_on_death,
                c.destroy_on_death,
                c.level,
                c.level_scales_with_player,
                c.ac_per_player_level,
                c.base_xp_min,
                c.base_xp_max,
                c.boss_xp_multiplier,
                c.initialized_xp,
                c.xp_per_player_level,
                c.effective_xp_multiplier,
                c.base_hp,
                c.base_ac,
                c.base_mana,
                c.base_str,
                c.base_end,
                c.base_dex,
                c.base_agi,
                c.base_int,
                c.base_wis,
                c.base_cha,
                c.base_res,
                c.base_mr,
                c.base_er,
                c.base_pr,
                c.base_vr,
                c.run_speed,
                c.base_life_steal,
                c.base_mh_atk_delay,
                c.base_oh_atk_delay,
                c.base_armor_pen_percentage,
                c.base_attack_roll_modifier,
                c.cannot_be_snared,
                c.effective_hp,
                c.effective_ac,
                c.effective_base_atk_dmg,
                c.effective_attack_ability,
                c.effective_min_mr,
                c.effective_max_mr,
                c.effective_min_er,
                c.effective_max_er,
                c.effective_min_pr,
                c.effective_max_pr,
                c.effective_min_vr,
                c.effective_max_vr,
                c.pet_spell_stable_key,
                c.spawn_with_status_stable_key,
                c.proc_on_hit_stable_key,
                c.proc_on_hit_chance,
                c.hand_set_resistances,
                c.hard_set_ac,
                c.test_dummy_hand_set_ac,
                c.base_atk_dmg,
                c.oh_atk_dmg,
                c.min_atk_dmg,
                c.damage_range_min,
                c.damage_range_max,
                c.damage_mult,
                c.armor_pen_mult,
                c.power_attack_base_dmg,
                c.power_attack_freq,
                c.heal_tolerance,
                c.leash_range,
                c.aggro_regardless_of_level,
                c.mobile,
                c.group_encounter,
                c.treasure_chest,
                EXISTS (
                    SELECT 1 FROM spells s WHERE s.pet_to_summon_stable_key = c.stable_key
                ) AS is_summon,
                c.guaranteed_drop_rolls,
                c.do_not_leave_corpse,
                c.set_achievement_on_defeat,
                c.set_achievement_on_spawn,
                c.aggro_msg,
                c.aggro_emote,
                c.spawn_emote,
                c.guild_name,
                c.vendor_desc
            FROM reps r
            JOIN characters c ON c.stable_key = r.rep_stable_key
            LEFT JOIN factions f ON f.stable_key = c.my_world_faction_stable_key
            ORDER BY c.display_name COLLATE NOCASE
        """

        try:
            rows = self._execute_raw(query, ())
            characters = [Character.model_validate(dict(row)) for row in rows]

            # Populate faction modifiers from junction table
            stable_keys = [char.stable_key for char in characters if char.stable_key]
            if stable_keys:
                faction_modifiers_map = self._get_faction_modifiers_for_characters(stable_keys)
                for char in characters:
                    if char.stable_key:
                        char.faction_modifiers = faction_modifiers_map.get(char.stable_key, [])

            logger.debug(f"Retrieved {len(characters)} characters for wiki generation")
            return characters
        except Exception as e:
            raise RepositoryError(f"Failed to retrieve characters for wiki: {e}") from e

    def _get_faction_modifiers_for_characters(self, stable_keys: list[str]) -> dict[str, list[FactionModifier]]:
        """Get faction modifiers for multiple characters.

        JOINs the factions table to populate display_name and wiki_page_name
        on each FactionModifier so section generators can build FactionLinks
        without a resolver.

        Args:
            stable_keys: List of character stable keys to query

        Returns:
            Dict mapping character stable key to list of FactionModifiers

        Raises:
            RepositoryError: If query execution fails
        """
        if not stable_keys:
            return {}

        placeholders = ",".join("?" * len(stable_keys))
        query = f"""
            SELECT
                cfm.character_stable_key,
                cfm.faction_stable_key,
                cfm.modifier_value,
                f.display_name   AS faction_display_name,
                f.wiki_page_name AS faction_wiki_page_name
            FROM character_faction_modifiers cfm
            LEFT JOIN factions f ON f.stable_key = cfm.faction_stable_key
            WHERE cfm.character_stable_key IN ({placeholders})
            ORDER BY cfm.character_stable_key, f.display_name COLLATE NOCASE
        """

        try:
            rows = self._execute_raw(query, tuple(stable_keys))

            result: dict[str, list[FactionModifier]] = {}
            for row in rows:
                char_key = str(row["character_stable_key"])
                display = (
                    str(row["faction_display_name"]) if row["faction_display_name"] else str(row["faction_stable_key"])
                )
                wiki = str(row["faction_wiki_page_name"]) if row["faction_wiki_page_name"] else None
                modifier = FactionModifier(
                    faction_stable_key=str(row["faction_stable_key"]),
                    modifier_value=int(row["modifier_value"]),
                    faction_display_name=display,
                    faction_wiki_page_name=wiki,
                )
                if char_key not in result:
                    result[char_key] = []
                result[char_key].append(modifier)

            logger.debug(f"Retrieved faction modifiers for {len(result)} characters")
            return result
        except Exception as e:
            raise RepositoryError(f"Failed to retrieve faction modifiers: {e}") from e

    def get_reward_chests(self) -> dict[CharacterLink, tuple[CharacterLink, ...]]:
        """Return each public raid chest and the public bosses that must be defeated for it.

        Arena rounds award their chest after the round's enemies die. Event scripts
        such as RewardListener spawn their chest once every summoner is defeated.
        """
        query = """
            SELECT r.award_chest_character_stable_key, e.enemy_character_stable_key
            FROM arena_rounds r
            JOIN arena_round_enemies e ON e.arena_round_stable_key = r.stable_key
            JOIN characters boss ON boss.stable_key = e.enemy_character_stable_key
            WHERE boss.encounter_tier = 'boss' AND boss.wiki_page_name IS NOT NULL
            UNION
            SELECT s.character_stable_key, s.summoner_stable_key
            FROM character_summons s
            JOIN characters chest ON chest.stable_key = s.character_stable_key
            JOIN characters boss ON boss.stable_key = s.summoner_stable_key
            WHERE s.summon = 'defeated' AND chest.encounter_tier = 'chest'
                AND boss.encounter_tier = 'boss' AND boss.wiki_page_name IS NOT NULL
        """
        pairs = {(str(row[0]), str(row[1])) for row in self._execute_raw(query)}
        links = {key: self.get_character_link(key) for key in {key for pair in pairs for key in pair}}
        chests: dict[CharacterLink, set[CharacterLink]] = {}
        for chest_key, boss_key in sorted(pairs):
            chest, boss = links[chest_key], links[boss_key]
            if chest and chest.page_title and boss and boss.page_title:
                chests.setdefault(chest, set()).add(boss)
        return {
            chest: tuple(sorted(bosses, key=lambda boss: (boss.display_name.casefold(), boss.stable_key or "")))
            for chest, bosses in chests.items()
        }

    def get_character_link(self, stable_key: str) -> CharacterLink | None:
        """Get a pre-built CharacterLink for a single character by stable key.

        Used for cross-entity links (e.g., pet_to_summon on spells) where the
        section generator needs a ready-to-render link object.

        Args:
            stable_key: Character stable key

        Returns:
            CharacterLink if found, None if character doesn't exist or is excluded.

        Raises:
            RepositoryError: If query execution fails
        """
        query = """
            WITH target_group AS (
                SELECT group_key
                FROM character_deduplications
                WHERE member_stable_key = ?
                LIMIT 1
            ),
            rep AS (
                SELECT MIN(d.member_stable_key) AS rep_stable_key
                FROM character_deduplications d
                WHERE d.group_key = (SELECT group_key FROM target_group)
                  AND d.is_wiki_generated = 1
            )
            SELECT c.stable_key, c.display_name, c.wiki_page_name
            FROM characters c
            WHERE c.stable_key = (SELECT rep_stable_key FROM rep)
            LIMIT 1
        """

        try:
            rows = self._execute_raw(query, (stable_key,))
            if not rows:
                return None
            row = rows[0]
            return CharacterLink(
                page_title=str(row["wiki_page_name"]) if row["wiki_page_name"] else None,
                display_name=str(row["display_name"]),
                stable_key=str(row["stable_key"]),
            )
        except Exception as e:
            raise RepositoryError(f"Failed to retrieve character link for '{stable_key}': {e}") from e

    def get_character_loot_drops(self, character_stable_key: str) -> list[LootDropDisplayInfo]:
        """Project one copy's public drops with equipped-item display metadata."""
        try:
            sources = [
                source
                for source in self._public().sources_from_copies((character_stable_key,))
                if source.kind == "character_drop"
            ]
            if not sources:
                return []
            keys = tuple(sorted({source.item_stable_key for source in sources}))
            placeholders = ",".join("?" for _ in keys)
            metadata = {
                str(row["stable_key"]): row
                for row in self._execute_raw(
                    "SELECT i.stable_key, i.display_name, i.wiki_page_name, i.image_name, "
                    "COALESCE(ld.is_visible, 0) AS is_visible, COALESCE(i.is_unique, 0) AS item_unique "
                    "FROM items i LEFT JOIN loot_drops ld ON ld.item_stable_key = i.stable_key "
                    f"AND ld.character_stable_key = ? WHERE i.stable_key IN ({placeholders})",
                    (character_stable_key, *keys),
                )
            }
            drops = []
            for source in sources:
                row = metadata[source.item_stable_key]
                if row["display_name"] is None or source.probability_min is None:
                    raise RepositoryError(
                        f"Public character drop has no display metadata or chance: {source.source_key}"
                    )
                drops.append(
                    LootDropDisplayInfo(
                        item_link=ItemLink(
                            page_title=str(row["wiki_page_name"]) if row["wiki_page_name"] else None,
                            display_name=str(row["display_name"]),
                            image_name=str(row["image_name"]) if row["image_name"] else None,
                            stable_key=source.item_stable_key,
                        ),
                        drop_probability=source.probability_min,
                        is_guaranteed=source.guaranteed,
                        is_visible=bool(row["is_visible"]),
                        item_unique=bool(row["item_unique"]),
                        quantity_min=source.quantity_min,
                        quantity_max=source.quantity_max,
                    )
                )
            return sorted(drops, key=lambda drop: (-drop.drop_probability, drop.item_link.display_name.casefold()))
        except Exception as e:
            raise RepositoryError(f"Failed to retrieve loot for character {character_stable_key}: {e}") from e

    def get_characters_using_spell(self, spell_stable_key: str) -> list[CharacterLink]:
        """Get characters that use the given spell.

        Returns pre-built CharacterLink objects sorted by display name.

        Args:
            spell_stable_key: Spell stable key (format: 'spell:resource_name')

        Returns:
            List of CharacterLink objects (sorted alphabetically, deduplicated).

        Raises:
            RepositoryError: If query execution fails
        """
        query = """
            WITH spell_groups AS (
                SELECT DISTINCT d.group_key
                FROM character_fact_sources d
                JOIN (
                    SELECT character_stable_key FROM character_attack_spells WHERE spell_stable_key = ?
                    UNION
                    SELECT character_stable_key FROM character_buff_spells WHERE spell_stable_key = ?
                    UNION
                    SELECT character_stable_key FROM character_heal_spells WHERE spell_stable_key = ?
                    UNION
                    SELECT character_stable_key FROM character_group_heal_spells WHERE spell_stable_key = ?
                    UNION
                    SELECT character_stable_key FROM character_cc_spells WHERE spell_stable_key = ?
                    UNION
                    SELECT character_stable_key FROM character_taunt_spells WHERE spell_stable_key = ?
                ) s ON s.character_stable_key = d.member_stable_key
            ),
            reps AS (
                SELECT sg.group_key, MIN(d.member_stable_key) AS rep_stable_key
                FROM spell_groups sg
                JOIN character_deduplications d ON d.group_key = sg.group_key
                WHERE d.is_wiki_generated = 1
                GROUP BY sg.group_key
            )
            SELECT c.stable_key, c.display_name, c.wiki_page_name
            FROM reps r
            JOIN characters c ON c.stable_key = r.rep_stable_key
            ORDER BY c.display_name COLLATE NOCASE
        """

        try:
            rows = self._execute_raw(query, (spell_stable_key,) * 6)
            links = [
                CharacterLink(
                    page_title=str(row["wiki_page_name"]) if row["wiki_page_name"] else None,
                    display_name=str(row["display_name"]),
                    stable_key=str(row["stable_key"]),
                )
                for row in rows
            ]
            logger.debug(f"Found {len(links)} characters using spell '{spell_stable_key}'")
            return links
        except Exception as e:
            raise RepositoryError(f"Failed to retrieve characters using spell '{spell_stable_key}': {e}") from e

    def get_vendor_stock(self) -> list[VendorStockEntry]:
        """Project public offers with copy-local furniture and stock-unlock gates."""
        try:
            public = self._public()
            stock = []
            for source in public.sources():
                if source.kind != "vendor":
                    continue
                if not source.source_group_key or not source.source_copy_stable_key:
                    raise RepositoryError(f"Public vendor offer has no copy identity: {source.source_key}")
                condition_sets = [
                    (*source.conditions, *place.conditions) for place in public.places(source.place_set_key)
                ] or [source.conditions]
                furniture_by_place = [
                    {
                        atom.reference_stable_key
                        for atom in conditions
                        if atom.predicate == "room_furnished" and atom.reference_stable_key is not None
                    }
                    for conditions in condition_sets
                ]
                furniture = set.union(*furniture_by_place) if furniture_by_place else set()
                furniture_key = (
                    next(iter(furniture))
                    if len(furniture) == 1 and all(len(keys) == 1 for keys in furniture_by_place)
                    else None
                )
                quests = {
                    atom.reference_stable_key
                    for atom in source.conditions
                    if atom.phase == "availability" and atom.predicate == "quest_done"
                }
                for quest in sorted(quests, key=lambda key: key or "") if quests else (None,):
                    stock.append(
                        VendorStockEntry(
                            vendor_key=source.source_group_key,
                            copy_key=source.source_copy_stable_key,
                            furniture_key=furniture_key,
                            item_key=source.item_stable_key,
                            quest_key=quest,
                        )
                    )
            return sorted(stock, key=lambda row: (row.vendor_key, row.copy_key, row.item_key, row.quest_key or ""))
        except Exception as e:
            raise RepositoryError(f"Failed to retrieve vendor stock: {e}") from e
